"""Local command records. Never collect stdin, raw OCR, screenshots or model traffic."""
import contextlib
from datetime import datetime, timezone
import importlib.util
import io
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time
import uuid

ROOT = Path(__file__).resolve().parent
STATE = Path(os.environ.get("DESK_STATE", Path.home() / ".cache/desk")).expanduser()
DIRECTORY = STATE / "logs"
RETENTION = 24 * 3600
COMMANDS = set("""begin end stop status say handoff see shot look front read find wait-for
click-text click-el click dclick rclick drag scroll touch-scroll move key type sequence navigate seek link-mark link-run
open windows ask ask-ref ask-report wait""".split())


def recent(now):
    """One file per completed command so stop/status never lock an active command."""
    if DIRECTORY.is_symlink():
        raise OSError("로그 폴더가 링크입니다")
    # On Windows 0o700 becomes an owner-only ACL; an elevated desk would lock out a normal one.
    DIRECTORY.mkdir(mode=0o777 if os.name == "nt" else 0o700, parents=True, exist_ok=True)
    files = []
    for path in DIRECTORY.glob("desk-*.json"):
        match = re.fullmatch(r"desk-(\d+)-[a-f0-9]{32}\.json", path.name)
        if not match or path.is_symlink():
            continue
        if int(match[1]) <= (now - RETENTION) * 1000000:
            path.unlink(missing_ok=True)
        else:
            files.append(path)
    return sorted(files)


def redactor():
    spec = importlib.util.spec_from_file_location("desk_see", ROOT / "desk-see.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module._rules()
    return module.redact


def mask(record, redact):
    def clean(text):
        return "\n".join(redact(line) for line in text.split("\n"))
    record["request"] = [clean(a) for a in record["request"]]
    for key in ("stdout", "stderr"):
        record[key] = clean(record[key])
    return record


def save(argv, stdout, stderr, code, events, timing=None):
    now = time.time()
    recent(now)
    private = "--private-ascii-stdin" in argv
    record = dict(time=datetime.fromtimestamp(now, timezone.utc).isoformat(),
                  route=os.environ.get("DESK_OUTPUT_ROUTE", "local"),
                  request=["type", "[비공개]"] if private else argv,
                  ocr=events, stdout=stdout, stderr=stderr, exit=code)
    if timing is not None:
        record["timing_ms"] = timing
    path = DIRECTORY / f"desk-{int(now * 1000000)}-{uuid.uuid4().hex}.json"
    data = json.dumps(mask(record, redactor()), ensure_ascii=False, indent=2)
    tmp = tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=DIRECTORY, delete=False)
    try:
        with tmp:
            tmp.write(data+"\n")
        os.replace(tmp.name, path)
    finally:
        Path(tmp.name).unlink(missing_ok=True)


def show(args):
    try:
        count = int(args[0]) if args else 10
        if count <= 0 or len(args) > 1:
            raise ValueError
        paths = recent(time.time())[-count:]
        redact = redactor()
        for path in paths:
            try:
                record = json.loads(path.read_text(encoding="utf-8"))
            except FileNotFoundError:
                continue
            print(json.dumps(mask(record, redact), ensure_ascii=False, indent=2))
        return 0
    except (ValueError, OSError, KeyError, TypeError):
        print("desk: 기록을 읽을 수 없습니다. desk review [양의 정수]", file=sys.stderr)
        return 2


def run(main, argv, events, timing=None):
    cmd = argv[1] if argv[:1] == ["-q"] and len(argv) > 1 else (argv or ["help"])[0]
    if cmd not in COMMANDS:
        return main(argv)
    out, err = io.StringIO(), io.StringIO()
    started = time.monotonic()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main(argv)
    if timing is not None:
        timing["command"] = round((time.monotonic() - started) * 1000)
    sys.stdout.write(out.getvalue())
    sys.stderr.write(err.getvalue())
    try:
        save(argv, out.getvalue(), err.getvalue(), code, events, timing)
    except (Exception, SystemExit):
        # Never retry an action or override a stop because recording failed.
        print("desk: 마스킹 설정 또는 저장 경로 오류로 기록을 저장하지 못했습니다.", file=sys.stderr)
    return code


def step_times(directory):
    """Durations from the empty NAME.start / NAME.end files the Bash driver leaves (file times, ms)."""
    at = {p.name: p.stat().st_mtime_ns for p in Path(directory).iterdir()}
    result = {}
    for name in ("action", "settle", "recognize", "ocr", "accessibility", "detector", "fuse"):
        # The parallel readers share one start.
        begin = at.get(name + ".start", at.get("recognize.start"))
        end = at.get(name + ".end")
        if begin is not None and end is not None and end >= begin:
            result[name] = round((end - begin) / 1000000)
    # What ending the wait early would have done; the wait itself is not shortened (desk-helper settle).
    early = Path(directory) / "settle-early"
    if early.exists():
        at_ms, missed = early.read_text().split()
        result["settle_early_at"] = int(at_ms)
        result["settle_early_missed"] = missed == "1"
    return result


def mac(argv):
    command = argv[1:] if argv[:1] == ["-q"] else argv
    if not command or command[0] not in COMMANDS:
        return subprocess.call(["/bin/bash", str(ROOT / "desk"), *argv], env=dict(os.environ, DESK_MAC_DRIVER="1"))
    events, timing = [], {}

    def call(args):
        with tempfile.TemporaryDirectory() as directory:
            trace = Path(directory) / "ocr"
            marks = Path(directory) / "marks"
            marks.mkdir()
            env = dict(os.environ, DESK_MAC_DRIVER="1", DESK_OCR_TRACE=str(trace), DESK_TIMING=str(marks))
            result = subprocess.run(["/bin/bash", str(ROOT / "desk"), *args],
                                    env=env, capture_output=True, encoding="utf-8", errors="replace")
            sys.stdout.write(result.stdout)
            sys.stderr.write(result.stderr)
            timing.update(step_times(marks))
            if trace.exists():
                for line in trace.read_text().splitlines():
                    use, count = line.split()
                    events.append(dict(use=use, rows=int(count) if count.isdigit() else None))
            return result.returncode
    return run(call, argv, events, timing)

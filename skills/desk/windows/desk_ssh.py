"""Relay Windows OpenSSH desk commands into the signed-in interactive desktop session."""
from __future__ import annotations

import ctypes
import json
import os
from pathlib import Path
import subprocess
import sys
import threading
import time
import uuid


TASK_NAME = "desk SSH bridge"
STATE = Path(os.environ.get("DESK_STATE", Path.home() / ".cache" / "desk"))
BRIDGE = STATE / "ssh-windows"
REQUESTS = BRIDGE / "requests"
RESPONSES = BRIDGE / "responses"
HEARTBEAT = BRIDGE / "worker-heartbeat"
WORKER_PID = BRIDGE / "worker.pid"
CREATE_NO_WINDOW = 0x08000000


def _atomic_json(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + "." + uuid.uuid4().hex + ".tmp")
    temporary.write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8")
    os.replace(temporary, path)


def _read_json(path: Path) -> object:
    return json.loads(path.read_text(encoding="utf-8"))


def _worker_fresh() -> bool:
    try:
        return time.time() - HEARTBEAT.stat().st_mtime < 3
    except FileNotFoundError:
        return False


def _powershell(script: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", script],
        capture_output=True,
        encoding="utf-8",
        errors="replace",
    )


def _ps_quote(value: str) -> str:
    return "'" + value.replace("'", "''") + "'"


def _task_action(entry: Path) -> tuple[Path, str]:
    runtime = STATE / "windows" / "Scripts" / "pythonw.exe"
    if not runtime.exists():
        raise RuntimeError("Windows desk 런타임이 없습니다. 먼저 desk.exe setup을 실행하세요.")
    arguments = f'-X utf8 "{entry}" --windows-ssh-worker'
    return runtime, arguments


def setup(entry: Path) -> int:
    """Register one highest, interactive-token task and verify its worker heartbeat."""
    if not ctypes.windll.shell32.IsUserAnAdmin():
        print("desk: SSH 브리지 설치는 관리자 PowerShell에서 한 번 실행해야 합니다.", file=sys.stderr)
        return 2
    runtime, arguments = _task_action(entry)
    root = entry.parent
    script = f"""
$ErrorActionPreference = 'Stop'
$name = {_ps_quote(TASK_NAME)}
$user = [Security.Principal.WindowsIdentity]::GetCurrent().Name
$existing = Get-ScheduledTask -TaskName $name -ErrorAction SilentlyContinue
if ($existing) {{
    Stop-ScheduledTask -TaskName $name -ErrorAction SilentlyContinue
}}
$action = New-ScheduledTaskAction -Execute {_ps_quote(str(runtime))} -Argument {_ps_quote(arguments)} -WorkingDirectory {_ps_quote(str(root))}
$trigger = New-ScheduledTaskTrigger -AtLogOn -User $user
$principal = New-ScheduledTaskPrincipal -UserId $user -LogonType Interactive -RunLevel Highest
$settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit ([TimeSpan]::Zero) -MultipleInstances IgnoreNew
$task = New-ScheduledTask -Action $action -Trigger $trigger -Principal $principal -Settings $settings
Register-ScheduledTask -TaskName $name -InputObject $task -Force | Out-Null
Start-ScheduledTask -TaskName $name
"""
    result = _powershell(script)
    if result.returncode:
        print("desk: SSH 브리지 예약 작업 등록 실패: " + (result.stderr.strip() or result.stdout.strip()), file=sys.stderr)
        return 2
    deadline = time.monotonic() + 12
    while time.monotonic() < deadline:
        if _worker_fresh():
            print(f"Windows SSH 화면 브리지 준비 완료 · 작업: {TASK_NAME}")
            return 0
        time.sleep(.2)
    print("desk: 예약 작업은 등록됐지만 로그인된 Windows 데스크톱에서 워커가 시작되지 않았습니다.", file=sys.stderr)
    return 2


def _start_task() -> bool:
    result = _powershell(
        "$ErrorActionPreference='Stop'; Start-ScheduledTask -TaskName " + _ps_quote(TASK_NAME)
    )
    return result.returncode == 0


def status() -> int:
    script = (
        "$t=Get-ScheduledTask -TaskName " + _ps_quote(TASK_NAME) + " -ErrorAction SilentlyContinue; "
        "if($t){[pscustomobject]@{exists=$true;state=[string]$t.State}|ConvertTo-Json -Compress}"
        "else{'{\"exists\":false}'}"
    )
    result = _powershell(script)
    task = result.stdout.strip() or '{"exists":false}'
    print(task)
    print("worker: " + ("ready" if _worker_fresh() else "not ready"))
    return 0 if result.returncode == 0 and _worker_fresh() else 2


def _validate_arguments(value: object) -> list[str]:
    if not isinstance(value, list) or not value or len(value) > 100:
        raise ValueError("desk 인수 배열이 올바르지 않습니다")
    if not all(isinstance(item, str) and len(item) <= 65536 for item in value):
        raise ValueError("desk 인수가 올바르지 않습니다")
    return value


def _environment():
    environment = os.environ.copy()
    environment["DESK_WINDOWS_INTERACTIVE"] = "1"
    environment["DESK_OUTPUT_ROUTE"] = "windows-ssh"
    environment.pop("SSH_CONNECTION", None)
    environment.pop("SSH_CLIENT", None)
    return environment


def _run_request(entry: Path, arguments: list[str]) -> dict[str, object]:
    environment = _environment()
    runtime = STATE / "windows" / "Scripts" / "python.exe"
    result = subprocess.run(
        [str(runtime), "-X", "utf8", str(entry), *arguments],
        capture_output=True,
        env=environment,
        creationflags=CREATE_NO_WINDOW,
    )
    return {
        "code": result.returncode,
        "stdout": result.stdout.decode("utf-8-sig", "replace"),
        "stderr": result.stderr.decode("utf-8-sig", "replace"),
    }



SESSION_COMMANDS = frozenset("""
front windows see look shot read find wait-for say wait open click-el click-text
key type move click dclick rclick drag scroll sequence
""".split())


def session_main():
    """One child per live session. stdout is reserved for framed replies."""
    from contextlib import redirect_stdout, redirect_stderr
    from io import StringIO
    root = Path(__file__).resolve().parents[1]
    sys.path[:0] = [str(root / "windows"), str(root)]
    sys.pycache_prefix = str(STATE / "pycache")
    os.environ["PYTHONPYCACHEPREFIX"] = sys.pycache_prefix
    import desk_review, desk_windows
    for line in sys.stdin:
        argv = _validate_arguments(json.loads(line))
        cmd = argv[1] if argv[0] == "-q" and len(argv)>1 else argv[0]
        if cmd not in SESSION_COMMANDS:
            raise ValueError("세션 명령이 아닙니다")
        desk_windows.OCR_EVENTS.clear()
        with redirect_stdout(StringIO()) as out, redirect_stderr(StringIO()) as err:
            code = desk_review.run(desk_windows.main, argv, desk_windows.OCR_EVENTS, desk_windows.TIMING_MS)
        print(json.dumps(dict(code=code, stdout=out.getvalue(), stderr=err.getvalue())), flush=True)
        if code == 3:
            return


class SessionRunner:
    def __init__(self, entry):
        self.entry = entry
        self.child = None
        self.revision = None

    def close(self):
        proc, self.child = self.child, None
        if proc is not None:
            try:
                proc.stdin.close()
            except OSError:
                pass
            try:
                proc.wait(timeout=2)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
            proc.stdout.close()

    def run(self, args):
        cmd = args[1] if args[:1] == ["-q"] and len(args)>1 else args[0]
        if cmd in ("begin", "end", "update"):
            self.close()
        if cmd not in SESSION_COMMANDS or not (STATE / "session.json").exists():
            return _run_request(self.entry, args)
        root = self.entry.parent
        revision = tuple(p.stat().st_mtime_ns for p in (
            STATE / "session.json", root / "VERSION", root / "desk_review.py",
            root / "desk-click.py", root / "desk_openvino.py", root / "windows/ocr_worker.py",
            root / "windows/desk_windows.py", Path(__file__)))
        if self.child is None or self.child.poll() is not None or revision != self.revision:
            self.close()
            runtime = STATE / "windows/Scripts/python.exe"
            self.child = subprocess.Popen(
                [str(runtime), "-I", "-B", "-X", "utf8", __file__, "--session"],
                stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                env=_environment(), creationflags=CREATE_NO_WINDOW)
            self.revision = revision
        try:
            self.child.stdin.write(json.dumps(args).encode("ascii") + b"\n")
            self.child.stdin.flush()
            result = json.loads(self.child.stdout.readline())
            if result["code"] == 3:
                self.close()
            return result
        except Exception:
            self.close()
            # The command may already have taken effect. Never replay it.
            if (STATE / "stopped").exists():
                return dict(code=3, stdout="", stderr="desk: 중지됨\n")
            return dict(code=2, stdout="", stderr="desk: 실행기 응답 중단. 입력을 반복하지 말고 화면을 확인하세요.\n")


def worker(entry: Path) -> int:
    """Run forever in the interactive scheduled task and consume same-user requests."""
    REQUESTS.mkdir(parents=True, exist_ok=True)
    RESPONSES.mkdir(parents=True, exist_ok=True)
    WORKER_PID.write_text(str(os.getpid()), encoding="ascii")
    stopping = threading.Event()

    def heartbeat() -> None:
        while not stopping.wait(.5):
            HEARTBEAT.touch()

    HEARTBEAT.touch()
    thread = threading.Thread(target=heartbeat, name="desk-ssh-heartbeat", daemon=True)
    thread.start()
    runner = SessionRunner(entry)
    try:
        while True:
            handled = False
            for request in sorted(REQUESTS.glob("*.json"), key=lambda path: path.stat().st_mtime):
                handled = True
                identifier = request.stem
                current = request.with_suffix(".working")
                try:
                    os.replace(request, current)
                except FileNotFoundError:
                    continue
                try:
                    payload = _read_json(current)
                    if not isinstance(payload, dict):
                        raise ValueError("요청 형식이 올바르지 않습니다")
                    arguments = _validate_arguments(payload.get("args"))
                    response = runner.run(arguments)
                except Exception as error:
                    response = {"code": 2, "stdout": "", "stderr": "desk: SSH 브리지 오류: " + str(error) + "\n"}
                _atomic_json(RESPONSES / f"{identifier}.json", response)
                current.unlink(missing_ok=True)
            if not handled:
                if runner.child is not None and ((STATE / "stopped").exists() or not (STATE / "session.json").exists()):
                    runner.close()
                time.sleep(.015 if runner.child is not None else .08)
    finally:
        runner.close()
        stopping.set()
        WORKER_PID.unlink(missing_ok=True)
    return 0


def relay(entry: Path, arguments: list[str]) -> int:
    if not _worker_fresh():
        if not _start_task():
            print("desk: Windows SSH 화면 브리지가 없습니다. 관리자 PowerShell에서 desk.exe ssh-setup을 한 번 실행하세요.", file=sys.stderr)
            return 2
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline and not _worker_fresh():
            time.sleep(.2)
        if not _worker_fresh():
            print("desk: 로그인된 Windows 데스크톱의 SSH 브리지 워커가 응답하지 않습니다.", file=sys.stderr)
            return 2
    identifier = f"{time.time_ns()}-{uuid.uuid4().hex}"
    request = REQUESTS / f"{identifier}.json"
    response = RESPONSES / f"{identifier}.json"
    _atomic_json(request, {"args": arguments, "created": time.time(), "client": os.getpid()})
    timeout = float(os.environ.get("DESK_SSH_TIMEOUT", "600"))
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if response.exists():
            try:
                result = _read_json(response)
            except (FileNotFoundError, PermissionError):
                # The elevated interactive worker may have completed the atomic
                # rename while Windows still holds a transient scan/share lock.
                # Keep the reply intact and retry instead of deleting it unread.
                time.sleep(.08)
                continue
            try:
                response.unlink(missing_ok=True)
            except PermissionError:
                # The identifier is unique, so delayed cleanup is harmless.
                pass
            if not isinstance(result, dict):
                print("desk: SSH 브리지 응답 형식이 올바르지 않습니다.", file=sys.stderr)
                return 2
            sys.stdout.write(str(result.get("stdout", "")))
            sys.stderr.write(str(result.get("stderr", "")))
            return int(result.get("code", 2))
        time.sleep(.015)
    print("desk: Windows SSH 화면 브리지 응답 시간 초과. 명령을 자동 재시도하지 않습니다.", file=sys.stderr)
    return 2


def should_relay(arguments: list[str]) -> bool:
    if os.environ.get("DESK_WINDOWS_INTERACTIVE") == "1" or not os.environ.get("SSH_CONNECTION"):
        return False
    command = arguments[1] if arguments[:1] == ["-q"] and len(arguments) > 1 else (arguments[0] if arguments else "help")
    return command not in {"setup", "install", "ssh-setup", "ssh-status", "help", "update", "stop", "status", "log"}


if __name__ == "__main__" and sys.argv[1:] == ["--session"]:
    session_main()

"""macOS adapter of desk_navigate: the Bash driver runs it inside one guarded action (act)."""
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
import desk_navigate as nav

CLICK = nav.CLICK


def parse_controls(text):
    controls = []
    for line in text.splitlines():
        box, role, name, state = (line.split("\t") + ["", "", ""])[:4]
        controls.append(dict(box=[int(v) for v in box.split(",")], role=role, name=name.strip(),
                             enabled="비활성" not in state))
    return nav.distinct(controls)


def parse_blockers(text):
    """-> (a dialog, sheet or page modal is open, boxes of other apps' windows lying over this one)"""
    rows = [line.split("\t") for line in text.splitlines() if line]
    return (any(r[0] != "다른 앱 창" for r in rows),
            [[int(v) for v in r[2].split(",")] for r in rows if r[0] == "다른 앱 창"])


class Mac:
    def __init__(self, state, helper):
        self.state, self.helper = Path(state), helper
        self.epoch = CLICK.input_epoch(state)
        self.window = self.call("window").rstrip("\n")
        self.key = CLICK.window_key(self.window)
        self.covers = []

    def call(self, *args, ok=True):
        result = subprocess.run([self.helper, *map(str, args)], capture_output=True, encoding="utf-8")
        self.stderr = result.stderr
        if ok and result.returncode:
            raise nav.Refused(3 if result.returncode == 3 else 6, result.stderr.strip() or "화면 도구 실패")
        return result.stdout

    def current(self):
        if (self.state / "stopped").exists():
            raise nav.Refused(3, "사용자 중지")
        if CLICK.input_epoch(self.state) != self.epoch:
            raise nav.Refused(6, "사용자가 개입했습니다")
        self.window = self.call("window").rstrip("\n")
        if CLICK.window_key(self.window) != self.key:
            raise nav.Refused(6, "대상 창이 바뀌었습니다")

    def region(self):
        x, y, w, h = map(int, self.window.split("\t")[0].split(","))
        width, height = map(int, self.call("size").split())
        return CLICK.intersect([x, y, w, h], [0, 0, width, height])

    def read(self):
        self.current()
        def one(*args):
            return subprocess.run([self.helper, *args], capture_output=True, encoding="utf-8")
        with ThreadPoolExecutor(2) as pool:
            ax, over = pool.submit(one, "ax", "3"), pool.submit(one, "blockers")
            ax, over = ax.result(), over.result()
        self.current()
        blocked, self.covers = parse_blockers(over.stdout)
        # ax writes to stderr when it ran out of time.
        return nav.View(parse_controls(ax.stdout), blocked, bool(ax.returncode or over.returncode or ax.stderr.strip()))

    # ---- adapter
    def progress(self, index, total):
        with (self.state / "actions.log").open("a", encoding="utf-8") as log:
            log.write(time.strftime("%Y-%m-%d %H:%M:%S ") + f"화면 이동 {index}/{total}\n")

    def observed(self):
        try:
            seen = json.loads((self.state / "observation.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            raise nav.Refused(6, "먼저 desk see로 활성 창을 확인하세요")
        if seen["region"] != self.region():
            raise nav.Refused(6, "활성 창 전체의 관측이 필요합니다. desk see로 확인하세요")
        return self.read()

    def look(self):
        return self.read()

    def pause(self):
        time.sleep(.04)

    def hidden(self, action):
        """Run a capture with desk's own marks off the screen (desk hide_focus)."""
        folder = self.state / "hiding"
        folder.mkdir(exist_ok=True)
        fd, token = tempfile.mkstemp(dir=folder)
        os.close(fd)
        try:
            for _ in range(25):
                if not (self.state / "focus-visible").exists():
                    break
                time.sleep(.02)
            return action()
        finally:
            Path(token).unlink(missing_ok=True)

    def press(self, control, verify):
        x, y, w, h = control["box"]
        x, y = int(x + w / 2), int(y + h / 2)
        self.current()
        # The first step is tied to what the agent was shown, later ones to the capture of adopt().
        token = CLICK.prepare(self.state, [x, y], self.window, control["box"])
        verify(self.read())
        panel = (self.state / "panel-rect")
        covers = self.covers + ([[int(float(v)) for v in panel.read_text().split(",")]] if panel.exists() else [])
        if any(CLICK.contains(box, x, y) for box in covers):
            raise nav.Refused(6, "클릭 지점이 다른 창이나 desk 패널에 가려졌습니다")
        image, region = self.state / "click-initial.png", self.region()
        shot = self.hidden(lambda: subprocess.run(
            ["/usr/sbin/screencapture", "-x", "-R", ",".join(map(str, region)), str(image)], capture_output=True))
        if shot.returncode:
            raise nav.Refused(6, "클릭 전 화면 캡처 실패")
        token["binding"] = json.loads(self.call("click-bind", x, y))
        CLICK.verify_initial(token, image, region, token["binding"])
        CLICK.atomic_json(self.state / "click-plan.json", token)
        self.call("guarded-press", x, y, "left", 0, control["name"])
        (self.state / "acted").touch()
        CLICK.invalidate(self.state)

    def arrive(self, deadline, last):
        self.image, self.box = self.state / "navigate.png", self.region()
        reply = self.hidden(lambda: self.call("settle", self.image, ",".join(map(str, self.box))))
        if reply.split("\t")[1] != "still":
            raise nav.Refused(6, "전환 애니메이션이 끝나지 않았습니다")
        self.view = self.read()
        return self.view

    def adopt(self):
        CLICK.observe(self.state, self.image, self.box, self.window,
                      [{"box": c["box"]} for c in self.view.controls], epoch=self.epoch)


def final(state, steps, stops):
    """The recognition returned to the agent must still show the destination."""
    state = Path(state)
    blocked, _ = parse_blockers((state / "see-block.txt").read_text(encoding="utf-8"))
    controls = parse_controls((state / "see-ax.txt").read_text(encoding="utf-8"))
    nav.check(nav.View(controls, blocked, bool((state / "see-ax.err").read_text(encoding="utf-8").strip())), stops)
    if nav.count(controls, steps[-1]["expect"]) != 1:
        raise nav.Refused(6, "마지막 화면이 인식 중 바뀌었습니다")


def main(args):
    command, state, helper, route = args
    try:
        steps, stops = nav.plan([route])
        if command == "run":
            done = nav.run(steps, stops, Mac(state, helper))
            print(f"화면 이동 {done}단계 확인 완료")
        elif command == "final":
            final(state, steps, stops)
        return 0
    except nav.Refused as error:
        if error.code != 2:
            CLICK.invalidate(state)
        print("desk: " + str(error), file=sys.stderr)
        return error.code


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))

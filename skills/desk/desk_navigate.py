"""Guarded navigation over a known route, shared by macOS, Windows and Linux.

The agent decides the route once; every step is checked here without a model call. This file owns the
rules (what may be clicked, what must appear, when to stop). Each platform only supplies an adapter
with its own reading, clicking and waiting, so a rule is never fixed on one OS alone.
"""
import importlib.util
import json
from pathlib import Path
import time

# Controls that lead somewhere. Check boxes, switches, menus and text fields change state instead.
ROLES = ("AXButton", "AXLink", "AXTab", "AXCell", "AXRow")
PLAIN = ROLES + ("AXGroup", "AXImage", "AXGenericElement", "AXHeading", "AXListItem")
WAIT = 3  # seconds for the expected control to appear and the screen to rest


def _click():
    spec = importlib.util.spec_from_file_location("desk_click_navigation", Path(__file__).with_name("desk-click.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


CLICK = _click()


class Refused(Exception):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code


class View:
    """What one read of the window found."""
    def __init__(self, controls, blocked=False, incomplete=False):
        self.controls, self.blocked, self.incomplete = controls, blocked, incomplete


def plan(args):
    try:
        value = json.loads(args[0]) if len(args) == 1 else None
    except ValueError:
        value = None
    if not isinstance(value, dict) or set(value) - {"steps", "stopOn"}:
        raise Refused(2, "navigate에는 steps와 선택 항목 stopOn을 지정하세요")
    steps, stops = value.get("steps"), value.get("stopOn", [])

    def label(v):
        return isinstance(v, str) and 0 < len(v) <= 160 and v == v.strip() and v.isprintable() and "*" not in v
    if not isinstance(stops, list) or len(stops) > 20 or not all(map(label, stops)):
        raise Refused(2, "stopOn은 중단할 컨트롤 이름 목록입니다")
    if not isinstance(steps, list) or not 1 <= len(steps) <= 8:
        raise Refused(2, "화면 이동은 1~8단계로 지정하세요")
    for step in steps:
        if (not isinstance(step, dict) or set(step) != {"click", "expect"}
                or not all(map(label, step.values())) or step["click"] == step["expect"]
                or any(v in stops for v in step.values())):
            raise Refused(2, "각 단계에 클릭할 이름과 새로 나타날 이름을 다르게 지정하세요")
    return steps, set(stops)


def count(controls, name):
    return sum(c["name"] == name for c in controls)


def binding_at(controls, x, y):
    return min((c for c in controls if c["enabled"] and c["role"] != "Text" and CLICK.contains(c["box"], x, y)),
               key=lambda c: CLICK.area(c["box"]), default=None)


def check(view, stops, waiting=False):
    if view.blocked:
        raise Refused(6, "팝업 또는 대화상자가 나타났습니다")
    if any(c["name"] in stops for c in view.controls):
        raise Refused(6, "지정한 중단 항목이 나타났습니다")
    if view.incomplete and not waiting:
        raise Refused(6, "접근성 컨트롤 목록이 불완전합니다")


def target(controls, step, previous):
    if previous and count(controls, previous) != 1:
        raise Refused(6, "직전 단계의 화면 표시가 바뀌었습니다")
    if count(controls, step["expect"]):
        raise Refused(6, "다음 화면의 표시가 이미 있어 전환을 구분할 수 없습니다")
    matches = [c for c in controls if c["name"] == step["click"]]
    if len(matches) != 1:
        raise Refused(6, "클릭 대상이 없거나 여러 개입니다")
    found = matches[0]
    if not found["enabled"] or found["role"] not in ROLES:
        raise Refused(6, "활성화된 탐색 컨트롤이 아닙니다")
    x, y, w, h = found["box"]
    if not CLICK.same_binding(found, binding_at(controls, x + w / 2, y + h / 2)):
        raise Refused(6, "클릭 지점에서 다른 컨트롤이 겹칩니다")
    return found


def distinct(controls):
    """One entry per visible control where a platform reports its layers under one name (a row and its cell).

    Only plain layers strictly around each other are merged. Two equal controls stay two, and a check box
    or switch inside a row stays, so an ambiguous or state-changing target is still refused.
    """
    def inside(a, b):
        return (b[0] <= a[0] and b[1] <= a[1] and a[0] + a[2] <= b[0] + b[2] and a[1] + a[3] <= b[1] + b[3])

    def rank(c):
        return (c["role"] not in ROLES, CLICK.area(c["box"]), ROLES.index(c["role"]) if c["role"] in ROLES else 0)
    kept = []
    for c in sorted(controls, key=rank):
        same = [k for k in kept if c["name"] and k["name"] == c["name"] and c["role"] in PLAIN and k["role"] in PLAIN
                and (inside(k["box"], c["box"]) or inside(c["box"], k["box"]))
                and (k["box"], k["role"]) != (c["box"], c["role"])]
        if not same:
            kept.append(c)
    return [c for c in controls if any(c is k for k in kept)]


def run(steps, stops, ui, errors=()):
    """Walk the route. ui: progress(i, n), observed(), press(control, verify), look(), pause(),
    arrive(deadline, last) and adopt(). The views come from observed, look and arrive."""
    previous, done = None, 0
    try:
        for index, step in enumerate(steps, 1):
            ui.progress(index, len(steps))
            view = ui.observed()
            check(view, stops)
            found = target(view.controls, step, previous)

            def verify(live):
                check(live, stops)
                if not CLICK.same_binding(found, target(live.controls, step, previous)):
                    raise Refused(6, "계획한 이동 대상이 바뀌었습니다")
            ui.press(found, verify)
            deadline = time.monotonic() + WAIT
            while True:
                view = ui.look()
                check(view, stops, waiting=True)
                shown = count(view.controls, step["expect"])
                if shown > 1:
                    raise Refused(6, "예상한 화면 표시가 여러 개입니다")
                if shown == 1 and not view.incomplete:
                    break
                if time.monotonic() >= deadline:
                    raise Refused(6, "예상한 화면 표시를 찾지 못했습니다")
                ui.pause()
            # A control may be exposed before its transition finishes painting.
            view = ui.arrive(deadline, index == len(steps))
            check(view, stops)
            previous = step["expect"]
            if count(view.controls, previous) != 1:
                raise Refused(6, "캡처 중 예상한 화면 표시가 바뀌었습니다")
            if index < len(steps):
                ui.adopt()
            done = index
        return done
    except (Refused, CLICK.StaleClick, *errors) as error:
        if getattr(error, "code", 6) == 3:
            raise
        raise Refused(6, f"{done}/{len(steps)}단계 확인 완료. 진행 중인 클릭은 이미 실행됐을 수 있습니다. {error}") from error

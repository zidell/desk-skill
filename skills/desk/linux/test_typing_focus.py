"""type가 입력칸이 아닌 포커스에 글자를 보내지 않게 하는 공통 판정(desk-click.py typing_focus)."""
import importlib.util
from pathlib import Path
import unittest

spec = importlib.util.spec_from_file_location("desk_click", Path(__file__).resolve().parent.parent / "desk-click.py")
CLICK = importlib.util.module_from_spec(spec)
spec.loader.exec_module(CLICK)


class TypingFocusTests(unittest.TestCase):
    def test_text_inputs_on_each_platform(self):
        for role, editable in (("AXTextField", None), ("AXTextArea", None), ("ControlType.Edit", None),
                               ("entry", False), ("terminal", False), ("section", True)):
            self.assertEqual(CLICK.typing_focus(role, editable), "ok", role)

    def test_qt_container_does_not_hide_unique_editor(self):
        from accessibility import resolve_focus
        layout={"role":"filler","editable":False}
        field={"role":"text","editable":True,"id":"field"}
        binding={"id":"field","enabled":True,"focused":True}
        focused=[layout,dict(layout,role="panel"),field]
        self.assertEqual(resolve_focus(focused,[binding]),field)
        for controls in ([],[dict(binding,enabled=False)],[dict(binding,id="other")]):
            self.assertEqual(resolve_focus(focused,controls),layout)
        conflict=resolve_focus(focused+[dict(layout,role="button")],[binding])
        self.assertEqual(CLICK.typing_focus(**conflict),"refuse")

    def test_known_non_inputs_are_refused(self):
        # Gmail 2026-12-16: focus on a button or the page body turned typed letters into shortcuts.
        for role, editable in (("AXButton", None), ("ControlType.Button", None), ("push button", False),
                               ("document web", False), ("link", False)):
            self.assertEqual(CLICK.typing_focus(role, editable), "refuse", role)

    def test_missing_or_undecided_focus_is_not_refused(self):
        for role in ("", "AXWebArea", "ControlType.Document", "Pane"):
            self.assertEqual(CLICK.typing_focus(role, None), "unknown", role)


if __name__ == "__main__":
    unittest.main()

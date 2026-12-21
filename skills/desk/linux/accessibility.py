"""Read only visible controls of the foreground process. No text/value/action APIs."""
import json
import sys


# Wayland toolkits report window-relative extents. The top-level accessible is matched to one of
# KWin's rectangles; Chrome's spans the shadowed buffer, so fitting it to the frame squeezed every
# control toward the centre (~2.5%, 19px at the bottom of a 1100px window, 2026-12-14).
# Only a rectangle with the same aspect ratio within ASPECT_TOLERANCE is trusted.
ASPECT_TOLERANCE = 0.004


def root_transform(rect, natives):
    """rect: (x, y, w, h) of the top-level accessible. natives: KWin window dicts.
    Returns ((ox, oy, sx, sy), visible_box) or None when no rectangle matches."""
    x, y, w, h = rect
    if min(w, h) <= 0:
        return None
    best = None
    for win in natives:
        visible = win["box"]
        for key in ("bufferBox", "clientBox", "box"):
            b = win.get(key)
            if not b or min(b[2], b[3]) <= 0:
                continue
            sx, sy = b[2] / w, b[3] / h
            if not (.25 <= sx <= 4 and .25 <= sy <= 4):
                continue
            mismatch = abs(sx - sy) / max(sx, sy)
            if mismatch <= ASPECT_TOLERANCE and (best is None or mismatch < best[0]):
                best = (mismatch, (b[0] - x * sx, b[1] - y * sy, sx, sy), visible)
    return None if best is None else (best[1], best[2])


def resolve_focus(focused, bindings):
    # Qt Quick can mark both layout containers and their editor as focused.
    # Only trust a unique, visible mapped editor. A conflicting button still vetoes typing.
    if not focused:return None
    controls=[item for item in focused if item["role"] not in ("filler","panel")]
    if len(controls)==1 and controls[0]["editable"] and any(
            b["focused"] and b["enabled"] and b["id"]==controls[0]["id"] for b in bindings):
        return controls[0]
    if len(controls)>1:return {"role":"ambiguous","editable":False}
    return focused[0]


def collect(window):
    import gi
    gi.require_version("Atspi", "2.0")
    from gi.repository import Atspi
    Atspi.set_timeout(350, 500)
    roles = {"push button":"AXButton", "button":"AXButton", "toggle button":"AXToggle", "check box":"AXCheckBox",
        "radio button":"AXRadioButton", "entry":"AXTextField", "password text":"AXTextField",
        "link":"AXLink", "combo box":"AXComboBox", "slider":"AXSlider",
        "menu item":"AXMenuItem", "check menu item":"AXMenuItem", "radio menu item":"AXMenuItem",
        "page tab":"AXTab", "table cell":"AXCell", "spin button":"AXIncrementor"}
    box = window["box"]
    def intersect(a,b):
        x,y=max(a[0],b[0]),max(a[1],b[1])
        return [x,y,max(0,min(a[0]+a[2],b[0]+b[2])-x),max(0,min(a[1]+a[3],b[1]+b[3])-y)]
    desktop = Atspi.get_desktop(0)
    desktop.clear_cache_single()
    result, warnings = [], []
    focused = []
    dialogs = []
    apps = [desktop.get_child_at_index(i) for i in range(desktop.get_child_count())]
    for app in apps:
        if app.get_process_id() != window["pid"]:
            continue
        app.clear_cache_single()
        # ACTIVE/FOCUSED top-level selection prevents names of background tabs/windows
        # in this process from entering the observation.
        roots=[]
        for i in range(min(app.get_child_count(),100)):
            child=app.get_child_at_index(i)
            child.clear_cache_single()
            states=child.get_state_set()
            popup="menu" in child.get_role_name().lower() and states.contains(Atspi.StateType.SHOWING) and bool(window.get("popups"))
            if states.contains(Atspi.StateType.ACTIVE) or popup: roots.append(child)
        if not roots:
            warnings.append("접근성이 활성 창을 식별하지 못해 OCR만 사용합니다")
            continue
        pending=[]
        for root in roots:
            try:
                rect=root.get_component_iface().get_extents(Atspi.CoordType.SCREEN)
                if min(rect.width,rect.height)<=0:continue
                native=window.get("popups",[]) if "menu" in root.get_role_name().lower() else [window]
                if not native:continue
                mapped=root_transform((rect.x,rect.y,rect.width,rect.height),native)
                if mapped is None:
                    warnings.append("접근성 창의 좌표 배율을 검증하지 못해 OCR만 사용합니다");continue
                transform,visible_box=mapped
                pending.append((root,0,transform,visible_box))
            except Exception: warnings.append("접근성 최상위 창의 좌표를 확인하지 못했습니다")
        count=0
        while pending and count<2500:
            node,depth,transform,visible_box=pending.pop();count+=1
            try:
                node.clear_cache_single()
                states=node.get_state_set()
                if states.contains(Atspi.StateType.DEFUNCT):continue
                visible=states.contains(Atspi.StateType.SHOWING) and states.contains(Atspi.StateType.VISIBLE)
                if visible and states.contains(Atspi.StateType.FOCUSED):
                    focused.append({"role":node.get_role_name().lower(),"editable":states.contains(Atspi.StateType.EDITABLE),
                                    "id":str(window["pid"])+":"+node.path})
                if visible:
                    role=node.get_role_name().lower(); mapped=roles.get(role)
                    if role in ("alert","dialog","file chooser","password text") or states.contains(Atspi.StateType.MODAL):
                        dialogs.append((role,node.path))
                    if role=="text" and states.contains(Atspi.StateType.EDITABLE):mapped="AXTextField"
                    if mapped:
                        component=node.get_component_iface()
                        if component:
                            rect=component.get_extents(Atspi.CoordType.SCREEN)
                            ox,oy,sx,sy=transform
                            bounds=[ox+rect.x*sx,oy+rect.y*sy,rect.width*sx,rect.height*sy]
                            clipped=intersect(bounds,visible_box)
                            if min(clipped[2:])>0:
                                flags=[]
                                enabled=states.contains(Atspi.StateType.ENABLED)
                                for flag,label in ((Atspi.StateType.CHECKED,"켬"),(Atspi.StateType.SELECTED,"선택됨"),(Atspi.StateType.EXPANDED,"펼침")):
                                    if states.contains(flag):flags.append(label)
                                if not enabled:flags.append("비활성")
                                result.append({"id":str(window["pid"])+":"+node.path,"role":mapped,
                                    "name":node.get_name() or "", "box":clipped,"enabled":enabled,
                                    "state":" · ".join(flags),"focused":states.contains(Atspi.StateType.FOCUSED)})
                if depth<28 and visible:
                    for i in range(min(node.get_child_count(),500)):
                        child=node.get_child_at_index(i)
                        if child:pending.append((child,depth+1,transform,visible_box))
            except Exception as error:
                if not warnings:warnings.append("접근성 일부 읽기 실패: "+type(error).__name__)
        if pending:warnings.append("접근성 조회 한도에 도달해 일부 컨트롤이 빠졌습니다")
    return {"dialogs":sorted(dialogs),"bindings":result,"warnings":warnings,"focus":resolve_focus(focused,result)}


def response(window):
    try:
        return collect(window)
    except Exception as error:
        return {"bindings":[],"warnings":["접근성 사용 불가: "+str(error)]}


if __name__ == "__main__":
    import os
    if not os.environ.get("DESK_PRIVATE_ATSPI"):
        from accessibility_worker import runtime_environment
        os.execve(sys.executable,[sys.executable,*sys.argv],runtime_environment())
    import ctypes
    # Refuse an incomplete installation rather than silently querying through
    # the system library and reintroducing the connection leak.
    private=ctypes.CDLL(os.path.join(os.environ["DESK_PRIVATE_ATSPI"],"libatspi.so.0.0.1"),mode=ctypes.RTLD_GLOBAL)
    if ctypes.CDLL("libatspi.so.0").gtools_atspi_runtime_revision() != 1:
        raise RuntimeError("접근성 런타임 버전 불일치")
    if sys.argv[1:] == ["--serve"]:
        for line in sys.stdin:
            request=json.loads(line)
            print(json.dumps({"request_id":request["request_id"],**response(request["window"])},ensure_ascii=False),flush=True)
    else:
        print(json.dumps(response(json.loads(sys.argv[1])),ensure_ascii=False))

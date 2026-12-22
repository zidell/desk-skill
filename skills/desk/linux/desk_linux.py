"""Linux desk CLI and persistent visible session; display-specific code is in adapters."""
import csv
import fcntl
import functools
import hashlib
import importlib.util
import io
import json
import math
import os
from pathlib import Path
import signal
import socket
import subprocess
import sys
import time
import uuid

ROOT = Path(__file__).resolve().parent.parent
STATE = Path(os.environ.get("DESK_STATE", Path.home()/".cache"/"desk")).expanduser().resolve()
STYLE = json.loads((ROOT/"widget.json").read_text())
STOP = "중지됨: 사용자가 컴퓨터 제어를 중지했습니다. 즉시 멈추고 새 요청을 기다리세요."


def handoff_text_color(message, now=None):
    if "사용자 차례" not in message:return STYLE["foreground"]
    interval=max(1,STYLE["handoffFlashMilliseconds"])/1000
    phase=int((time.monotonic() if now is None else now)/interval)%2
    return STYLE["accent"] if phase==0 else STYLE["foreground"]


class DeskError(Exception):
    def __init__(self, code, message):
        super().__init__(message)
        self.code=code


def module(name, filename):
    spec=importlib.util.spec_from_file_location(name,ROOT/filename)
    result=importlib.util.module_from_spec(spec);spec.loader.exec_module(result)
    return result


CLICK=module("desk_click", "desk-click.py")
FUSION=module("desk_fusion", "desk-see.py")
OCR_EVENTS=[]


def state_dir():
    STATE.mkdir(parents=True,exist_ok=True,mode=0o700)
    STATE.chmod(0o700)
    (STATE/"shots").mkdir(exist_ok=True,mode=0o700)


def socket_path():
    # AF_UNIX path length is bounded even if DESK_STATE is a long test directory.
    runtime=Path(os.environ.get("XDG_RUNTIME_DIR", "/tmp"))
    return runtime/("desk-"+str(os.getuid())+"-"+hashlib.sha256(str(STATE).encode()).hexdigest()[:16]+".sock")


def send(argv, timeout=650):
    with socket.socket(socket.AF_UNIX,socket.SOCK_STREAM) as connection:
        connection.settimeout(timeout);connection.connect(str(socket_path()))
        connection.sendall(json.dumps(argv,ensure_ascii=False).encode()+b"\n")
        data=b""
        while b"\n" not in data:
            chunk=connection.recv(65536)
            if not chunk:raise RuntimeError("desk 세션 연결이 닫혔습니다")
            data+=chunk
        return json.loads(data)


def log(message):
    from resources import rotate_log
    rotate_log(STATE/"actions.log")
    with (STATE/"actions.log").open("a",encoding="utf-8") as output:
        output.write(time.strftime("%Y-%m-%d %H:%M:%S ")+message.replace("\n"," ")+"\n")


def run(argv, pump=None, timeout=15, input_data=None, on_started=None):
    process=subprocess.Popen(argv,stdin=subprocess.PIPE if input_data is not None else subprocess.DEVNULL,
                             stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    start=time.monotonic()
    try:
        if on_started:on_started()
        while True:
            try:
                pending,input_data=input_data,None
                out,err=process.communicate(input=pending,timeout=.05)
                break
            except subprocess.TimeoutExpired:
                if pump:pump(.005)
                if time.monotonic()-start>timeout:raise DeskError(2,"로컬 도구 시간 초과: "+Path(argv[0]).name)
        if process.returncode:raise DeskError(2,err.decode("utf-8","replace").strip() or "로컬 도구 실패")
        return out.decode("utf-8","replace")
    finally:
        if process.poll() is None:process.kill();process.communicate()


def timed(name):
    """Add one phase's wall time to the command record. Phases may overlap."""
    def wrap(method):
        @functools.wraps(method)
        def run_phase(self,*args,**kwargs):
            began=time.monotonic()
            try:return method(self,*args,**kwargs)
            finally:
                spent=self.phases.setdefault(name,[0,0])
                spent[0]+=1;spent[1]+=round((time.monotonic()-began)*1000)
        return run_phase
    return wrap


def doctor():
    import openvino_ocr
    import importlib.util
    import shutil
    session=os.environ.get("XDG_SESSION_TYPE", "wayland" if os.environ.get("WAYLAND_DISPLAY") else "x11")
    lines=["platform: Linux", "session: "+session,"desktop: "+os.environ.get("XDG_CURRENT_DESKTOP","unknown"),
           "state: "+str(STATE),"runtime: "+sys.executable]
    for name in ("PyQt6","PIL","dbus","gi","Xlib"):
        lines.append(name+": "+("installed" if importlib.util.find_spec(name) else "missing"))
    for name in ("tesseract","cmake","c++","spectacle","pkg-config"):
        lines.append(name+": "+str(shutil.which(name) or "missing"))
    lines.append("OCR: "+("PP-OCRv5 / OpenVINO CPU" if openvino_ocr.enabled() else "Tesseract (선택 설치 → desk setup --openvino)"))
    if shutil.which("tesseract"):
        langs=subprocess.run(["tesseract","--list-langs"],capture_output=True,text=True,timeout=5).stdout.splitlines()[1:]
        lines.append("OCR languages: "+", ".join(langs))
    try:
        bus=subprocess.run(["busctl","--user","get-property","org.a11y.Bus","/org/a11y/bus","org.a11y.Status","IsEnabled"],
                           capture_output=True,text=True,timeout=5).stdout.strip()
        lines.append("accessibility bus: "+("enabled" if bus=="b true" else "disabled → 시스템 설정에서 보조 기술(접근성)을 켜거나 "
                     "gsettings set org.gnome.desktop.interface toolkit-accessibility true 후 다시 로그인"))
    except (OSError,subprocess.TimeoutExpired):
        lines.append("accessibility bus: unknown (busctl 없음) — OCR만으로 동작할 수 있음")
    lines.append("Wayland safety: KDE only; other compositors are refused")
    if session=="wayland":
        include=Path("/usr/include/LayerShellQt/window.h")
        cached=Path.home()/".cache/desk/headers/usr/include/LayerShellQt/window.h"
        lines.append("LayerShellQt headers: "+("installed" if include.exists() or cached.exists() else "missing"))
        approved=any(STATE.glob("portal-restore-token-*"))
        lines.append("capture: "+{"native":"KDE Spectacle (DESK_CAPTURE=native)","portal":"PipeWire (approval required)"}.get(
            os.environ.get("DESK_CAPTURE","auto"),
            "PipeWire on approved monitors, otherwise KDE Spectacle" if approved
            else "KDE Spectacle (더 빠른 화면 공유 → desk begin --stream 으로 모니터마다 한 번 승인)"))
    sys.path.insert(0,str(Path(__file__).resolve().parent))
    from setup_linux import install_status
    lines.extend(install_status())
    try:lines.append("session status: "+send(["status"],2)["output"])
    except (OSError,RuntimeError):lines.append("panel: off")
    print("\n".join(lines))
    return 0


class Session:
    ocr_cache=None
    ocr_worker=None
    baseline=None
    captured_view=None
    access_incomplete=False
    dialogs=()
    seen_dialogs=()
    partial=None
    phases={}

    def __init__(self, app):
        self.ocr_events=[]
        self.phases={}
        from PyQt6 import QtCore,QtGui,QtWidgets
        self.app=app;self.QtCore=QtCore;self.QtGui=QtGui;self.QtWidgets=QtWidgets
        self.backend=None;self.active=False;self.busy=False;self.lines=[];self.warnings=[];self.last_activity=0;self.last_epoch=None
        from accessibility_worker import AccessibilityWorker
        self.accessibility_worker=AccessibilityWorker()
        import openvino_ocr
        if openvino_ocr.enabled():
            self.ocr_worker=openvino_ocr.worker()
            self.app.aboutToQuit.connect(self.ocr_worker.close)
        self.app.aboutToQuit.connect(self.accessibility_worker.close)
        self.quiet=False;self.observation=None;self.expected=None;self.expected_focus=None
        self.popup_pending=False;self.occluded_panel_box=None;self.ocr_languages=None
        from widget import Panel,Marks
        self.panel=Panel(STYLE,flags=QtCore.Qt.WindowType.FramelessWindowHint|QtCore.Qt.WindowType.WindowStaysOnTopHint|QtCore.Qt.WindowType.Tool|QtCore.Qt.WindowType.WindowDoesNotAcceptFocus)
        self.panel.setAttribute(QtCore.Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.panel.setAttribute(QtCore.Qt.WidgetAttribute.WA_TranslucentBackground)
        self.panel.setObjectName("DeskPanel");self.panel.setWindowTitle("desk · 중지(ESC)")
        self.marks=Marks(STYLE)
        self.layer=None
        if os.environ.get("XDG_SESSION_TYPE")=="wayland" or os.environ.get("WAYLAND_DISPLAY") and os.environ.get("XDG_SESSION_TYPE")!="x11":
            from layer import load,configure
            self.layer=load();configure(self.layer,self.panel,margin=STYLE["bottomMargin"]);configure(self.layer,self.marks,overlay=True)
        self.panel.resize(STYLE["width"],STYLE["height"])
        self.panel.setStyleSheet(f'QLabel {{color:{STYLE["foreground"]};border:0;background:transparent;}} QPushButton {{color:white;background:{STYLE["accent"]};border:0;border-radius:10px;padding:8px;}}')
        layout=QtWidgets.QHBoxLayout(self.panel);layout.setContentsMargins(14,5,10,5)
        text=QtWidgets.QVBoxLayout();self.older=QtWidgets.QLabel();self.newer=QtWidgets.QLabel()
        self.older.setStyleSheet(f'font-size:{STYLE["olderFontSize"]}px;color:{STYLE["muted"]};')
        self.newer.setStyleSheet(f'font-size:{STYLE["newerFontSize"]}px;')
        text.addWidget(self.older);text.addWidget(self.newer);layout.addLayout(text,1)
        button=QtWidgets.QPushButton(STYLE["stopLabel"]);button.setFixedWidth(STYLE["stopWidth"]);button.clicked.connect(self.stop);layout.addWidget(button)
        self.timer=QtCore.QTimer();self.timer.timeout.connect(self.tick);self.timer.start(100)
        self.listener=socket.socket(socket.AF_UNIX,socket.SOCK_STREAM)
        socket_path().unlink(missing_ok=True)
        self.listener.bind(str(socket_path()));os.chmod(socket_path(),0o600);self.listener.listen(8);self.listener.setblocking(False)
        self.notifier=QtCore.QSocketNotifier(self.listener.fileno(),QtCore.QSocketNotifier.Type.Read)
        self.notifier.activated.connect(self.receive)
        import gi
        from gi.repository import GLib
        self.glib=GLib.MainContext.default()

    def pump(self, seconds=0):
        until=time.monotonic()+seconds
        while True:
            self.app.processEvents()
            while self.glib.pending():self.glib.iteration(False)
            if time.monotonic()>=until:return
            time.sleep(min(.005,max(0,until-time.monotonic())))

    def hide_stopped(self):
        backend=getattr(self,"backend",None)
        if getattr(backend,"stream",False) and backend.session:backend.close_stream()
        self.panel.hide()
        self.marks.target=None;self.marks.elements=[];self.marks.ripple=None;self.marks.hide()

    def tick(self):
        if (STATE/"stopped").exists():
            self.hide_stopped()
            return
        color=handoff_text_color(self.newer.text())
        self.newer.setStyleSheet(f'font-size:{STYLE["newerFontSize"]}px;color:{color};')
        if self.backend:
            try:
                self.backend.heartbeat()
                if self.active:
                    snapshot=self.backend.snapshot()
                    if self.last_epoch!=snapshot["epoch"]:
                        if self.last_epoch is not None:self.last_activity=time.monotonic()
                        self.last_epoch=snapshot["epoch"]
                    if (STATE/"stopped").exists():self.hide_stopped()
            except Exception:
                if self.active:self.stop()

    def show_message(self, message, record=True):
        if record:log(message)
        if not self.lines or self.lines[-1]!=message:self.lines=(self.lines+[message])[-2:]
        self.older.setText(self.lines[0][:50] if len(self.lines)>1 else "")
        self.newer.setText(self.lines[-1][:50])

    def stop(self):
        (STATE/"stopped").write_text("사용자 중지\n")
        CLICK.invalidate(STATE)
        self.hide_stopped()
        self.show_message("중지됨 · 새 요청을 기다립니다")

    def check(self):
        if (STATE/"stopped").exists():raise DeskError(3,STOP)
        if not self.active or not self.panel.isVisible():raise DeskError(2,"desk begin으로 보이는 제어 세션을 먼저 시작하세요")
        if not self.backend.snapshot().get("armed"):raise DeskError(2,"안전 어댑터가 비활성화되어 입력을 거부합니다")

    def idle(self):
        self.tick();self.check()
        idle=float(os.environ.get("DESK_USER_IDLE","5"))
        while time.monotonic()-self.last_activity<idle or self.backend.snapshot().get("physicalInputHeld",False):
            self.pump(.03);self.tick();self.check()

    @staticmethod
    def keywindow(window):
        return [window.get("id"),window.get("pid"),window.get("box")]

    def current(self, expected=None):
        self.check()
        window=self.backend.snapshot()
        if window.get("locked"):raise DeskError(6,"잠금 화면에서는 조작하지 않습니다")
        if not window.get("id") or not window.get("pid"):raise DeskError(6,"대상 창을 식별하지 못했습니다")
        # Do not use the agent's own host or a terminal as an accidental input target.
        if window["pid"]==os.getpid() or (any(n in window["app"].lower() for n in ("ghostty","konsole","gnome-terminal","wezterm","codex")) and window["id"]!=getattr(self,"explicit_terminal_id",None)):
            raise DeskError(1,"에이전트 터미널·호스트 창입니다. 대상 앱을 desk open으로 먼저 앞으로 가져오세요")
        if expected is not None and expected.get("popups",[])!=window.get("popups",[]):
            raise DeskError(6,"팝업이 바뀌었습니다. desk see로 확인하세요")
        if expected is not None and (self.keywindow(window)!=self.keywindow(expected) or window["epoch"]!=expected["epoch"]):
            raise DeskError(6,"마지막으로 본 뒤 창·위치·사용자 입력이 바뀌었습니다. desk see로 다시 확인하세요")
        return window

    def place_panel(self):
        screen=self.app.primaryScreen().availableGeometry()
        x=screen.x()+(screen.width()-STYLE["width"])//2;y=screen.y()+screen.height()-STYLE["height"]-STYLE["bottomMargin"]
        self.panel.move(x,y)
        if not self.layer and getattr(self.backend,"guard",None):
            self.backend.guard.PlacePanel(os.getpid(),x,y,STYLE["width"],STYLE["height"])

    def begin(self, label, stream=False):
        if self.active:raise DeskError(2,"이미 제어 세션이 실행 중입니다. 중지 상태는 새 요청에서 end 후 begin으로 시작하세요")
        (STATE/"stopped").unlink(missing_ok=True);CLICK.invalidate(STATE)
        self.expected=None;self.expected_focus=None;self.observation=None
        self.links={}
        self.baseline=self.captured_view=None
        self.dialogs=self.seen_dialogs=()
        self.partial=None
        session=os.environ.get("XDG_SESSION_TYPE", "wayland" if os.environ.get("WAYLAND_DISPLAY") else "x11")
        if session=="wayland":
            from wayland import Wayland
            self.backend=Wayland(STATE,self.pump,stream)
        elif stream:raise DeskError(2,"--stream은 KDE Wayland에서만 지원합니다")
        elif session=="x11":
            from x11 import X11
            self.backend=X11(STATE,self.pump)
        else:raise DeskError(2,"지원하지 않는 디스플레이 세션: "+session)
        if getattr(self.backend,"stream",False):
            self.panel_opacity=self.QtWidgets.QGraphicsOpacityEffect(self.panel)
            self.panel_opacity.setOpacity(1)
            self.panel.setGraphicsEffect(self.panel_opacity)
        self.show_message("시작 준비 · "+label)
        self.panel.show();self.pump(.08)
        try:
            if self.ocr_worker:
                try:self.ocr_worker.start()
                except OSError:pass  # Retry at first read, then use Tesseract.
            self.backend.start()
            self.place_panel();self.pump(.05)
            if (STATE/"stopped").exists():raise DeskError(3,STOP)
            self.backend.arm(STYLE["userPointerThresholdPixels"])
            self.active=True;self.last_epoch=self.backend.snapshot()["epoch"];self.last_activity=0
            self.show_message("제어 시작 · "+label)
            mode=" · PipeWire" if getattr(self.backend,"stream",False) else ""
            return "제어 시작: "+self.backend.name+mode+" · 하단 중지 버튼 / 물리 ESC 한 번"+("\n경고: "+self.backend.notice if getattr(self.backend,"notice","") else "")
        except BaseException:
            self.active=False
            try:self.backend.close()
            finally:self.backend=None;self.panel.hide()
            if (STATE/"stopped").exists():raise DeskError(3,STOP)
            raise

    @timed("capture")
    def capture(self, region=None):
        from resources import prune_shots
        protected=[self.observation["image"]] if self.observation else []
        prune_shots(STATE/"shots",protected)
        streaming=getattr(self.backend,"stream",False) is True
        active=self.backend.snapshot()
        keep_panel=self.popup_pending or bool(active.get("popups"))
        if streaming:self.backend.discard_pending()
        self.marks.hidden_for_capture=True
        try:
            if streaming:
                # Unmapping starts a compositor animation visible to PipeWire.
                # Paint both surfaces clear in place before sampling instead.
                self.marks.update()
                if not keep_panel:self.panel_opacity.setOpacity(0)
                # A later frame in the same transition often has no marks left.
                # Only use the short path if the panel is outside both crops.
                settle=.22
                if region and active.get("box") and not self.marks.isVisible():
                    screen=self.app.primaryScreen().geometry()
                    top=screen.y()+screen.height()-STYLE["height"]-STYLE["bottomMargin"]
                    if self.layer and all(box[1]+box[3]<top for box in (region,active["box"])):
                        settle=.07
                self.pump(settle)
            else:
                self.marks.hide()
                if not keep_panel:self.panel.hide()
                self.pump(.07)
            if (STATE/"stopped").exists():raise DeskError(3,STOP)
            image,bounds=self.backend.capture()
        except RuntimeError:
            if (STATE/"stopped").exists():raise DeskError(3,STOP)
            raise
        finally:
            if streaming:
                self.marks.hide()
                if not keep_panel:self.panel_opacity.setOpacity(1)
            elif not keep_panel and self.active and not (STATE/"stopped").exists():
                self.panel.show();self.place_panel();self.pump(.01)
            self.marks.hidden_for_capture=False
        self.occluded_panel_box=None
        if keep_panel:
            # Re-mapping a top-level tool surface can dismiss a menu grab.
            # Keep the panel mapped and mask its visible area instead of reading
            # its text or pretending controls underneath it are visible.
            from PIL import ImageDraw
            screen=self.app.primaryScreen().geometry()
            panel=[screen.x()+(screen.width()-STYLE["width"])/2,screen.y()+screen.height()-STYLE["height"]-STYLE["bottomMargin"],STYLE["width"],STYLE["height"]+2]
            if not self.layer:
                r=self.panel.frameGeometry();panel=[r.x(),r.y(),r.width(),r.height()]
            self.occluded_panel_box=panel
            visible=CLICK.intersect(panel,bounds)
            if min(visible[2:])>0:
                x,y,w,h=visible;sx,sy=image.width/bounds[2],image.height/bounds[3]
                ImageDraw.Draw(image).rectangle((math.floor((x-bounds[0])*sx),math.floor((y-bounds[1])*sy),math.ceil((x+w-bounds[0])*sx),math.ceil((y+h-bounds[1])*sy)),fill="black")
        # Keep the visible window in RAM only, before cropping the OCR input.
        self.captured_view=None
        if active.get("box"):
            x,y,w,h=CLICK.intersect(active["box"],bounds)
            sx,sy=image.width/bounds[2],image.height/bounds[3]
            left,top=round((x-bounds[0])*sx),round((y-bounds[1])*sy)
            right,bottom=round((x+w-bounds[0])*sx),round((y+h-bounds[1])*sy)
            if right>left and bottom>top:
                self.captured_view=(self.keywindow(active),(bounds[0]+left/sx,bounds[1]+top/sy,sx,sy),
                                    image.crop((left,top,right,bottom)).convert("RGB"))
        if region:
            if min(region[2:])<=0 or CLICK.intersect(region,bounds)!=list(region):raise DeskError(2,"캡처 영역이 선택한 화면 밖입니다")
            x,y,w,h=region;ox,oy,bw,bh=bounds
            sx,sy=image.width/bw,image.height/bh
            left,top,right,bottom=round((x-ox)*sx),round((y-oy)*sy),round((x+w-ox)*sx),round((y+h-oy)*sy)
            image=image.crop((left,top,right,bottom))
            # Preserve the real pixel-aligned origin and scale. Re-labeling a
            # rounded pixel crop with the requested fractional rectangle creates
            # 1px differences against full-screen evidence at fractional DPI.
            bounds=[ox+left/sx,oy+top/sy,(right-left)/sx,(bottom-top)/sy]
        path=STATE/"shots"/(uuid.uuid4().hex+".png");image.save(path,compress_level=1)
        return path,bounds

    def check_outside(self,window,region,tolerance=0,*,frame=None,retries=2):
        from PIL import ImageChops
        before,now=self.baseline,self.captured_view
        if (window.get("popups") or not before or not now or before[:2]!=now[:2]
                or now[0]!=self.keywindow(window) or before[2].size!=now[2].size):
            raise DeskError(6,"팝업 또는 창 확인이 필요합니다. desk see로 창 전체를 확인하세요")
        ox,oy,sx,sy=now[1]
        x,y,w,h=region
        diff=ImageChops.difference(before[2],now[2])
        diff.paste((0,0,0),(round((x-ox)*sx),round((y-oy)*sy),round((x+w-ox)*sx),round((y+h-oy)*sy)))
        if all(high<=tolerance for _,high in diff.getextrema()):return frame
        # A thin vertical change inside the focused editor may be a blinking
        # caret. Never ignore pixels: require a fresh matching frame before use.
        if frame and retries and getattr(self.backend,"stream",False) is True:
            if tolerance:diff=diff.point(lambda v:255 if v>tolerance else 0)
            left,top,right,bottom=diff.getbbox()
            if right-left<=math.ceil(2*sx) and bottom-top>=6*sy:
                line=[ox+left/sx,oy+top/sy,(right-left)/sx,(bottom-top)/sy]
                editor=self.caret_editor(window,line)
                if editor:
                    _,bounds=frame
                    path,fresh=self.capture(bounds)
                    self.current(window)
                    if fresh!=bounds or not CLICK.same_binding(editor,self.caret_editor(window,line)):
                        raise DeskError(6,"입력칸 또는 캡처 영역이 바뀌었습니다. desk see로 확인하세요")
                    return self.check_outside(window,region,tolerance,frame=(path,fresh),retries=retries-1)
        raise DeskError(6,"영역 밖 화면이 바뀌었습니다. desk see로 대화상자 여부를 확인하세요")

    def caret_editor(self,window,line):
        self.current(window)
        fields=[b for b in self.input_controls(window) if b.get("focused") and b["enabled"]
                and b["role"]=="AXTextField" and CLICK.intersect(b["box"],line)==line]
        if not self.dialogs and not self.access_incomplete and len(fields)==1:return fields[0]

    def input_controls(self,window):
        controls=self.accessibility(window)
        if self.dialogs!=self.seen_dialogs:
            raise DeskError(6,"대화상자 또는 암호 입력칸이 바뀌었습니다. desk see로 확인하세요")
        return controls

    @timed("accessibility")
    def accessibility(self, window):
        try:
            result=self.accessibility_worker.request(window,self.pump,timeout=5)
        except (OSError,EOFError,TimeoutError,ValueError):
            result={"bindings":[],"warnings":["접근성 도구 응답 실패: 화면 픽셀·OCR만 사용합니다"]}
        self.access_incomplete=bool(result["warnings"])
        self.dialogs=tuple(result.get("dialogs",()))
        self.last_focus=result.get("focus")
        self.warnings.extend(result["warnings"])
        self.warnings=list(dict.fromkeys(self.warnings))[-32:]
        return result["bindings"]

    def recognize(self, path, bounds, window):
        # Keep AT-SPI and its Qt event pump on the main thread while Tesseract runs.
        bindings=[]
        def read_controls():
            bindings.extend(self.accessibility(window))
        ocr=self.ocr_lines(path,bounds,on_started=read_controls)
        if self.occluded_panel_box:bindings=[b for b in bindings if CLICK.area(CLICK.intersect(b["box"],self.occluded_panel_box))==0]
        bindings=[{**b,"box":CLICK.intersect(b["box"],bounds)} for b in bindings if min(CLICK.intersect(b["box"],bounds)[2:])>0]
        (STATE/"ocr.tsv").write_text("\n".join(ocr))
        (STATE/"ax.tsv").write_text("\n".join(",".join(map(str,b["box"]))+"\t"+b["role"]+"\t"+b["name"].replace("\t"," ").replace("\n"," ")+"\t"+b["state"] for b in bindings))
        (STATE/"det.tsv").write_text("")
        elements=FUSION.fuse(STATE/"ocr.tsv",STATE/"ax.tsv",STATE/"det.tsv")
        for element in elements:element["src"]=sorted(element["src"])
        return elements,bindings

    @timed("ocr")
    def ocr_lines(self, path, bounds, use="elements+image", on_started=None):
        event={"use":use,"rows":None}
        self.ocr_events.append(event)
        # Cache only raw lines in memory. Always fuse and redact with current rules.
        key=(tuple(bounds),hashlib.sha256(path.read_bytes()).digest())
        if self.ocr_cache and self.ocr_cache[0]==key:
            event["use"]="cache"
            lines,engine=self.ocr_cache[1:]
            if on_started:on_started()
        else:
            self.ocr_cache=None
            lines=None
            engine="tesseract"
            if self.ocr_worker:
                import openvino_ocr
                def started():
                    nonlocal on_started
                    fn,on_started=on_started,None
                    if fn:fn()
                try:
                    lines=openvino_ocr.recognize(self.ocr_worker,path,bounds,self.ocr_pump,started,event)
                    if lines:engine="openvino"
                    else:event["fallback"]="empty"
                except (OSError,EOFError,ValueError) as error:
                    event["fallback"]=type(error).__name__
                if not lines:
                    self.check()
                    self.warnings.append("OpenVINO 결과가 없거나 실패해 Tesseract로 다시 확인합니다")
            if not lines:lines=self._ocr_lines(path,bounds,on_started)
            if lines:self.ocr_cache=(key,lines,engine)
        event["engine"]=engine
        if engine=="tesseract" and "kor" not in self.ocr_languages:
            self.warnings.append("한국어 OCR 모델 없음: 영어 OCR만 사용합니다")
        event["rows"]=len(lines)
        return lines

    def ocr_pump(self,seconds):
        self.pump(seconds)
        self.check()

    def ocr_language(self):
        languages=self.ocr_languages
        return "kor+eng" if "kor" in languages and "eng" in languages else "eng" if "eng" in languages else languages[0]

    def _ocr_lines(self, path, bounds, on_started):
        """Tesseract lines as "x,y,w,h<TAB>text" in screen coordinates."""
        if not self.ocr_languages:
            self.ocr_languages=run(["tesseract","--list-langs"],self.pump,timeout=5).splitlines()[1:]
        languages=self.ocr_languages
        if not languages:raise DeskError(2,"사용할 수 있는 OCR 언어 모델이 없습니다")
        language=self.ocr_language()
        from PIL import Image
        import ocr_bands
        options=["stdout","-l",language,"--psm","11","-c","tessedit_create_tsv=1"]
        with Image.open(path) as image:
            sx,sy=bounds[2]/image.width,bounds[3]/image.height
            choice=os.environ.get("DESK_OCR_WORKERS","1")
            if choice not in ("1","2","3","4"):raise DeskError(2,"DESK_OCR_WORKERS는 1~4 중 하나여야 합니다")
            workers=min(os.cpu_count() or 1,int(choice))
            bands=ocr_bands.spans(image,workers)
            if len(bands)>1:
                self.ocr_events[-1]["bands"]=len(bands)
                def scan(data,offset):
                    tsv=run(["tesseract","stdin",*options],timeout=20,input_data=data)
                    return self.parse_lines(tsv,bounds,sx,sy,offset)
                return ocr_bands.recognize(image,bands,scan,self.pump,on_started)
        tsv=run(["tesseract",str(path),*options],self.pump,timeout=20,on_started=on_started)
        return self.parse_lines(tsv,bounds,sx,sy,0)

    @staticmethod
    def parse_lines(tsv,bounds,sx,sy,offset):
        if not tsv.startswith("level\tpage_num\t"):raise DeskError(2,"OCR이 좌표 TSV를 반환하지 않았습니다")
        lines={}
        for row in csv.DictReader(io.StringIO(tsv),delimiter="\t",quoting=csv.QUOTE_NONE):
            text=" ".join(row.get("text","").split())
            if not text or float(row.get("conf","-1"))<0:continue
            key=tuple(row[k] for k in ("page_num","block_num","par_num","line_num"))
            x,y,w,h=(int(row[k]) for k in ("left","top","width","height"))
            lines.setdefault(key,[]).append((x,y,w,h,text))
        ocr=[]
        for words in lines.values():
            x=min(w[0] for w in words);y=min(w[1] for w in words)
            right=max(w[0]+w[2] for w in words);bottom=max(w[1]+w[3] for w in words)
            box=[bounds[0]+x*sx,bounds[1]+(y+offset)*sy,(right-x)*sx,(bottom-y)*sy]
            ocr.append(",".join(map(str,box))+"\t"+" ".join(w[4] for w in words))
        return ocr

    def front_region(self,window):
        boxes=[window["box"]]+[p["box"] for p in window.get("popups",[])]
        x=min(b[0] for b in boxes);y=min(b[1] for b in boxes)
        front=[x,y,max(b[0]+b[2] for b in boxes)-x,max(b[1]+b[3] for b in boxes)-y]
        return CLICK.intersect(front,self.backend.region)

    def inspect_front(self,command,args):
        options={}
        allowed=("--id",) if command=="front" else ("--id","--region")
        for i in range(0,len(args),2):
            key=args[i]
            if key not in allowed or key in options or i+1>=len(args) or not args[i+1]:
                raise DeskError(2,"창 확인 옵션 오류. desk help를 확인하세요")
            options[key]=args[i+1]
        region=None
        if "--region" in options:
            try:region=[int(n) for n in options["--region"].split(",")]
            except ValueError:region=[]
            if len(region)!=4 or min(region[2:])<=0:raise DeskError(2,"--region은 정수 x,y,너비,높이로 지정하세요")
        if command!="front":self.idle()
        window=self.current()
        if "--id" in options and window["id"]!=options["--id"]:
            raise DeskError(6,"대상 창이 활성 창과 다릅니다. desk windows로 확인하세요")
        if command=="front":
            if options and window.get("popups"):raise DeskError(6,"팝업이 있습니다. desk see로 확인하세요")
            if options:return "활성 창 일치"
            return json.dumps(window,ensure_ascii=False)
        frame=self.result_frame(window,lambda:self.current(window),region)
        return self.observe(frame=frame,region=region)

    def result_frame(self,window,check,region=None):
        # A new menu may extend outside the crop. A title update alone doesn't
        # change the geometry; use the title from the post-capture snapshot.
        for _ in range(2):
            selected=self.front_region(window)
            if region is not None:
                if window.get("popups"):raise DeskError(6,"팝업이 있습니다. desk see로 확인하세요")
                selected=CLICK.intersect(region,selected)
                if min(selected[2:])<=0:raise DeskError(2,"지정 영역이 활성 창 밖입니다")
            path,bounds=self.capture(selected)
            fresh=check()
            if fresh.get("popups")==window.get("popups"):
                return path,bounds,fresh
            window=fresh
        raise DeskError(6,"결과 화면이 전환 중입니다. desk see로 다시 확인하세요")

    def observe(self, recognize=True, full=False, region=None, frame=None):
        self.warnings=[]
        if frame is None:
            self.idle();window=self.current()
            selected=CLICK.intersect(region,self.backend.region) if region else (None if full else self.front_region(window))
            path,bounds=self.capture(selected)
        else:
            path,bounds,window=frame
            self.current(window)
        for attempt in range(2):
            if region is not None and (recognize or self.baseline):
                path,bounds=self.check_outside(window,bounds,frame=(path,bounds))
            elements,bindings=self.recognize(path,bounds,window) if recognize else ([],[])
            fresh=self.current(window)
            if frame is None or (window["title"]==fresh["title"] and window.get("popups")==fresh.get("popups")):
                break
            # A slow app finished navigation during OCR. Never publish the prior page.
            if attempt:raise DeskError(6,"인식 중 화면이 계속 바뀌었습니다. desk see로 다시 확인하세요")
            path,bounds,window=self.result_frame(fresh,lambda:self.current(fresh),region)
            self.warnings=[]
        if recognize:
            if region is not None and self.dialogs:
                raise DeskError(6,"대화상자 또는 암호 입력칸이 있습니다. desk see로 확인하세요")
            self.seen_dialogs=self.dialogs
            if self.dialogs:self.warnings.append("대화상자 또는 암호 입력칸이 있습니다. 입력 전에 확인하세요")
        self.partial=bounds if region is not None else None
        # A region-only image cannot establish what was previously visible outside it.
        if recognize or not self.partial:self.baseline=self.captured_view
        CLICK.observe(STATE,path,bounds,self.keywindow(window),elements,bindings,epoch=str(window["epoch"]))
        self.observation={"window":window,"image":str(path),"region":bounds,"elements":elements,"bindings":bindings}
        self.expected=window
        self.expected_focus=next((b for b in bindings if b.get("focused")),None)
        marked=path.with_name(path.stem+"-marked.png")
        if recognize:
            palette={key:tuple(int(STYLE[name][i:i+2],16) for i in (1,3,5)) for key,name in (("A","scanControl"),("O","scanText"),("D","scanDetection"))}
            FUSION.draw_marks(elements,str(path),bounds[0],bounds[1],bounds[2],str(marked),
                              colors=palette,rows=FUSION.ocr_rows(STATE/"ocr.tsv"),
                              whole_lines=bool(getattr(self,"ocr_worker",None)))
        else:
            # The raw capture stays the click evidence; the agent gets a copy with secrets painted over.
            marked=path.with_name(path.stem+"-shown.png")
            tsv=STATE/"shot-ocr.tsv";tsv.write_text("\n".join(self.ocr_lines(path,bounds,"image")))
            rows=FUSION.ocr_rows(tsv)
            FUSION.redact_image(str(path),rows,bounds[0],bounds[1],bounds[2],out=str(marked),
                                whole_lines=bool(getattr(self,"ocr_worker",None)))
        if recognize and not window.get("popups"):
            self.marks.scan(elements,self.backend.region);self.place_marks()
        result=[f"→ {window['app']} · {FUSION.redact(window['title'])}", "region: "+",".join(map(str,bounds)), "image: "+str(marked)]
        for i,e in enumerate(elements,1):
            x,y,w,h=e["box"]
            result.append(f'{i} · {x+w/2:.1f},{y+h/2:.1f} · {e["kind"]} · {e["name"]}'+(" ["+e["state"]+"]" if e["state"] else "")+" · ["+"".join(sorted(e["src"]))+"]")
        result.extend("경고: "+w for w in self.warnings)
        return "\n".join(result)

    def require(self, result):
        self.check()
        if not result:raise DeskError(6,"입력 직전 안전 검사가 거부했습니다. 다시 화면을 확인하세요")

    def place_marks(self):
        self.pump(.005)
        if not self.layer and getattr(self.backend,"guard",None):
            self.backend.guard.PlaceOverlay(os.getpid(),*map(round,self.marks.region))

    @timed("move")
    def move(self,x,y,window):
        if not math.isfinite(x) or not math.isfinite(y) or not CLICK.contains(self.backend.region,x,y):
            raise DeskError(2,"커서 좌표가 선택한 화면 밖입니다")
        self.current(window)
        start=self.backend.snapshot()["pointer"]
        distance=math.dist(start,[x,y]);duration=distance/STYLE["cursorPointsPerSecond"]
        steps=max(1,math.ceil(duration/(STYLE["cursorFrameMilliseconds"]/1000)))
        began=time.monotonic()
        for i in range(1,steps+1):
            self.current(window)
            self.require(self.backend.motion(start[0]+(x-start[0])*i/steps,start[1]+(y-start[1])*i/steps,window))
            self.pump(max(0,began+duration*i/steps-time.monotonic()))

    def approach(self,x,y,window,requested=None,verify=None):
        token=CLICK.prepare(STATE,[x,y],self.keywindow(window),requested)
        path,bounds=self.capture(self.observation["region"])
        if verify:path,bounds=self.check_outside(window,requested,CLICK.PIXEL_TOLERANCE,frame=(path,bounds))
        elif self.partial:path,bounds=self.check_outside(window,bounds,frame=(path,bounds))
        controls=self.input_controls(window)
        if verify:verify(controls)
        binding=self.binding_at(controls,x,y)
        CLICK.verify_initial(token,path,bounds,binding)
        if not window.get("popups"):
            self.marks.mark_target(token["box"],self.backend.region);self.place_marks()
        self.move(x,y,window)
        # Hover paint is not click evidence. Recheck identity and input immediately.
        controls=self.input_controls(window)
        if verify:verify(controls)
        current=self.binding_at(controls,x,y)
        CLICK.verify_arrival(STATE,token,binding,current)
        self.marks.target=None;self.marks.hide();self.pump(.005)
        self.current(window)
        return path,bounds,current

    @staticmethod
    def binding_at(bindings,x,y):
        return min((b for b in bindings if b["enabled"] and b["role"]!="Text" and CLICK.contains(b["box"],x,y)),key=lambda b:CLICK.area(b["box"]),default=None)

    def click(self,x,y,mode="left",requested=None,verify=None):
        self.idle()
        if not self.observation:raise DeskError(6,"desk see/shot으로 화면을 먼저 확인하세요")
        window=self.current(self.observation["window"])
        path,bounds,current=self.approach(x,y,window,requested,verify)
        button=273 if mode=="right" else 272
        try:
            self.require(self.backend.button(button,True,window))
        finally:self.backend.button(button,False,window)
        if mode=="double":
            if current is None:raise DeskError(6,"접근성 대상 없는 더블클릭은 첫 클릭 뒤 재확인이 필요합니다")
            self.current(window)
            if not CLICK.same_binding(current,self.binding_at(self.input_controls(window),x,y)):raise DeskError(6,"첫 클릭 뒤 대상이 바뀌었습니다")
            try:self.require(self.backend.button(button,True,window))
            finally:self.backend.button(button,False,window)
        self.popup_pending=mode=="right"
        try:
            # Let the page transition paint before sampling the final result.
            if not self.quiet:self.pump(.5)
            result=self.after(window,settle=0)
        finally:self.popup_pending=False
        if mode!="right" and not self.expected.get("popups"):
            self.marks.clicked(x,y,self.backend.region);self.place_marks()
        if self.observation and self.observation["region"]==bounds and self.keywindow(self.expected)==self.keywindow(window):
            from PIL import Image,ImageChops
            with Image.open(path) as before,Image.open(self.observation["image"]) as after:
                if before.size==after.size and ImageChops.difference(before.convert("RGB"),after.convert("RGB")).getbbox() is None:
                    raise DeskError(5,"클릭 뒤 화면 변화 없음. 결과를 확인하세요.\n"+result)
        return result

    def settled(self,frame,check,limit=1.2):
        """Return the first streamed frame that equals the one before it.

        PipeWire delivers a frame before a page finishes painting; Spectacle's
        start-up used to hide that. A page that never rests keeps its last frame.
        """
        deadline=time.monotonic()+limit
        while time.monotonic()<deadline:
            prior=self.captured_view
            frame=self.result_frame(frame[2],check)
            if (prior and self.captured_view and prior[:2]==self.captured_view[:2]
                    and CLICK.matching_pixels(prior[2],self.captured_view[2])):break
        return frame

    def after(self,window,refresh_focus=True,settle=.3):
        CLICK.invalidate(STATE);self.observation=None
        streaming=getattr(self.backend,"stream",False) is True
        if streaming and not self.quiet:self.pump(settle)
        current=self.current()
        if current["epoch"]!=window["epoch"]:raise DeskError(6,"입력 도중 사용자가 개입했습니다. 다시 화면을 확인하세요")
        self.expected=current
        if self.quiet:
            if self.keywindow(current)!=self.keywindow(window) or current.get("popups")!=window.get("popups"):
                raise DeskError(6,"입력 뒤 창 또는 팝업이 바뀌었습니다. desk see로 확인하세요")
            controls=self.input_controls(current)
            if refresh_focus:self.expected_focus=next((b for b in controls if b.get("focused")),None)
            return "입력 완료"
        def checked_window():
            fresh=self.current()
            if self.keywindow(fresh)!=self.keywindow(current) or fresh["epoch"]!=current["epoch"]:
                raise DeskError(6,"결과 화면을 읽는 중 창·사용자 입력이 바뀌었습니다")
            return fresh
        frame=self.result_frame(current,checked_window)
        if streaming:frame=self.settled(frame,checked_window)
        return self.observe(frame=frame)

    def key(self,combo,window=None,repeat=1):
        self.idle()
        if window is None and self.expected is None:raise DeskError(6,"desk see/shot으로 대상 창을 먼저 확인하세요")
        window=self.current(window or self.expected)
        if self.partial:
            path,bounds=self.capture(self.partial)
            self.check_outside(window,bounds,frame=(path,bounds))
        controls=self.input_controls(window)
        if self.expected_focus and not (repeat>1 and combo.lower() in ("ctrl","control","primary")):
            focus=next((b for b in controls if b.get("focused")),None)
            same=bool(focus) and all(self.expected_focus.get(k)==focus.get(k) for k in ("id","role","name","enabled")) and all(abs(a-b)<=1 for a,b in zip(self.expected_focus["box"],focus["box"]))
            if not same:
                fields=("id","role","box","enabled")
                raise DeskError(6,"마지막으로 본 뒤 키보드 포커스가 바뀌었습니다. desk see로 다시 확인하세요\n"+json.dumps({"expected":{k:self.expected_focus.get(k) for k in fields},"current":{k:focus.get(k) for k in fields} if focus else None},ensure_ascii=False))
        aliases={"primary":"Control_L","ctrl":"Control_L","control":"Control_L","alt":"Alt_L","shift":"Shift_L","super":"Super_L","win":"Super_L",
          "return":"Return","enter":"Return","esc":"Escape","escape":"Escape","tab":"Tab","space":"space","backspace":"BackSpace","delete":"Delete",
          "up":"Up","down":"Down","left":"Left","right":"Right","home":"Home","end":"End","pageup":"Prior","pagedown":"Next"}
        parts=combo.split("+")
        if not all(parts):raise DeskError(2,"잘못된 키 조합")
        symbols=[aliases.get(p.lower(),p) for p in parts]
        if hasattr(self.backend,"chord"):
            for index in range(repeat):
                if index:time.sleep(.08)  # Bound tap timing; native ESC guard remains active.
                window=self.current(window)
                self.require(self.backend.chord(symbols,window))
            return window
        held=[]
        try:
            for symbol in symbols:self.require(self.backend.key(symbol,True,window));held.append(symbol)
        finally:
            for symbol in reversed(held):self.backend.key(symbol,False,window)
        return window

    def key_plan(self,plan):
        """Bounded held-key test through the normal guard, with physical-input cancellation."""
        self.idle();window=self.current(self.expected)
        if "userEpoch" not in window:raise DeskError(2,"이 어댑터는 실제 입력 구분을 지원하지 않습니다")
        if not isinstance(plan,list) or not 1<=len(plan)<=32:raise DeskError(2,"키 계획은 1..32 단계여야 합니다")
        total=0
        for step in plan:
            if not isinstance(step,list) or len(step)!=3 or not isinstance(step[0],str) or len(step[0])!=1 or step[0] not in "abcdefghijklmnopqrstuvwxyz" or not isinstance(step[1],bool) or not isinstance(step[2],int) or not 0<=step[2]<=2000:raise DeskError(2,"각 단계: [영문 키, 누름 여부, 0..2000ms]")
            total+=step[2]
        if total>10000:raise DeskError(2,"키 계획은 10초 이하여야 합니다")
        identity=self.keywindow(window);user_epoch=window["userEpoch"];held=[]
        def checked_window():
            current=self.current()
            if self.keywindow(current)!=identity or current.get("userEpoch")!=user_epoch:raise DeskError(6,"키 유지 검사 중 창 또는 실제 사용자 입력이 바뀌었습니다")
            return current
        try:
            for symbol,down,milliseconds in plan:
                current=checked_window()
                if down:
                    if symbol in held:raise DeskError(2,"이미 누른 키입니다: "+symbol)
                    self.require(self.backend.key(symbol,True,current));held.append(symbol)
                else:
                    if symbol not in held:raise DeskError(2,"누르지 않은 키입니다: "+symbol)
                    self.require(self.backend.key(symbol,False,current));held.remove(symbol)
                end=time.monotonic()+milliseconds/1000
                while time.monotonic()<end:self.pump(min(.01,max(0,end-time.monotonic())));checked_window()
        finally:
            for symbol in reversed(held):
                try:self.backend.key(symbol,False,self.backend.snapshot())
                except Exception:pass
        current=checked_window();self.expected=current;self.expected_focus=None
        CLICK.invalidate(STATE);self.observation=None
        if self.quiet:return "키 유지 검사 완료"
        return self.observe(frame=self.result_frame(current,checked_window))

    @staticmethod
    def navigation_plan(args):
        try:
            plan=json.loads(args[0]) if len(args)==1 else None
        except ValueError:
            plan=None
        if not isinstance(plan,dict) or set(plan)-{"steps","stopOn"}:
            raise DeskError(2,"navigate에는 steps와 선택 항목 stopOn을 지정하세요")
        steps=plan.get("steps")
        stops=plan.get("stopOn",[])
        def label(v):
            return isinstance(v,str) and 0<len(v)<=160 and v==v.strip() and v.isprintable() and "*" not in v
        if not isinstance(stops,list) or len(stops)>20 or not all(map(label,stops)):
            raise DeskError(2,"stopOn은 중단할 컨트롤 이름 목록입니다")
        if not isinstance(steps,list) or not 1<=len(steps)<=8:
            raise DeskError(2,"화면 이동은 1~8단계로 지정하세요")
        for step in steps:
            if (not isinstance(step,dict) or set(step)!={"click","expect"}
                    or not all(map(label,step.values())) or step["click"]==step["expect"]
                    or any(v in stops for v in step.values())):
                raise DeskError(2,"각 단계에 클릭할 이름과 새로 나타날 이름을 다르게 지정하세요")
        return steps,set(stops)

    def navigation_check(self,window,controls,stops,waiting=False):
        if window.get("popups") or self.dialogs:
            raise DeskError(6,"팝업 또는 대화상자가 나타났습니다")
        if any(b["name"] in stops for b in controls):
            raise DeskError(6,"지정한 중단 항목이 나타났습니다")
        if self.access_incomplete and not waiting:
            raise DeskError(6,"접근성 컨트롤 목록이 불완전합니다")

    def navigation_target(self,controls,step,previous):
        if previous and sum(b["name"]==previous for b in controls)!=1:
            raise DeskError(6,"직전 단계의 화면 표시가 바뀌었습니다")
        if any(b["name"]==step["expect"] for b in controls):
            raise DeskError(6,"다음 화면의 표시가 이미 있어 전환을 구분할 수 없습니다")
        matches=[b for b in controls if b["name"]==step["click"]]
        if len(matches)!=1:raise DeskError(6,"클릭 대상이 없거나 여러 개입니다")
        b=matches[0]
        if not b["enabled"] or b["role"] not in ("AXButton","AXLink","AXTab","AXCell","AXRow"):
            raise DeskError(6,"활성화된 탐색 컨트롤이 아닙니다")
        x,y,w,h=b["box"]
        if not CLICK.same_binding(b,self.binding_at(controls,x+w/2,y+h/2)):
            raise DeskError(6,"클릭 지점에서 다른 컨트롤이 겹칩니다")
        return b

    @staticmethod
    def link_signature(path,bounds):
        # Keep only a digest of the entire capture, never a reusable textual selector.
        return tuple(bounds),hashlib.sha256(path.read_bytes()).digest()

    def link_guard(self,window,controls):
        if window.get("popups") or self.dialogs or controls:
            raise DeskError(6,"팝업·대화상자 또는 접근성 컨트롤이 있습니다. 전체 화면을 확인하세요")

    def link_mark(self,args):
        if (len(args) not in (1,3) or not args[0].isidentifier() or len(args[0])>32
                or len(args)==3 and (args[1]!="--confirmed" or not args[2].isdecimal())):
            raise DeskError(2,"desk link-mark 이름 [--confirmed 확인한글자번호]")
        if len(self.links)>=24 and args[0] not in self.links:
            raise DeskError(2,"같은 세션에 등록할 수 있는 화면은 24개입니다")
        view=self.observation
        if not view or self.partial or not view["elements"] or not self.baseline:
            raise DeskError(6,"desk see로 창 전체를 읽고 그림을 확인하세요")
        window=self.current(view["window"])
        self.link_guard(window,view["bindings"])
        if any(abs(a-b)>1 for a,b in zip(view["region"],self.front_region(window))):
            raise DeskError(6,"활성 창 전체가 필요합니다")
        box=None
        if len(args)==3:
            i=int(args[2])-1
            if not 0<=i<len(view["elements"]):raise DeskError(2,"글자 번호 범위 밖입니다")
            e=view["elements"][i]
            if e["kind"]!="글자" or "O" not in e["src"] or not e["name"] or "*" in e["name"]:
                raise DeskError(2,"가리지 않은 OCR 글자만 링크로 등록할 수 있습니다")
            box=list(e["box"])
        signature=self.link_signature(Path(view["image"]),view["region"])
        self.links[args[0]]=(self.keywindow(window),signature,box)
        return "링크 화면 등록" if box else "도착 화면 등록"

    def link_run(self,args):
        if self.quiet or not 2<=len(args)<=9 or any(name not in self.links for name in args):
            raise DeskError(2,"desk link-run 출발 [경유 …] 도착 (등록된 화면 2~9개)")
        route=[self.links[name] for name in args]
        if any(not box or sig==route[i+1][1] for i,(_,sig,box) in enumerate(route[:-1])):
            raise DeskError(2,"각 이동에 확인된 링크와 구별되는 다음 화면이 필요합니다")
        if not self.expected:raise DeskError(6,"출발 창을 먼저 확인하세요")
        initial=self.current(self.expected)
        if any(key!=self.keywindow(initial) for key,_,_ in route):
            raise DeskError(6,"등록한 창 또는 위치가 다릅니다")
        completed=0
        try:
            for i,(_,signature,box) in enumerate(route):
                self.show_message(f"링크 화면 확인 {i+1}/{len(route)}")
                deadline=time.monotonic()+5
                while True:
                    window=self.current(initial)
                    self.link_guard(window,self.input_controls(window))
                    frame=self.result_frame(window,lambda:self.current(initial))
                    path,bounds,window=frame
                    if self.link_signature(path,bounds)==signature:break
                    if not i or time.monotonic()>=deadline:
                        raise DeskError(6,"등록한 화면과 다릅니다")
                self.link_guard(window,self.input_controls(window))
                if i==len(route)-1:
                    output=self.observe(frame=frame)
                    view=self.observation
                    self.link_guard(view["window"],view["bindings"])
                    if self.link_signature(Path(view["image"]),view["region"])!=signature:
                        raise DeskError(6,"마지막 화면이 인식 중 바뀌었습니다")
                    completed=i
                    return f"링크 이동 {i}단계 확인 완료\n"+output
                completed=i
                CLICK.observe(STATE,path,bounds,self.keywindow(window),epoch=str(window["epoch"]))
                self.observation={"window":window,"image":str(path),"region":bounds,"elements":[],"bindings":[]}
                self.baseline=self.captured_view
                self.partial=None
                x,y,w,h=box
                self.quiet=True
                self.click(x+w/2,y+h/2,requested=box,verify=lambda live:self.link_guard(window,live))
                self.quiet=False
        except (DeskError,CLICK.StaleClick) as error:
            if isinstance(error,DeskError) and error.code==3:raise
            raise DeskError(6,f"{completed}/{len(route)-1}단계 확인 완료. {error} 직전 클릭을 반복하지 마세요") from error
        finally:
            self.quiet=False
            if completed!=len(route)-1:
                self.observation=self.expected=self.expected_focus=None
                CLICK.invalidate(STATE)

    def navigate(self,args):
        if self.quiet:raise DeskError(2,"navigate는 최종 화면 확인을 생략할 수 없습니다")
        steps,stops=self.navigation_plan(args)
        if not self.observation or self.partial or not self.baseline or not self.observation["bindings"]:
            raise DeskError(6,"먼저 desk see로 활성 창과 접근성 컨트롤을 확인하세요")
        initial=self.current(self.observation["window"])
        if any(abs(a-b)>1 for a,b in zip(self.observation["region"],self.front_region(initial))):
            raise DeskError(6,"활성 창 전체의 관측이 필요합니다")
        previous=None
        completed=0
        try:
            for index,step in enumerate(steps,1):
                self.show_message(f"화면 이동 {index}/{len(steps)}")
                window=self.current(initial)
                controls=self.observation["bindings"]
                self.navigation_check(window,controls,stops)
                target=self.navigation_target(controls,step,previous)
                x,y,w,h=target["box"]
                def verify(live):
                    self.navigation_check(window,live,stops)
                    if not CLICK.same_binding(target,self.navigation_target(live,step,previous)):
                        raise DeskError(6,"계획한 이동 대상이 바뀌었습니다")
                self.quiet=True
                self.click(x+w/2,y+h/2,requested=target["box"],verify=verify)
                self.quiet=False
                deadline=time.monotonic()+3
                while True:
                    window=self.current(initial)
                    controls=self.input_controls(window)
                    self.navigation_check(window,controls,stops,waiting=True)
                    count=sum(b["name"]==step["expect"] for b in controls)
                    if count>1:raise DeskError(6,"예상한 화면 표시가 여러 개입니다")
                    if count==1 and not self.access_incomplete:break
                    if time.monotonic()>=deadline:raise DeskError(6,"예상한 화면 표시를 찾지 못했습니다")
                    self.pump(.04)
                frame=self.result_frame(window,lambda:self.current(initial))
                # A control may be exposed before its transition finishes painting.
                if getattr(self.backend,"stream",False):
                    while time.monotonic()<deadline:
                        prior=self.captured_view
                        frame=self.result_frame(frame[2],lambda:self.current(initial))
                        if (prior and self.captured_view and prior[:2]==self.captured_view[:2]
                                and CLICK.matching_pixels(prior[2],self.captured_view[2])):break
                    else:raise DeskError(6,"전환 애니메이션이 끝나지 않았습니다")
                path,bounds,window=frame
                if index==len(steps):
                    output=self.observe(frame=frame)
                    controls=self.observation["bindings"]
                else:
                    controls=self.input_controls(window)
                    self.current(initial)
                self.navigation_check(window,controls,stops)
                previous=step["expect"]
                if sum(b["name"]==previous for b in controls)!=1:
                    raise DeskError(6,"캡처 중 예상한 화면 표시가 바뀌었습니다")
                if index<len(steps):
                    CLICK.observe(STATE,path,bounds,self.keywindow(window),bindings=controls,epoch=str(window["epoch"]))
                    self.observation={"window":window,"image":str(path),"region":bounds,"elements":[],"bindings":controls}
                    self.baseline=self.captured_view
                completed=index
            return f"화면 이동 {completed}단계 확인 완료\n"+output
        except (DeskError,CLICK.StaleClick) as error:
            if isinstance(error,DeskError) and error.code==3:raise
            raise DeskError(6,f"{completed}/{len(steps)}단계 확인 완료. 진행 중인 클릭은 이미 실행됐을 수 있습니다. {error}") from error
        finally:
            self.quiet=False
            if completed!=len(steps):
                self.observation=self.expected=self.expected_focus=None
                CLICK.invalidate(STATE)

    def sequence(self,args):
        """One client round trip. Do not replay coordinates after the first action."""
        if len(args)!=1:raise DeskError(2,"sequence는 JSON 배열 하나가 필요합니다")
        actions=json.loads(args[0])
        if not isinstance(actions,list) or not 1<=len(actions)<=20:
            raise DeskError(2,"sequence는 행동 1~20개의 JSON 배열입니다")
        steps=[]
        for item in actions:
            if not isinstance(item,dict):raise DeskError(2,"묶음 명령 형식 오류")
            kind=item.get("kind")
            values=item.get("args",[])
            if not isinstance(values,list):raise DeskError(2,"args 배열이 필요합니다")
            if kind=="type":
                value=item.get("text")
                if not isinstance(value,str) or not value or value in ("--keys","--force") or values:
                    raise DeskError(2,"입력할 text가 필요합니다")
                values=[value]
            elif kind=="key":
                if len(values)!=1 or not isinstance(values[0],str) or not values[0]:
                    raise DeskError(2,"키 조합 하나가 필요합니다")
            elif kind=="click" and not steps:
                if len(values)!=2 or not all(type(v) in (float,int) and math.isfinite(v) for v in values):
                    raise DeskError(2,"클릭 좌표 두 개가 필요합니다")
                values=list(map(str,values))
            else:raise DeskError(2,"Linux 묶음은 key·type과 첫 단계 click만 지원합니다")
            steps.append([kind,*values])
        if self.expected is None:raise DeskError(6,"desk see로 대상 창을 먼저 확인하세요")
        initial=self.current(self.expected)
        quiet=self.quiet
        for index,step in enumerate(steps):
            self.current(initial)
            intermediate=index<len(steps)-1
            result=self.dispatch((["-q"] if intermediate or quiet else [])+step)
        return result

    def seek_miss(self,previous,frame,needle,up):
        # Only a negative result can skip a full observation. Never expose
        # partial text, boxes or pixels to the agent or the click cache.
        import ocr_bands,scroll_ocr
        path,bounds,window=frame
        if not previous or not self.captured_view or previous[:2]!=self.captured_view[:2]:
            return False
        if any(abs(x-y)>1 for x,y in zip(self.front_region(window),bounds)) or window.get("popups"):return False
        controls=self.input_controls(window)
        if self.dialogs or controls:return False
        result=scroll_ocr.probe(previous[2],self.captured_view[2],up)
        if not result:return False
        image,dy,pixels=result
        if self.ocr_worker:
            import openvino_ocr,tempfile
            event={"use":"seek-probe","engine":"openvino","shift":dy,"pixels":pixels,"rows":None}
            self.ocr_events.append(event)
            with tempfile.NamedTemporaryFile(dir=STATE,suffix=".png") as tmp:
                image.save(tmp,format="PNG",compress_level=1)
                tmp.flush()
                try:
                    lines=openvino_ocr.recognize(self.ocr_worker,tmp.name,bounds,self.ocr_pump,event=event)
                except (OSError,EOFError,ValueError):
                    return False
            event["rows"]=len(lines)
            text=" ".join(line.split("\t",1)[1] for line in lines)
            return bool(lines) and needle not in " ".join(text.casefold().split())
        lang=self.ocr_language()
        bands=scroll_ocr.bands(image,dy,min(3,os.cpu_count() or 1))
        event={"use":"seek-probe","shift":dy,"pixels":pixels,"bands":len(bands),"rows":None}
        self.ocr_events.append(event)
        def scan(data,offset):
            text=run(["tesseract","stdin","stdout","-l",lang,"--psm","11"],timeout=20,input_data=data)
            return text.splitlines()
        try:
            lines=ocr_bands.recognize(image,bands,scan,self.pump,None)
        except DeskError as error:
            if error.code!=2:raise
            return False
        event["rows"]=len(lines)
        text=" ".join(" ".join(lines).casefold().split())
        return bool(text) and needle not in text

    def seek(self,args):
        """Search visible pages only. Return the matched view without clicking."""
        fast=args[:1]==["--fast"]
        if fast:args=args[1:]
        up=args[-1:]==["--up"]
        if up:args=args[:-1]
        if self.quiet or len(args) not in (3,4) or not args[0].strip():
            raise DeskError(2,"desk seek [--fast] '글자' X Y [횟수] [--up]")
        try:
            x,y=map(float,args[1:3])
            limit=int(args[3]) if len(args)==4 else 3
        except ValueError:raise DeskError(2,"스크롤 위치와 횟수를 확인하세요")
        if not 1<=limit<=8 or not all(map(math.isfinite,(x,y))):
            raise DeskError(2,"스크롤 횟수는 1~8로 지정하세요")
        if self.expected is None:raise DeskError(6,"먼저 desk see로 대상 창을 확인하세요")
        self.idle()
        initial=self.current(self.expected)
        if not CLICK.contains(CLICK.intersect(initial["box"],self.backend.region),x,y):
            raise DeskError(2,"스크롤 위치가 활성 창 밖입니다")
        needle=" ".join(args[0].casefold().split())
        seen=set()
        previous=None
        for count in range(limit+1):
            self.show_message(f"본문 찾기 · 스크롤 {count}/{limit}회")
            window=self.current(initial)
            if window.get("popups"):raise DeskError(6,"팝업이 있어 검색을 중단했습니다")
            frame=self.result_frame(window,lambda:self.current(initial))
            signature=self.link_signature(*frame[:2]) if fast and 0<count<limit else None
            if frame[2]["title"]!=initial["title"]:
                raise DeskError(6,"문서 전환으로 검색을 중단했습니다")
            skip=(fast and 0<count<limit and signature not in seen
                  and self.seek_miss(previous,frame,needle,up))
            if not skip:
                output=self.observe(frame=frame)
                view=self.observation
                if signature is None or str(frame[0])!=view["image"]:
                    signature=self.link_signature(Path(view["image"]),view["region"])
            window=self.current(initial)
            if self.dialogs or window["title"]!=initial["title"]:
                raise DeskError(6,"대화상자 또는 문서 전환으로 검색을 중단했습니다")
            if not skip:
                hits=[str(i) for i,e in enumerate(view["elements"],1)
                      if needle in " ".join(e["name"].casefold().split())]
                if hits:return f"스크롤 {count}회 · 일치 번호 {', '.join(hits)}\n"+output
            if fast:previous=self.captured_view
            if signature in seen or count==limit:
                reason="같은 화면 반복" if signature in seen else "횟수 도달"
                raise DeskError(1,f"스크롤 {count}회 · {reason} · 일치 항목 없음")
            seen.add(signature)
            self.idle()
            # OCR can take seconds. Check for an intervening in-page dialog
            # even when the browser has no accessibility tree.
            check_path,check_bounds,_=self.result_frame(window,lambda:self.current(initial))
            if self.link_signature(check_path,check_bounds)!=signature:
                raise DeskError(6,"스크롤 전에 화면이 바뀌었습니다")
            self.move(x,y,window)
            self.input_controls(window)
            fresh=self.current(initial)
            if fresh["title"]!=initial["title"]:raise DeskError(6,"스크롤 전에 문서가 바뀌었습니다")
            CLICK.invalidate(STATE)
            self.observation=None
            self.require(self.backend.scroll(0,-5 if up else 5,fresh))
            self.pump(.32)  # Let smooth scrolling finish before sampling.

    def command_result(self,argv):
        # Capture the original identity before a failed plan clears its state.
        initial=None if self.partial else self.expected
        command=argv[1:2] if argv[:1]==["-q"] else argv[:1]
        try:
            return {"code":0,"output":self.dispatch(argv)}
        except (DeskError,CLICK.StaleClick) as error:
            code=error.code if isinstance(error,DeskError) else 6
            if (code not in (1,6) or initial is None or not command
                    or command[0] not in ("navigate","link-run","sequence","seek")):
                raise
            message=FUSION.redact(str(error))
            try:
                self.check()
                window=self.current(initial)
                self.show_message("입력 중단 · 현재 창 다시 확인")
                frame=self.result_frame(window,lambda:self.current(initial))
                output=self.observe(frame=frame)
                self.current(initial)
                self.check()
                return {"code":code,"review":True,"output":message+"\n현재 창 재확인 완료 · 입력을 반복하지 마세요\n"+output}
            except (Exception,SystemExit) as failure:
                if (isinstance(failure,DeskError) and failure.code==3) or (STATE/"stopped").exists():
                    raise DeskError(3,STOP) from failure
                self.expected=self.observation=self.expected_focus=None
                self.baseline=self.captured_view=None
                CLICK.invalidate(STATE)
                raise DeskError(code,message+"\n현재 창을 안전하게 다시 확인하지 못했습니다") from failure

    def dispatch(self,argv):
        self.quiet=bool(argv and argv[0]=="-q")
        if self.quiet:argv=argv[1:]
        command=argv[0] if argv else "help";args=argv[1:]
        if command=="begin":
            stream=args[:1]==["--stream"]
            return self.begin(" ".join(args[1:] if stream else args),stream)
        if command=="status":return ("stopped" if (STATE/"stopped").exists() else "not stopped")+"; panel: "+("on" if self.panel.isVisible() else "off")
        if command=="stop":self.stop();return "중지함"
        if command=="end":
            if self.backend:self.backend.close();self.backend=None
            self.active=False;self.panel.hide();self.marks.hide();CLICK.invalidate(STATE);self.show_message("제어 끝")
            self.QtCore.QTimer.singleShot(0,self.app.quit);return "제어 끝"
        self.check()
        if command=="seek":return self.seek(args)
        if command=="link-mark":return self.link_mark(args)
        if command=="link-run":return self.link_run(args)
        if command=="navigate":return self.navigate(args)
        if command=="sequence":return self.sequence(args)
        if command=="say":self.show_message(" ".join(args));return "기록함"
        if command=="ask-ref":
            if len(args)!=2:raise DeskError(2,"desk ask-ref ID '답'")
            ASK=module("desk_ask","desk-ask.py");ASK.ref(str(STATE/"ask"),args[0],args[1]);return "기록함"
        if command=="ask-report":
            ASK=module("desk_ask","desk-ask.py")
            import contextlib
            stream=io.StringIO()
            with contextlib.redirect_stdout(stream):ASK.report(str(STATE/"ask"),"--list" in args)
            return stream.getvalue()
        self.show_message(command+(" · "+" ".join(args)[:60] if args else ""))
        if command in ("see","look","front"):return self.inspect_front(command,args)
        if command=="windows":return json.dumps(self.backend.windows(),ensure_ascii=False)
        if command=="ask":
            if "--region" not in args or "--type" not in args:raise DeskError(2,"desk ask --region x,y,w,h --type 종류 '질문'")
            region=[float(n) for n in args[args.index("--region")+1].split(",")]
            kind=args[args.index("--type")+1];question=args[-1]
            ASK=module("desk_ask","desk-ask.py")
            if kind not in ASK.KINDS:raise DeskError(2,"질문 종류 오류")
            output=self.observe(False,region=region)
            directory=STATE/"ask";directory.mkdir(exist_ok=True,mode=0o700);ident=time.strftime("%Y%m%d-%H%M%S-")+uuid.uuid4().hex[:6]
            import shutil
            shutil.copyfile(self.observation["image"],directory/(ident+".png"))
            ASK.new(str(directory),ident,",".join(map(str,region)),kind,self.expected["title"],question)
            return output+"\nquestion ID: "+ident+"\n로컬 비전 모델 미설치: 에이전트가 그림을 직접 보고 ask-ref로 기록하세요"
        if command in ("shot","read"):
            if command=="shot" and not args:return self.observe()
            region=None
            if "--region" in args:region=[float(n) for n in args[args.index("--region")+1].split(",")]
            return self.observe(command=="read",full="--full" in args or (command=="read" and "--window" not in args),region=region)
        if command in ("click","dclick","rclick"):
            if len(args)!=2:raise DeskError(2,"desk "+command+" X Y")
            return self.click(*map(float,args),mode={"click":"left","dclick":"double","rclick":"right"}[command])
        if command in ("click-el","click-text"):
            if not args:raise DeskError(2,"요소 번호 또는 이름이 필요합니다")
            if not self.observation or not self.observation["elements"]:
                raise DeskError(6,"요소 목록이 없습니다. desk see로 새 화면을 읽으세요")
            elements=self.observation["elements"]
            if command=="click-el":
                index=int(args[0])-1
                if index<0 or index>=len(elements):raise DeskError(1,"요소 번호가 없습니다")
                element=elements[index]
            else:
                candidates=[e for e in elements if e["name"]==args[0]] or [e for e in elements if args[0] in e["name"]]
                nth=next((int(a) for a in args[1:] if a.isdigit()),None)
                if not candidates:raise DeskError(1,"NOT_FOUND: "+args[0])
                if nth is None and len(candidates)!=1:raise DeskError(1,"AMBIGUOUS: 후보 "+str(len(candidates))+"개; see로 보고 click-el 번호를 고르세요")
                if nth is not None and not 1<=nth<=len(candidates):raise DeskError(1,"후보 번호 범위 밖")
                element=candidates[(nth or 1)-1]
            if element["kind"]=="글자" and "--force" not in args:raise DeskError(1,"OCR 글자입니다. 그림에서 컨트롤임을 확인한 뒤 --force를 사용하세요")
            if "비활성" in element["state"]:raise DeskError(1,"비활성 컨트롤입니다")
            x,y,w,h=element["box"];return self.click(x+w/2,y+h/2,requested=element["box"])
        if command=="key-plan":
            if len(args)!=1:raise DeskError(2,"desk key-plan JSON")
            return self.key_plan(json.loads(args[0]))
        if command=="key":
            repeat=1
            if len(args)==3 and args[0]=="--repeat":
                try:repeat=int(args[1])
                except ValueError:raise DeskError(2,"repeat must be an integer")
                if not 1<=repeat<=5:raise DeskError(2,"repeat must be 1..5")
                args=args[2:]
            if len(args)!=1:raise DeskError(2,"desk key [--repeat 1..5] COMBO")
            return self.after(self.key(args[0],repeat=repeat),refresh_focus=not(self.quiet and repeat>1 and args[0].lower() in ("ctrl","control","primary")))
        if command=="type":
            force=args[:1]==["--force"]
            if force:args=args[1:]
            if len(args)!=1:raise DeskError(2,"Linux type은 클립보드 입력을 사용합니다: desk type [--force] '텍스트'")
            if self.expected is None:raise DeskError(6,"desk see/shot으로 입력할 창을 먼저 확인하세요")
            self.idle();window=self.current(self.expected) if self.expected else self.current()
            if not force:
                # Typing goes to whatever has focus. Refuse a known non-input; shortcut pages turn letters into commands.
                self.last_focus=None;self.input_controls(window);focus=self.last_focus
                if focus and CLICK.typing_focus(focus["role"],focus["editable"])=="refuse":
                    raise DeskError(1,CLICK.TYPING_REFUSED.format(role=focus["role"]))
            # Keep the offered selection alive for asynchronous Wayland clipboard
            # transfer. Never read the user's previous clipboard or history.
            if hasattr(self.backend,"set_clipboard"):self.backend.set_clipboard(args[0])
            else:self.app.clipboard().setText(args[0])
            self.pump(.02)
            self.key("primary+v",window);self.pump(.08)
            return self.after(window)
        if command=="move":
            self.idle();window=self.current(self.expected) if self.expected else self.current()
            if len(args)==4 and args[0]=="--modifiers":
                combinations={"super+alt":["Super_L","Alt_L"],"super+ctrl":["Super_L","Control_L"]}
                if args[1] not in combinations:raise DeskError(2,"지원하는 조합: super+alt, super+ctrl")
                x,y=map(float,args[2:]);start=self.backend.snapshot()["pointer"]
                # A single frame permits an intentional window geometry change
                # without relaxing the normal window/epoch guard between steps.
                limit=STYLE["cursorPointsPerSecond"]*STYLE["cursorFrameMilliseconds"]/1000
                if not all(map(math.isfinite,(x,y))) or math.dist(start,[x,y])>limit or not CLICK.contains(self.backend.region,x,y):
                    raise DeskError(2,"조합 이동은 화면 안에서 한 프레임 거리 이내로만 가능합니다")
                held=[]
                try:
                    for symbol in combinations[args[1]]:
                        self.require(self.backend.key(symbol,True,window));held.append(symbol)
                    self.require(self.backend.motion(*start,window))
                    self.current(window)
                    self.require(self.backend.motion(x,y,window))
                finally:
                    for symbol in reversed(held):self.backend.key(symbol,False,window)
                current=self.current()
                if any(current[k]!=window[k] for k in ("id","pid","epoch")):
                    raise DeskError(6,"조합 이동 중 대상 창 또는 사용자 입력이 바뀌었습니다")
                return self.after(current)
            x,y=map(float,args);self.move(x,y,window);CLICK.invalidate(STATE);self.observation=None;return "커서 이동 완료"
        if command=="touch-scroll":
            if len(args) not in (4,5):raise DeskError(2,"desk touch-scroll X Y up|down|left|right DELTA [MS]")
            if not hasattr(self.backend,"touch_scroll"):raise DeskError(2,"트랙패드 스크롤 입력은 KDE Wayland에서만 지원합니다")
            x,y=map(float,args[:2]);direction=args[2];distance=float(args[3]);duration=float(args[4]) if len(args)>4 else 400
            if direction not in ("up","down","left","right") or not all(map(math.isfinite,(x,y,distance,duration))) or not 0<distance<=2400 or not 80<=duration<=2000:
                raise DeskError(2,"방향·거리를 확인하세요: 0 < DELTA <= 2400, 80 <= MS <= 2000")
            self.idle();window=self.current(self.expected) if self.expected else self.current();self.move(x,y,window)
            axis=0 if direction in ("left","right") else 1
            steps=max(math.ceil(duration/16),math.ceil(distance/120))
            delta=distance/steps*(-1 if direction in ("left","up") else 1)
            try:
                for _ in range(steps):
                    self.current(window)
                    self.require(self.backend.touch_scroll(axis,delta,False,window))
                    self.pump(duration/steps/1000)
            finally:
                self.backend.touch_scroll(axis,0,True,window)
            return self.after(window)
        if command=="scroll":
            if len(args) not in (3,4):raise DeskError(2,"desk scroll X Y up|down|left|right [N]")
            x,y=map(float,args[:2]);direction=args[2]
            if direction not in ("up","down","left","right"):raise DeskError(2,"스크롤 방향 오류")
            amount=float(args[3]) if len(args)>3 else 5
            self.idle();window=self.current(self.expected) if self.expected else self.current();self.move(x,y,window)
            self.require(self.backend.scroll(amount if direction=="right" else -amount if direction=="left" else 0,
                                             amount if direction=="down" else -amount if direction=="up" else 0,window));return self.after(window)
        if command=="drag":
            if len(args)!=4:raise DeskError(2,"desk drag X Y X2 Y2")
            x,y,x2,y2=map(float,args);self.idle()
            if not self.observation:raise DeskError(6,"desk see/shot으로 먼저 확인하세요")
            window=self.current(self.observation["window"])
            if not CLICK.contains(self.observation["region"],x2,y2):raise DeskError(6,"드래그 끝점도 관측한 화면 안이어야 합니다. desk shot --full로 확인하세요")
            self.approach(x,y,window)
            try:self.require(self.backend.button(272,True,window));self.move(x2,y2,window)
            finally:self.backend.button(272,False,window)
            result=self.after(window);self.marks.clicked(x2,y2,self.backend.region);self.place_marks();return result
        if command in ("find","wait-for"):
            if not args:raise DeskError(2,"찾을 글자가 필요합니다")
            flags=args[1:]
            limit=15
            if command=="wait-for" and flags and not flags[0].startswith("--"):
                limit=float(flags.pop(0))
            gone="--gone" in flags
            if gone:flags.remove("--gone")
            full=flags==["--full"]
            deadline=time.monotonic()+limit
            while True:
                output=self.observe(full=True) if full else self.inspect_front("see",flags)
                hits=[e for e in self.observation["elements"] if args[0] in e["name"]]
                if (not hits if gone else bool(hits)):return output
                if command=="find" or time.monotonic()>deadline:raise DeskError(1,"NOT_FOUND: "+args[0])
                self.pump(.2);self.check()
        if command=="wait":
            deadline=time.monotonic()+float(args[0] if args else 1)
            while time.monotonic()<deadline:self.check();self.pump(.03)
            return "대기 완료"
        if command=="handoff":
            if not args:raise DeskError(2,"desk handoff '안내' [초]")
            self.show_message("사용자 차례 · "+args[0]);start=self.backend.snapshot()["epoch"]
            deadline=time.monotonic()+float(args[1] if len(args)>1 else 180);began=False
            while time.monotonic()<deadline:
                self.pump(.05);self.tick();self.check()
                began=began or self.backend.snapshot()["epoch"]!=start
                if began and time.monotonic()-self.last_activity>=10:CLICK.invalidate(STATE);self.observation=None;self.expected=None;return "입력이 멈췄습니다. desk see로 결과를 확인하세요"
            raise DeskError(1,"사용자 입력 대기 시간 초과")
        if command=="open":
            if len(args)==3 and args[0]=="--terminal" and args[1]=="--id":
                matches=[w for w in self.backend.windows() if w["id"]==args[2]]
                if len(matches)!=1 or not any(n in matches[0]["app"].lower() for n in ("ghostty","konsole","gnome-terminal","wezterm")):raise DeskError(2,"명시한 터미널 창을 찾지 못했습니다")
                self.explicit_terminal_id=args[2];args=args[1:]
            if len(args)==2 and args[0]=="--id":
                self.idle();self.expected=None;self.expected_focus=None;self.observation=None;CLICK.invalidate(STATE)
                self.require(self.backend.activate(args[1]));self.pump(.1);return self.inspect_front("see",args)
            if len(args)!=1:raise DeskError(2,"desk open 앱.desktop|URL|파일 또는 desk open --id 창ID")
            target=args[0];self.idle();CLICK.invalidate(STATE);self.observation=None;self.expected=None
            environment=dict(os.environ);environment.pop("QT_WAYLAND_SHELL_INTEGRATION",None)
            if target.endswith(".desktop"):process=subprocess.Popen(["gtk-launch",target],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,env=environment)
            elif "://" in target or Path(target).exists():process=subprocess.Popen(["xdg-open",target],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,env=environment)
            else:raise DeskError(2,"Linux 앱은 desktop ID로 지정하세요 (예: org.kde.kwrite.desktop)")
            self.pump(.5)
            if process.poll() not in (None,0):raise DeskError(2,"앱 실행 실패")
            return self.observe()
        raise DeskError(2,"Linux에서 지원하지 않는 명령: "+command+"; desk help 참고")

    def receive(self,*unused):
        events=[]
        connection,_=self.listener.accept();connection.settimeout(.2)
        try:
            data=b""
            while b"\n" not in data:
                chunk=connection.recv(65536)
                if not chunk:raise ValueError("빈 요청")
                data+=chunk
                if len(data)>1024*1024:raise ValueError("요청이 너무 큽니다")
            argv=json.loads(data)
            if self.busy:raise DeskError(6,"다른 desk 명령이 실행 중입니다")
            self.busy=True
            self.ocr_events=[]
            self.phases={};began=time.monotonic()
            FUSION._RULES=None
            try:
                result=self.command_result(argv)
            except SystemExit as error:
                result={"code":2,"output":str(error)}
            finally:
                events=self.ocr_events
                if self.phases:
                    # [calls, milliseconds] per phase, for desk review.
                    events.append({"use":"timing","total_ms":round((time.monotonic()-began)*1000),**self.phases})
                self.busy=False
        except CLICK.StaleClick as error:result={"code":6,"output":str(error)}
        except DeskError as error:result={"code":error.code,"output":str(error)}
        except Exception as error:
            import traceback
            traceback.print_exc()
            result={"code":2,"output":type(error).__name__+": "+str(error)}
        if result["code"] and not result.get("review"):
            self.marks.target=None;self.marks.elements=[];self.marks.ripple=None;self.marks.hide()
            if result["code"]==6:
                CLICK.invalidate(STATE);self.observation=None;self.expected=None;self.expected_focus=None
                self.baseline=self.captured_view=None
        result["ocr"]=events
        try:connection.sendall(json.dumps(result,ensure_ascii=False).encode()+b"\n")
        except (BrokenPipeError,ConnectionResetError):
            if self.active:self.stop()
        finally:connection.close()

    def close(self):
        if self.ocr_worker:self.ocr_worker.close()
        self.accessibility_worker.close()
        if self.backend:self.backend.close();self.backend=None
        self.listener.close();socket_path().unlink(missing_ok=True);self.panel.hide();self.marks.hide()


HELP="""desk begin [--stream] '요청' | say '설명' | status | stop | end | doctor | update
desk see | look [--id 창ID] [--region x,y,w,h] | front [--id 창ID]
desk shot [--full|--region x,y,w,h] | read [--window]
desk click|dclick|rclick X Y | click-el N [--force] | click-text '이름' [N] [--force]
desk seek [--fast] '글자' X Y [최대스크롤횟수] [--up]
desk link-mark 이름 [--confirmed 글자번호] | link-run 출발 [경유 …] 도착
desk navigate '{"steps":[{"click":"Topics","expect":"Index"},{"click":"Index","expect":"Home"}],"stopOn":["Login"]}'
desk sequence '[{"kind":"key","args":["primary+f"]},{"kind":"type","text":"검색어"}]'
desk key primary+l | type '텍스트' | move X Y | drag X Y X2 Y2
desk scroll X Y up|down|left|right [N]
desk find '글자' | wait-for '글자' [초] [--gone]  (두 명령에 --id 창ID와 --region x,y,w,h 사용 가능)
desk touch-scroll X Y up|down|left|right DELTA [MS] : KDE Wayland 트랙패드 스크롤
desk review [N]                 최근 24시간 명령·OCR 용도·반환 텍스트 조회
desk redact-init | redact-check 개인 마스킹 규칙 복사 / 검사
desk tunnel SERVER /PROJECT : SSH 중계로 개발 서버에 접속 (옵션: desk tunnel --help)
desk windows | open --id 창ID | open 앱.desktop|URL|파일 | handoff '안내' [초] | wait 초 | log [N]
desk -q 명령 … : 중간 입력 뒤 결과 캡처 생략. 다음 좌표 클릭 전 새 see/shot 필요.
Linux: KDE Wayland / X11 자동 선택. --stream으로 한 번 승인한 모니터는 다음부터 PipeWire, 그 밖에는 Spectacle로 캡처. DESK_CAPTURE=native로 Spectacle 고정.
종료 코드: 1=없음·모호함·거부, 2=환경·인자 오류, 3=사용자 중지, 5=클릭 뒤 변화 없음, 6=오래된 화면·대상 변경.
"""


def main(argv):
    state_dir();os.environ.pop("NO_COLOR",None)
    wayland_session=os.environ.get("XDG_SESSION_TYPE")=="wayland" or bool(os.environ.get("WAYLAND_DISPLAY")) and os.environ.get("XDG_SESSION_TYPE")!="x11"
    if argv and argv[0] in ("begin","--serve") and wayland_session and "KDE" not in os.environ.get("XDG_CURRENT_DESKTOP","").upper():
        print("desk: 이 Wayland compositor의 안전 어댑터가 없습니다. 현재 KDE Wayland만 지원합니다.",file=sys.stderr)
        return 2
    tessdata=Path.home()/".cache"/"desk"/"tessdata"
    if (tessdata/"kor.traineddata").exists() and (tessdata/"eng.traineddata").exists():
        os.environ.setdefault("TESSDATA_PREFIX",str(tessdata))
    if argv==["--serve"]:
        lock=(STATE/"linux-session.lock").open("w")
        try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:return 2
        from PyQt6.QtWidgets import QApplication
        from PyQt6.QtGui import QGuiApplication
        QGuiApplication.setDesktopFileName("org.desk.Tool")
        if os.environ.get("XDG_SESSION_TYPE")=="wayland" or os.environ.get("WAYLAND_DISPLAY") and os.environ.get("XDG_SESSION_TYPE")!="x11":
            os.environ["QT_WAYLAND_SHELL_INTEGRATION"]="layer-shell"
        app=QApplication(["desk"]);app.setQuitOnLastWindowClosed(False)
        session=Session(app)
        signal.signal(signal.SIGTERM,lambda *_:app.quit())
        try:return app.exec()
        finally:session.close()
    if not argv or argv[0] in ("help","--help","-h"):print(HELP);return 0
    if argv[0]=="doctor":return doctor()
    if argv[0] in ("install","setup"):
        # install: launcher and skill links only. setup: also the local runtime and OCR models.
        if argv==["setup","--openvino"]:
            return subprocess.call([sys.executable,str(ROOT/"linux/setup_linux.py"),"--openvino"])
        flags=["--install-only"] if argv[0]=="install" else ["--runtime","--ocr",*argv[1:]]
        return subprocess.call([sys.executable,str(Path(__file__).resolve().parent/"setup_linux.py"),*flags])
    if argv[0]=="log":
        path=STATE/"actions.log";print("\n".join(path.read_text().splitlines()[-int(argv[1] if len(argv)>1 else 30):]) if path.exists() else "");return 0
    if argv[0]=="stop":
        (STATE/"stopped").write_text("desk stop\n");CLICK.invalidate(STATE)
        try:result=send(argv,2)
        except (OSError,RuntimeError):result={"code":0,"output":"중지함"}
    else:
        if argv[0] not in ("begin","status","end") and (STATE/"stopped").exists():print(STOP,file=sys.stderr);return 3
        try:result=send(argv)
        except (FileNotFoundError,ConnectionRefusedError):
            if argv[0] in ("status","end"):
                print(("stopped" if (STATE/"stopped").exists() else "not stopped")+"; panel: off");return 0
            if argv[0]!="begin":print("desk begin으로 먼저 시작하세요",file=sys.stderr);return 2
            with (STATE/"linux-session.log").open("a") as logfile:
                subprocess.Popen([sys.executable,str(ROOT/"desk.py"),"--serve"],stdin=subprocess.DEVNULL,stdout=logfile,stderr=logfile,start_new_session=True)
            for _ in range(100):
                try:result=send(argv);break
                except (FileNotFoundError,ConnectionRefusedError):time.sleep(.05)
            else:print("Linux 세션 시작 실패: "+str(STATE/"linux-session.log"),file=sys.stderr);return 2
    if argv[0]=="end" and not result["code"]:
        deadline=time.monotonic()+3
        while socket_path().exists() and time.monotonic()<deadline:time.sleep(.02)
    OCR_EVENTS.extend(result.get("ocr",[]))
    print(result["output"],file=sys.stderr if result["code"] else sys.stdout)
    return result["code"]


if __name__=="__main__":raise SystemExit(main(sys.argv[1:]))

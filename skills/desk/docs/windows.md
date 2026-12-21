# Windows 실행 환경

Windows 10/11 데스크톱 세션, Python 3.10 이상, .NET Framework 4.x(`csc.exe`)를 쓴다.

## 준비

스킬 폴더에서 실행한다.

```powershell
py -3 -X utf8 .\desk.py setup                       # 기본
py -3 -X utf8 .\desk.py setup --detector --vision   # 아이콘 검출기·비전 모델까지
py -3 -X utf8 .\desk.py install                     # 런타임은 있고 명령·스킬 연결만 복구
```

- 런타임은 `~/.cache/desk/windows` venv, C# helper는 `~/.cache/desk/desk-native.exe`다. 소스가 바뀌면 다시 빌드한다.
- `--detector`는 OmniParser icon_detect_v3 가중치와 PyTorch를, `--vision`은 SmolVLM2-500M과 Transformers를 설치한다. NVIDIA GPU면 CUDA 12.8 wheel, 아니면 CPU wheel을 쓴다.
- 모델은 설치할 때만 내려받는다. 실행 중에는 로컬 파일만 쓰고 화면을 외부 추론 API로 보내지 않는다.
- 설치는 `~/.local/bin`에 `desk.exe`, `desk.cmd`, `desk.ps1`을 만들고 사용자 PATH에 추가한다. 셸 프로필과 실행 정책은 바꾸지 않는다.
- `~/.codex/skills/desk`, `~/.agents/skills/desk`, `~/.claude/skills/desk`는 이 폴더로 가는 junction이다. `desk.cmd`·`desk.exe`는 `~/.codex/skills/desk`를 거쳐 들어온다. 다른 곳을 가리키던 junction은 교체하고, 링크가 아닌 폴더는 건드리지 않는다. 상태는 `doctor`의 `skill_links`.
- 플러그인 첫 사용 때 에이전트가 현재 스킬 폴더에서 기본 준비와 `doctor`를 처리한다. Codex 플러그인 자동 갱신은 Codex CLI가 새 캐시를 설치한 뒤 junction만 연결한다. 실행 중인 `desk.exe`를 재빌드하지 않는다.

## 권한과 첫 실행 점검

macOS 같은 앱별 권한 승인은 없다. `desk doctor`가 다음을 알려 준다.

- `ocr_languages`: 설치된 Windows OCR 언어. 한국어나 영어가 없으면 `ocr_hint`대로 **설정 → 시간 및 언어 → 언어 및 지역**에서 그 언어의 광학 문자 인식 기능을 설치한다. 한국어만 있어도 섞인 영문을 인식한다.
- `elevated`: desk가 관리자 권한으로 실행 중인지. 관리자 권한 앱은 일반 권한 프로세스의 입력을 막는다(UIPI). 그런 앱을 다뤄야 하면 에이전트 터미널을 관리자 권한으로 실행한다. UAC 같은 보호된 데스크톱은 OS가 실제로 입력을 막을 때만 사용자에게 필요한 동작을 알린다.
- `cuda`, `detector_weights`, `local_vision`: 선택 구성 요소 상태.

## 실행

- Windows에는 디스플레이 설정을 여는 `desk.cpl`이 있어 bare `desk`가 그쪽으로 해석될 수 있다. `& "$env:USERPROFILE\.local\bin\desk.exe" help`처럼 절대 경로를 쓰고, PATH가 반영된 새 셸에서는 `desk.exe`·`desk.cmd`도 된다.
- `desk.exe`는 Unicode·공백·따옴표를 그대로 전달한다. cmd.exe의 `%`·`!` 확장은 그대로 일어나므로 복잡한 텍스트는 PowerShell에서 호출한다.
- `desk windows`로 보이는 창의 HWND·앱·제목을 보고 `desk open --hwnd 번호`로 특정 창을 앞으로 가져온다. 같은 앱 창이 여럿이면 임의로 고르지 않는다. 에이전트 터미널·호스트 창에는 입력하지 않는다.

## OpenSSH 셸에서 쓸 때

Windows OpenSSH의 프로세스는 세션 0에서 실행되므로 로그인된 Explorer 데스크톱을 직접 캡처하거나 입력할 수 없다. 관리자 PowerShell에서 최초 한 번 다음 명령을 실행한다.

```powershell
& "$env:USERPROFILE\.local\bin\desk.exe" ssh-setup
```

`desk SSH bridge` 로그인 예약 작업이 `InteractiveToken`·`Highest`로 등록되고 로그인된 사용자 세션에 워커를 띄운다. 이후 SSH 셸에서 평소와 같은 `desk.exe begin`, `see`, `click` 명령을 실행하면 인수 배열이 사용자 전용 JSON 요청으로 워커에 전달된다. 셸 문자열이나 임의 명령은 전달하지 않는다. 상태는 `desk.exe ssh-status`로 확인한다.

로그인된 데스크톱이 없거나 잠겨 있으면 워커가 있어도 화면 입력은 거부한다. 패널·물리 ESC·중지 버튼·사용자 개입·창 검증은 로컬 실행과 같다.

### SSH 명령 실행기

- 기존 설치에서 새 경로를 쓰려면 세션을 끝내고 스킬 폴더에서 `py -3 -X utf8 .\desk.py install`로 실행기를 다시 빌드한다. 로그인 예약 작업은 다음 Windows 로그인 때 새 코드를 읽는다. 바로 적용할 때는 요청이 없는 상태에서 관리자 PowerShell로 기존 `desk SSH bridge` 작업을 중지하고 다시 시작한 뒤 `desk.exe ssh-status`로 확인한다.
- Windows OpenSSH에서 세션과 브리지가 준비되면 `desk.exe`가 자주 쓰는 명령의 인수를 요청 폴더에 직접 전달한다. 사용자 지정 시간 제한이나 준비되지 않은 브리지는 Python 중계 경로를 쓴다. 요청을 게시한 뒤에는 응답이 끊겨도 자동 재전송하지 않는다.
- 첫 화면 명령에 Python 실행기를 만들고 같은 세션 동안 재사용한다. 매번 OCR 측정 목록과 `-q` 상태를 초기화한다. 중지·상태는 대기열을 거치지 않는다. `begin`·`end`와 세션 변경 시 이전 실행기를 닫는다. C# 화면 도구는 명령별로 실행한다.
- Windows 11에서 같은 SSH 연결 안의 명령별 5회 중앙값은 `front` 0.666→0.263초, `windows` 0.663→0.313초, `say` 0.505→0.141초였다. 새 세션의 첫 `front`는 0.55초였다. 새 실행기의 `windows` 5회 중 한 번은 1.25초였다.
- Chrome의 Python 한영 목차를 교대로 열고 본문을 확인했다. 이전 2회와 새 실행기 4회의 평균은 3단계 주소 입력 1.58→1.01초, 0.8초 대기와 `see` 포함 5.29→4.08초였다. SSH 연결 수립·클라우드 모델 판단은 제외했다.

## 구현 규칙

- 캡처는 GDI, 좌표는 캡처·UIA·패널·입력 모두 physical pixel/virtual desktop 기준이다.
- UIA는 보이는 foreground 컨트롤의 이름·종류·상태만 읽는다. ValuePattern·TextPattern이나 컨트롤 동작은 호출하지 않는다.
- `open`/`see`는 한 캡처로 OCR·UIA·검출을 병렬 실행하고 완료된 인식 표시를 한 번만 그린다. 검출기는 인증된 named pipe로 모델을 재사용한다.
- native `step` 한 번이 이동·입력·전후 캡처를 처리한다. 입력 도중 helper 프로세스를 반복 실행하지 않는다.
- 입력 전후 캡처를 비교해 입력칸 밖이 바뀌었을 때만 결과 캡처를 한 번 인식한다. 입력칸 안의 타이핑·커서만 바뀌면 결과 그림만 돌려준다.
- `click-text`는 창과 사용자 입력 세대가 같은 기존 인식 결과를 먼저 쓴다.
- 키 포커스는 같은 관측의 Win32 포커스로 판단한다. 다른 시점의 UIA 포커스를 다시 조회하지 않는다.
- SendInput으로 Unicode·키·포인터를 보낸다. 사용자 입력 hook과 창·포커스·위치 이벤트를 감지하고 입력 직전에 다시 검증한다.
- 패널은 포커스를 뺏지 않는다. 인식 표시는 캡처 전에 닫고 확인 응답을 기다리며, 클릭을 가로채지 않는다.
- 패널·검출기·비전 작업자는 호출한 터미널과 분리된 프로세스로 실행한다.
- 자동 로컬 sLLM 설명은 기본 인식 경로에 없다. `ask` 비교는 명시적으로 호출할 때만 쓴다. SmolVLM2는 영어 모델이라 한국어 질문 품질을 Mac MLX 모델과 같다고 보지 않는다.
- 검출 임계값은 Mac과 같은 0.05다. 검출 상자는 클릭 가능성의 추측으로만 쓴다.
- UIA provider가 응답하지 않으면 helper를 종료하고 OCR·검출로 진행한다. 부분 읽기·도구 실패는 출력에 표시한다.

## 테스트

보이는 별도 검증 창과 격리된 상태 디렉터리를 쓴다. 사용자 중지나 예상 못 한 앱 전환이 있으면 더 조작하지 않는다.

```powershell
$py = "$env:USERPROFILE\.cache\desk\windows\Scripts\python.exe"
& $py -X utf8 '<skill>\windows\tests\smoke.py'           # 화면 조작 없음
& $py -X utf8 '<skill>\windows\tests\smoke.py' --widget  # 위젯·인식 표시 구성 요소
& $py -X utf8 '<skill>\windows\tests\smoke.py' --ui      # 실제 입력, 화면을 맡길 수 있을 때만
& $py -X utf8 '<skill>\windows\tests\reflow.py'          # 로딩·리플로우 중 오래된 클릭 방지
```

## OpenVINO 선택 설치

기본 설치 후 제어 세션을 끝내고 `desk.exe setup --openvino`를 실행한다. 다음 `begin`부터 한국어·영어 PP-OCRv5를 CPU로 실행한다. `desk.exe setup --winrt`로 기본 엔진을 선택할 수 있다. `doctor`의 `ocr_engine`은 선택한 엔진이고, 작업 기록의 `ocr`에서 실제 엔진·소요 시간·대체 사유를 확인한다.

- 공통 `desk_openvino.py`가 별도 환경과 모델을 `~/.cache/desk/openvino-v1`에 설치한다. Windows 11·Python 3.13에서 확인했다.
- `windows/ocr_worker.py`는 세션별로 실행한다. 직전 PNG와 바이트가 같으면 비어 있지 않은 OCR 행을 현재 좌표로 옮긴다. 그림이 바뀌면 영역을 다시 검출한다. 정규화된 글자 이미지의 크기·자료형·SHA-256이 일치하면 모델 출력만 재사용하고 현재 좌표와 결합한다. 세션 메모리에 최근 256개까지 둔다. 비밀값 가림 규칙을 다시 적용하고 그림에서 감지된 줄 전체를 가린다. 인식 누락까지 보장할 수 없다.
- 결과가 비거나 모델 호출이 실패하면 WinRT로 읽는다. 프로세스가 종료됐으면 다음 요청에서 다시 시작한다. 700×150 합성 이미지에서 시작 포함 1.51초, 같은 그림 재사용 2ms, 종료 뒤 재시작 포함 1.50초였다. 캡처·접근성 조회·SSH 시간은 제외했다.

### 화면 인식 시간

활성 창 정보 조회·영역 계산·캡처를 한 프로세스에서 처리하고 패널을 가린 뒤 PNG를 한 번 저장한다. UI Automation 조회는 캡처와 함께 시작한다. 두 결과와 최종 확인의 창 번호·프로세스·위치가 다르거나 사용자가 개입하면 결과를 버린다. 작업 기록의 `ocr`에 모델 시간과 재사용한 줄 수(`rec_hits`), 검사한 줄 수(`rec_inputs`), 단계별 시간(`snapshot_ms`)을 남긴다. 병렬 구간의 시간은 더하지 않는다.

- Windows 11 Chrome에서 Python 한영 목차를 번갈아 열었다. 변경 전 `see` 2회는 2.41초와 2.32초였다. 변경 후 모델 시작을 포함한 첫 화면은 3.01초, 처음 여는 영문 목차는 2.37초, 재방문 3회는 1.31~1.35초였다. 재방문 시 78~79개 중 72~77개 입력을 재사용했다. 주소 입력·0.8초 대기·본문 확인을 합한 재방문은 3.20~3.25초였다. 모델 판단 시간은 제외했다.
- 합성 30줄 중 1·8·30줄을 바꿔 전체 인식과 재사용을 번갈아 4회씩 비교했다. OCR 중앙값은 각각 239→177ms, 229→229ms, 225→228ms였다. 변경한 줄이 적어도 검출 좌표와 묶음별 여백이 달라지면 재사용되지 않는다.
- 선택 설치한 OpenVINO 환경에서 `windows/tests/row_cache.py`를 실행해 행 순서·부분 변경·위치 이동·캐시 크기 제한과 전체 인식 결과 일치를 검증한다.

## 창 선택과 전환

`desk windows`에서 현재 표시되는 창의 제목과 앱을 함께 확인한다. Windows 설정은 `ApplicationFrameHost`가 표시용 창을 소유할 수 있다. `SystemSettings` 이름만으로 대상을 정하지 않는다. DWM이 숨긴 창은 목록에서 제외하고 최소화된 창만 복원한다. 기본 데스크톱에서 활성 창이 일시적으로 없으면 코드 6, 기본 입력 데스크톱에 접근하지 못하면 코드 2다. 활성 창이 없으면 창 목록을 다시 확인하고 의도한 창의 번호로 전환한다.

Windows 11에서 Chrome과 설정을 번갈아 선택해 4회 모두 대상 창과 본문을 확인했다. `open --hwnd`는 인식까지 설정 2.32~2.76초, Chrome 3.37~3.63초였다. Chrome 파일 열기 대화상자에 보낸 Tab과 Shift+Tab 묶음은 코드 6으로 중단됐다. 실제 암호 입력란은 시험하지 않았다.

## 행동 묶음과 결과 재사용

- 키 입력과 텍스트가 확정된 경우 좌표 클릭은 맨 앞에서만 허용한다. 중간 캡처를 생략하되 클릭 검증은 유지한다. `-q`로 보내면 결과 그림도 생략하므로 전환된 페이지가 준비된 뒤 `see`로 확인한다.
- 묶음 도중 대상 창·제목·위치·사용자 입력을 대조하고 UI Automation에서 암호란·대화상자·입력 초점을 검사한다. 코드 6이면 이전 근거를 버리고 사용자 개입이 없고 같은 창일 때만 다시 읽는다. 앱이 알리지 않는 자체 팝업까지 감지한다고 가정하지 않는다.
- Windows 11에서 SSH 중계로 Chrome의 Python 한영 목차를 각각 한 번씩 열었다. 주소창 선택·URL 입력·Enter를 개별 명령으로 보내면 2.71~3.01초, 묶으면 1.54~1.62초였다. 0.8초 대기와 결과 확인을 포함하면 평균 6.35초에서 5.29초로 줄었다. 모델 판단 시간은 포함하지 않았다.


- `sequence` 또는 중간 `-q` 명령으로 이미 판단한 행동을 이어 실행한다. 마지막 결과에서 입력칸 밖이 바뀌면 native step의 결과 캡처를 그대로 한 번 인식한다. 입력칸 안만 바뀌면 결과 그림을 재사용한다.
- `click-text`는 마지막 인식 목록만 검색한다. 목록이 없거나 사용자 입력으로 무효하면 종료 코드 6, 유효한 목록에 글자가 없으면 1로 반환한다. 누락된 대상을 찾으려고 내부에서 화면을 다시 읽지 않는다.

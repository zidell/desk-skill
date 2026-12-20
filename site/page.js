const translations = {
  en: {
    title: 'Work with your AI agent on your desktop',
    intro: '“Use desk to turn on dark mode in System Settings.” Ask Claude Code or Codex, and desk reads the screen you’re looking at and uses your mouse and keyboard to get it done.',
    watch: 'Follow the cursor as it moves. Press Esc once or click Stop in the bottom panel at any time.',
    settings: 'System Settings', dark: 'Dark mode', demo: 'Simulation', play: 'Start demo',
    reading: 'Reading the screen…', moving: 'Turning on dark mode…', stopped: 'Demo stopped', done: 'Dark mode is on', stop: 'Stop', replay: 'Replay',
    how: 'How to use desk',
    start: 'After installation, start a new chat and try “Use desk to open the PDF I downloaded yesterday.” On first use, your agent checks the setup and guides you through permissions.',
    local: 'Screen recognition runs on your computer. Your agent and its model API receive text and images with sensitive details masked. Masking can miss some information.',
    safety: 'Sign in and verify your identity yourself. Agents can make mistakes. Stay at your computer and never run desk unattended.',
    install: 'Installation', os: 'Supports macOS, Windows and Linux (KDE Plasma on Wayland or X11). Check the setup guide for your system.'
  },
  'zh-CN': {
    title: '和 AI 助手一起操作桌面',
    intro: '试着对 Claude Code 或 Codex 说：“用 desk 在系统设置里打开深色模式。” desk 会读取你眼前的屏幕，用鼠标和键盘完成操作。',
    watch: '你可以看到光标的移动。随时按一下 Esc 或点击底部面板的停止按钮即可中止操作。',
    settings: '系统设置', dark: '深色模式', demo: '模拟演示', play: '开始演示',
    reading: '正在读取屏幕…', moving: '正在开启深色模式…', stopped: '演示已停止', done: '已开启深色模式', stop: '停止', replay: '重播',
    how: '使用方法',
    start: '安装后，在新对话中试试“用 desk 打开昨天下载的 PDF”。首次使用时，助手会检查运行环境并引导你授予所需权限。',
    local: '屏幕识别在本机完成。助手及其模型 API 会收到经过脱敏处理的文字和图片，但部分敏感信息可能未被遮盖。',
    safety: '请亲自登录并验证身份。助手可能会误操作，请全程在电脑前留意操作，切勿无人值守运行。',
    install: '安装', os: '支持 macOS、Windows 和 Linux（KDE Plasma Wayland 或 X11）。请查看对应系统的准备步骤。'
  },
  ja: {
    title: 'AI エージェントと一緒にデスクトップで作業',
    intro: '「desk でシステム設定のダークモードをオンにして」と Claude Code や Codex に頼んでみてください。desk が目の前の画面を読み取り、マウスとキーボードで操作します。',
    watch: 'カーソルの動きを見ながら、いつでも Esc を一度押すか、下のパネルの停止ボタンを押して止められます。',
    settings: 'システム設定', dark: 'ダークモード', demo: '操作シミュレーション', play: 'デモを開始',
    reading: '画面を読み取り中…', moving: 'ダークモードに切り替え中…', stopped: 'デモを停止しました', done: 'ダークモードがオンになりました', stop: '停止', replay: 'もう一度',
    how: '使い方',
    start: 'インストール後、新しいチャットで「desk で昨日ダウンロードした PDF を開いて」と頼んでみましょう。初回はエージェントが実行環境を確認し、必要な権限を案内します。',
    local: '画面認識はこのパソコン上で行います。エージェントとモデル API には機密情報を隠したテキストと画像が渡りますが、一部の情報が隠れない場合があります。',
    safety: 'ログインと本人確認はご自身で行ってください。誤操作の可能性があるため、必ず操作を見守り、無人での実行は避けてください。',
    install: 'インストール', os: 'macOS、Windows、Linux（KDE Plasma Wayland または X11）に対応しています。各 OS の準備手順をご確認ください。'
  },
  es: {
    title: 'Trabaja con tu agente de IA en el escritorio',
    intro: 'Pídele a Claude Code o Codex que use desk para activar el modo oscuro en los ajustes del sistema. desk lee la pantalla que tienes delante y usa el ratón y el teclado para hacerlo.',
    watch: 'Sigue el movimiento del cursor. Puedes detenerlo en cualquier momento con una pulsación de Esc o con el botón Detener del panel inferior.',
    settings: 'Ajustes del sistema', dark: 'Modo oscuro', demo: 'Simulación', play: 'Iniciar demo',
    reading: 'Leyendo la pantalla…', moving: 'Activando el modo oscuro…', stopped: 'Demo detenida', done: 'Modo oscuro activado', stop: 'Detener', replay: 'Repetir',
    how: 'Cómo usar desk',
    start: 'Tras la instalación, abre un chat nuevo y prueba a decir «Usa desk para abrir el PDF que descargué ayer». La primera vez, el agente revisará el entorno y te indicará qué permisos necesita.',
    local: 'La pantalla se analiza en tu equipo. El agente y la API del modelo reciben texto e imágenes con los datos sensibles ocultos. Algunos datos pueden quedar visibles.',
    safety: 'Inicia sesión y verifica tu identidad personalmente. El agente puede cometer errores. Supervisa sus acciones y nunca dejes que desk funcione sin supervisión.',
    install: 'Instalación', os: 'Compatible con macOS, Windows y Linux (KDE Plasma en Wayland o X11). Consulta los requisitos de tu sistema.'
  },
  ko: {
    reading: '화면을 읽는 중…', moving: '다크 모드를 켜는 중…', stopped: '데모 중지됨', done: '다크 모드를 켰어요', stop: '중지', replay: '다시 보기'
  }
};

const requested = new URLSearchParams(location.search).get('lang') || navigator.language;
const code = requested.toLowerCase().split('-')[0];
const lang = code === 'zh' ? 'zh-CN' : Object.hasOwn(translations, code) ? code : 'en';
const t = translations[lang];
document.documentElement.lang = lang;
document.querySelector('nav a[lang="' + lang + '"]').setAttribute('aria-current', 'page');
if (lang !== 'ko') {
  document.title = 'desk — ' + t.title;
  document.querySelector('meta[name="description"]').content = t.intro;
  for (const element of document.querySelectorAll('[data-t]')) {
    element.textContent = t[element.dataset.t];
  }
}

const demo = document.querySelector('figure');
const button = demo.querySelector('button');
const message = document.getElementById('status');
let timer;

function finish(stopped) {
  clearTimeout(timer);
  timer = undefined;
  demo.className = stopped ? '' : 'moving on';
  message.textContent = stopped ? t.stopped : t.done;
  button.textContent = t.replay;
}

button.hidden = false;
button.addEventListener('click', () => {
  if (timer) return finish(true);
  demo.className = 'running';
  message.textContent = t.reading;
  button.textContent = t.stop + ' · Esc';
  timer = setTimeout(() => {
    demo.classList.add('moving');
    message.textContent = t.moving;
    timer = setTimeout(() => finish(false), 1800);
  }, 1100);
});
document.addEventListener('keydown', event => {
  if (event.key === 'Escape' && timer) finish(true);
});

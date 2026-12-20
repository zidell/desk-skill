const translations = {
  en: {
    title: "Work with your AI agent on your desktop",
    intro: "Ask Claude Code or Codex to handle a task. The AI uses your mouse and keyboard on your screen while you watch.",
    watch: "In this simulation, desk silences Calendar alerts while keeping notifications on. Blue numbers show what the agent sees. Orange marks the next click.",
    why: "Why build desk?",
    story: "Faster tools exist for controlling a desktop. But sharing a screenshot with a cloud AI service during development can also expose API keys or passwords.",
    local: "That’s why desk first reads the screen on your computer with OCR and masks sensitive details it detects in text and images before sending them to the AI.",
    how: "How to use desk-skill",
    auto: "Your agent can select desk automatically for on-screen tasks. To ask for it by name, say “Use desk”.",
    form: "“Fill in the shipping address on this form. Leave it for me to submit.”",
    settings: "“Use desk to mute notifications only while I share my screen.”",
    safety: "Watch the work and press Esc once or click Stop in the bottom panel at any time.",
    install: "Installation",
    start: "Start a new chat after installation. Your agent will guide you through permissions on first use.",
    os: "Supports macOS, Windows and Linux (KDE Plasma on Wayland or X11). Check the setup guide for your system.",
    limits: "Some sensitive details may remain visible."
  },
  'zh-CN': {
    title: "和 AI 助手一起操作桌面",
    intro: "把任务交给 Claude Code 或 Codex，AI 就会在你眼前用鼠标和键盘操作电脑。",
    watch: "模拟演示中，desk 关闭了日历的提示音，同时保留通知。蓝色编号表示助手看到的项目，橙色表示下一步要点击的目标。",
    why: "为什么开发 desk？",
    story: "有些桌面控制工具速度更快。但开发时，直接把截图发给云端 AI 也可能把 API 密钥或密码一起发出去。",
    local: "因此，desk 先在本机用 OCR 读取屏幕，遮盖文字和图片中检测到的敏感信息，再将结果发给 AI。",
    how: "使用方法",
    auto: "需要操作屏幕时，助手可以自动选择 desk。要明确指定，可以说“用 desk”。",
    form: "“在这张表里填好收货地址，留给我自己提交。”",
    settings: "“用 desk 设置一下，只在共享屏幕时关闭通知。”",
    safety: "请留意操作过程。随时按一下 Esc 或点击底部面板的停止按钮即可停止。",
    install: "安装",
    start: "安装后请在新对话中提出请求。首次使用时，助手会引导你授予所需权限。",
    os: "支持 macOS、Windows 和 Linux（KDE Plasma Wayland 或 X11）。请查看对应系统的准备步骤。",
    limits: "部分敏感信息可能未被完全遮盖。"
  },
  ja: {
    title: "AI エージェントと一緒にデスクトップで作業",
    intro: "Claude Code や Codex に仕事を頼むと、AI が目の前の画面でマウスとキーボードを使って作業します。操作の様子をそのまま見守れます。",
    watch: "カレンダーの通知を残して音だけ消す操作を再現しました。青い番号はエージェントが見ている項目、オレンジは次にクリックする対象です。",
    why: "なぜ desk を作ったのか",
    story: "もっと速くデスクトップを操作できるツールもあります。ただ、開発中の画面をそのままクラウド AI に送ると、API キーやパスワードまで渡ってしまうことがあります。",
    local: "そこで desk は手元のパソコンで OCR を使って画面を読み取り、文字と画像から検出した機密情報を隠してから AI に送ります。",
    how: "使い方",
    auto: "画面操作が必要なときは、エージェントが desk を自動で選べます。指定したいときは「desk で」と添えてください。",
    form: "「このフォームに配送先を入力して。送信は自分でするよ」",
    settings: "「desk で画面共有中だけ通知が出ないように設定して」",
    safety: "作業を見守りながら、いつでも Esc を一度押すか、画面下の停止ボタンで止められます。",
    install: "インストール",
    start: "インストール後、新しいチャットで依頼してください。初回は必要な権限を案内します。",
    os: "macOS、Windows、Linux（KDE Plasma Wayland または X11）に対応しています。各 OS の準備手順をご確認ください。",
    limits: "機密情報の一部が隠れずに残る場合があります。"
  },
  es: {
    title: "Trabaja con tu agente de IA en el escritorio",
    intro: "Pide una tarea a Claude Code o Codex. La IA usa el ratón y el teclado en tu pantalla mientras tú observas cada paso.",
    watch: "En esta simulación, desk silencia los avisos del calendario sin desactivar las notificaciones. Los números azules indican lo que ve el agente y el naranja señala el siguiente clic.",
    why: "¿Por qué creé desk?",
    story: "Hay herramientas más rápidas para controlar el escritorio. Pero si envías una captura a una IA en la nube mientras programas, puedes revelar claves de API o contraseñas.",
    local: "Por eso desk primero lee la pantalla con OCR en tu equipo y oculta los datos sensibles que detecta en el texto y las imágenes antes de enviarlos a la IA.",
    how: "Cómo usar desk-skill",
    auto: "El agente puede elegir desk automáticamente cuando necesite interactuar con la pantalla. Para pedirlo expresamente, di «Usa desk».",
    form: "«Rellena la dirección de envío en este formulario. Yo me encargo de enviarlo».",
    settings: "«Usa desk para silenciar las notificaciones solo cuando comparta la pantalla».",
    safety: "Supervisa la tarea. Puedes detenerla en cualquier momento pulsando Esc una vez o haciendo clic en Detener en el panel inferior.",
    install: "Instalación",
    start: "Abre un chat nuevo tras la instalación. La primera vez, el agente te guiará con los permisos.",
    os: "Compatible con macOS, Windows y Linux (KDE Plasma en Wayland o X11). Consulta los requisitos de tu sistema.",
    limits: "Algunos datos sensibles pueden quedar visibles."
  },
  ko: {}
};

const requested = new URLSearchParams(location.search).get('lang') || navigator.language;
const code = requested.toLowerCase().split('-')[0];
const lang = code === 'zh' ? 'zh-CN' : Object.hasOwn(translations, code) ? code : 'en';
const t = translations[lang];
document.documentElement.lang = lang;
document.querySelector('nav a[lang="' + lang + '"]').setAttribute('aria-current', 'page');
if (lang !== 'ko') {
  document.title = 'desk-skill — ' + t.title;
  document.querySelector('meta[name="description"]').content = t.intro;
  for (const element of document.querySelectorAll('[data-t]')) {
    element.textContent = t[element.dataset.t];
  }
}

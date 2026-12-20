const translations = {
  en: {
    title: "Desktop control skill for developers",
    intro: "Your AI agent reads your screen and uses your mouse and keyboard to carry out tasks.",
    why: "Why I built desk",
    story: "I built desk to reduce the risk of sending API keys and passwords visible during development to an AI server.",
    local: "That’s why desk first reads the screen locally with OCR and masks sensitive details it detects before sending the results to the AI server.",
    how: "How to use desk-skill",
    auto: "Your agent can select desk automatically for on-screen tasks. To ask for it by name, say “Use desk”.",
    form: "“Fill in the shipping address on this form. Leave it for me to submit.”",
    settings: "“Use desk to mute notifications only while I share my screen.”",
    safety: "I designed desk to act only on what’s visible on screen. If it does something unexpected, press ESC at any time to stop it.",
    ssh: "With SSH forwarding configured, an agent on your development server can control the Mac or Linux desktop you connected from.",
    support: "Use the same skill in Claude Code and Codex across macOS, Windows and Linux.",
    install: "Installation",
    start: "Start a new chat after installation. Your agent will guide you through permissions on first use.",
    os: "Supports macOS, Windows and Linux (KDE Plasma on Wayland or X11). Check the setup guide for your system.",
    limits: "Some sensitive details may remain visible."
  },
  'zh-CN': {
    title: "面向开发者的桌面控制技能",
    intro: "AI 助手直接读取你的屏幕，用鼠标和键盘完成任务。",
    why: "开发初衷",
    story: "开发 desk 是为了降低开发过程中屏幕上的 API 密钥和密码被发送到 AI 服务器的风险。",
    local: "因此，desk 先在本机通过 OCR 读取屏幕，遮盖识别出的敏感信息，再把处理后的结果发送到 AI 服务器。",
    how: "使用方法",
    auto: "需要操作屏幕时，助手可以自动选择 desk。要明确指定，可以说“用 desk”。",
    form: "“在这张表里填好收货地址，留给我自己提交。”",
    settings: "“用 desk 设置一下，只在共享屏幕时关闭通知。”",
    safety: "我特意将操作范围限制在屏幕上看得见的内容。如果出现意料之外的操作，随时按 ESC 即可停止。",
    ssh: "配置 SSH 中继后，开发服务器上的助手可以操作你用来连接服务器的 Mac 或 Linux 电脑。",
    support: "在 Claude Code 和 Codex 中使用同一技能控制 macOS、Windows 和 Linux。",
    install: "安装",
    start: "安装后请在新对话中提出请求。首次使用时，助手会引导你授予所需权限。",
    os: "支持 macOS、Windows 和 Linux（KDE Plasma Wayland 或 X11）。请查看对应系统的准备步骤。",
    limits: "部分敏感信息可能未被完全遮盖。"
  },
  ja: {
    title: "開発者向けデスクトップ操作スキル",
    intro: "AI エージェントがパソコンの画面を読み取り、マウスとキーボードを操作して作業します。",
    why: "開発のきっかけ",
    story: "開発中に画面に表示される API キーやパスワードが AI サーバーに渡るリスクを減らすために作りました。",
    local: "そこで desk は、まず手元のパソコンで OCR を使って画面を読み取り、検出した機密情報を隠してから AI サーバーに送る仕組みにしました。",
    how: "使い方",
    auto: "画面操作が必要なときは、エージェントが desk を自動で選べます。指定したいときは「desk で」と添えてください。",
    form: "「このフォームに配送先を入力して。送信は自分でするよ」",
    settings: "「desk で画面共有中だけ通知が出ないように設定して」",
    safety: "操作の対象は画面に見えているものに限定しました。意図しない動作があれば、いつでも ESC キーで停止できます。",
    ssh: "SSH 中継を設定すると、開発サーバーのエージェントから接続元の Mac や Linux PC を操作できます。",
    support: "Claude Code と Codex で同じスキルを使って macOS、Windows、Linux を操作できます。",
    install: "インストール",
    start: "インストール後、新しいチャットで依頼してください。初回は必要な権限を案内します。",
    os: "macOS、Windows、Linux（KDE Plasma Wayland または X11）に対応しています。各 OS の準備手順をご確認ください。",
    limits: "機密情報の一部が隠れずに残る場合があります。"
  },
  es: {
    title: "Control de escritorio para desarrolladores",
    intro: "Tu agente de IA lee la pantalla y usa el ratón y el teclado para realizar tareas en tu equipo.",
    why: "Por qué creé desk",
    story: "Creé desk para reducir el riesgo de enviar a un servidor de IA las claves de API y contraseñas que aparecen en pantalla al programar.",
    local: "Por eso diseñé desk para que primero lea la pantalla con OCR en tu equipo y oculte los datos sensibles que detecte antes de enviar el resultado al servidor de IA.",
    how: "Cómo usar desk-skill",
    auto: "El agente puede elegir desk automáticamente cuando necesite interactuar con la pantalla. Para pedirlo expresamente, di «Usa desk».",
    form: "«Rellena la dirección de envío en este formulario. Yo me encargo de enviarlo».",
    settings: "«Usa desk para silenciar las notificaciones solo cuando comparta la pantalla».",
    safety: "Limité las acciones de desk a lo que se ve en pantalla. Si hace algo inesperado, pulsa ESC en cualquier momento para detenerlo.",
    ssh: "Si configuras la conexión por SSH con desk, el agente del servidor de desarrollo puede controlar el Mac o el equipo Linux desde el que te conectas.",
    support: "Usa la misma herramienta en Claude Code y Codex para controlar macOS, Windows y Linux.",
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

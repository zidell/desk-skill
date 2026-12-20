const translations = {
  en: {
    title: 'Work with your AI agent on your desktop',
    lead: "Sensitive details are masked on your computer before AI sees the screen",
    intro: "API keys and passwords can appear on screen as you work. To reduce the risk of sending them to an AI server, desk reads the screen and masks sensitive details on your computer first.",
    watch: "In this simulation, desk silences Calendar alerts while keeping notifications on. Blue numbers show what the agent sees. Orange marks the next click.",
    privacy: "What reaches the AI model?",
    read: "Read the screen locally",
    mask: "Mask sensitive details",
    decide: "AI chooses the next action",
    local: "desk uses local OCR to read the screen and masks sensitive details it detects in text and images before sharing them with Claude Code or Codex.",
    limits: "Some sensitive details may remain visible.",
    visible: "Actions stay in view",
    actions: "desk works with visible buttons and fields using your mouse and keyboard. It does not read hidden windows or internal app data. Follow the cursor and the activity panel at the bottom of the screen.",
    stop: "Stop a mistaken action",
    safety: "If a target changes just before a click, desk stops without clicking. If the cursor heads the wrong way or the agent types in the wrong field, press Esc once or click Stop in the panel.",
    how: "How to use desk-skill",
    auto: "Ask for a task that needs on-screen interaction. Agents that support automatic skill selection can use desk without you naming it. To request it explicitly, say “Use desk”.",
    form: "“Fill in the shipping address on this form. Leave it for me to submit.”",
    settings: "“Use desk to mute notifications only while I share my screen.”",
    start: "Start a new chat after installation. Your agent will guide you through permissions on first use. Sign in and confirm your identity yourself, and stay at your computer throughout the task.",
    install: 'Installation', os: 'Supports macOS, Windows and Linux (KDE Plasma on Wayland or X11). Check the setup guide for your system.'
  },
  'zh-CN': {
    title: '和 AI 助手一起操作桌面',
    lead: "在 AI 看到屏幕之前，先在本机遮盖敏感信息",
    intro: "开发时，屏幕上可能出现 API 密钥或密码。为降低这些信息泄露给 AI 服务器的风险，desk 先在本机读取屏幕并遮盖敏感信息。",
    watch: "模拟演示中，desk 关闭了日历的提示音，同时保留通知。蓝色编号表示助手看到的项目，橙色表示下一步要点击的目标。",
    privacy: "哪些信息会传给 AI？",
    read: "在本机读取屏幕",
    mask: "遮盖敏感信息",
    decide: "AI 判断下一步操作",
    local: "desk 通过本机 OCR 读取屏幕，遮盖文字和图片中检测到的敏感信息，再将结果交给 Claude Code 或 Codex。",
    limits: "部分敏感信息可能未被完全遮盖。",
    visible: "只操作眼前可见的内容",
    actions: "desk 不读取隐藏窗口或应用内部数据。它用鼠标和键盘操作可见的按钮和输入框。你可以通过光标和屏幕底部的面板查看进度。",
    stop: "发现误操作，随时停止",
    safety: "如果点击前目标发生变化，desk 会停下来，不再点击。如果光标移错位置或输入有误，按一下 Esc 或点击底部面板的停止按钮即可。",
    how: "使用方法",
    auto: "像平时一样提出需要操作屏幕的请求。支持自动选择技能的助手可以自动调用 desk，无需指明名称。想明确指定时，可以说“用 desk”。",
    form: "“在这张表里填好收货地址，留给我自己提交。”",
    settings: "“用 desk 设置一下，只在共享屏幕时关闭通知。”",
    start: "安装后请在新对话中提出请求。首次使用时，助手会引导你授予所需权限。请亲自登录并验证身份，全程在电脑前留意操作。",
    install: '安装', os: '支持 macOS、Windows 和 Linux（KDE Plasma Wayland 或 X11）。请查看对应系统的准备步骤。'
  },
  ja: {
    title: 'AI エージェントと一緒にデスクトップで作業',
    lead: "AI に画面を見せる前に、手元のパソコンで機密情報を隠します",
    intro: "開発中に画面に表示される API キーやパスワードが AI サーバーに渡るリスクを減らすため、desk はまず手元のパソコンで画面を読み取り、機密情報を隠します。",
    watch: "カレンダーの通知を残して音だけ消す操作を再現しました。青い番号はエージェントが見ている項目、オレンジは次にクリックする対象です。",
    privacy: "AI に何が渡るのでしょうか？",
    read: "端末上で画面を読み取る",
    mask: "機密情報を隠す",
    decide: "AI が次の操作を判断",
    local: "desk は端末上の OCR で画面を読み取り、文字と画像から検出した機密情報を隠してから Claude Code や Codex に渡します。",
    limits: "機密情報の一部が隠れずに残る場合があります。",
    visible: "目に見える範囲だけを操作",
    actions: "desk は隠れたウィンドウやアプリの内部データを読みません。画面上のボタンや入力欄をマウスとキーボードで操作します。カーソルと画面下のパネルで進み具合を確認できます。",
    stop: "誤操作に気づいたらすぐに停止",
    safety: "クリック直前に対象が変わると、desk はクリックせずに止まります。カーソルの移動先や入力が違っていたら、Esc を一度押すか、画面下の停止ボタンを押してください。",
    how: "使い方",
    auto: "画面操作が必要な作業を普段どおりに頼んでください。スキルの自動選択に対応したエージェントは、名前を言わなくても desk を呼び出せます。指定したい場合は「desk で」と添えてください。",
    form: "「このフォームに配送先を入力して。送信は自分でするよ」",
    settings: "「desk で画面共有中だけ通知が出ないように設定して」",
    start: "インストール後、新しいチャットで依頼してください。初回は必要な権限を案内します。ログインと本人確認はご自身で行い、作業中はパソコンの前で操作を見守ってください。",
    install: 'インストール', os: 'macOS、Windows、Linux（KDE Plasma Wayland または X11）に対応しています。各 OS の準備手順をご確認ください。'
  },
  es: {
    title: 'Trabaja con tu agente de IA en el escritorio',
    lead: "Los datos sensibles se ocultan en tu equipo antes de que la IA vea la pantalla",
    intro: "Al programar, pueden aparecer claves de API o contraseñas en pantalla. Para reducir el riesgo de enviarlas a un servidor de IA, desk lee la pantalla y oculta los datos sensibles en tu equipo.",
    watch: "En esta simulación, desk silencia los avisos del calendario sin desactivar las notificaciones. Los números azules indican lo que ve el agente y el naranja señala el siguiente clic.",
    privacy: "¿Qué información recibe la IA?",
    read: "Lectura local de la pantalla",
    mask: "Ocultación de datos sensibles",
    decide: "La IA decide el siguiente paso",
    local: "desk lee la pantalla con OCR local y oculta los datos sensibles que detecta en el texto y las imágenes antes de enviarlos a Claude Code o Codex.",
    limits: "Algunos datos sensibles pueden quedar visibles.",
    visible: "Todo ocurre a la vista",
    actions: "desk usa el ratón y el teclado para interactuar con botones y campos visibles. No lee ventanas ocultas ni datos internos de las aplicaciones. Sigue el cursor y el panel inferior para ver el progreso.",
    stop: "Puedes detener una acción equivocada",
    safety: "Si el objetivo cambia justo antes de hacer clic, desk se detiene sin pulsarlo. Si el cursor se desvía o ves un error al escribir, pulsa Esc una vez o haz clic en Detener en el panel inferior.",
    how: "Cómo usar desk-skill",
    auto: "Pide una tarea que requiera interactuar con la pantalla. Los agentes que admiten la selección automática de habilidades pueden elegir desk sin que lo menciones. Para pedirlo expresamente, di «Usa desk».",
    form: "«Rellena la dirección de envío en este formulario. Yo me encargo de enviarlo».",
    settings: "«Usa desk para silenciar las notificaciones solo cuando comparta la pantalla».",
    start: "Abre un chat nuevo después de la instalación. La primera vez, el agente te guiará con los permisos. Inicia sesión y verifica tu identidad personalmente. Quédate frente al equipo durante la tarea.",
    install: 'Instalación', os: 'Compatible con macOS, Windows y Linux (KDE Plasma en Wayland o X11). Consulta los requisitos de tu sistema.'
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

const translations = {
  en: {
    title: 'Work with your AI agent on your desktop',
    lead: "Sensitive details are masked on your computer before AI sees the screen",
    intro: "An API key or access token that flashes in your terminal during development can reach an AI server in a single screenshot. To reduce that risk, desk uses OCR on your computer to read the screen and mask sensitive details it detects before sharing the result with Claude Code or Codex.",
    watch: "In this simulation, desk silences Calendar alerts while keeping notifications on. Blue numbers show what the agent sees. Orange marks the next click.",
    privacy: "What reaches the AI model?",
    read: "Read the screen locally",
    mask: "Mask sensitive details",
    decide: "AI chooses the next action",
    local: "desk reads the screen on your computer using optical character recognition (OCR) and accessibility information from your operating system. It applies rules to mask parts of detected passwords, API keys and card numbers in both text and images.",
    limits: "The agent and model server receive the processed text and images. Recognition errors and unfamiliar formats can leave details visible. Close anything that must stay private before you start.",
    visible: "Actions stay in view",
    actions: "desk works with visible buttons and fields using your mouse and keyboard. It does not read hidden windows or internal app data. Follow the cursor and the activity panel at the bottom of the screen.",
    stop: "Stop a mistaken action",
    safety: "If a target changes just before a click, desk stops without clicking. If the cursor heads the wrong way or the agent types in the wrong field, press Esc once or click Stop in the panel.",
    how: "Try asking",
    form: "“Use desk to fill in the shipping address on this form. Leave it for me to submit.”",
    settings: "“Use desk to mute notifications only while I share my screen.”",
    start: "Start a new chat after installation. Your agent will guide you through permissions on first use. Sign in and confirm your identity yourself, and stay at your computer throughout the task.",
    install: 'Installation', os: 'Supports macOS, Windows and Linux (KDE Plasma on Wayland or X11). Check the setup guide for your system.'
  },
  'zh-CN': {
    title: '和 AI 助手一起操作桌面',
    lead: "在 AI 看到屏幕之前，先在本机遮盖敏感信息",
    intro: "开发时，终端里一闪而过的 API 密钥或访问令牌，可能因一次截图就传到 AI 服务器。为降低风险，desk 先在本机用 OCR 读取屏幕，遮盖检测到的敏感信息，再将结果交给 Claude Code 或 Codex。",
    watch: "模拟演示中，desk 关闭了日历的提示音，同时保留通知。蓝色编号表示助手看到的项目，橙色表示下一步要点击的目标。",
    privacy: "哪些信息会传给 AI？",
    read: "在本机读取屏幕",
    mask: "遮盖敏感信息",
    decide: "AI 判断下一步操作",
    local: "desk 在本机通过文字识别（OCR）和系统辅助功能信息读取屏幕，再按预设规则，在文字和图片中遮盖识别出的密码、API 密钥、银行卡号等信息的一部分。",
    limits: "助手和模型服务器会收到处理后的文字和图片。识别错误或规则未涵盖的格式可能导致遗漏。开始前请关闭包含机密信息的窗口。",
    visible: "只操作眼前可见的内容",
    actions: "desk 不读取隐藏窗口或应用内部数据。它用鼠标和键盘操作可见的按钮和输入框。你可以通过光标和屏幕底部的面板查看进度。",
    stop: "发现误操作，随时停止",
    safety: "如果点击前目标发生变化，desk 会停下来，不再点击。如果光标移错位置或输入有误，按一下 Esc 或点击底部面板的停止按钮即可。",
    how: "试试这样说",
    form: "“用 desk 在这张表里填好收货地址，留给我自己提交。”",
    settings: "“用 desk 设置一下，只在共享屏幕时关闭通知。”",
    start: "安装后请在新对话中提出请求。首次使用时，助手会引导你授予所需权限。请亲自登录并验证身份，全程在电脑前留意操作。",
    install: '安装', os: '支持 macOS、Windows 和 Linux（KDE Plasma Wayland 或 X11）。请查看对应系统的准备步骤。'
  },
  ja: {
    title: 'AI エージェントと一緒にデスクトップで作業',
    lead: "AI に画面を見せる前に、手元のパソコンで機密情報を隠します",
    intro: "開発中にターミナルに一瞬だけ表示された API キーやアクセストークンも、たった一枚のスクリーンショットで AI サーバーに渡ることがあります。リスクを抑えるため、desk は手元のパソコンで OCR を使って画面を読み取り、検出した機密情報を隠してから Claude Code や Codex に渡します。",
    watch: "カレンダーの通知を残して音だけ消す操作を再現しました。青い番号はエージェントが見ている項目、オレンジは次にクリックする対象です。",
    privacy: "AI に何が渡るのでしょうか？",
    read: "端末上で画面を読み取る",
    mask: "機密情報を隠す",
    decide: "AI が次の操作を判断",
    local: "desk は手元のパソコンで文字認識（OCR）と OS のアクセシビリティ情報を使って画面を読み取ります。決められたルールに従い、検出したパスワードや API キー、カード番号などの一部を文字と画像の両方で隠します。",
    limits: "処理後の文字と画像がエージェントとモデルのサーバーに渡ります。読み取りの誤りやルールにない形式で見落とすこともあるため、外部に出せない情報は事前に閉じてください。",
    visible: "目に見える範囲だけを操作",
    actions: "desk は隠れたウィンドウやアプリの内部データを読みません。画面上のボタンや入力欄をマウスとキーボードで操作します。カーソルと画面下のパネルで進み具合を確認できます。",
    stop: "誤操作に気づいたらすぐに停止",
    safety: "クリック直前に対象が変わると、desk はクリックせずに止まります。カーソルの移動先や入力が違っていたら、Esc を一度押すか、画面下の停止ボタンを押してください。",
    how: "こんなふうに頼めます",
    form: "「desk でこのフォームに配送先を入力して。送信は自分でするよ」",
    settings: "「desk で画面共有中だけ通知が出ないように設定して」",
    start: "インストール後、新しいチャットで依頼してください。初回は必要な権限を案内します。ログインと本人確認はご自身で行い、作業中はパソコンの前で操作を見守ってください。",
    install: 'インストール', os: 'macOS、Windows、Linux（KDE Plasma Wayland または X11）に対応しています。各 OS の準備手順をご確認ください。'
  },
  es: {
    title: 'Trabaja con tu agente de IA en el escritorio',
    lead: "Los datos sensibles se ocultan en tu equipo antes de que la IA vea la pantalla",
    intro: "Una sola captura puede enviar a un servidor de IA una clave de API o un token de acceso que apareció un instante en la terminal durante el desarrollo. Para reducir ese riesgo, desk lee la pantalla con OCR en tu equipo y oculta los datos sensibles que detecta antes de enviar el resultado a Claude Code o Codex.",
    watch: "En esta simulación, desk silencia los avisos del calendario sin desactivar las notificaciones. Los números azules indican lo que ve el agente y el naranja señala el siguiente clic.",
    privacy: "¿Qué información recibe la IA?",
    read: "Lectura local de la pantalla",
    mask: "Ocultación de datos sensibles",
    decide: "La IA decide el siguiente paso",
    local: "desk lee la pantalla en tu equipo con reconocimiento óptico de caracteres (OCR) y datos de accesibilidad del sistema. Aplica reglas para ocultar parte de las contraseñas, claves de API y números de tarjeta que detecta, tanto en el texto como en las imágenes.",
    limits: "El agente y el servidor del modelo reciben el texto y las imágenes procesados. Los errores de lectura y los formatos desconocidos pueden dejar datos visibles. Cierra antes cualquier ventana con información que deba permanecer privada.",
    visible: "Todo ocurre a la vista",
    actions: "desk usa el ratón y el teclado para interactuar con botones y campos visibles. No lee ventanas ocultas ni datos internos de las aplicaciones. Sigue el cursor y el panel inferior para ver el progreso.",
    stop: "Puedes detener una acción equivocada",
    safety: "Si el objetivo cambia justo antes de hacer clic, desk se detiene sin pulsarlo. Si el cursor se desvía o ves un error al escribir, pulsa Esc una vez o haz clic en Detener en el panel inferior.",
    how: "Prueba a pedirle estas tareas",
    form: "«Usa desk para rellenar la dirección de envío en este formulario. Yo me encargo de enviarlo».",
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

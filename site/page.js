const translations = {
  en: {
    title: 'Work with your AI agent on your desktop',
    intro: '“Use desk to silence Calendar alerts but keep the notifications on.” Ask Claude Code or Codex, and desk finds the setting in the window in front of you and uses your mouse and keyboard to change it.',
    watch: 'This simulation shows desk reading the foreground window, clicking the search field and typing “Notifications.” After each change it reads the window again to choose the next target. Blue numbers show the agent’s view. Orange marks the selected target.',
    how: 'How to use desk-skill',
    start: 'After installation, start a new chat and try “Use desk to open the PDF I downloaded yesterday.” On first use, your agent checks the setup and guides you through permissions.',
    local: 'Screen recognition runs on your computer. Your agent and its model API receive text and images with sensitive details masked. Masking can miss some information.',
    safety: 'Press Esc once or click Stop to interrupt desk. Sign in and verify your identity yourself. Agents can make mistakes. Stay at your computer and never run desk unattended.',
    install: 'Installation', os: 'Supports macOS, Windows and Linux (KDE Plasma on Wayland or X11). Check the setup guide for your system.'
  },
  'zh-CN': {
    title: '和 AI 助手一起操作桌面',
    intro: '试着对 Claude Code 或 Codex 说：“用 desk 关闭日历的通知声音，但保留通知。” desk 会在眼前的窗口中找到设置，用鼠标和键盘完成操作。',
    watch: '模拟演示中，desk 读取前台窗口，点击搜索框并输入“通知”。每次画面变化后，desk 都会重新识别并选择下一个目标。蓝色编号来自助手看到的图像，橙色表示选中的目标。',
    how: '使用方法',
    start: '安装后，在新对话中试试“用 desk 打开昨天下载的 PDF”。首次使用时，助手会检查运行环境并引导你授予所需权限。',
    local: '屏幕识别在本机完成。助手及其模型 API 会收到经过脱敏处理的文字和图片，但部分敏感信息可能未被遮盖。',
    safety: '按一下 Esc 或点击底部的停止按钮即可中止操作。请亲自登录并验证身份。助手可能会误操作，请全程在电脑前留意操作，切勿无人值守运行。',
    install: '安装', os: '支持 macOS、Windows 和 Linux（KDE Plasma Wayland 或 X11）。请查看对应系统的准备步骤。'
  },
  ja: {
    title: 'AI エージェントと一緒にデスクトップで作業',
    intro: '「desk でカレンダーの通知は残して音だけ消して」と Claude Code や Codex に頼んでみてください。desk が目の前のウィンドウで設定を探し、マウスとキーボードで操作します。',
    watch: '操作を再現した動画です。手前のウィンドウを読み取り、検索欄をクリックして「通知」と入力します。画面が変わるたびに読み直し、次の対象を選びます。青い番号はエージェントが見る画像の表示で、オレンジは選択した対象です。',
    how: '使い方',
    start: 'インストール後、新しいチャットで「desk で昨日ダウンロードした PDF を開いて」と頼んでみましょう。初回はエージェントが実行環境を確認し、必要な権限を案内します。',
    local: '画面認識はこのパソコン上で行います。エージェントとモデル API には機密情報を隠したテキストと画像が渡りますが、一部の情報が隠れない場合があります。',
    safety: 'Esc を一度押すか、下の停止ボタンで止められます。ログインと本人確認はご自身で行ってください。誤操作の可能性があるため、必ず操作を見守り、無人での実行は避けてください。',
    install: 'インストール', os: 'macOS、Windows、Linux（KDE Plasma Wayland または X11）に対応しています。各 OS の準備手順をご確認ください。'
  },
  es: {
    title: 'Trabaja con tu agente de IA en el escritorio',
    intro: 'Pide a Claude Code o Codex que use desk para silenciar los avisos del calendario sin desactivar las notificaciones. desk busca el ajuste en la ventana que tienes delante y lo cambia con el ratón y el teclado.',
    watch: 'En esta simulación, desk lee la ventana activa, hace clic en el buscador y escribe «Notificaciones». Tras cada cambio vuelve a leer la ventana para elegir el siguiente elemento. Los números azules muestran lo que ve el agente. El naranja indica el elemento elegido.',
    how: 'Cómo usar desk-skill',
    start: 'Tras la instalación, abre un chat nuevo y prueba a decir «Usa desk para abrir el PDF que descargué ayer». La primera vez, el agente revisará el entorno y te indicará qué permisos necesita.',
    local: 'La pantalla se analiza en tu equipo. El agente y la API del modelo reciben texto e imágenes con los datos sensibles ocultos. Algunos datos pueden quedar visibles.',
    safety: 'Pulsa Esc una vez o haz clic en Detener para parar. Inicia sesión y verifica tu identidad personalmente. El agente puede cometer errores. Supervisa sus acciones y nunca dejes que desk funcione sin supervisión.',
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

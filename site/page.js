const translations = {
  en: {
    title: "Privacy-first desktop control for AI agents",
    intro: "Your AI agent reads your screen and uses your mouse and keyboard to carry out tasks.",
    why: "Why I built desk",
    story: "I built desk to automate tasks while reducing the risk of sending API keys or passwords visible on screen during development to an AI server.",
    direct: "Manual installation",
    action: "/desk Turn on notifications in Settings",
    local: "That’s why desk first reads the screen locally with OCR and masks sensitive details it detects before sending the results to the AI server.",
    how: "Usage examples",
    auto: "Your agent can select desk automatically for on-screen tasks. To ask for it by name, say “Use desk”.",
    battery: "“Check this laptop’s model and battery part number, then find a matching battery on AliExpress. Ask me before ordering.”",
    review: "“Check the rejection reason in App Store Connect, fix the code and rebuild the app. Once I approve, resubmit it for review.”",
    bug: "“Reproduce the bug from the GitHub issue in the app, fix it, then repeat the same steps to verify the fix.”",
    design: "“Use desk to open the Figma design and the website I’m building side by side. Find and fix differences in font size and spacing.”",
    receipts: "“Download receipts for this month’s subscription payments and sort them into folders by service.”",
    reviewLog: "Review the past 24 hours of agent requests, text returned by desk and how OCR was used.",
    safety: "I designed desk to act only on what’s visible on screen. If it does something unexpected, press ESC at any time to stop it.",
    ssh: "With SSH forwarding configured, an agent on your development server can control the Mac or Linux desktop you connected from.",
    support: "Use the same skill in Claude Code, Codex and Antigravity across macOS, Windows and Linux.",
    install: "Installation",
    start: "Start a new chat after installation. Your agent will guide you through permissions on first use.",
    os: "Supports macOS, Windows and Linux (KDE Plasma on Wayland or X11). Check the setup guide for your system.",
    benefits: "Benefits",
    custom: "Edit or remove default masking rules and add your own for details such as customer IDs or project names.",
    cautions: "Before you start",
    watch: "Only use desk when you can watch the agent and press ESC to stop it immediately.",
    limits: "OCR can misread text, and some details may fall outside your rules. Hide anything you cannot share with the AI before you start."
  },
  'zh-CN': {
    title: "注重隐私保护的 AI 桌面控制技能",
    intro: "AI 助手直接读取你的屏幕，用鼠标和键盘完成任务。",
    why: "开发初衷",
    story: "开发 desk 是为了在自动执行任务的同时，降低开发时屏幕上的 API 密钥或密码被发送到 AI 服务器的风险。",
    direct: "手动安装",
    action: "/desk 在设置中开启通知",
    local: "因此，desk 先在本机通过 OCR 读取屏幕，遮盖识别出的敏感信息，再把处理后的结果发送到 AI 服务器。",
    how: "使用示例",
    auto: "需要操作屏幕时，助手可以自动选择 desk。要明确指定，可以说“用 desk”。",
    battery: "“查一下这台笔记本的型号和电池零件编号，在 AliExpress 上找到匹配的电池。下单前先跟我确认。”",
    review: "“在 App Store Connect 查看审核被拒的原因，修改代码并重新构建应用。等我确认后再提交审核。”",
    bug: "“在应用中复现 GitHub Issue 里描述的问题，修复后按相同的步骤再测试一次。”",
    design: "“用 desk 并排打开 Figma 设计稿和正在开发的网站，找出并修正字号和间距的差异。”",
    receipts: "“下载本月支付的各项订阅服务的收据，按服务分别存入文件夹。”",
    reviewLog: "可查看过去 24 小时内 AI 助手发出的请求、desk 返回的文字以及 OCR 结果的用途。",
    safety: "我特意将操作范围限制在屏幕上看得见的内容。如果出现意料之外的操作，随时按 ESC 即可停止。",
    ssh: "配置 SSH 中继后，开发服务器上的助手可以操作你用来连接服务器的 Mac 或 Linux 电脑。",
    support: "在 Claude Code、Codex 和 Antigravity 中使用同一技能控制 macOS、Windows 和 Linux。",
    install: "安装",
    start: "安装后请在新对话中提出请求。首次使用时，助手会引导你授予所需权限。",
    os: "支持 macOS、Windows 和 Linux（KDE Plasma Wayland 或 X11）。请查看对应系统的准备步骤。",
    benefits: "优势",
    custom: "可以修改或删除默认遮盖规则，也可以添加客户编号、项目名称等自定义规则。",
    cautions: "注意事项",
    watch: "请仅在能随时观察操作并按 ESC 立即停止时使用 desk。",
    limits: "OCR 可能误读文字，规则也可能漏掉敏感信息。开始前请先隐藏不能与 AI 分享的内容。"
  },
  ja: {
    title: "プライバシーを重視した AI デスクトップ操作スキル",
    intro: "AI エージェントがパソコンの画面を読み取り、マウスとキーボードを操作して作業します。",
    why: "開発のきっかけ",
    story: "作業を自動化しながら、開発中に画面に表示される API キーやパスワードが AI サーバーに送られるリスクを減らすために作りました。",
    direct: "手動インストール",
    action: "/desk 設定で通知をオンにして",
    local: "そこで desk は、まず手元のパソコンで OCR を使って画面を読み取り、検出した機密情報を隠してから AI サーバーに送る仕組みにしました。",
    how: "使用例",
    auto: "画面操作が必要なときは、エージェントが desk を自動で選べます。指定したいときは「desk で」と添えてください。",
    battery: "「このノートパソコンの型番とバッテリーの部品番号を調べて、AliExpress で適合するバッテリーを探して。注文する前に確認してね」",
    review: "「App Store Connect で審査に通らなかった理由を調べて、コードを修正して再ビルドして。私が確認したら再審査に出して」",
    bug: "「GitHub の Issue にある不具合を実際のアプリで再現して、修正したら同じ手順でテストして」",
    design: "「desk で Figma のデザインと開発中のサイトを並べて開き、文字の大きさや余白の違いを見つけて直して」",
    receipts: "「今月支払ったサブスクリプションの領収書をダウンロードして、サービスごとにフォルダに分けて」",
    reviewLog: "過去24時間のエージェントからの依頼、desk が返したテキスト、OCR の用途を確認できます。",
    safety: "操作の対象は画面に見えているものに限定しました。意図しない動作があれば、いつでも ESC キーで停止できます。",
    ssh: "SSH 中継を設定すると、開発サーバーのエージェントから接続元の Mac や Linux PC を操作できます。",
    support: "Claude Code、Codex、Antigravity で同じスキルを使って macOS、Windows、Linux を操作できます。",
    install: "インストール",
    start: "インストール後、新しいチャットで依頼してください。初回は必要な権限を案内します。",
    os: "macOS、Windows、Linux（KDE Plasma Wayland または X11）に対応しています。各 OS の準備手順をご確認ください。",
    benefits: "特長",
    custom: "標準のマスキングルールを編集・削除し、顧客番号やプロジェクト名などを追加できます。",
    cautions: "注意事項",
    watch: "操作を見守り、必要なときに ESC ですぐに停止できる状況でのみ使用してください。",
    limits: "OCR の誤認識やルールの対象外の情報が原因で、機密情報がそのまま AI に送信されることがあります。共有できない情報は事前に画面から隠してください。"
  },
  es: {
    title: "Control de escritorio para agentes de IA con prioridad en la privacidad",
    intro: "Tu agente de IA lee la pantalla y usa el ratón y el teclado para realizar tareas en tu equipo.",
    why: "Por qué creé desk",
    story: "Creé desk para automatizar tareas y reducir el riesgo de enviar a un servidor de IA las claves de API o contraseñas visibles en pantalla durante el desarrollo.",
    direct: "Instalación manual",
    action: "/desk Activa las notificaciones en Ajustes",
    local: "Por eso diseñé desk para que primero lea la pantalla con OCR en tu equipo y oculte los datos sensibles que detecte antes de enviar el resultado al servidor de IA.",
    how: "Ejemplos de uso",
    auto: "El agente puede elegir desk automáticamente cuando necesite interactuar con la pantalla. Para pedirlo expresamente, di «Usa desk».",
    battery: "«Comprueba el modelo de este portátil y la referencia de la batería. Busca una compatible en AliExpress y consúltame antes de hacer el pedido».",
    review: "«Revisa el motivo del rechazo en App Store Connect, corrige el código y vuelve a compilar la app. Cuando te dé el visto bueno, envíala de nuevo a revisión».",
    bug: "«Reproduce en la app el fallo descrito en GitHub, corrígelo y repite los mismos pasos para comprobar que se ha resuelto».",
    design: "«Usa desk para abrir el diseño de Figma junto a la web que estoy desarrollando. Detecta y corrige las diferencias de tamaño de letra y espaciado».",
    receipts: "«Descarga los recibos de las suscripciones que he pagado este mes y organízalos en carpetas por servicio».",
    reviewLog: "Consulta las solicitudes del agente, el texto devuelto por desk y el uso del OCR durante las últimas 24 horas.",
    safety: "Limité las acciones de desk a lo que se ve en pantalla. Si hace algo inesperado, pulsa ESC en cualquier momento para detenerlo.",
    ssh: "Si configuras la conexión por SSH con desk, el agente del servidor de desarrollo puede controlar el Mac o el equipo Linux desde el que te conectas.",
    support: "Usa la misma herramienta en Claude Code, Codex y Antigravity para controlar macOS, Windows y Linux.",
    install: "Instalación",
    start: "Abre un chat nuevo tras la instalación. La primera vez, el agente te guiará con los permisos.",
    os: "Compatible con macOS, Windows y Linux (KDE Plasma en Wayland o X11). Consulta los requisitos de tu sistema.",
    benefits: "Ventajas",
    custom: "Puedes editar o eliminar las reglas predeterminadas y añadir otras para ocultar números de cliente o nombres de proyectos.",
    cautions: "Precauciones",
    watch: "Usa desk solo cuando puedas supervisar las acciones y detenerlas de inmediato con ESC.",
    limits: "El OCR puede leer mal el texto y las reglas pueden pasar por alto datos sensibles. Antes de empezar, oculta lo que no quieras compartir con la IA."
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

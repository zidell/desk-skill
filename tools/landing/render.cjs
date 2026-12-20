// Requires Playwright Chromium and ffmpeg. Run from the repository root.
const {chromium} = require('playwright');
const {spawn} = require('node:child_process');
const {once} = require('node:events');
const {pathToFileURL} = require('node:url');

(async () => {
  const browser = await chromium.launch();
  try {
    const page = await browser.newPage({viewport:{width:1440,height:900}});
    await page.goto(pathToFileURL(__dirname+'/demo.html').href);
    const fps = 30;
    const [introFrames,totalFrames] = await page.evaluate(fps=>[introSeconds*fps,duration*fps],fps);
    const encoder = spawn('ffmpeg', ['-loglevel','error','-y','-f','image2pipe','-framerate',String(fps),'-i','-',
      '-c:v','libx264','-crf','16','-pix_fmt','yuv420p','-movflags','+faststart','site/desk.mp4'],{stdio:['pipe','ignore','inherit']});
    const exit = once(encoder,'close');
    for(let frame=0;frame<totalFrames;frame++) {
      await page.evaluate(t=>render(t),frame/fps);
      const png=await page.screenshot();
      if(frame===introFrames+47) require('node:fs').writeFileSync('site/preview.png',png);
      if(!encoder.stdin.write(png)) await once(encoder.stdin,'drain');
    }
    encoder.stdin.end();
    if((await exit)[0]!==0) throw Error('Video encoding failed');
    const gif = spawn('ffmpeg', ['-loglevel','error','-y','-i','site/desk.mp4','-filter_complex',
      'fps=12,scale=800:-1:flags=lanczos,split[a][b];[a]palettegen[p];[b][p]paletteuse=dither=bayer:diff_mode=rectangle',
      '-loop','0','assets/demo.gif'],{stdio:'inherit'});
    if((await once(gif,'close'))[0]!==0) throw Error('GIF encoding failed');
  } finally { await browser.close(); }
})();

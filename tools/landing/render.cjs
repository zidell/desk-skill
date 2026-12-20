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
    const encoder = spawn('ffmpeg', ['-loglevel','error','-y','-f','image2pipe','-framerate',String(fps),'-i','-',
      '-c:v','libx264','-crf','16','-pix_fmt','yuv420p','-movflags','+faststart','site/desk.mp4'],{stdio:['pipe','ignore','inherit']});
    const exit = once(encoder,'close');
    for(let frame=0;frame<18*fps;frame++) {
      await page.evaluate(t=>render(t),frame/fps);
      const png=await page.screenshot();
      if(frame===47) require('node:fs').writeFileSync('site/preview.png',png);
      if(!encoder.stdin.write(png)) await once(encoder.stdin,'drain');
    }
    encoder.stdin.end();
    if((await exit)[0]!==0) throw Error('Video encoding failed');
  } finally { await browser.close(); }
})();

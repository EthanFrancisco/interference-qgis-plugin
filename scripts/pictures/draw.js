// Draws every figure of pictures.html to a PNG: node draw.js pictures.html SCREENSHOTS OUT
const { chromium } = require('playwright'), fs = require('fs'), path = require('path');
(async () => {
  const [page_, shots, out] = process.argv.slice(2).map(p => path.resolve(p));
  const icon = path.resolve(__dirname, '../../interference_toolkit/icon.svg');
  const work = path.join(shots, 'pictures.html');          // beside the screenshots, so their names are short
  fs.writeFileSync(work, fs.readFileSync(page_, 'utf8').replace('ICON', 'data:image/svg+xml;base64,' + fs.readFileSync(icon).toString('base64')));
  const browser = await chromium.launch(), page = await browser.newPage({ viewport: { width: 920, height: 900 }, deviceScaleFactor: 2 });
  page.on('pageerror', e => { console.error(e); process.exitCode = 1 });
  await page.goto('file://' + work);
  const wrong = await page.evaluate(async () => { await document.fonts.ready; return lay() });
  if (wrong.length) { console.error('Not found, so change pictures.html:\n  ' + wrong.join('\n  ')); process.exitCode = 1 }
  for (const f of await page.$$('figure')) await f.screenshot({ path: path.join(out, await f.getAttribute('id') + '.png'), omitBackground: true });
  await browser.close();
})();

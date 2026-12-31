// Draws every figure of pictures.html, light and dark, and each moment of the moving ones:
// node draw.js pictures.html SCREENSHOTS OUT
const { chromium } = require('playwright'), fs = require('fs'), path = require('path');
(async () => {
  const [page_, shots, out] = process.argv.slice(2).map(p => path.resolve(p));
  const icon = path.resolve(__dirname, '../../interference_toolkit/icon.svg');
  const html = fs.readFileSync(page_, 'utf8').replace('ICON', 'data:image/svg+xml;base64,' + fs.readFileSync(icon).toString('base64'));
  const browser = await chromium.launch();
  await Promise.all(['light', 'dark'].map(async theme => {
    const here = path.join(shots, theme), end = theme === 'dark' ? '-dark' : '';
    fs.writeFileSync(path.join(here, 'pictures.html'), html);          // beside the screenshots, so their names are short
    const page = await browser.newPage({ viewport: { width: 920, height: 900 }, deviceScaleFactor: 2 });
    page.on('pageerror', e => { console.error(e); process.exitCode = 1 });
    await page.goto('file://' + path.join(here, 'pictures.html'));
    await page.addScriptTag({ path: path.join(here, 'places.js') });
    const wrong = await page.evaluate(async t => { document.body.className = t; await document.fonts.ready; return lay() }, theme);
    if (wrong.length) { console.error(theme + ', not found, so change pictures.html:\n  ' + wrong.join('\n  ')); process.exitCode = 1 }
    const moving = {};
    for (const f of await page.$$('figure')) {
      const id = await f.getAttribute('id'), kind = await f.getAttribute('moves');
      if (id.startsWith('fix-') && theme === 'dark') continue;          // one for both
      if (!kind) { await f.screenshot({ path: path.join(out, id + end + '.png'), omitBackground: true }); continue }
      const count = await f.evaluate((e, kind) => { const [n, draw] = moves[kind](e); e.draw = draw; return n }, kind);
      moving[id] = [];
      for (let t = 0; t < count; t++) {
        const wait = await f.evaluate(async (e, t) => { const w = e.draw(t); await Promise.all([...e.querySelectorAll('img')].map(i => i.decode())); return w }, t);
        const name = `move-${id}-${String(t).padStart(3, '0')}.png`;
        await f.screenshot({ path: path.join(here, name), omitBackground: true });
        moving[id].push([name, wait]);
      }
    }
    fs.writeFileSync(path.join(here, 'moving.json'), JSON.stringify(moving));
    await page.close();
  }));
  await browser.close();
})();

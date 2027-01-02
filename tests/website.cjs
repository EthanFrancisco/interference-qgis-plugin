// The website in a real browser: node tests/website.cjs FOLDER [chromium|firefox|webkit]
// FOLDER is what scripts/web/make.py made (FOLDER/site). Every page is opened on a phone, a tablet and a desktop, light and dark,
// scrolled to its end, and each button is pressed once. Needs the npm package playwright and its browsers.
const fs = require("fs"), http = require("http"), path = require("path"), playwright = require("playwright");
const root = path.join(path.resolve(process.argv[2]), "site"), name = process.argv[3] || "chromium", BASE = "/interference-qgis-plugin/";
const types = { html: "text/html; charset=utf-8", css: "text/css", js: "text/javascript", svg: "image/svg+xml", png: "image/png", gif: "image/gif", woff2: "font/woff2", mp3: "audio/mpeg", mp4: "video/mp4", json: "application/json" };
let good = 0, bad = 0;
const ok = (what, fine, more) => { fine ? good++ : (bad++, console.log("FAIL " + what, more === undefined ? "" : JSON.stringify(more).slice(0, 600))); };

const server = http.createServer((ask, answer) => {             // like GitHub: the site is in a folder, and only what exists is there
  const file = decodeURIComponent(new URL(ask.url, "http://x").pathname);
  const real = file.startsWith(BASE) ? path.join(root, file.slice(BASE.length) || "index.html") : "";
  if (!real || !real.startsWith(root) || !fs.existsSync(real) || fs.statSync(real).isDirectory()) { answer.writeHead(404); return answer.end("none"); }
  answer.writeHead(200, { "Content-Type": types[path.extname(real).slice(1)] || "application/octet-stream" });
  fs.createReadStream(real).pipe(answer);
});

const SIZES = [
  { name: "small phone", viewport: { width: 360, height: 640 }, touch: true, mobile: true, scale: 3 },
  { name: "phone", viewport: { width: 393, height: 852 }, touch: true, mobile: true, scale: 3, dark: true },
  { name: "phone on its side", viewport: { width: 852, height: 393 }, touch: true, mobile: true, scale: 2 },
  { name: "tablet", viewport: { width: 820, height: 1180 }, touch: true, mobile: true, scale: 2, still: true },
  { name: "laptop", viewport: { width: 1366, height: 768 }, dark: true },
  { name: "large screen", viewport: { width: 2560, height: 1440 } },
];

(async () => {
  await new Promise(go => server.listen(0, "127.0.0.1", go));
  const site = `http://127.0.0.1:${server.address().port}${BASE}`, every = fs.readdirSync(root).filter(f => f.endsWith(".html")).sort();
  const moved = every.filter(f => /http-equiv="refresh"/.test(fs.readFileSync(path.join(root, f), "utf8"))), pages = every.filter(f => !moved.includes(f));
  const browser = await playwright[name].launch();
  console.log(name, browser.version(), pages.length, "pages");
  const places = {}, links = new Set(), outside = new Set();
  for (const size of SIZES) {
    const context = await browser.newContext({ viewport: size.viewport, hasTouch: !!size.touch, deviceScaleFactor: size.scale || 1, colorScheme: size.dark ? "dark" : "light",
      reducedMotion: size.still ? "reduce" : "no-preference", ...(size.mobile && name !== "firefox" ? { isMobile: true } : {}) });
    await context.route(u => !u.href.startsWith(`http://127.0.0.1`), r => r.abort());      // other websites are not part of this
    for (const file of pages) {
      const here = `${file} on a ${size.name}`, page = await context.newPage(), wrong = [];
      let bytes = 0;
      page.on("pageerror", e => wrong.push("error: " + e.message));
      page.on("console", m => m.type() === "error" && !/ERR_FAILED|net::|NetworkError|Cross-Origin|access control/i.test(m.text()) && wrong.push("console: " + m.text()));
      page.on("dialog", d => d.dismiss().catch(() => {}));
      page.on("response", async r => { if (r.url().startsWith(site)) { if (r.status() >= 400) wrong.push(r.status() + " " + r.url().slice(site.length)); bytes += (await r.body().catch(() => "")).length; } });
      const began = Date.now();
      await page.goto(site + file, { waitUntil: "load", timeout: 30000 });
      const took = Date.now() - began;
      ok(`${here}: there within 5 s`, took < 5000, took);
      await page.waitForTimeout(400);
      const gate = page.locator("#enter");                       // the first page waits for a click
      if (await gate.count() && await gate.isVisible()) { size.touch ? await gate.tap({ timeout: 15000 }) : await gate.click({ timeout: 15000 }); await page.waitForTimeout(900); }
      // to the end and back, in steps like a person
      await page.evaluate(async () => {
        const step = Math.max(200, innerHeight * .8);
        for (let y = 0, n = 0; y < document.documentElement.scrollHeight && n < 60; y += step, n++) { scrollTo(0, y); await new Promise(r => setTimeout(r, 50)); }
      });
      const wide = await page.evaluate(() => ({ page: document.documentElement.scrollWidth, screen: innerWidth,
        who: [...document.querySelectorAll("body *")].filter(e => e.getBoundingClientRect().right > innerWidth + 2 && getComputedStyle(e).position !== "fixed").slice(0, 4).map(e => e.tagName + "." + e.className) }));
      ok(`${here}: no scrolling sideways`, wide.page <= wide.screen + 1, wide);
      await page.evaluate(() => scrollTo(0, 0));
      await page.waitForTimeout(150);
      const seen = await page.evaluate(() => ({
        ids: [...document.querySelectorAll("[id]")].map(e => e.id), links: [...document.querySelectorAll("a[href]")].map(a => a.href), h1: document.querySelectorAll("h1").length,
        title: document.title, lang: document.documentElement.lang, unnamed: [...document.querySelectorAll("button, a[href], input, select")].filter(e => e.getClientRects().length
          && !(e.textContent.trim() || e.getAttribute("aria-label") || e.title || e.querySelector("img[alt], svg[aria-label], title") || e.labels?.length)).map(e => e.outerHTML.slice(0, 90)),
        noalt: [...document.querySelectorAll("img:not([alt])")].map(e => e.src), broken: [...document.images].filter(i => i.complete && !i.naturalWidth && i.src.startsWith("http://127")).map(i => i.src),
        small: [...document.querySelectorAll("button, nav a, a.button, select, input")].filter(e => { const b = e.getBoundingClientRect(), s = getComputedStyle(e); return b.width && b.height && s.visibility === "visible" && s.opacity > 0 && !e.closest("[aria-hidden=true]") && (b.width < 24 || b.height < 24); }).map(e => [e.outerHTML.slice(0, 70), Math.round(e.getBoundingClientRect().width), Math.round(e.getBoundingClientRect().height)]) }));
      places[file] = new Set([...(places[file] || []), ...seen.ids]);
      seen.links.forEach(l => l.startsWith(site) ? links.add(l.slice(site.length)) : l.startsWith("http") && outside.add(l));
      ok(`${here}: title, language and a heading`, seen.title && seen.lang && seen.h1, seen.title);
      ok(`${here}: every button and link has a name`, !seen.unnamed.length, seen.unnamed);
      ok(`${here}: every picture has words and is there`, !seen.noalt.length && !seen.broken.length, [seen.noalt, seen.broken]);
      if (size.touch) ok(`${here}: buttons are large enough for a finger`, !seen.small.length, seen.small);
      // each button once
      const count = Math.min(await page.locator("button").count(), 40);
      for (let n = 0; n < count; n++) {
        const b = page.locator("button").nth(n);
        if (await b.isVisible().catch(() => false) && await b.isEnabled().catch(() => false)) { await b.click({ timeout: 2000, force: true, noWaitAfter: true }).catch(() => {}); await page.waitForTimeout(60); }
      }
      await page.waitForTimeout(200);
      ok(`${here}: no errors`, !wrong.length, wrong);
      ok(`${here}: not more than 4 MB`, bytes < 4e6, bytes);
      if (size.name === "phone") console.log(`LOG ${file}: ${took} ms, ${Math.round(bytes / 1000)} kB`);
      await page.close();
    }
    await context.close();
  }
  const scripts = fs.readdirSync(root).filter(f => f.endsWith(".js")).map(f => fs.readFileSync(path.join(root, f), "utf8")).join("\n");    // some places are made by these
  for (const link of links) {
    const [file, id] = link.split("#"), page = file || "index.html";
    ok(`link to ${link}`, fs.existsSync(path.join(root, page)) && (!id || !places[page] || places[page].has(decodeURIComponent(id)) || scripts.includes(id)));
  }
  for (const file of moved) { const to = fs.readFileSync(path.join(root, file), "utf8").match(/url=([^"]+)/); ok(`${file} says where it went`, to && to[1].startsWith("https://")); if (to) outside.add(to[1]); }
  // without JavaScript there is still something to read
  const plain = await browser.newContext({ javaScriptEnabled: false });
  for (const file of pages) { const p = await plain.newPage(); await p.goto(site + file); ok(`${file} can be read without JavaScript`, (await p.locator("body").innerText()).trim().length > 200); await p.close(); }
  await browser.close();
  server.close();
  fs.writeFileSync("outside.txt", [...outside].map(u => u.split("#")[0]).sort().filter((u, i, all) => all.indexOf(u) === i).join("\n") + "\n");
  console.log(`${bad ? "FAIL" : "PASS"} website in ${name}: ${good} checks passed, ${bad} problems, ${outside.size} links to other websites`);
  process.exit(bad ? 1 : 0);
})().catch(e => { console.log("FAIL the test stopped:", e.stack); process.exit(1); });

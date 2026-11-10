// Renders intro.html into an MP4: seek(t) for every frame → JPEG screenshot → ffmpeg, plus a synth pad soundtrack.
//
//   PYTHONPATH=src python -m rags2riches.site --out site      # the website, for the screenshots in scene 8
//   cd video/promo && npm i playwright-core@1.48.2
//   node render.js --site ../../site --out ../out/rags2riches-intro.mp4 [--chrome /usr/bin/google-chrome] [--fps 30]
//   node render.js --stills 3,12,30 ...   # check single frames first
//
// Needs ffmpeg on PATH and a local Chrome (playwright-core does not download browsers).

const http = require("http");
const fs = require("fs");
const path = require("path");
const { spawn, spawnSync } = require("child_process");
const { chromium } = require("playwright-core");

const arg = (k, d) => { const i = process.argv.indexOf("--" + k); return i > 0 ? process.argv[i + 1] : d; };
const SITE = path.resolve(arg("site", "../../site"));
const OUT = path.resolve(arg("out", "../out/rags2riches-intro.mp4"));
const CHROME = arg("chrome", "/usr/bin/google-chrome");
const FPS = Number(arg("fps", 30));
const HERE = __dirname;
const ASSETS = path.join(path.dirname(OUT), "promo-assets");

const TYPES = { ".html": "text/html; charset=utf-8", ".json": "application/json", ".png": "image/png", ".js": "text/javascript" };
function serve() {
  const roots = [["/site/", SITE], ["/assets/", ASSETS], ["/", HERE]];
  const srv = http.createServer((req, res) => {
    const url = decodeURIComponent(req.url.split("?")[0].split("#")[0]);
    const [prefix, root] = roots.find(([p]) => url.startsWith(p));
    let file = path.join(root, url.slice(prefix.length) || "index.html");
    if (!file.startsWith(root)) { res.writeHead(403); return res.end(); }
    if (fs.existsSync(file) && fs.statSync(file).isDirectory()) file = path.join(file, "index.html");
    fs.readFile(file, (err, buf) => {
      if (err) { res.writeHead(404); return res.end(); }
      res.writeHead(200, { "content-type": TYPES[path.extname(file)] || "application/octet-stream" });
      res.end(buf);
    });
  });
  return new Promise((ok) => srv.listen(0, "127.0.0.1", () => ok(srv)));
}

async function siteShots(browser, base) {
  fs.mkdirSync(ASSETS, { recursive: true });
  const page = await browser.newPage({ viewport: { width: 1280, height: 860 }, deviceScaleFactor: 1, colorScheme: "light" });
  await page.goto(`${base}/site/#2026-10-16`);
  await page.waitForSelector(".case");
  await page.waitForTimeout(2500);
  await page.screenshot({ path: path.join(ASSETS, "site.png"), fullPage: true });
  await page.locator(".case", { hasText: "MU" }).first().click();
  await page.waitForTimeout(800);
  await page.screenshot({ path: path.join(ASSETS, "trial.png") });
  await page.close();
}

function music(seconds, file) {
  // Am – F – C – G, four seconds each, soft envelope per chord, a little echo.
  const pick = (a, b, c, d) => `if(eq(ld(0),0),${a},if(eq(ld(0),1),${b},if(eq(ld(0),2),${c},${d})))`;
  const expr = [
    "st(0,floor(mod(t,16)/4))",
    `st(1,${pick(220, 174.61, 261.63, 196)})`,
    `st(2,${pick(261.63, 220, 329.63, 246.94)})`,
    `st(3,${pick(329.63, 261.63, 392, 293.66)})`,
    "st(4,min(1,mod(t,4)/0.7)*min(1,(4-mod(t,4))/0.9))",
    "ld(4)*(0.055*sin(2*PI*ld(1)*t)+0.045*sin(2*PI*ld(2)*t)+0.04*sin(2*PI*ld(3)*t)+0.07*sin(PI*ld(1)*t)" +
      "+0.02*sin(2*PI*ld(1)*2*t)*(0.5+0.5*sin(2*PI*4*t)))",
  ].join(";");
  const r = spawnSync("ffmpeg", ["-y", "-loglevel", "error", "-f", "lavfi", "-i", `aevalsrc='${expr}':s=44100:d=${seconds}`,
    "-af", `lowpass=f=2400,aecho=0.8:0.6:90:0.25,afade=t=in:d=2,afade=t=out:st=${seconds - 3}:d=3,volume=1.4`, file]);
  if (r.status !== 0) throw new Error("music: " + r.stderr);
}

(async () => {
  const srv = await serve();
  const base = `http://127.0.0.1:${srv.address().port}`;
  const browser = await chromium.launch({ executablePath: CHROME, args: ["--no-sandbox", "--force-color-profile=srgb"] });
  await siteShots(browser, base);

  const page = await browser.newPage({ viewport: { width: 1920, height: 1080 }, deviceScaleFactor: 1 });
  await page.goto(`${base}/intro.html`);
  const duration = await page.evaluate(() => window.DURATION);
  // Visit every scene once so the web fonts for all of its glyphs are fetched before capture.
  for (let t = 0; t < duration; t += 2) await page.evaluate((x) => window.seek(x), t);
  await page.evaluate(() => document.fonts.ready);
  await page.waitForTimeout(2500);

  fs.mkdirSync(path.dirname(OUT), { recursive: true });
  const stills = arg("stills");   // e.g. --stills 3,12,30: PNG frames next to OUT instead of a video
  if (stills) {
    for (const t of stills.split(",").map(Number)) {
      await page.evaluate((x) => window.seek(x), t);
      await page.screenshot({ path: OUT.replace(/\.mp4$/, "") + `-t${t}.png` });
    }
    await browser.close(); srv.close(); return;
  }
  const wav = path.join(ASSETS, "music.wav");
  music(duration, wav);
  const ff = spawn("ffmpeg", ["-y", "-loglevel", "error", "-f", "image2pipe", "-framerate", String(FPS), "-c:v", "mjpeg", "-i", "-",
    "-i", wav, "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k",
    "-shortest", "-movflags", "+faststart", OUT], { stdio: ["pipe", "inherit", "inherit"] });
  const frames = Math.round(duration * FPS);
  const t0 = Date.now();
  for (let f = 0; f < frames; f++) {
    await page.evaluate((x) => window.seek(x), f / FPS);
    const jpg = await page.screenshot({ type: "jpeg", quality: 92 });
    if (!ff.stdin.write(jpg)) await new Promise((ok) => ff.stdin.once("drain", ok));
    if (f % (FPS * 5) === 0) console.log(`frame ${f}/${frames} (${((Date.now() - t0) / 1000).toFixed(0)}s)`);
  }
  ff.stdin.end();
  await new Promise((ok, bad) => ff.on("close", (c) => (c === 0 ? ok() : bad(new Error("ffmpeg exit " + c)))));
  await browser.close();
  srv.close();
  console.log("wrote", OUT);
})().catch((e) => { console.error(e); process.exit(1); });

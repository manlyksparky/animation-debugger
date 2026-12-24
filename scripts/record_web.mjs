#!/usr/bin/env node
// Record a web interaction with its real frame timestamps. Needs Node 22+, Chrome/Chromium/Edge, ffmpeg.
//
//   node record_web.mjs URL -o out.mp4 [--size 1280x800] [--rate 0.2] [steps...]
//
// Steps run in the order given:
//   --click SEL   --hover SEL   --key Enter   --eval "JS"   --wait MS
// --rate slows CSS and Web Animations only, not JS-driven motion.
// Chrome is found automatically; set CHROME_PATH to override.
import { spawn, spawnSync } from "node:child_process";
import { existsSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";

const die = (m) => { console.error("error: " + m); process.exit(1); };
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const argv = process.argv.slice(2);
const opt = { size: "1280x800", rate: "1" }, steps = [];
let url;
for (let i = 0; i < argv.length; i++) {
  const a = argv[i], next = () => argv[++i] ?? die(a + " needs a value");
  if (a === "-o" || a === "--out") opt.out = next();
  else if (a === "--size" || a === "--rate") opt[a.slice(2)] = next();
  else if (["--click", "--hover", "--key", "--eval", "--wait"].includes(a)) steps.push([a.slice(2), next()]);
  else if (a.startsWith("-")) die("unknown option " + a);
  else url = a;
}
if (!url || !opt.out) die("usage: record_web.mjs URL -o out.mp4 [--size WxH] [--rate N] [steps]");
if (typeof WebSocket === "undefined") die("Node 22 or newer is required");
const [width, height] = opt.size.split("x").map(Number);
if (!width || !height) die("--size is WxH");

const chrome = [
  process.env.CHROME_PATH,
  "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
  "/Applications/Chromium.app/Contents/MacOS/Chromium",
  "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
  "/usr/bin/google-chrome", "/usr/bin/chromium", "/usr/bin/chromium-browser",
  "C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe",
].find((p) => p && existsSync(p));
if (!chrome) die("no Chrome found; set CHROME_PATH");

const dir = mkdtempSync(join(tmpdir(), "record-web-"));
const proc = spawn(chrome, ["--headless=new", "--remote-debugging-port=0", "--user-data-dir=" + join(dir, "profile"),
  "--no-first-run", "--no-default-browser-check", "--hide-scrollbars", "about:blank"], { stdio: ["ignore", "ignore", "pipe"] });
const cleanup = () => { proc.kill("SIGKILL"); try { rmSync(dir, { recursive: true, force: true, maxRetries: 5, retryDelay: 100 }); } catch {} };
process.on("exit", cleanup);
process.on("SIGINT", () => process.exit(130));

const port = await new Promise((ok, no) => {
  let s = "";
  proc.stderr.on("data", (d) => { s += d; const m = s.match(/ws:\/\/[^:]+:(\d+)\//); if (m) ok(m[1]); });
  proc.on("exit", () => no(new Error("Chrome exited: " + s.slice(-400))));
  setTimeout(() => no(new Error("Chrome did not start in 15 s")), 15000);
}).catch((e) => die(e.message));

const target = (await (await fetch(`http://127.0.0.1:${port}/json`)).json()).find((t) => t.type === "page");
const ws = new WebSocket(target.webSocketDebuggerUrl);
await new Promise((ok) => (ws.onopen = ok));
let id = 0;
const pending = new Map(), handlers = {};
ws.onmessage = ({ data }) => {
  const m = JSON.parse(data);
  if (m.id) { const p = pending.get(m.id); pending.delete(m.id); m.error ? p.no(new Error(m.error.message)) : p.ok(m.result); }
  else handlers[m.method]?.(m.params);
};
const cdp = (method, params = {}) => new Promise((ok, no) => { pending.set(++id, { ok, no }); ws.send(JSON.stringify({ id, method, params })); });
const js = async (expression) => {
  const r = await cdp("Runtime.evaluate", { expression, awaitPromise: true, returnByValue: true });
  if (r.exceptionDetails) throw new Error(r.exceptionDetails.exception?.description ?? r.exceptionDetails.text);
  return r.result.value;
};

try {
  await cdp("Page.enable");
  await cdp("Emulation.setDeviceMetricsOverride", { width, height, deviceScaleFactor: 1, mobile: false });
  const loaded = new Promise((ok) => (handlers["Page.loadEventFired"] = ok));
  const nav = await cdp("Page.navigate", { url });
  if (nav.errorText) throw new Error(`${url}: ${nav.errorText}`);
  await Promise.race([loaded, sleep(15000).then(() => { throw new Error("page did not load in 15 s"); })]);
  await js("document.fonts.ready.then(() => true)");
  await sleep(300);
  if (Number(opt.rate) !== 1) {
    await cdp("Animation.enable");
    await cdp("Animation.setPlaybackRate", { playbackRate: Number(opt.rate) });
  }

  const shots = [];
  handlers["Page.screencastFrame"] = (p) => {
    cdp("Page.screencastFrameAck", { sessionId: p.sessionId }).catch(() => {});
    shots.push({ t: p.metadata.timestamp, data: p.data });
  };
  await cdp("Page.startScreencast", { format: "jpeg", quality: 92, everyNthFrame: 1 });
  await sleep(300);

  const log = [];
  for (const [kind, v] of steps) {
    const at = Date.now() / 1000;
    if (kind === "wait") { await sleep(Number(v)); continue; }
    if (kind === "eval") await js(v);
    if (kind === "key") {
      const code = { Enter: 13, Escape: 27, Tab: 9, " ": 32 }[v];
      const k = { key: v, code: v === " " ? "Space" : v, windowsVirtualKeyCode: code, text: v === "Enter" ? "\r" : v.length === 1 ? v : undefined };
      await cdp("Input.dispatchKeyEvent", { type: "keyDown", ...k });
      await cdp("Input.dispatchKeyEvent", { type: "keyUp", ...k, text: undefined });
    }
    if (kind === "click" || kind === "hover") {
      const pt = await js(`(() => { const e = document.querySelector(${JSON.stringify(v)}); if (!e) return null;
        e.scrollIntoView({ block: "nearest", behavior: "instant" }); const r = e.getBoundingClientRect();
        return { x: r.x + r.width / 2, y: r.y + r.height / 2 }; })()`);
      if (!pt) throw new Error("no element matches " + v);
      await cdp("Input.dispatchMouseEvent", { type: "mouseMoved", ...pt });
      if (kind === "click") {
        await cdp("Input.dispatchMouseEvent", { type: "mousePressed", ...pt, button: "left", clickCount: 1 });
        await cdp("Input.dispatchMouseEvent", { type: "mouseReleased", ...pt, button: "left", clickCount: 1 });
      }
    }
    log.push([at, `${kind} ${v}`]);
  }
  await sleep(500);
  await cdp("Page.stopScreencast");
  if (shots.length < 2) throw new Error("nothing on the page changed, so there is nothing to record");

  const t0 = shots[0].t;
  shots.forEach((s, i) => writeFileSync(join(dir, `f${i}.jpg`), Buffer.from(s.data, "base64")));
  writeFileSync(join(dir, "list.txt"), "ffconcat version 1.0\n" + shots.map((s, i) =>
    `file f${i}.jpg\noption framerate 1000\nduration ${Math.max(0.001, (shots[i + 1]?.t ?? s.t + 0.1) - s.t).toFixed(6)}\n`).join(""));
  const ff = spawnSync("ffmpeg", ["-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", join(dir, "list.txt"), "-fps_mode", "passthrough",
    "-vf", "scale=trunc(iw/2)*2:trunc(ih/2)*2", "-c:v", "libx264", "-crf", "12", "-pix_fmt", "yuv420p",
    "-enc_time_base", "1:1000", "-video_track_timescale", "1000", opt.out], { encoding: "utf8" });
  if (ff.error) throw new Error("ffmpeg not found");
  if (ff.status) throw new Error("ffmpeg: " + ff.stderr);
  console.log(`${opt.out}: ${shots.length} frames, ${(shots.at(-1).t - t0).toFixed(3)} s`);
  for (const [t, s] of log) console.log(`  ${(t - t0).toFixed(3)} s  ${s}`);
  process.exit(0);
} catch (e) { die(e.message); }

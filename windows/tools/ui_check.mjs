// Headless Chrome CDP smoke test for the YOGO web console.
// Usage: node ui_check.mjs <url> <outDir>
import { spawn } from "node:child_process";
import fs from "node:fs";
import path from "node:path";

const url = process.argv[2] || "http://127.0.0.1:17575/";
const outDir = process.argv[3] || ".";
fs.mkdirSync(outDir, { recursive: true });
const chrome = "C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe";
const port = 9333;
const userData = path.join(outDir, "chrome-profile");
fs.rmSync(userData, { recursive: true, force: true });
const proc = spawn(chrome, [
  "--headless=new", "--disable-gpu", "--no-first-run", "--no-default-browser-check",
  "--window-size=1280,900", `--remote-debugging-port=${port}`,
  `--user-data-dir=${userData}`, "about:blank",
], { stdio: "ignore" });

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

async function waitJson(urlStr, tries = 40) {
  for (let i = 0; i < tries; i++) {
    try {
      const res = await fetch(urlStr);
      if (res.ok) return await res.json();
    } catch { /* retry */ }
    await sleep(150);
  }
  throw new Error("Chrome debug endpoint not ready");
}

const errors = [];
const logs = [];
try {
  await waitJson(`http://127.0.0.1:${port}/json/version`);
  const targets = await waitJson(`http://127.0.0.1:${port}/json/list`);
  const page = targets.find((t) => t.type === "page");
  const ws = new WebSocket(page.webSocketDebuggerUrl);
  await new Promise((resolve, reject) => { ws.onopen = resolve; ws.onerror = reject; });
  let nextId = 1;
  const pending = new Map();
  ws.onmessage = (ev) => {
    const msg = JSON.parse(ev.data);
    if (msg.id && pending.has(msg.id)) {
      const { resolve, reject } = pending.get(msg.id);
      pending.delete(msg.id);
      if (msg.error) reject(new Error(JSON.stringify(msg.error))); else resolve(msg.result);
      return;
    }
    if (msg.method === "Runtime.exceptionThrown") {
      errors.push(msg.params.exceptionDetails.exception?.description || msg.params.exceptionDetails.text);
    } else if (msg.method === "Runtime.consoleAPICalled" && ["error", "warning"].includes(msg.params.type)) {
      logs.push(msg.params.type + ": " + msg.params.args.map((a) => a.value ?? a.description ?? "").join(" "));
    } else if (msg.method === "Log.entryAdded" && ["error", "warning"].includes(msg.params.entry.level)) {
      logs.push("log " + msg.params.entry.level + ": " + msg.params.entry.text + " " + (msg.params.entry.url || ""));
    }
  };
  const send = (method, params = {}) => new Promise((resolve, reject) => {
    const id = nextId++;
    pending.set(id, { resolve, reject });
    ws.send(JSON.stringify({ id, method, params }));
  });
  await send("Runtime.enable");
  await send("Page.enable");
  await send("Log.enable");
  await send("Page.navigate", { url });
  await sleep(3500);
  const evalJs = async (expression) => {
    const res = await send("Runtime.evaluate", { expression, returnByValue: true, awaitPromise: true });
    return res.result?.value;
  };
  const text = await evalJs("document.body.innerText");
  const tabs = ["overview", "lighting", "sources", "keys", "setup"];
  for (const tab of tabs) {
    await evalJs(`(() => { const b = document.querySelector('[data-tab="${tab}"]'); if (b) b.click(); return !!b; })()`);
    await sleep(1200);
    const shot = await send("Page.captureScreenshot", { format: "png" });
    fs.writeFileSync(path.join(outDir, `ui-${tab}.png`), Buffer.from(shot.data, "base64"));
    const tabText = await evalJs("document.querySelector('main').innerText.slice(0, 400)");
    console.log(`--- TAB ${tab} ---\n${(tabText || "").replace(/\n+/g, " | ")}`);
  }
  const stillLoading = (text || "").includes("正在连接本地 hub");
  console.log("INITIAL_LOADING_STUCK=" + stillLoading);
  console.log("ERRORS=" + JSON.stringify(errors));
  console.log("LOGS=" + JSON.stringify(logs.slice(0, 20)));
  console.log("BODY_TEXT_HEAD=" + JSON.stringify((text || "").slice(0, 600)));
  ws.close();
} catch (err) {
  console.error("UI_CHECK_FAIL", err);
  process.exitCode = 1;
} finally {
  proc.kill();
}

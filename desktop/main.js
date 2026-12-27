const { app, BrowserWindow, Menu, Tray, nativeImage, shell } = require("electron");
const { spawn } = require("child_process");
const http = require("http");
const path = require("path");
const fs = require("fs");

const REPO_ROOT = path.resolve(__dirname, "..");
const PORT = Number(process.env.MINITOO_PORT || 8765);
const SERVER_URL = `http://127.0.0.1:${PORT}`;
const PYTHON_BIN =
  process.env.MINITOO_PYTHON ||
  path.join(REPO_ROOT, ".venv", "bin", "python");

let mainWindow = null;
let tray = null;
let ownedServer = null;
let isQuitting = false;

// 16x16 crisp amber pixel-grid icon for macOS Tray / Dock fallback
function createPixelIcon(size = 16) {
  // Simple SVG rendered cleanly by nativeImage via data URL? No, nativeImage on macOS
  // reliably decodes PNG. Use a crisp tiny inline PNG (1x1 transparent for text-only tray title).
  const transparentPng =
    "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNkYAAAAAYAAjCB0C8AAAAASUVORK5CYII=";
  const img = nativeImage.createFromDataURL(transparentPng);
  img.setTemplateImage(true);
  return img;
}

function httpRequest(method, apiPath, body = null, timeoutMs = 2000) {
  return new Promise((resolve, reject) => {
    const payload = body ? JSON.stringify(body) : null;
    const req = http.request(
      `${SERVER_URL}${apiPath}`,
      {
        method,
        timeout: timeoutMs,
        headers: payload
          ? {
              "Content-Type": "application/json",
              "Content-Length": Buffer.byteLength(payload),
            }
          : {},
      },
      (res) => {
        let chunks = "";
        res.on("data", (c) => (chunks += c));
        res.on("end", () => {
          try {
            resolve({ status: res.statusCode, data: chunks ? JSON.parse(chunks) : null });
          } catch {
            resolve({ status: res.statusCode, data: chunks });
          }
        });
      }
    );
    req.on("timeout", () => {
      req.destroy(new Error("timeout"));
    });
    req.on("error", reject);
    if (payload) req.write(payload);
    req.end();
  });
}

async function isServerAlive() {
  try {
    const res = await httpRequest("GET", "/api/status", null, 1200);
    return res.status === 200;
  } catch {
    return false;
  }
}

async function ensureServerRunning() {
  if (await isServerAlive()) {
    return true;
  }
  const py = fs.existsSync(PYTHON_BIN) ? PYTHON_BIN : "python3";
  ownedServer = spawn(py, ["-m", "minitoo.server", "--port", String(PORT)], {
    cwd: REPO_ROOT,
    stdio: ["ignore", "pipe", "pipe"],
  });
  ownedServer.stdout.on("data", (d) => process.stdout.write(`[minitoo-server] ${d}`));
  ownedServer.stderr.on("data", (d) => process.stderr.write(`[minitoo-server] ${d}`));
  ownedServer.on("exit", () => {
    ownedServer = null;
  });

  // Poll up to 10s for backend startup
  for (let i = 0; i < 40; i++) {
    if (await isServerAlive()) return true;
    await new Promise((r) => setTimeout(r, 250));
  }
  return false;
}

function stopOwnedServer() {
  if (!ownedServer) return;
  try {
    ownedServer.kill("SIGTERM");
  } catch {
    // ignore
  }
  ownedServer = null;
}

function fireAndForget(apiPath, body = {}) {
  httpRequest("POST", apiPath, body, 4000).catch(() => {});
}

function showMainWindow() {
  if (!mainWindow) {
    createMainWindow();
    return;
  }
  if (mainWindow.isMinimized()) mainWindow.restore();
  mainWindow.show();
  mainWindow.focus();
}

function createMainWindow() {
  mainWindow = new BrowserWindow({
    width: 1280,
    height: 840,
    minWidth: 960,
    minHeight: 660,
    title: "Divoom MiniToo Hub",
    backgroundColor: "#121316",
    titleBarStyle: process.platform === "darwin" ? "hiddenInset" : "default",
    trafficLightPosition: { x: 16, y: 20 },
    show: false,
    webPreferences: {
      preload: path.join(__dirname, "preload.js"),
      contextIsolation: true,
      nodeIntegration: false,
    },
  });

  mainWindow.once("ready-to-show", () => {
    mainWindow.show();
    mainWindow.focus();
  });

  mainWindow.webContents.on("dom-ready", () => {
    mainWindow.webContents
      .executeJavaScript("document.body.classList.add('is-electron');")
      .catch(() => {});
  });

  // Open external links in system browser
  mainWindow.webContents.setWindowOpenHandler(({ url }) => {
    if (!url.startsWith(SERVER_URL)) {
      shell.openExternal(url);
      return { action: "deny" };
    }
    return { action: "allow" };
  });

  mainWindow.on("close", (e) => {
    if (process.platform === "darwin" && !isQuitting) {
      e.preventDefault();
      mainWindow.hide();
    }
  });

  mainWindow.on("closed", () => {
    mainWindow = null;
  });

  mainWindow.loadURL(SERVER_URL);
}

function createAppMenu() {
  const template = [
    ...(process.platform === "darwin"
      ? [
          {
            label: "MiniToo Hub",
            submenu: [
              { role: "about", label: "关于 MiniToo Hub" },
              { type: "separator" },
              {
                label: "在浏览器中打开控制台",
                click: () => shell.openExternal(SERVER_URL),
              },
              { type: "separator" },
              { role: "hide", label: "隐藏 MiniToo Hub" },
              { role: "hideOthers", label: "隐藏其他" },
              { role: "unhide", label: "全部显示" },
              { type: "separator" },
              {
                label: "退出 MiniToo Hub",
                accelerator: "Command+Q",
                click: () => {
                  isQuitting = true;
                  app.quit();
                },
              },
            ],
          },
        ]
      : []),
    {
      label: "编辑",
      submenu: [
        { role: "undo", label: "撤销" },
        { role: "redo", label: "重做" },
        { type: "separator" },
        { role: "cut", label: "剪切" },
        { role: "copy", label: "拷贝" },
        { role: "paste", label: "粘贴" },
        { role: "selectAll", label: "全选" },
      ],
    },
    {
      label: "视图",
      submenu: [
        { role: "reload", label: "刷新界面" },
        { role: "toggleDevTools", label: "开发者工具" },
        { type: "separator" },
        { role: "resetZoom", label: "实际大小" },
        { role: "zoomIn", label: "放大" },
        { role: "zoomOut", label: "缩小" },
        { type: "separator" },
        { role: "togglefullscreen", label: "全屏" },
      ],
    },
    {
      label: "快捷控制",
      submenu: [
        { label: "亮屏", click: () => fireAndForget("/api/settings/screen", { on: true }) },
        { label: "息屏", click: () => fireAndForget("/api/settings/screen", { on: false }) },
        { label: "同步系统时间", click: () => fireAndForget("/api/settings/sync-time", {}) },
        { type: "separator" },
        { label: "启动 AI 编队副屏 (AGY/Claude/Codex/OpenCode/DSH)", click: () => fireAndForget("/api/dashboard/start", { mode: "agents", interval: 2.5, auto_notify: true }) },
        { label: "启动 Mac 仪表盘（智能自动）", click: () => fireAndForget("/api/dashboard/start", { mode: "auto", interval: 3.0, auto_notify: true }) },
        { label: "停止 Mac 仪表盘", click: () => fireAndForget("/api/dashboard/stop", {}) },
        { type: "separator" },
        { label: "AI 伴侣：写代码中", click: () => fireAndForget("/api/agent/state", { state: "coding", message: "Coding...", notify: false }) },
        { label: "AI 伴侣：完成提醒", click: () => fireAndForget("/api/agent/state", { state: "success", message: "Task Done!", notify: true }) },
      ],
    },
    {
      label: "窗口",
      submenu: [{ role: "minimize", label: "最小化" }, { role: "close", label: "关闭窗口" }],
    },
  ];
  Menu.setApplicationMenu(Menu.buildFromTemplate(template));
}

function createTray() {
  tray = new Tray(createPixelIcon());
  tray.setTitle("◈ MiniToo");
  tray.setToolTip("Divoom MiniToo Hub");
  const menu = Menu.buildFromTemplate([
    { label: "显示主窗口", click: () => showMainWindow() },
    { label: "在浏览器打开", click: () => shell.openExternal(SERVER_URL) },
    { type: "separator" },
    {
      label: "AI 编队副屏 (AGY/Claude/Codex/OC/DSH)",
      click: () => fireAndForget("/api/dashboard/start", { mode: "agents", interval: 2.5, auto_notify: true }),
    },
    {
      label: "桌面仪表盘（智能自动）",
      click: () => fireAndForget("/api/dashboard/start", { mode: "auto", interval: 3.0, auto_notify: true }),
    },
    {
      label: "停止仪表盘",
      click: () => fireAndForget("/api/dashboard/stop", {}),
    },
    { type: "separator" },
    { label: "亮度 50%", click: () => fireAndForget("/api/settings/brightness", { level: 50 }) },
    { label: "亮度 100%", click: () => fireAndForget("/api/settings/brightness", { level: 100 }) },
    { label: "亮屏", click: () => fireAndForget("/api/settings/screen", { on: true }) },
    { label: "息屏", click: () => fireAndForget("/api/settings/screen", { on: false }) },
    { type: "separator" },
    {
      label: "退出 MiniToo Hub",
      click: () => {
        isQuitting = true;
        app.quit();
      },
    },
  ]);
  tray.setContextMenu(menu);
}

const gotLock = app.requestSingleInstanceLock();
if (!gotLock) {
  app.quit();
} else {
  app.on("second-instance", () => showMainWindow());

  app.whenReady().then(async () => {
    app.setName("MiniToo Hub");
    createAppMenu();
    await ensureServerRunning();
    createMainWindow();
    createTray();
  });

  app.on("activate", () => showMainWindow());

  app.on("before-quit", () => {
    isQuitting = true;
    stopOwnedServer();
  });

  app.on("window-all-closed", () => {
    if (process.platform !== "darwin") {
      app.quit();
    }
  });
}

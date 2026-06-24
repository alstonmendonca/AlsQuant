import { app, BrowserWindow } from "electron";
import { spawn, ChildProcess } from "child_process";
import path from "path";

let mainWindow: BrowserWindow | null = null;
let loadingWindow: BrowserWindow | null = null;
let apiProcess: ChildProcess | null = null;

const isDev = !app.isPackaged;
const API_URL = "http://localhost:8000";
const NEXT_URL = "http://localhost:3000";
const rootDir = path.join(__dirname, "..", "..");

function createLoadingWindow(): BrowserWindow {
  const win = new BrowserWindow({
    width: 400,
    height: 200,
    frame: false,
    transparent: true,
    resizable: false,
    center: true,
    webPreferences: { nodeIntegration: false },
  });

  win.loadURL(
    `data:text/html;charset=utf-8,
    <!DOCTYPE html>
    <html>
    <head><style>
      * { margin: 0; padding: 0; box-sizing: border-box; }
      body {
        background: #f9fafb;
        display: flex; align-items: center; justify-content: center;
        height: 100vh; font-family: 'Inter', system-ui, sans-serif;
        color: #9ca3af; font-size: 14px; letter-spacing: 0.05em;
      }
      .container { text-align: center; }
      .dots span {
        animation: pulse 1.4s infinite ease-in-out;
        opacity: 0.3;
      }
      .dots span:nth-child(2) { animation-delay: 0.2s; }
      .dots span:nth-child(3) { animation-delay: 0.4s; }
      @keyframes pulse {
        0%, 80%, 100% { opacity: 0.3; }
        40% { opacity: 1; }
      }
    </style></head>
    <body>
      <div class="container">
        <div>Starting engine<span class="dots"><span>.</span><span>.</span><span>.</span></span></div>
      </div>
    </body>
    </html>`
  );

  return win;
}

async function waitForService(url: string, maxRetries = 30): Promise<boolean> {
  for (let i = 0; i < maxRetries; i++) {
    try {
      const res = await fetch(url);
      if (res.ok) return true;
    } catch {}
    await new Promise((r) => setTimeout(r, 500));
  }
  return false;
}

function startApi(): Promise<void> {
  return new Promise((resolve, reject) => {
    apiProcess = spawn("uvicorn", ["backend.main:app", "--port", "8000"], {
      cwd: rootDir,
      shell: true,
    });
    apiProcess.stdout?.on("data", (d) => console.log(`API: ${d}`));
    apiProcess.stderr?.on("data", (d) => console.log(`API: ${d}`));
    apiProcess.on("error", (err) => {
      console.error("Failed to start API:", err);
      reject(err);
    });
    setTimeout(resolve, 500);
  });
}

async function createWindow() {
  loadingWindow = createLoadingWindow();

  await startApi();

  const apiReady = await waitForService(`${API_URL}/health`);
  if (!apiReady) {
    console.error("API failed to start");
    app.quit();
    return;
  }

  const nextReady = await waitForService(NEXT_URL);
  if (!nextReady) {
    console.error("Next.js failed to start");
    app.quit();
    return;
  }

  mainWindow = new BrowserWindow({
    width: 1280,
    height: 800,
    minWidth: 1024,
    minHeight: 700,
    title: "QuantClone",
    backgroundColor: "#f9fafb",
    show: false,
    webPreferences: {
      preload: path.join(__dirname, "preload.js"),
      contextIsolation: true,
      nodeIntegration: false,
    },
  });

  mainWindow.setMenuBarVisibility(false);

  if (isDev) {
    mainWindow.loadURL(NEXT_URL);
  } else {
    mainWindow.loadFile(path.join(__dirname, "..", "out", "index.html"));
  }

  mainWindow.once("ready-to-show", () => {
    if (loadingWindow) {
      loadingWindow.close();
      loadingWindow = null;
    }
    mainWindow?.show();
  });

  mainWindow.on("closed", () => {
    mainWindow = null;
  });
}

app.whenReady().then(createWindow).catch((err) => {
  console.error("Failed to start:", err);
  app.quit();
});

app.on("window-all-closed", () => {
  if (apiProcess) {
    apiProcess.kill();
    apiProcess = null;
  }
  app.quit();
});

app.on("activate", () => {
  if (BrowserWindow.getAllWindows().length === 0) {
    createWindow();
  }
});

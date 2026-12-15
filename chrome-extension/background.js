const BRIDGE_BASE = "http://127.0.0.1:47821";
const ENDPOINTS = [BRIDGE_BASE];

const DEFAULT_SETTINGS = {
  interceptDownloads: false,
  showActionsOnComplete: true,
};

const INTERCEPT_EXTS = new Set([
  ".zip", ".rar", ".7z", ".tar", ".gz", ".bz2", ".xz",
  ".pdf", ".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx",
  ".exe", ".msi", ".apk", ".iso", ".dmg", ".bin", ".deb", ".rpm",
  ".mp4", ".mkv", ".webm", ".avi", ".mov", ".flv", ".wmv", ".m4v",
  ".mp3", ".m4a", ".wav", ".flac", ".ogg", ".aac", ".opus",
]);

const inflightProbes = new Map();

async function getSettings() {
  try {
    const saved = await chrome.storage.local.get(DEFAULT_SETTINGS);
    return { ...DEFAULT_SETTINGS, ...saved };
  } catch {
    return { ...DEFAULT_SETTINGS };
  }
}

async function fetchBridge(path, options = {}, timeoutMs = 2500) {
  let lastErr = null;
  for (const base of ENDPOINTS) {
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), timeoutMs);
    try {
      const res = await fetch(`${base}${path}`, {
        ...options,
        signal: controller.signal,
      });
      clearTimeout(timer);
      const data = await res.json().catch(() => ({}));
      return { ok: res.ok && data.ok !== false, status: res.status, data };
    } catch (err) {
      clearTimeout(timer);
      lastErr = err;
    }
  }
  return { ok: false, offline: true, error: String(lastErr || "offline") };
}

function runProbeDedup(url) {
  const key = String(url || "").trim();
  if (!key) return Promise.resolve({ ok: false, error: "Invalid URL" });
  const existing = inflightProbes.get(key);
  if (existing) return existing;

  const p = fetchBridge(
    "/probe",
    {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "X-ClipDesk-Client": "chrome-extension",
      },
      body: JSON.stringify({ url: key }),
    },
    16000
  ).finally(() => {
    inflightProbes.delete(key);
  });

  inflightProbes.set(key, p);
  return p;
}

function isInterceptableFile(item) {
  const url = String(item.finalUrl || item.url || "");
  if (!url.startsWith("http://") && !url.startsWith("https://")) return false;
  if (url.includes("127.0.0.1:47821") || url.includes("localhost:47821")) return false;

  const size = Number(item.fileSize || item.totalBytes || 0);
  if (size >= 2 * 1024 * 1024) return true;

  try {
    const p = decodeURIComponent(new URL(url).pathname || "").toLowerCase();
    const dot = p.lastIndexOf(".");
    if (dot !== -1 && INTERCEPT_EXTS.has(p.slice(dot))) return true;
  } catch {}

  const fname = String(item.filename || "").toLowerCase();
  const fdot = fname.lastIndexOf(".");
  if (fdot !== -1 && INTERCEPT_EXTS.has(fname.slice(fdot))) return true;

  const mime = String(item.mime || "").toLowerCase();
  if (
    mime.startsWith("video/") ||
    mime.startsWith("audio/") ||
    mime === "application/pdf" ||
    mime.includes("zip") ||
    mime.includes("octet-stream") ||
    mime.includes("x-msdownload") ||
    mime.includes("android.package-archive")
  ) {
    return true;
  }
  return false;
}

if (typeof chrome !== "undefined" && chrome.downloads && chrome.downloads.onCreated) {
  chrome.downloads.onCreated.addListener(async (item) => {
    try {
      const settings = await getSettings();
      if (!settings.interceptDownloads) return;
      if (!isInterceptableFile(item)) return;

      const health = await fetchBridge("/health", {}, 900);
      if (!health.ok) return;

      const url = item.finalUrl || item.url;
      const baseName = item.filename ? item.filename.split(/[\\/]/).pop() : "";
      const handed = await fetchBridge(
        "/download-file",
        {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
            "X-ClipDesk-Client": "chrome-extension",
          },
          body: JSON.stringify({
            url,
            filename: baseName || "",
            referer: item.referrer || "",
            show_actions: Boolean(settings.showActionsOnComplete),
          }),
        },
        2500
      );

      if (handed.ok) {
        chrome.downloads.cancel(item.id, () => {
          void chrome.runtime.lastError;
          chrome.downloads.erase({ id: item.id }, () => {
            void chrome.runtime.lastError;
          });
        });
      }
    } catch {
      // Never block Chrome native downloads on unexpected errors
    }
  });
}

chrome.runtime.onMessage.addListener((message, _sender, sendResponse) => {
  if (message?.type === "CLIPDESK_GET_SETTINGS") {
    getSettings().then((s) => sendResponse({ ok: true, settings: s }));
    return true;
  }

  if (message?.type === "CLIPDESK_SET_SETTINGS") {
    chrome.storage.local.set(message.patch || {}).then(async () => {
      sendResponse({ ok: true, settings: await getSettings() });
    });
    return true;
  }

  if (message?.type === "CLIPDESK_HEALTH") {
    fetchBridge("/health", {}, 1500).then(sendResponse);
    return true;
  }

  if (message?.type === "CLIPDESK_JOBS") {
    fetchBridge("/jobs", {}, 1500).then(sendResponse);
    return true;
  }

  if (message?.type === "CLIPDESK_SHOW") {
    fetchBridge("/show", { method: "POST" }, 1500).then(sendResponse);
    return true;
  }

  if (message?.type === "CLIPDESK_OPEN_FOLDER") {
    fetchBridge("/open-folder", { method: "POST" }, 1500).then(sendResponse);
    return true;
  }

  if (message?.type === "CLIPDESK_PROBE") {
    runProbeDedup(message.url).then(sendResponse);
    return true;
  }

  if (message?.type === "CLIPDESK_OPEN_FILE") {
    fetchBridge(
      "/open-file",
      {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "X-ClipDesk-Client": "chrome-extension",
        },
        body: JSON.stringify({ job_id: message.job_id }),
      },
      1500
    ).then(sendResponse);
    return true;
  }

  if (message?.type === "CLIPDESK_REVEAL_FILE") {
    fetchBridge(
      "/reveal-file",
      {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "X-ClipDesk-Client": "chrome-extension",
        },
        body: JSON.stringify({ job_id: message.job_id }),
      },
      1500
    ).then(sendResponse);
    return true;
  }

  if (message?.type === "CLIPDESK_SET_AFTER_ACTION") {
    fetchBridge(
      "/set-after-action",
      {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "X-ClipDesk-Client": "chrome-extension",
        },
        body: JSON.stringify({
          job_id: message.job_id,
          show_actions: Boolean(message.show_actions),
        }),
      },
      1500
    ).then(sendResponse);
    return true;
  }

  if (message?.type === "CLIPDESK_CANCEL") {
    fetchBridge(
      "/cancel",
      {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "X-ClipDesk-Client": "chrome-extension",
        },
        body: JSON.stringify({ job_id: message.job_id }),
      },
      1500
    ).then(sendResponse);
    return true;
  }

  if (message?.type === "CLIPDESK_DOWNLOAD") {
    getSettings().then((settings) => {
      const showActions =
        typeof message.show_actions === "boolean"
          ? message.show_actions
          : Boolean(settings.showActionsOnComplete);
      fetchBridge(
        "/download",
        {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
            "X-ClipDesk-Client": "chrome-extension",
          },
          body: JSON.stringify({
            url: message.url,
            format: message.format,
            title: message.title || "",
            show_actions: showActions,
          }),
        },
        3500
      )
        .then(sendResponse)
        .catch(() => sendResponse({ ok: false, offline: true }));
    });
    return true;
  }

  return false;
});

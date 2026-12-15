const statusEl = document.getElementById("status");
const formatEl = document.getElementById("format");
const downloadBtn = document.getElementById("downloadBtn");
const detectBtn = document.getElementById("detectBtn");
const showBtn = document.getElementById("showBtn");
const folderBtn = document.getElementById("folderBtn");
const interceptChk = document.getElementById("interceptChk");
const afterActionChk = document.getElementById("afterActionChk");
const msgEl = document.getElementById("msg");
const jobsEl = document.getElementById("jobs");

function fmtBytes(bytes) {
  const n = Number(bytes || 0);
  if (n <= 0) return "0 KB";
  const units = ["B", "KB", "MB", "GB"];
  let s = n;
  for (let i = 0; i < units.length; i++) {
    if (s < 1024 || i === units.length - 1) return s.toFixed(1) + " " + units[i];
    s /= 1024;
  }
  return s.toFixed(1) + " GB";
}

function fmtSpeed(bps) {
  const n = Number(bps || 0);
  if (n <= 0) return "--";
  return n >= 1048576 ? (n / 1048576).toFixed(2) + " MB/s" : (n / 1024).toFixed(0) + " KB/s";
}

chrome.runtime.sendMessage({ type: "CLIPDESK_GET_SETTINGS" }, (res) => {
  if (!chrome.runtime.lastError && res?.settings) {
    interceptChk.checked = Boolean(res.settings.interceptDownloads);
    afterActionChk.checked = Boolean(res.settings.showActionsOnComplete);
  }
});

interceptChk.addEventListener("change", () => {
  chrome.runtime.sendMessage({
    type: "CLIPDESK_SET_SETTINGS",
    patch: { interceptDownloads: interceptChk.checked },
  });
  msgEl.textContent = interceptChk.checked
    ? "Chrome file downloads will be sent to ClipDesk (when running)."
    : "Chrome native downloads active.";
});

afterActionChk.addEventListener("change", () => {
  chrome.runtime.sendMessage({
    type: "CLIPDESK_SET_SETTINGS",
    patch: { showActionsOnComplete: afterActionChk.checked },
  });
});

function refreshJobs() {
  chrome.runtime.sendMessage({ type: "CLIPDESK_JOBS" }, (res) => {
    if (chrome.runtime.lastError || !res?.ok || !Array.isArray(res.data?.jobs)) return;
    jobsEl.textContent = "";
    res.data.jobs.slice(0, 4).forEach((j) => {
      const box = document.createElement("div");
      box.className = "job";
      const top = document.createElement("div");
      top.className = "job-top";
      const nm = document.createElement("span");
      nm.className = "job-name";
      nm.textContent = j.title || j.url;
      const pct = document.createElement("span");
      pct.textContent = Number(j.progress || 0).toFixed(1) + "%";
      top.append(nm, pct);

      const bar = document.createElement("div");
      bar.className = "bar";
      const fill = document.createElement("div");
      fill.className = "fill" + (j.status === "error" || j.status === "cancelled" ? " err" : "");
      fill.style.width = Math.min(100, Math.max(0, Number(j.progress || 0))) + "%";
      bar.appendChild(fill);

      const meta = document.createElement("div");
      meta.className = "meta";
      const sz = document.createElement("span");
      sz.textContent = fmtBytes(j.downloaded_bytes) + " / " + (j.total_bytes > 0 ? fmtBytes(j.total_bytes) : "--");
      const sp = document.createElement("span");
      sp.textContent = j.status === "downloading" ? fmtSpeed(j.speed_bps) : j.status;
      meta.append(sz, sp);

      box.append(top, bar, meta);
      jobsEl.appendChild(box);
    });
  });
}

chrome.runtime.sendMessage({ type: "CLIPDESK_HEALTH" }, (res) => {
  if (chrome.runtime.lastError || !res?.ok) {
    statusEl.textContent = "Offline — run START_CLIPDESK.bat once";
    statusEl.className = "status off";
    return;
  }
  const turbo = res.data?.aria2 ? " · aria2c" : "";
  const active = Number(res.data?.active || 0);
  statusEl.textContent = "Connected v" + (res.data?.version || "2.4") + (active ? " · " + active + " active" : " · Tray Ready") + turbo;
  statusEl.className = "status ok";
  refreshJobs();
  setInterval(refreshJobs, 900);
});

detectBtn.addEventListener("click", async () => {
  const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
  if (!tab?.url || !tab.url.startsWith("http")) {
    msgEl.textContent = "Open a video page first.";
    return;
  }
  detectBtn.disabled = true;
  msgEl.textContent = "Detecting available resolutions...";
  chrome.runtime.sendMessage({ type: "CLIPDESK_PROBE", url: tab.url }, (res) => {
    detectBtn.disabled = false;
    if (chrome.runtime.lastError || !res?.ok || !res.data?.ok) {
      msgEl.textContent = res?.data?.error || "Could not detect resolutions (app offline?).";
      return;
    }
    const list = res.data.resolutions || [];
    if (list.length > 0) {
      formatEl.textContent = "";
      list.forEach((r) => {
        const opt = document.createElement("option");
        opt.value = r.label;
        opt.textContent = r.label;
        formatEl.appendChild(opt);
      });
    }
    const orig = res.data.original_height ? res.data.original_height + "p original" : "best available";
    msgEl.textContent = "Detected (" + (res.data.platform || "web") + "): " + orig;
  });
});

downloadBtn.addEventListener("click", async () => {
  const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
  if (!tab?.url || !tab.url.startsWith("http")) {
    msgEl.textContent = "Open a video page first.";
    return;
  }
  msgEl.textContent = "Starting download...";
  chrome.runtime.sendMessage(
    {
      type: "CLIPDESK_DOWNLOAD",
      url: tab.url,
      format: formatEl.value,
      title: tab.title || "",
      show_actions: afterActionChk.checked,
    },
    (res) => {
      if (chrome.runtime.lastError || !res?.ok) {
        msgEl.textContent = "Offline. Run START_CLIPDESK.bat once.";
        return;
      }
      msgEl.textContent = "Download started (IDM window opened)!";
      refreshJobs();
    }
  );
});

showBtn.addEventListener("click", () => {
  chrome.runtime.sendMessage({ type: "CLIPDESK_SHOW" }, (res) => {
    msgEl.textContent = res?.ok ? "Window opened." : "App is not running yet.";
  });
});

folderBtn.addEventListener("click", () => {
  chrome.runtime.sendMessage({ type: "CLIPDESK_OPEN_FOLDER" });
});

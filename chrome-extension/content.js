(() => {
  if (window.__CLIPDESK_MOUNTED__) return;
  window.__CLIPDESK_MOUNTED__ = true;

  const BAR_ID = "clipdesk-idm-bar";
  const WIN_ID = "clipdesk-idm-win";
  const APP_NAME = "ClipDesk Downloader";
  const DEFAULT_FORMAT = "Full HD 1080p (MP4)";

  const DEFAULT_FORMATS = [
    { label: "Available Best Quality (MP4)", tag: "BEST" },
    { label: "Full HD 1080p (MP4)", tag: "1080p" },
    { label: "High Quality 720p (MP4)", tag: "720p" },
    { label: "Medium Quality 480p (MP4)", tag: "480p" },
    { label: "Low Quality 360p (MP4)", tag: "360p" },
    { label: "MP3 Audio — High Quality (320k)", tag: "MP3 320k" },
    { label: "MP3 Audio — Low Quality (128k)", tag: "MP3 128k" },
  ];

  let lastNavUrl = location.href;
  let probedUrl = "";
  let probedFormats = null;
  let probing = false;
  let probeAttemptedUrl = "";
  let shownLocations = new Set();

  let pollTimer = null;
  let guardTimer = null;
  let userClosedWindow = false;
  let lastJobs = [];
  let contextDead = false;
  let sendingDownload = false;

  function isRuntimeValid() {
    try {
      return Boolean(typeof chrome !== "undefined" && chrome.runtime && chrome.runtime.id);
    } catch {
      return false;
    }
  }

  function handleDeadContext() {
    contextDead = true;
    if (pollTimer) {
      clearInterval(pollTimer);
      pollTimer = null;
    }
    if (guardTimer) {
      clearInterval(guardTimer);
      guardTimer = null;
    }
    const bar = document.getElementById(BAR_ID);
    const lbl = bar?.querySelector(".clipdesk-main-btn span");
    const btn = bar?.querySelector(".clipdesk-main-btn");
    if (lbl && btn) {
      btn.classList.add("clipdesk-err");
      lbl.textContent = "Refresh tab (F5)";
      btn.title = "Extension was reloaded/updated — press F5 on this page to reconnect.";
    }
  }

  function safeSendMessage(payload, cb, retriesLeft = 1) {
    if (contextDead || !isRuntimeValid()) {
      handleDeadContext();
      if (typeof cb === "function") cb({ ok: false, invalidated: true });
      return;
    }
    try {
      chrome.runtime.sendMessage(payload, (res) => {
        let lastErr = null;
        try {
          lastErr = chrome.runtime.lastError;
        } catch {
          handleDeadContext();
          if (typeof cb === "function") cb({ ok: false, invalidated: true });
          return;
        }
        if (lastErr) {
          const msg = String(lastErr.message || "");
          if (msg.includes("Extension context invalidated")) {
            handleDeadContext();
            if (typeof cb === "function") cb({ ok: false, invalidated: true });
            return;
          }
          if (
            retriesLeft > 0 &&
            (msg.includes("Receiving end does not exist") || msg.includes("message port closed"))
          ) {
            setTimeout(() => safeSendMessage(payload, cb, retriesLeft - 1), 150);
            return;
          }
          if (typeof cb === "function") cb({ ok: false, error: msg });
          return;
        }
        if (typeof cb === "function") cb(res || { ok: false, error: "empty" });
      });
    } catch (err) {
      if (String(err || "").includes("Extension context invalidated") || !isRuntimeValid()) {
        handleDeadContext();
      }
      if (typeof cb === "function") cb({ ok: false, invalidated: true, error: String(err || "") });
    }
  }

  function fmtBytes(bytes) {
    const n = Number(bytes || 0);
    if (n <= 0) return "0 KB";
    const units = ["B", "KB", "MB", "GB", "TB"];
    let s = n;
    for (let i = 0; i < units.length; i++) {
      if (s < 1024 || i === units.length - 1) {
        if (units[i] === "B") return Math.round(s) + " B";
        return (units[i] === "GB" ? s.toFixed(2) : s.toFixed(1)) + " " + units[i];
      }
      s /= 1024;
    }
    return s.toFixed(1) + " GB";
  }

  function fmtSpeed(bps) {
    const n = Number(bps || 0);
    if (n <= 0) return "-- KB/s";
    if (n >= 1024 * 1024) return (n / (1024 * 1024)).toFixed(2) + " MB/s";
    return (n / 1024).toFixed(1) + " KB/s";
  }

  function fmtEta(secs) {
    if (secs === null || secs === undefined || !Number.isFinite(Number(secs)) || secs < 0) return "--:--";
    const s = Math.ceil(Number(secs));
    const h = Math.floor(s / 3600);
    const m = Math.floor((s % 3600) / 60);
    const r = s % 60;
    const pad = (v) => String(v).padStart(2, "0");
    return h > 0 ? h + ":" + pad(m) + ":" + pad(r) : pad(m) + ":" + pad(r);
  }

  function isActiveStatus(status) {
    return status === "queued" || status === "connecting" || status === "downloading" || status === "merging";
  }

  function isVideoPage() {
    const host = location.hostname.toLowerCase();
    const p = location.pathname;
    if (host.includes("youtube.com")) {
      return p === "/watch" || p.startsWith("/shorts/");
    }
    if (host.includes("tiktok.com")) {
      return p.includes("/video/") || Boolean(document.querySelector("video"));
    }
    if (host.includes("instagram.com")) {
      return p.startsWith("/reel") || p.startsWith("/p/") || p.startsWith("/tv/");
    }
    if (host.includes("facebook.com") || host.includes("fb.watch")) {
      return p.includes("/watch") || p.includes("/videos/") || p.includes("/reel") || host.includes("fb.watch");
    }
    if (host.includes("x.com") || host.includes("twitter.com")) {
      return p.includes("/status/") && Boolean(document.querySelector("video"));
    }
    if (host.includes("vimeo.com") || host.includes("dailymotion.com")) {
      return /^\/\d+/.test(p) || p.includes("/video/") || Boolean(document.querySelector("video"));
    }
    if (host.includes("reddit.com")) {
      return p.includes("/comments/") && Boolean(document.querySelector("video, shreddit-player"));
    }
    return Boolean(document.querySelector("video"));
  }

  function getVideoTitle() {
    const h1 =
      document.querySelector("ytd-watch-metadata h1 yt-formatted-string") ||
      document.querySelector("h1.ytd-watch-metadata") ||
      document.querySelector("ytd-reel-video-renderer[is-active] h2") ||
      document.querySelector("h1") ||
      document.querySelector("title");
    return (h1?.textContent || document.title || "")
      .replace(/\s*-\s*(YouTube|TikTok|Instagram|Facebook|X|Vimeo|Dailymotion)\s*$/i, "")
      .trim()
      .slice(0, 110);
  }

  function findPlayerContainer() {
    const host = location.hostname.toLowerCase();
    if (host.includes("youtube.com")) {
      if (location.pathname.startsWith("/shorts/")) {
        return null;
      }
      return (
        document.querySelector("#movie_player") ||
        document.querySelector("ytd-player #container") ||
        null
      );
    }
    return null;
  }

  function ensureProgressWindow() {
    let win = document.getElementById(WIN_ID);
    if (win) return win;

    win = document.createElement("div");
    win.id = WIN_ID;

    const header = document.createElement("div");
    header.className = "cd-win-header";

    const titleWrap = document.createElement("div");
    titleWrap.className = "cd-win-title-wrap";
    const badge = document.createElement("span");
    badge.className = "cd-win-badge";
    badge.textContent = (APP_NAME[0] || "C").toUpperCase();
    const titleEl = document.createElement("span");
    titleEl.className = "cd-win-title";
    titleEl.textContent = APP_NAME + " — Downloads";
    titleWrap.append(badge, titleEl);

    const ctrls = document.createElement("div");
    ctrls.className = "cd-win-controls";

    const minBtn = document.createElement("button");
    minBtn.type = "button";
    minBtn.className = "cd-ctrl-btn";
    minBtn.title = "Minimize (keeps downloading in background)";
    minBtn.textContent = "—";
    minBtn.addEventListener("click", (e) => {
      e.stopPropagation();
      win.classList.toggle("minimized");
      minBtn.textContent = win.classList.contains("minimized") ? "▢" : "—";
    });

    const closeBtn = document.createElement("button");
    closeBtn.type = "button";
    closeBtn.className = "cd-ctrl-btn close";
    closeBtn.title = "Close window (downloads continue in background)";
    closeBtn.textContent = "×";
    closeBtn.addEventListener("click", (e) => {
      e.stopPropagation();
      userClosedWindow = true;
      win.classList.remove("visible");
    });

    ctrls.append(minBtn, closeBtn);
    header.append(titleWrap, ctrls);

    const miniBar = document.createElement("div");
    miniBar.className = "cd-mini-bar";
    miniBar.addEventListener("click", () => {
      win.classList.remove("minimized");
      minBtn.textContent = "—";
    });

    const body = document.createElement("div");
    body.className = "cd-win-body";

    const footer = document.createElement("div");
    footer.className = "cd-win-footer";
    const footInfo = document.createElement("span");
    footInfo.textContent = "Minimizing keeps downloading";
    const footActions = document.createElement("div");
    footActions.style.display = "inline-flex";
    footActions.style.gap = "10px";

    const openFolderBtn = document.createElement("button");
    openFolderBtn.type = "button";
    openFolderBtn.className = "cd-link-btn";
    openFolderBtn.textContent = "Open Folder";
    openFolderBtn.addEventListener("click", () => {
      safeSendMessage({ type: "CLIPDESK_OPEN_FOLDER" });
    });

    const showAppBtn = document.createElement("button");
    showAppBtn.type = "button";
    showAppBtn.className = "cd-link-btn";
    showAppBtn.textContent = "PC App";
    showAppBtn.addEventListener("click", () => {
      safeSendMessage({ type: "CLIPDESK_SHOW" });
    });

    footActions.append(openFolderBtn, showAppBtn);
    footer.append(footInfo, footActions);

    // Drag handlers attached ONLY while dragging (zero idle mousemove load)
    let startX = 0;
    let startY = 0;
    let origLeft = 0;
    let origTop = 0;

    function onDragMove(e) {
      const nx = Math.max(8, Math.min(window.innerWidth - 120, origLeft + (e.clientX - startX)));
      const ny = Math.max(8, Math.min(window.innerHeight - 50, origTop + (e.clientY - startY)));
      win.style.left = nx + "px";
      win.style.top = ny + "px";
    }

    function onDragEnd() {
      window.removeEventListener("mousemove", onDragMove);
      window.removeEventListener("mouseup", onDragEnd);
    }

    header.addEventListener("mousedown", (e) => {
      if (e.target.closest("button")) return;
      const rect = win.getBoundingClientRect();
      origLeft = rect.left;
      origTop = rect.top;
      startX = e.clientX;
      startY = e.clientY;
      win.style.right = "auto";
      win.style.bottom = "auto";
      win.style.left = origLeft + "px";
      win.style.top = origTop + "px";
      window.addEventListener("mousemove", onDragMove);
      window.addEventListener("mouseup", onDragEnd);
    });

    win.append(header, miniBar, body, footer);
    document.body.appendChild(win);
    return win;
  }

  function makeMetric(label, value) {
    const row = document.createElement("div");
    row.className = "cd-metric-row";
    const l = document.createElement("span");
    l.className = "cd-metric-lbl";
    l.textContent = label;
    const v = document.createElement("span");
    v.className = "cd-metric-val";
    v.textContent = value;
    row.append(l, v);
    return row;
  }

  function renderJobs(jobs) {
    lastJobs = jobs;
    const win = ensureProgressWindow();
    const visibleJobs = jobs.slice(0, 6);
    const active = jobs.filter((j) => isActiveStatus(j.status));

    const titleEl = win.querySelector(".cd-win-title");
    const miniBar = win.querySelector(".cd-mini-bar");
    const body = win.querySelector(".cd-win-body");

    if (active.length > 0) {
      const totalSpeed = active.reduce((acc, j) => acc + Number(j.speed_bps || 0), 0);
      const avgPct = active.reduce((acc, j) => acc + Number(j.progress || 0), 0) / active.length;
      titleEl.textContent = active.length + " downloading · " + fmtSpeed(totalSpeed);
      miniBar.textContent = "";
      const left = document.createElement("span");
      left.textContent = active.length + " active · " + avgPct.toFixed(1) + "%";
      const right = document.createElement("span");
      right.textContent = fmtSpeed(totalSpeed) + " ▴";
      miniBar.append(left, right);
    } else {
      titleEl.textContent = APP_NAME + " — Downloads";
      miniBar.textContent = "";
      const left = document.createElement("span");
      left.textContent = "All downloads complete";
      const right = document.createElement("span");
      right.textContent = "Open ▴";
      miniBar.append(left, right);
    }

    body.textContent = "";
    visibleJobs.forEach((job) => {
      const card = document.createElement("div");
      card.className = "cd-job-card";

      const top = document.createElement("div");
      top.className = "cd-job-top";
      const left = document.createElement("div");
      left.style.minWidth = "0";
      const jt = document.createElement("div");
      jt.className = "cd-job-title";
      jt.textContent = job.title || job.url;
      jt.title = job.title || job.url;
      const js = document.createElement("div");
      js.className = "cd-job-sub";
      js.textContent = (job.format || "") + (job.engine ? " · " + job.engine : "");
      left.append(jt, js);

      const pct = Number(job.progress || 0);
      const pctEl = document.createElement("div");
      pctEl.className = "cd-job-pct";
      pctEl.textContent = pct.toFixed(1) + "%";
      top.append(left, pctEl);

      const track = document.createElement("div");
      track.className = "cd-bar-track";
      const fill = document.createElement("div");
      fill.className =
        "cd-bar-fill" +
        (job.status === "completed" ? " done" : job.status === "error" || job.status === "cancelled" ? " err" : "");
      fill.style.width = Math.max(0, Math.min(100, pct)) + "%";
      if (job.status !== "error" && job.status !== "cancelled") {
        fill.style.background = "#16a34a";
      }
      track.appendChild(fill);

      const total = Number(job.total_bytes || 0);
      const done = Number(job.downloaded_bytes || 0);
      const rem = total > 0 ? Math.max(0, total - done) : Number(job.remaining_bytes || 0);

      const metrics = document.createElement("div");
      metrics.className = "cd-metrics";
      metrics.append(
        makeMetric("File size:", total > 0 ? fmtBytes(total) : "Calc..."),
        makeMetric("Speed:", job.status === "downloading" ? fmtSpeed(job.speed_bps) : "--"),
        makeMetric("Downloaded:", fmtBytes(done) + " (" + pct.toFixed(1) + "%)"),
        makeMetric("Time left:", job.status === "downloading" ? fmtEta(job.eta_seconds) : job.status === "completed" ? "0 sec" : "--:--"),
        makeMetric("Remaining:", total > 0 ? fmtBytes(rem) : "--"),
        makeMetric("Resume:", job.resumable === false ? "Limited" : "Yes")
      );

      const optLabel = document.createElement("label");
      optLabel.style.display = "flex";
      optLabel.style.alignItems = "center";
      optLabel.style.gap = "6px";
      optLabel.style.fontSize = "10px";
      optLabel.style.color = "#cbd5e1";
      optLabel.style.margin = "5px 0 3px";
      optLabel.style.cursor = "pointer";
      const optChk = document.createElement("input");
      optChk.type = "checkbox";
      optChk.checked = job.show_actions_on_complete !== false;
      optChk.style.accentColor = "#16a34a";
      optChk.style.margin = "0";
      optChk.addEventListener("change", () => {
        safeSendMessage(
          { type: "CLIPDESK_SET_AFTER_ACTION", job_id: job.id, show_actions: optChk.checked },
          pollJobsOnce
        );
      });
      const optTxt = document.createElement("span");
      optTxt.textContent = "Show Open File / Folder options on complete";
      optLabel.append(optChk, optTxt);

      const actions = document.createElement("div");
      actions.className = "cd-job-actions";
      actions.style.flexWrap = "wrap";
      actions.style.gap = "5px";
      const st = document.createElement("span");
      st.className =
        "cd-status-text" +
        (job.status === "completed" ? " done" : job.status === "error" || job.status === "cancelled" ? " err" : "");
      st.textContent =
        job.status === "downloading"
          ? "Receiving data..."
          : job.status === "connecting"
          ? "Connecting..."
          : job.status === "merging"
          ? "Finalizing / merging..."
          : job.status === "completed"
          ? (job.warning ? "Done (" + job.warning + ")" : "Done")
          : job.status === "cancelled"
          ? "Cancelled"
          : job.status === "error"
          ? "Error: " + String(job.error || "").slice(0, 42)
          : "Queued";
      actions.appendChild(st);

      if (isActiveStatus(job.status)) {
        const cBtn = document.createElement("button");
        cBtn.type = "button";
        cBtn.className = "cd-small-btn danger";
        cBtn.textContent = "Cancel";
        cBtn.addEventListener("click", () => {
          safeSendMessage({ type: "CLIPDESK_CANCEL", job_id: job.id }, pollJobsOnce);
        });
        actions.appendChild(cBtn);
      } else if (job.status === "completed" && job.show_actions_on_complete !== false) {
        const btnWrap = document.createElement("div");
        btnWrap.style.display = "inline-flex";
        btnWrap.style.gap = "4px";
        btnWrap.style.flexWrap = "wrap";

        const openFileBtn = document.createElement("button");
        openFileBtn.type = "button";
        openFileBtn.className = "cd-small-btn";
        openFileBtn.style.background = "#16a34a";
        openFileBtn.style.color = "#fff";
        openFileBtn.textContent = "Open File";
        openFileBtn.addEventListener("click", () => {
          safeSendMessage({ type: "CLIPDESK_OPEN_FILE", job_id: job.id });
        });

        const fBtn = document.createElement("button");
        fBtn.type = "button";
        fBtn.className = "cd-small-btn";
        fBtn.textContent = "Open Folder";
        fBtn.addEventListener("click", () => {
          safeSendMessage({ type: "CLIPDESK_REVEAL_FILE", job_id: job.id });
        });

        const locBtn = document.createElement("button");
        locBtn.type = "button";
        locBtn.className = "cd-small-btn";
        locBtn.textContent = "Show Location";
        locBtn.addEventListener("click", () => {
          if (shownLocations.has(job.id)) {
            shownLocations.delete(job.id);
          } else {
            shownLocations.add(job.id);
            if (job.file_path && navigator.clipboard) {
              navigator.clipboard.writeText(job.file_path).catch(() => {});
            }
          }
          renderJobs(lastJobs);
        });

        btnWrap.append(openFileBtn, fBtn, locBtn);
        actions.appendChild(btnWrap);
      }

      card.append(top, track, metrics, optLabel, actions);

      if (job.status === "completed" && job.show_actions_on_complete !== false && shownLocations.has(job.id)) {
        const locBox = document.createElement("div");
        locBox.style.marginTop = "4px";
        locBox.style.padding = "4px 6px";
        locBox.style.background = "rgba(15,23,42,0.85)";
        locBox.style.border = "1px solid rgba(148,163,184,0.25)";
        locBox.style.borderRadius = "4px";
        locBox.style.fontFamily = "Consolas, monospace";
        locBox.style.fontSize = "10px";
        locBox.style.color = "#cbd5e1";
        locBox.style.wordBreak = "break-all";
        locBox.textContent = job.file_path || "Saved inside ClipDesk Downloads folder";
        card.appendChild(locBox);
      }

      body.appendChild(card);
    });

    if (!userClosedWindow && visibleJobs.length > 0) {
      win.classList.add("visible");
    }
  }

  function pollJobsOnce() {
    if (document.hidden || contextDead) return;
    safeSendMessage({ type: "CLIPDESK_JOBS" }, (res) => {
      if (!res?.ok || !Array.isArray(res.data?.jobs)) {
        return;
      }
      const jobs = res.data.jobs;
      renderJobs(jobs);
      const hasActive = jobs.some((j) => isActiveStatus(j.status));
      if (!hasActive && pollTimer) {
        clearInterval(pollTimer);
        pollTimer = null;
      }
    });
  }

  function startPolling() {
    pollJobsOnce();
    if (!pollTimer) {
      pollTimer = setInterval(pollJobsOnce, 900);
    }
  }

  function sendDownload(formatLabel, mainBtn, labelSpan) {
    if (sendingDownload) return;
    sendingDownload = true;

    const url = location.href;
    const title = getVideoTitle();

    mainBtn.classList.remove("clipdesk-ok", "clipdesk-err");
    labelSpan.textContent = "Starting...";

    safeSendMessage(
      {
        type: "CLIPDESK_DOWNLOAD",
        url,
        format: formatLabel,
        title,
      },
      (res) => {
        sendingDownload = false;
        if (!res?.ok) {
          mainBtn.classList.add("clipdesk-err");
          labelSpan.textContent = res?.invalidated ? "Refresh tab (F5)" : "Open ClipDesk App";
          setTimeout(() => {
            if (!contextDead) {
              mainBtn.classList.remove("clipdesk-err");
              labelSpan.textContent = "Download this video";
            }
          }, 3200);
          return;
        }

        mainBtn.classList.add("clipdesk-ok");
        labelSpan.textContent = "Downloading ✓";
        userClosedWindow = false;
        const win = ensureProgressWindow();
        win.classList.add("visible");
        win.classList.remove("minimized");
        startPolling();

        setTimeout(() => {
          mainBtn.classList.remove("clipdesk-ok");
          labelSpan.textContent = "Download this video";
        }, 2000);
      }
    );
  }

  function createBar() {
    const bar = document.createElement("div");
    bar.id = BAR_ID;

    const group = document.createElement("div");
    group.className = "clipdesk-btn-group";

    const mainBtn = document.createElement("button");
    mainBtn.type = "button";
    mainBtn.className = "clipdesk-main-btn";
    mainBtn.title = "Pick quality & start fast download (" + DEFAULT_FORMAT + ")";

    const icon = document.createElementNS("http://www.w3.org/2000/svg", "svg");
    icon.setAttribute("width", "13");
    icon.setAttribute("height", "13");
    icon.setAttribute("viewBox", "0 0 24 24");
    icon.setAttribute("fill", "none");
    icon.setAttribute("stroke", "currentColor");
    icon.setAttribute("stroke-width", "2.4");
    icon.setAttribute("stroke-linecap", "round");
    icon.setAttribute("stroke-linejoin", "round");
    icon.innerHTML =
      '<path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="7 10 12 15 17 10"/><line x1="12" y1="15" x2="12" y2="3"/>';

    const labelSpan = document.createElement("span");
    labelSpan.textContent = "Download this video";
    mainBtn.append(icon, labelSpan);

    const caretBtn = document.createElement("button");
    caretBtn.type = "button";
    caretBtn.className = "clipdesk-caret-btn";
    caretBtn.setAttribute("aria-label", "Choose quality");
    caretBtn.textContent = "▾";

    const menu = document.createElement("div");
    menu.className = "clipdesk-menu";

    const header = document.createElement("div");
    header.className = "clipdesk-menu-header";
    header.textContent = APP_NAME + " · Pick Quality";
    menu.appendChild(header);

    const listWrap = document.createElement("div");
    menu.appendChild(listWrap);

    function renderMenuItems(items, statusNote) {
      header.textContent = statusNote ? APP_NAME + " · " + statusNote : APP_NAME + " · Pick Quality";
      listWrap.textContent = "";
      items.forEach((fmt) => {
        const item = document.createElement("button");
        item.type = "button";
        item.className = "clipdesk-menu-item";
        const left = document.createElement("span");
        left.textContent = fmt.label;
        const right = document.createElement("span");
        right.className = "cd-tag clipdesk-menu-tag";
        right.textContent = fmt.tag || "";
        item.append(left, right);

        item.addEventListener("click", (e) => {
          e.stopPropagation();
          menu.classList.remove("open");
          sendDownload(fmt.label, mainBtn, labelSpan);
        });
        listWrap.appendChild(item);
      });
    }

    renderMenuItems(DEFAULT_FORMATS, "Pick Quality");

    function triggerProbeOnOpen() {
      const curUrl = location.href;
      if (probedUrl === curUrl && probedFormats) {
        renderMenuItems(probedFormats, "Detected Quality");
        return;
      }
      // Show usable quality buttons right away (never block clicking!)
      if (probing || probeAttemptedUrl === curUrl) {
        return;
      }
      probing = true;
      probeAttemptedUrl = curUrl;
      header.textContent = APP_NAME + " · Checking sizes (click any to start)";
      safeSendMessage({ type: "CLIPDESK_PROBE", url: curUrl }, (res) => {
        probing = false;
        if (location.href !== curUrl) return;
        if (res?.ok && res.data?.ok && Array.isArray(res.data.resolutions) && res.data.resolutions.length > 0) {
          probedUrl = curUrl;
          probedFormats = res.data.resolutions;
          const origTxt = res.data.original_height ? res.data.original_height + "p Original" : "Detected";
          if (menu.classList.contains("open")) {
            renderMenuItems(probedFormats, origTxt);
          }
        } else if (menu.classList.contains("open")) {
          header.textContent = res?.offline ? APP_NAME + " · Start ClipDesk App first" : APP_NAME + " · Pick Quality";
        }
      }, 0);
    }

    const showProgItem = document.createElement("button");
    showProgItem.type = "button";
    showProgItem.className = "clipdesk-menu-item";
    showProgItem.style.borderTop = "1px solid rgba(255,255,255,0.08)";
    showProgItem.style.marginTop = "3px";
    showProgItem.textContent = "Show Progress Window";
    showProgItem.addEventListener("click", (e) => {
      e.stopPropagation();
      menu.classList.remove("open");
      userClosedWindow = false;
      const win = ensureProgressWindow();
      win.classList.add("visible");
      win.classList.remove("minimized");
      startPolling();
      if (lastJobs.length === 0) {
        pollJobsOnce();
      }
    });
    menu.appendChild(showProgItem);

    function toggleMenu(e) {
      e.stopPropagation();
      const willOpen = !menu.classList.contains("open");
      menu.classList.toggle("open");
      if (willOpen) {
        if (probedUrl === location.href && probedFormats) {
          renderMenuItems(probedFormats, "Detected Quality");
        } else {
          renderMenuItems(DEFAULT_FORMATS, "Pick Quality");
          triggerProbeOnOpen();
        }
      }
    }

    mainBtn.addEventListener("click", toggleMenu);
    caretBtn.addEventListener("click", toggleMenu);

    document.addEventListener("click", (e) => {
      if (!bar.contains(e.target)) {
        menu.classList.remove("open");
      }
    });

    group.append(mainBtn, caretBtn);
    bar.append(group, menu);
    return bar;
  }

  function handleUrlChangeIfNeeded() {
    if (location.href === lastNavUrl) return;
    lastNavUrl = location.href;
    probing = false;
    probedUrl = "";
    probedFormats = null;
    probeAttemptedUrl = "";
    const bar = document.getElementById(BAR_ID);
    const menu = bar?.querySelector(".clipdesk-menu");
    if (menu) menu.classList.remove("open");
  }

  function mountBar() {
    handleUrlChangeIfNeeded();
    const existing = document.getElementById(BAR_ID);
    if (!isVideoPage()) {
      if (existing) existing.remove();
      return;
    }

    const container = findPlayerContainer();
    const bar = existing || createBar();

    if (container) {
      if (bar.parentElement !== container) {
        if (getComputedStyle(container).position === "static") {
          container.style.position = "relative";
        }
        bar.classList.remove("clipdesk-fixed");
        container.appendChild(bar);
      }
    } else if (bar.parentElement !== document.body || !bar.classList.contains("clipdesk-fixed")) {
      bar.classList.add("clipdesk-fixed");
      if (bar.parentElement !== document.body) {
        document.body.appendChild(bar);
      }
    }
  }

  function scheduleNavMounts() {
    mountBar();
    setTimeout(mountBar, 180);
    setTimeout(mountBar, 650);
  }

  window.addEventListener("yt-navigate-finish", scheduleNavMounts, { passive: true });
  window.addEventListener("yt-page-data-updated", scheduleNavMounts, { passive: true });
  window.addEventListener("popstate", scheduleNavMounts, { passive: true });

  // Ultra-lightweight O(1) presence check without any MutationObserver DOM overhead
  guardTimer = setInterval(() => {
    if (document.hidden || contextDead) return;
    handleUrlChangeIfNeeded();
    if (!isVideoPage()) {
      const existing = document.getElementById(BAR_ID);
      if (existing) existing.remove();
      return;
    }
    const existing = document.getElementById(BAR_ID);
    const container = findPlayerContainer();
    if (!existing || !existing.isConnected || (container && existing.parentElement !== container)) {
      mountBar();
    }
  }, 1500);

  scheduleNavMounts();

  // Resume floating progress window only if downloads are already running in the PC app
  safeSendMessage({ type: "CLIPDESK_HEALTH" }, (res) => {
    if (res?.ok && Number(res.data?.active || 0) > 0) {
      startPolling();
    }
  }, 0);
})();

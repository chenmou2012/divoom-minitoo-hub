/* Divoom MiniToo Hub — Pure Vanilla JS Control Center */

(() => {
  "use strict";

  // ==================== STATIC CATALOGS (MATCHING BACKEND) ====================

  const LYRIC_BG_SWATCHES = [
    "linear-gradient(135deg,#181c24,#2c3240)",
    "linear-gradient(135deg,#1b2838,#31475e)",
    "linear-gradient(135deg,#2b1d12,#7a4514)",
    "linear-gradient(135deg,#102a22,#1f6f54)",
    "linear-gradient(135deg,#331a1e,#8c2e3b)",
    "linear-gradient(135deg,#23241d,#5c5a27)",
    "linear-gradient(135deg,#122229,#265c6b)",
    "linear-gradient(135deg,#2e2018,#b36a1f)",
    "linear-gradient(135deg,#191919,#3d3d3d)",
    "linear-gradient(135deg,#0f2027,#2c5364)",
    "linear-gradient(135deg,#3b1d18,#b84b2c)",
    "linear-gradient(135deg,#11261c,#2ca679)",
    "linear-gradient(135deg,#241c13,#ffb020)",
    "linear-gradient(135deg,#1c212b,#4b6584)",
    "linear-gradient(135deg,#2a161a,#ff5b6e)",
    "linear-gradient(135deg,#132a28,#2ce5a7)",
    "linear-gradient(135deg,#29241b,#9e8152)",
    "linear-gradient(135deg,#1c2529,#457b9d)",
    "linear-gradient(135deg,#301e12,#d97706)",
    "linear-gradient(135deg,#18241d,#3a6b4c)",
    "linear-gradient(135deg,#101115,#3b404e)",
  ];

  const LYRIC_EFFECTS = ["静态", "逐行滚动", "卡拉OK", "弹跳律动", "打字机", "淡入淡出"];

  const WEATHER_ICONS = [
    { code: 1, ico: "☀", name: "晴·日" },
    { code: 2, ico: "🌤", name: "少云·日" },
    { code: 3, ico: "⛅", name: "多云·日" },
    { code: 4, ico: "☁", name: "阴·日" },
    { code: 5, ico: "🌦", name: "阵雨·日" },
    { code: 6, ico: "🌧", name: "雨·日" },
    { code: 7, ico: "⛈", name: "雷暴·日" },
    { code: 8, ico: "🌨", name: "雪·日" },
    { code: 9, ico: "🌫", name: "雾·日" },
    { code: 10, ico: "🌙", name: "晴·夜" },
    { code: 11, ico: "🌙", name: "少云·夜" },
    { code: 12, ico: "☁", name: "多云·夜" },
    { code: 13, ico: "☁", name: "阴·夜" },
    { code: 14, ico: "🌧", name: "阵雨·夜" },
    { code: 15, ico: "🌧", name: "雨·夜" },
    { code: 16, ico: "⛈", name: "雷暴·夜" },
    { code: 17, ico: "❄", name: "雪·夜" },
    { code: 18, ico: "🌫", name: "雾·夜" },
  ];

  // Exact Constant.NOTIFICATION codes from minitoo/tools.py (0..23)
  const NOTIFY_ICONS = [
    [0, "Kakao"], [1, "Instagram"], [2, "Snapchat"], [3, "Facebook"],
    [4, "Twitter"], [5, "来电"], [6, "未接来电"], [7, "WhatsApp"],
    [8, "短信"], [9, "Skype"], [10, "LINE"], [11, "微信"],
    [12, "QQ"], [13, "Divoom"], [14, "Viber"], [15, "Messenger"],
    [16, "OK"], [17, "VK"], [18, "Telegram"], [19, "TikTok"],
    [20, "Discord"], [21, "GroupMe"], [22, "抖音"], [23, "TamTam"],
  ];

  // Exact GameTypeV5 catalog from minitoo/tools.py (1..15)
  const GAMES = [
    [1, "老虎机", "Slot"],
    [2, "骰子", "Dice"],
    [3, "神奇8号球", "8-Ball"],
    [4, "接球", "Catch"],
    [5, "小鸟", "Little Bird"],
    [6, "贪吃蛇", "Snake"],
    [7, "赛车", "Racing Car"],
    [8, "垃圾分类", "Rubbish Sort"],
    [9, "游戏 #9", "Game 10"],
    [10, "游戏 #10", "Game 11"],
    [11, "游戏 #11", "Game 12"],
    [12, "游戏 #12", "Game 13"],
    [13, "游戏 #13", "Game 14"],
    [14, "游戏 #14", "Game 15"],
    [15, "游戏 #15", "Game 16"],
  ];

  const WHITE_NOISE_LABELS = ["雨声", "雷声", "海浪", "篝火", "森林", "风声", "虫鸣", "溪流"];

  const MIXER_TRACKS = [
    [1, "鼓点", "DRUM"],
    [2, "打击乐", "PERC"],
    [3, "贝斯", "BASS"],
    [4, "旋律", "MEL"],
    [5, "循环", "LOOP"],
    [6, "音效", "FX"],
    [7, "合成器", "SYN"],
    [8, "人声", "VOX"],
  ];

  const MIXER_INSTRUMENTS = [
    [1, "钢琴 Piano"],
    [2, "XY 控板"],
    [3, "鼓组 Drum"],
    [4, "铃音 Bell"],
    [5, "管弦乐 Orch"],
    [6, "管乐 Wind"],
    [7, "奥尔夫 Orff"],
  ];

  // Exact order from minitoo/settings.py
  const LANGUAGES = [
    "English", "简体中文", "繁體中文", "日本語", "Deutsch", "ภาษาไทย",
    "Русский", "한국어", "Tiếng Việt", "Français", "Türkçe", "Español",
    "Português", "Bahasa Indonesia", "Italiano", "Україна", "Svenska", "Dansk",
  ];

  const DATE_FORMATS = [
    "yyyy-mm-dd", "dd-mm-yyyy", "mm-dd-yyyy",
    "yyyy.mm.dd", "dd.mm.yyyy", "mm.dd.yyyy",
  ];

  const AGENT_STATES = [
    ["idle", "待机 idle"],
    ["thinking", "思考中 thinking"],
    ["coding", "写代码 coding"],
    ["running", "运行中 running"],
    ["waiting", "等待中 waiting"],
    ["success", "已完成 success"],
    ["error", "报错了 error"],
  ];

  const WEEK_CHARS = ["日", "一", "二", "三", "四", "五", "六"];

  // ==================== APP STATE ====================

  const state = {
    activeTab: "visual",
    connected: false,
    screenOn: true,
    mediaFile: null,
    mediaDataB64: "",
    lyricBg: 0,
    lyricEffect: 0,
    weatherCode: 1,
    eqPos: 0,
    notifyIcon: 11, // default WeChat
    scoreboard: { on_off: 1, red: 0, blue: 0 },
    delaySeconds: 0,
    powerSlots: Array.from({ length: 9 }, (_, i) => ({
      slot: i, enable: false, mode: 1, hour: 8, minute: 0, week_mask: 0, rgb: [255, 176, 32],
    })),
    editingSlot: null,
    selectedGameId: 6,
    pressedGameKeys: new Set(),
    activeSchedSubtab: "tomato",
    schedules: { tomato: [], alarm: [], planner: [], memorial: [] },
    wnVolumes: [0, 0, 0, 0, 0, 0, 0, 0],
    wnTime: 0,
    mixerTab: 1,
    mixerPadState: {},
    agentState: "idle",
    lockTime: 0,
    autoOffMin: 0,
    clearStorageArmed: false,
    clearStorageTimer: null,
    logOpen: false,
    logPaused: false,
    logFilter: "ALL",
    lastLogs: [],
    clearedLogCount: 0,
  };

  // ==================== HELPERS ====================

  const $ = (sel, root = document) => root.querySelector(sel);
  const $$ = (sel, root = document) => Array.from(root.querySelectorAll(sel));

  async function api(path, options = {}) {
    const opts = {
      method: options.method || "GET",
      headers: { "Content-Type": "application/json", ...(options.headers || {}) },
    };
    if (options.body !== undefined) {
      opts.body = typeof options.body === "string" ? options.body : JSON.stringify(options.body);
    }
    const res = await fetch(path, opts);
    let data = {};
    const ct = res.headers.get("content-type") || "";
    if (ct.includes("application/json")) {
      try {
        data = await res.json();
      } catch {
        data = {};
      }
    } else {
      const txt = await res.text();
      data = { raw: txt };
    }
    if (!res.ok) {
      throw new Error(data.error || data.detail || data.message || `HTTP ${res.status}`);
    }
    return data;
  }

  function toast(msg, type = "info") {
    const stack = $("#toast-stack");
    const el = document.createElement("div");
    el.className = `toast ${type}`;
    el.textContent = msg;
    stack.appendChild(el);
    setTimeout(() => {
      el.style.opacity = "0";
      el.style.transform = "translateX(12px)";
      el.style.transition = "all 0.2s";
      setTimeout(() => el.remove(), 220);
    }, 2800);
  }

  function escapeHtml(str) {
    return String(str ?? "").replace(/[&<>"']/g, (ch) => ({
      "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
    }[ch]));
  }

  function rgbToHex(rgb) {
    if (!Array.isArray(rgb) || rgb.length < 3) return "#ffb020";
    return "#" + rgb.slice(0, 3).map((n) => Math.max(0, Math.min(255, n | 0)).toString(16).padStart(2, "0")).join("");
  }

  function hexToRgb(hex) {
    const clean = String(hex || "#ffb020").replace("#", "");
    return [
      parseInt(clean.slice(0, 2), 16) || 0,
      parseInt(clean.slice(2, 4), 16) || 0,
      parseInt(clean.slice(4, 6), 16) || 0,
    ];
  }

  function drawBase64ToCanvas(canvas, b64) {
    if (!canvas || !b64) return;
    const ctx = canvas.getContext("2d");
    const img = new Image();
    img.onload = () => {
      ctx.imageSmoothingEnabled = false;
      ctx.clearRect(0, 0, canvas.width, canvas.height);
      ctx.drawImage(img, 0, 0, canvas.width, canvas.height);
    };
    img.src = b64.startsWith("data:") ? b64 : `data:image/png;base64,${b64}`;
  }

  function initPlaceholderCanvas(canvas, text) {
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    ctx.fillStyle = "#0b0d11";
    ctx.fillRect(0, 0, 128, 128);
    ctx.strokeStyle = "#222631";
    ctx.lineWidth = 2;
    ctx.strokeRect(4, 4, 120, 120);
    ctx.fillStyle = "#525866";
    ctx.font = "bold 10px monospace";
    ctx.textAlign = "center";
    ctx.fillText(text, 64, 68);
  }

  function setActiveInGroup(container, selector, matchEl) {
    $$(selector, container).forEach((el) => el.classList.toggle("active", el === matchEl));
  }

  // ==================== TOP BAR & CONNECTION ====================

  function updateConnectionUI(info) {
    state.connected = !!info.connected;
    const pill = $("#conn-pill");
    const led = $("#conn-led");
    const lbl = $("#conn-label");
    const btn = $("#btn-connect");
    const side = $("#sidebar-state");

    pill.classList.toggle("connected", state.connected);
    led.className = state.connected ? "led led-mint" : "led led-off";
    lbl.textContent = state.connected ? "已连接" : "未连接";
    btn.textContent = state.connected ? "断开设备" : "连接设备";
    btn.classList.toggle("btn-danger", state.connected);
    btn.classList.toggle("btn-accent", !state.connected);
    side.textContent = state.connected ? "ONLINE" : "IDLE";

    if (info.address) $("#conn-mac").textContent = info.address;
  }

  async function refreshStatus() {
    try {
      const data = await api("/api/status");
      updateConnectionUI(data);
    } catch {
      // Server may be starting
    }
  }

  function initTopbar() {
    $("#btn-connect").addEventListener("click", async () => {
      const btn = $("#btn-connect");
      btn.disabled = true;
      try {
        if (state.connected) {
          await api("/api/disconnect", { method: "POST" });
          toast("已断开 MiniToo 连接", "info");
        } else {
          await api("/api/connect", { method: "POST" });
          toast("MiniToo 蓝牙连接成功", "ok");
        }
        await refreshStatus();
      } catch (e) {
        toast(`连接操作失败: ${e.message}`, "err");
      } finally {
        btn.disabled = false;
      }
    });

    const qb = $("#quick-bright");
    let qbTimer = null;
    qb.addEventListener("input", () => {
      $("#quick-bright-val").textContent = `${qb.value}%`;
      $("#set-bright").value = qb.value;
      $("#set-bright-val").textContent = `${qb.value}%`;
      clearTimeout(qbTimer);
      qbTimer = setTimeout(async () => {
        try {
          await api("/api/settings/brightness", { method: "POST", body: { level: Number(qb.value) } });
        } catch (e) {
          toast(`亮度设置失败: ${e.message}`, "err");
        }
      }, 150);
    });

    $("#btn-quick-screen").addEventListener("click", async () => {
      const next = !state.screenOn;
      try {
        await api("/api/settings/screen", { method: "POST", body: { on: next } });
        setScreenBtnUI(next);
        toast(next ? "屏幕已开启" : "屏幕已熄灭", "ok");
      } catch (e) {
        toast(`开关屏失败: ${e.message}`, "err");
      }
    });

    $("#btn-quick-sync-time").addEventListener("click", async () => {
      try {
        await api("/api/settings/sync-time", { method: "POST" });
        toast("系统时间已同步到 MiniToo", "ok");
      } catch (e) {
        toast(`对时失败: ${e.message}`, "err");
      }
    });

    $("#btn-toggle-logs").addEventListener("click", () => toggleLogDrawer());
  }

  function setScreenBtnUI(on) {
    state.screenOn = !!on;
    const btn = $("#btn-quick-screen");
    btn.classList.toggle("is-on", state.screenOn);
    $("#quick-screen-led").className = state.screenOn ? "led led-mint" : "led led-off";
    $("#quick-screen-text").textContent = state.screenOn ? "屏幕开" : "屏幕关";
  }

  // ==================== NAVIGATION ====================

  function switchTab(tab) {
    if (state.activeTab === "arcade" && tab !== "arcade") {
      releaseAllArcadeKeys();
    }
    state.activeTab = tab;
    $$(".nav-item").forEach((el) => el.classList.toggle("active", el.dataset.tab === tab));
    $$(".panel-view").forEach((el) => el.classList.toggle("active", el.id === `tab-${tab}`));
    updateArcadeKbdBadge();

    if (tab === "companion") {
      refreshDashboardStatus();
      refreshAgentStatus();
    } else if (tab === "schedules") {
      loadSchedules();
    } else if (tab === "settings") {
      loadSettings();
    }
  }

  function initNavigation() {
    $$(".nav-item").forEach((btn) => {
      btn.addEventListener("click", () => switchTab(btn.dataset.tab));
    });
  }

  // ==================== TAB 1: VISUAL & DISPLAY ====================

  function initVisualTab() {
    // Target radio keycaps
    $$(".radio-key", $("#media-target-group")).forEach((lbl) => {
      lbl.addEventListener("click", () => {
        setActiveInGroup($("#media-target-group"), ".radio-key", lbl);
        lbl.querySelector("input").checked = true;
      });
    });

    // Grid overlay toggle
    $("#media-grid-toggle").addEventListener("change", (e) => {
      $("#media-grid-overlay").classList.toggle("hidden", !e.target.checked);
    });

    // File picker & drag-drop
    const stage = $("#media-stage");
    const fileInput = $("#media-file-input");

    stage.addEventListener("click", () => fileInput.click());
    $("#btn-pick-media").addEventListener("click", () => fileInput.click());

    stage.addEventListener("dragover", (e) => {
      e.preventDefault();
      stage.classList.add("dragover");
    });
    stage.addEventListener("dragleave", () => stage.classList.remove("dragover"));
    stage.addEventListener("drop", (e) => {
      e.preventDefault();
      stage.classList.remove("dragover");
      const file = e.dataTransfer?.files?.[0];
      if (file) handleMediaFile(file);
    });

    fileInput.addEventListener("change", () => {
      const file = fileInput.files?.[0];
      if (file) handleMediaFile(file);
    });

    $("#btn-clear-media").addEventListener("click", () => {
      state.mediaFile = null;
      state.mediaDataB64 = "";
      fileInput.value = "";
      const ctx = $("#media-preview-canvas").getContext("2d");
      ctx.clearRect(0, 0, 128, 128);
      $("#media-drop-hint").classList.remove("hidden");
      $("#media-file-meta").textContent = "尚未选择文件 · 128×128 PX";
      $("#media-upload-status").textContent = "";
    });

    $("#btn-media-upload").addEventListener("click", async () => {
      if (!state.mediaDataB64) {
        toast("请先选择或拖入图片 / GIF 文件", "err");
        return;
      }
      const target = $('input[name="media-target"]:checked')?.value || "live";
      const payload = {
        target,
        filename: state.mediaFile?.name || "upload.png",
        data_b64: state.mediaDataB64,
        size: Number($("#media-size").value) || 128,
        fps: Number($("#media-fps").value) || 10,
        speed: Number($("#media-speed").value) || 100,
        max_frames: Number($("#media-max-frames").value) || 48,
        posterize_bits: Number($("#media-posterize").value) || 0,
        codec: $("#media-codec").value || "zstd",
      };
      const btn = $("#btn-media-upload");
      btn.disabled = true;
      $("#media-upload-status").textContent = "推送中…";
      try {
        const res = await api("/api/media/upload", { method: "POST", body: payload });
        $("#media-upload-status").textContent = `已发送 (${target})`;
        toast(`媒体推送完成 → ${target}`, "ok");
        if (res.preview_b64) drawBase64ToCanvas($("#media-preview-canvas"), res.preview_b64);
      } catch (e) {
        $("#media-upload-status").textContent = "失败";
        toast(`媒体推送失败: ${e.message}`, "err");
      } finally {
        btn.disabled = false;
      }
    });

    $("#btn-gif-speed").addEventListener("click", async () => {
      try {
        const speed = Number($("#gif-speed-input").value) || 100;
        await api("/api/media/gif-speed", { method: "POST", body: { speed } });
        toast(`动画速度已设为 ${speed} ms`, "ok");
      } catch (e) {
        toast(`改速失败: ${e.message}`, "err");
      }
    });

    $("#btn-photo-cancel").addEventListener("click", async () => {
      try {
        await api("/api/media/photo-cancel", { method: "POST" });
        toast("已发送取消推图指令", "info");
      } catch (e) {
        toast(`取消推图失败: ${e.message}`, "err");
      }
    });

    // Lyric backgrounds (0..20) & effects (0..5)
    const bgGrid = $("#lyric-bg-grid");
    LYRIC_BG_SWATCHES.forEach((bg, idx) => {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = `swatch-btn ${idx === 0 ? "active" : ""}`;
      btn.style.background = bg;
      btn.textContent = String(idx).padStart(2, "0");
      btn.title = `歌词背景 #${idx}`;
      btn.addEventListener("click", () => {
        state.lyricBg = idx;
        setActiveInGroup(bgGrid, ".swatch-btn", btn);
        updateLyricStatus();
      });
      bgGrid.appendChild(btn);
    });

    const effGroup = $("#lyric-effect-group");
    LYRIC_EFFECTS.forEach((name, idx) => {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = `chip-btn ${idx === 0 ? "active" : ""}`;
      btn.textContent = `${idx}: ${name}`;
      btn.addEventListener("click", () => {
        state.lyricEffect = idx;
        setActiveInGroup(effGroup, ".chip-btn", btn);
        updateLyricStatus();
      });
      effGroup.appendChild(btn);
    });

    $("#btn-lyric-enter").addEventListener("click", async () => {
      try {
        await api("/api/lyric/enter", { method: "POST" });
        toast("已进入歌词显示模式", "ok");
      } catch (e) {
        toast(`进入歌词失败: ${e.message}`, "err");
      }
    });

    $("#btn-lyric-get").addEventListener("click", async () => {
      try {
        const res = await api("/api/lyric/config");
        const bg = res.background ?? res.Background ?? state.lyricBg;
        const eff = res.text_effect ?? res.TextEffect ?? state.lyricEffect;
        state.lyricBg = Number(bg) || 0;
        state.lyricEffect = Number(eff) || 0;
        $$(".swatch-btn", bgGrid).forEach((el, i) => el.classList.toggle("active", i === state.lyricBg));
        $$(".chip-btn", effGroup).forEach((el, i) => el.classList.toggle("active", i === state.lyricEffect));
        updateLyricStatus();
        toast("已读取歌词配置", "ok");
      } catch (e) {
        toast(`读取歌词配置失败: ${e.message}`, "err");
      }
    });

    $("#btn-lyric-apply").addEventListener("click", async () => {
      try {
        await api("/api/lyric/config", {
          method: "POST",
          body: { background: state.lyricBg, text_effect: state.lyricEffect },
        });
        toast(`歌词配置已应用 (BG ${state.lyricBg} / 特效 ${state.lyricEffect})`, "ok");
      } catch (e) {
        toast(`应用歌词配置失败: ${e.message}`, "err");
      }
    });

    // Weather (#5)
    const wSlider = $("#weather-temp-slider");
    const wNum = $("#weather-temp");
    const syncTemp = (val) => {
      wSlider.value = val;
      wNum.value = val;
      $("#weather-temp-val").textContent = `${val}°C`;
    };
    wSlider.addEventListener("input", () => syncTemp(wSlider.value));
    wNum.addEventListener("input", () => syncTemp(wNum.value));

    const wGrid = $("#weather-icon-grid");
    WEATHER_ICONS.forEach((w) => {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = `weather-btn ${w.code === 1 ? "active" : ""}`;
      btn.innerHTML = `<span class="w-ico">${w.ico}</span><span>${w.code} ${w.name}</span>`;
      btn.addEventListener("click", () => {
        state.weatherCode = w.code;
        setActiveInGroup(wGrid, ".weather-btn", btn);
        $("#weather-status").textContent = `代码: ${w.code} (${w.name})`;
      });
      wGrid.appendChild(btn);
    });

    $("#btn-weather-send").addEventListener("click", async () => {
      try {
        const temp = Number(wNum.value) || 0;
        await api("/api/weather/send", { method: "POST", body: { temp, code: state.weatherCode } });
        toast(`天气已推送: ${temp}°C / 图标 ${state.weatherCode}`, "ok");
      } catch (e) {
        toast(`推送天气失败: ${e.message}`, "err");
      }
    });

    $("#btn-weather-auto").addEventListener("click", async () => {
      const city = $("#weather-city").value.trim() || "Shanghai";
      try {
        const res = await api("/api/weather/auto", { method: "POST", body: { city } });
        toast(`已获取并推送 ${city} 天气`, "ok");
        if (res.temp !== undefined) syncTemp(Math.round(res.temp));
        if (res.code !== undefined) {
          state.weatherCode = res.code;
          const match = WEATHER_ICONS.find((w) => w.code === res.code);
          $$(".weather-btn", wGrid).forEach((el, idx) => el.classList.toggle("active", WEATHER_ICONS[idx].code === res.code));
          $("#weather-status").textContent = `代码: ${res.code}${match ? ` (${match.name})` : ""}`;
        }
      } catch (e) {
        toast(`自动天气拉取失败: ${e.message}`, "err");
      }
    });

    // EQ & Clock (#7, #8)
    const eqGrid = $("#eq-pos-grid");
    for (let i = 0; i < 12; i++) {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = `eq-btn ${i === 0 ? "active" : ""}`;
      btn.textContent = `EQ ${i}`;
      btn.addEventListener("click", async () => {
        state.eqPos = i;
        setActiveInGroup(eqGrid, ".eq-btn", btn);
        try {
          await api("/api/eq/position", { method: "POST", body: { position: i } });
          toast(`已切换至 EQ #${i}`, "ok");
        } catch (e) {
          toast(`切换 EQ 失败: ${e.message}`, "err");
        }
      });
      eqGrid.appendChild(btn);
    }

    $("#btn-eq-time").addEventListener("click", async () => {
      try {
        const seconds = Number($("#eq-time-sec").value) || 30;
        await api("/api/eq/time", { method: "POST", body: { seconds } });
        toast(`EQ 时长已设为 ${seconds}s`, "ok");
      } catch (e) {
        toast(`设置 EQ 时长失败: ${e.message}`, "err");
      }
    });

    $("#btn-clock-select").addEventListener("click", async () => {
      try {
        const clock_id = Number($("#clock-id-input").value) || 0;
        await api("/api/clock/select", { method: "POST", body: { clock_id } });
        toast(`已切换表盘 ClockId=${clock_id}`, "ok");
      } catch (e) {
        toast(`切换表盘失败: ${e.message}`, "err");
      }
    });

    $("#btn-clock-startup").addEventListener("click", async () => {
      try {
        const clock_id = Number($("#clock-id-input").value) || 0;
        const on_off = Number($("#clock-startup-onoff").value);
        await api("/api/clock/startup", { method: "POST", body: { clock_id, on_off } });
        toast(`开机表盘已${on_off ? "启用" : "关闭"} (ID=${clock_id})`, "ok");
      } catch (e) {
        toast(`设置开机表盘失败: ${e.message}`, "err");
      }
    });

    $("#btn-clock-style").addEventListener("click", async () => {
      try {
        const style_id = Number($("#clock-style-id").value) || 0;
        const image_id = $("#clock-style-img").value.trim();
        await api("/api/clock/style", { method: "POST", body: { style_id, image_id } });
        toast(`像素边框已设为 StyleId=${style_id}`, "ok");
      } catch (e) {
        toast(`设置边框失败: ${e.message}`, "err");
      }
    });
  }

  function updateLyricStatus() {
    $("#lyric-status").textContent = `当前: BG ${state.lyricBg} / 特效 ${state.lyricEffect}`;
  }

  function handleMediaFile(file) {
    state.mediaFile = file;
    const reader = new FileReader();
    reader.onload = () => {
      const dataUrl = String(reader.result || "");
      const comma = dataUrl.indexOf(",");
      state.mediaDataB64 = comma >= 0 ? dataUrl.slice(comma + 1) : dataUrl;

      const img = new Image();
      img.onload = () => {
        const canvas = $("#media-preview-canvas");
        const ctx = canvas.getContext("2d");
        ctx.imageSmoothingEnabled = false;
        ctx.fillStyle = "#000";
        ctx.fillRect(0, 0, 128, 128);
        const side = Math.min(img.width, img.height);
        const sx = (img.width - side) / 2;
        const sy = (img.height - side) / 2;
        ctx.drawImage(img, sx, sy, side, side, 0, 0, 128, 128);
        $("#media-drop-hint").classList.add("hidden");
        const kb = (file.size / 1024).toFixed(1);
        $("#media-file-meta").textContent = `${file.name} · ${img.width}×${img.height} · ${kb} KB`;
      };
      img.src = dataUrl;
    };
    reader.readAsDataURL(file);
  }

  // ==================== TAB 2: TOOLS & NOTIFICATIONS ====================

  function initToolsTab() {
    // Notification icon chips (0..23)
    const iconGrid = $("#notify-icon-grid");
    NOTIFY_ICONS.forEach(([id, label]) => {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = `icon-chip ${id === state.notifyIcon ? "active" : ""}`;
      btn.innerHTML = `<span>${label}</span><span class="ic-id">${id}</span>`;
      btn.addEventListener("click", () => {
        state.notifyIcon = id;
        setActiveInGroup(iconGrid, ".icon-chip", btn);
      });
      iconGrid.appendChild(btn);
    });

    $("#btn-notify-send").addEventListener("click", async () => {
      const text = $("#notify-text").value;
      try {
        await api("/api/notify/send", { method: "POST", body: { icon: state.notifyIcon, text } });
        toast(`通知已发送 (图标 #${state.notifyIcon})`, "ok");
      } catch (e) {
        toast(`发送通知失败: ${e.message}`, "err");
      }
    });

    $("#btn-notify-reset").addEventListener("click", async () => {
      try {
        await api("/api/notify/reset", { method: "POST" });
        toast("已重置设备通知", "info");
      } catch (e) {
        toast(`重置通知失败: ${e.message}`, "err");
      }
    });

    $("#btn-notify-color").addEventListener("click", async () => {
      const [r, g, b] = hexToRgb($("#notify-color-picker").value);
      try {
        await api("/api/notify/color", { method: "POST", body: { index: state.notifyIcon, r, g, b } });
        toast(`已设置图标 #${state.notifyIcon} 颜色`, "ok");
      } catch (e) {
        toast(`设置颜色失败: ${e.message}`, "err");
      }
    });

    // Stopwatch (#11)
    $$("[data-sw]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const status = Number(btn.dataset.sw);
        try {
          await api("/api/tool/stopwatch", { method: "POST", body: { status } });
          $("#sw-readout").textContent = status === 1 ? "计时中 / RUN" : status === 0 ? "已暂停 / PAUSE" : "已复位 / RESET";
          toast("秒表指令已发送", "ok");
        } catch (e) {
          toast(`秒表操作失败: ${e.message}`, "err");
        }
      });
    });

    $("#btn-sw-get").addEventListener("click", async () => {
      try {
        const res = await api("/api/tool/stopwatch");
        const st = res.status ?? res.state;
        $("#sw-readout").textContent = st === 1 ? "计时中 / RUN" : st === 0 ? "已暂停 / PAUSE" : `状态: ${JSON.stringify(res)}`;
      } catch (e) {
        toast(`读取秒表失败: ${e.message}`, "err");
      }
    });

    // Countdown (#12)
    $$("[data-cd-preset]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const total = Number(btn.dataset.cdPreset);
        $("#cd-min").value = Math.floor(total / 60);
        $("#cd-sec").value = total % 60;
      });
    });

    const sendCountdown = async (on_off) => {
      const minutes = Number($("#cd-min").value) || 0;
      const seconds = Number($("#cd-sec").value) || 0;
      try {
        await api("/api/tool/countdown", { method: "POST", body: { on_off, minutes, seconds } });
        toast(on_off ? `倒计时已启动: ${minutes}分${seconds}秒` : "倒计时已停止", "ok");
      } catch (e) {
        toast(`倒计时失败: ${e.message}`, "err");
      }
    };
    $("#btn-cd-start").addEventListener("click", () => sendCountdown(1));
    $("#btn-cd-stop").addEventListener("click", () => sendCountdown(0));
    $("#btn-cd-get").addEventListener("click", async () => {
      try {
        const res = await api("/api/tool/countdown");
        if (res.minutes !== undefined) $("#cd-min").value = res.minutes;
        if (res.seconds !== undefined) $("#cd-sec").value = res.seconds;
        toast("已读取倒计时状态", "info");
      } catch (e) {
        toast(`读取倒计时失败: ${e.message}`, "err");
      }
    });

    // Scoreboard (#13)
    const renderScore = () => {
      $("#sb-red-val").textContent = state.scoreboard.red;
      $("#sb-blue-val").textContent = state.scoreboard.blue;
      $("#sb-onoff").checked = !!state.scoreboard.on_off;
    };
    const syncScore = async () => {
      state.scoreboard.on_off = $("#sb-onoff").checked ? 1 : 0;
      try {
        await api("/api/tool/scoreboard", { method: "POST", body: state.scoreboard });
      } catch (e) {
        toast(`同步记分板失败: ${e.message}`, "err");
      }
    };
    $$("[data-sb]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const [team, delta] = btn.dataset.sb.split(":");
        state.scoreboard[team] = Math.max(0, Math.min(999, state.scoreboard[team] + Number(delta)));
        renderScore();
        syncScore();
      });
    });
    $("#btn-sb-sync").addEventListener("click", async () => {
      await syncScore();
      toast(`记分板已同步 (${state.scoreboard.red}:${state.scoreboard.blue})`, "ok");
    });
    $("#btn-sb-reset").addEventListener("click", async () => {
      state.scoreboard.red = 0;
      state.scoreboard.blue = 0;
      renderScore();
      await syncScore();
      toast("记分板已清零", "info");
    });
    $("#btn-sb-get").addEventListener("click", async () => {
      try {
        const res = await api("/api/tool/scoreboard");
        if (res.red !== undefined) state.scoreboard.red = Number(res.red) || 0;
        if (res.blue !== undefined) state.scoreboard.blue = Number(res.blue) || 0;
        if (res.on_off !== undefined) state.scoreboard.on_off = Number(res.on_off) ? 1 : 0;
        renderScore();
        toast("已读取记分板", "info");
      } catch (e) {
        toast(`读取记分板失败: ${e.message}`, "err");
      }
    });

    // Noise Meter (#14)
    const setNoise = async (enabled) => {
      try {
        await api("/api/tool/noise", { method: "POST", body: { enabled } });
        $("#noise-status").textContent = enabled ? "运行中 (ON)" : "已关闭 (OFF)";
        toast(enabled ? "分贝仪已开启" : "分贝仪已关闭", "ok");
      } catch (e) {
        toast(`分贝仪失败: ${e.message}`, "err");
      }
    };
    $("#btn-noise-on").addEventListener("click", () => setNoise(true));
    $("#btn-noise-off").addEventListener("click", () => setNoise(false));
    $("#btn-noise-get").addEventListener("click", async () => {
      try {
        const res = await api("/api/tool/noise");
        $("#noise-status").textContent = res.enabled ? "运行中 (ON)" : "已关闭 (OFF)";
      } catch (e) {
        toast(`读取分贝仪失败: ${e.message}`, "err");
      }
    });

    // Delay Power Off (#16)
    $$("[data-delay]", $("#delay-power-chips")).forEach((btn) => {
      btn.addEventListener("click", async () => {
        const seconds = Number(btn.dataset.delay);
        setActiveInGroup($("#delay-power-chips"), ".chip-btn", btn);
        try {
          await api("/api/power/delay", { method: "POST", body: { seconds } });
          $("#delay-status").textContent = seconds === 0 ? "当前: 关闭" : `当前: ${seconds / 60} 分钟后关机`;
          toast(seconds === 0 ? "已取消延时关机" : `已设 ${seconds / 60}m 后关机`, "ok");
        } catch (e) {
          toast(`设置延时关机失败: ${e.message}`, "err");
        }
      });
    });

    $("#btn-delay-get").addEventListener("click", async () => {
      try {
        const res = await api("/api/power/delay");
        const sec = Number(res.seconds ?? res.DelayPowerOff ?? 0);
        $("#delay-status").textContent = sec === 0 ? "当前: 关闭" : `当前剩余: ${sec} 秒 (${Math.round(sec / 60)}m)`;
      } catch (e) {
        toast(`读取延时关机失败: ${e.message}`, "err");
      }
    });

    // 9-slot Power Schedules (#15)
    renderPowerSchedules();
    $("#btn-power-refresh").addEventListener("click", async () => {
      try {
        const res = await api("/api/power/schedules");
        const list = res.schedules || res.slots || [];
        if (Array.isArray(list) && list.length) {
          state.powerSlots = list.map((s, idx) => ({
            slot: s.slot ?? idx,
            enable: !!s.enable,
            mode: Number(s.mode ?? 1),
            hour: Number(s.hour ?? 0),
            minute: Number(s.minute ?? 0),
            week_mask: Number(s.week_mask ?? 0),
            rgb: Array.isArray(s.rgb) ? s.rgb : [255, 176, 32],
          }));
          renderPowerSchedules();
          toast("已刷新 9 组定时开关机", "ok");
        }
      } catch (e) {
        toast(`读取定时开关机失败: ${e.message}`, "err");
      }
    });

    $$(".wk-chip", $("#pe-week-chips")).forEach((chip) => {
      chip.addEventListener("click", () => chip.classList.toggle("active"));
    });
    $("#pe-cancel").addEventListener("click", () => {
      $("#power-slot-editor").hidden = true;
      state.editingSlot = null;
    });
    $("#pe-save").addEventListener("click", async () => {
      if (state.editingSlot === null) return;
      const [hStr, mStr] = ($("#pe-time").value || "08:00").split(":");
      let week_mask = 0;
      $$(".wk-chip.active", $("#pe-week-chips")).forEach((c) => {
        week_mask |= (1 << Number(c.dataset.bit));
      });
      const payload = {
        slot: state.editingSlot,
        enable: $("#pe-enable").checked,
        mode: Number($("#pe-mode").value),
        hour: Number(hStr) || 0,
        minute: Number(mStr) || 0,
        week_mask,
        rgb: hexToRgb($("#pe-color").value),
      };
      try {
        await api("/api/power/schedule", { method: "POST", body: payload });
        state.powerSlots[state.editingSlot] = payload;
        renderPowerSchedules();
        $("#power-slot-editor").hidden = true;
        toast(`已保存定时槽位 #${payload.slot}`, "ok");
      } catch (e) {
        toast(`保存槽位失败: ${e.message}`, "err");
      }
    });
  }

  function renderPowerSchedules() {
    const tbody = $("#power-schedule-tbody");
    tbody.innerHTML = state.powerSlots.map((s) => {
      const hhmm = `${String(s.hour).padStart(2, "0")}:${String(s.minute).padStart(2, "0")}`;
      const days = WEEK_CHARS.filter((_, bit) => (s.week_mask & (1 << bit)) !== 0).join("") || "单次";
      const hex = rgbToHex(s.rgb);
      return `
        <tr>
          <td class="mono">#${s.slot}</td>
          <td><span class="led ${s.enable ? "led-mint" : "led-off"}"></span> ${s.enable ? "开" : "关"}</td>
          <td>${s.mode === 1 ? '<span class="val-mint">开机</span>' : '<span class="muted-text">关机</span>'}</td>
          <td class="mono">${hhmm}</td>
          <td>${days}</td>
          <td><span class="rgb-dot" style="background:${hex}"></span></td>
          <td><button class="btn btn-xs" data-edit-slot="${s.slot}" type="button">编辑</button></td>
        </tr>`;
    }).join("");

    $$("[data-edit-slot]", tbody).forEach((btn) => {
      btn.addEventListener("click", () => openSlotEditor(Number(btn.dataset.editSlot)));
    });
  }

  function openSlotEditor(slotIdx) {
    const s = state.powerSlots[slotIdx];
    if (!s) return;
    state.editingSlot = slotIdx;
    $("#pe-title").textContent = `编辑槽位 #${slotIdx}`;
    $("#pe-enable").checked = !!s.enable;
    $("#pe-mode").value = String(s.mode ?? 1);
    $("#pe-time").value = `${String(s.hour).padStart(2, "0")}:${String(s.minute).padStart(2, "0")}`;
    $("#pe-color").value = rgbToHex(s.rgb);
    $$(".wk-chip", $("#pe-week-chips")).forEach((c) => {
      c.classList.toggle("active", (s.week_mask & (1 << Number(c.dataset.bit))) !== 0);
    });
    $("#power-slot-editor").hidden = false;
  }

  // ==================== TAB 3: RETRO ARCADE ====================

  function initArcadeTab() {
    const grid = $("#game-grid");
    GAMES.forEach(([id, zh, en]) => {
      const card = document.createElement("button");
      card.type = "button";
      card.className = `game-card ${id === state.selectedGameId ? "active" : ""}`;
      card.innerHTML = `
        <span class="game-num">${id}</span>
        <span class="game-info">
          <div class="game-name">${zh}</div>
          <div class="game-sub">${en}</div>
        </span>`;
      card.addEventListener("click", () => {
        state.selectedGameId = id;
        setActiveInGroup(grid, ".game-card", card);
        $("#active-game-label").textContent = `已选择: #${id} ${zh} (${en})`;
      });
      grid.appendChild(card);
    });

    $("#btn-game-enter").addEventListener("click", async () => {
      try {
        await api("/api/game/enter", { method: "POST", body: { game_id: state.selectedGameId } });
        toast(`已进入游戏 #${state.selectedGameId}`, "ok");
      } catch (e) {
        toast(`进入游戏失败: ${e.message}`, "err");
      }
    });

    const exitGame = async () => {
      releaseAllArcadeKeys();
      try {
        await api("/api/game/exit", { method: "POST" });
        $("#last-key-readout").textContent = "KEY: EXIT";
        toast("已退出游戏", "info");
      } catch (e) {
        toast(`退出游戏失败: ${e.message}`, "err");
      }
    };
    $("#btn-game-exit").addEventListener("click", exitGame);
    $("#btn-pad-exit").addEventListener("click", exitGame);

    // On-screen D-Pad & A button (pointerdown/up)
    $$("[data-game-key]").forEach((btn) => {
      const key = Number(btn.dataset.gameKey);
      const down = (e) => {
        e.preventDefault();
        sendGameKey("down", key);
      };
      const up = (e) => {
        e.preventDefault();
        sendGameKey("up", key);
      };
      btn.addEventListener("pointerdown", down);
      btn.addEventListener("pointerup", up);
      btn.addEventListener("pointercancel", up);
      btn.addEventListener("pointerleave", () => {
        if (state.pressedGameKeys.has(key)) sendGameKey("up", key);
      });
    });

    // START / Shake (0x88)
    $("#btn-game-start").addEventListener("click", () => triggerGameStart());

    // Real Mac Keyboard Binding
    window.addEventListener("keydown", (e) => {
      if (state.activeTab !== "arcade") return;
      if (e.repeat) return;
      const tag = document.activeElement?.tagName;
      if (tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT") return;

      const keyCode = mapKeyboardToGameKey(e.code);
      if (keyCode !== null) {
        e.preventDefault();
        sendGameKey("down", keyCode);
        return;
      }
      if (e.code === "Enter") {
        e.preventDefault();
        triggerGameStart();
        return;
      }
      if (e.code === "Escape") {
        e.preventDefault();
        exitGame();
      }
    });

    window.addEventListener("keyup", (e) => {
      if (state.activeTab !== "arcade") return;
      const keyCode = mapKeyboardToGameKey(e.code);
      if (keyCode !== null) {
        e.preventDefault();
        sendGameKey("up", keyCode);
      }
    });

    window.addEventListener("blur", () => releaseAllArcadeKeys());
  }

  function mapKeyboardToGameKey(code) {
    switch (code) {
      case "ArrowLeft":
      case "KeyA":
        return 1;
      case "ArrowRight":
      case "KeyD":
        return 2;
      case "ArrowUp":
      case "KeyW":
        return 3;
      case "ArrowDown":
      case "KeyS":
        return 4;
      case "Space":
      case "KeyJ":
        return 5;
      default:
        return null;
    }
  }

  function setKeyHighlight(key, pressed) {
    $$(`[data-game-key="${key}"]`).forEach((el) => el.classList.toggle("pressed", pressed));
  }

  async function sendGameKey(action, key) {
    if (action === "down") {
      if (state.pressedGameKeys.has(key)) return;
      state.pressedGameKeys.add(key);
      setKeyHighlight(key, true);
    } else if (action === "up") {
      if (!state.pressedGameKeys.has(key)) return;
      state.pressedGameKeys.delete(key);
      setKeyHighlight(key, false);
    }
    const labels = { 1: "LEFT", 2: "RIGHT", 3: "UP", 4: "DOWN", 5: "A/ROT" };
    $("#last-key-readout").textContent = `KEY: ${labels[key] || key} ${action.toUpperCase()}`;
    try {
      await api("/api/game/key", { method: "POST", body: { action, key } });
    } catch (e) {
      toast(`游戏按键失败: ${e.message}`, "err");
    }
  }

  async function triggerGameStart() {
    const btn = $("#btn-game-start");
    btn.classList.add("pressed");
    setTimeout(() => btn.classList.remove("pressed"), 140);
    $("#last-key-readout").textContent = "KEY: START (0x88)";
    try {
      await api("/api/game/key", { method: "POST", body: { action: "start", key: 0 } });
    } catch (e) {
      toast(`START 指令失败: ${e.message}`, "err");
    }
  }

  function releaseAllArcadeKeys() {
    const keys = Array.from(state.pressedGameKeys);
    keys.forEach((k) => sendGameKey("up", k));
  }

  function updateArcadeKbdBadge() {
    const badge = $("#arcade-kbd-badge");
    if (!badge) return;
    if (state.activeTab === "arcade") {
      badge.innerHTML = `<span class="led led-mint"></span> 键盘直连已激活`;
    } else {
      badge.innerHTML = `<span class="led led-off"></span> 键盘直连待命`;
    }
  }

  // ==================== TAB 4: SCHEDULES ====================

  function initSchedulesTab() {
    $("#mem-date").value = new Date().toISOString().slice(0, 10);

    $$(".subtab", $("#sched-subtabs")).forEach((btn) => {
      btn.addEventListener("click", () => {
        state.activeSchedSubtab = btn.dataset.subtab;
        setActiveInGroup($("#sched-subtabs"), ".subtab", btn);
        $$(".subtab-panel").forEach((p) => p.classList.toggle("active", p.id === `sched-${state.activeSchedSubtab}`));
      });
    });

    $$("#alm-week-chips .wk-chip, #pln-week-chips .wk-chip").forEach((c) => {
      c.addEventListener("click", () => c.classList.toggle("active"));
    });

    $("#btn-sched-refresh").addEventListener("click", () => loadSchedules(true));

    $("#btn-sched-sync").addEventListener("click", async () => {
      try {
        await api("/api/schedules/sync", { method: "POST", body: { kind: state.activeSchedSubtab } });
        toast(`已同步 ${state.activeSchedSubtab} 到 MiniToo`, "ok");
      } catch (e) {
        toast(`同步失败: ${e.message}`, "err");
      }
    });

    $("#btn-tom-add").addEventListener("click", async () => {
      const payload = {
        TomatoName: $("#tom-name").value.trim() || "专注任务",
        WorkTime: Number($("#tom-work").value) || 25,
        ShortRestTime: Number($("#tom-short").value) || 5,
        LongRestTime: Number($("#tom-long").value) || 15,
        SoundOnOff: Number($("#tom-sound").value),
        SoundVolume: Number($("#tom-vol").value) || 60,
      };
      try {
        await api("/api/schedules/tomato", { method: "POST", body: payload });
        toast("已添加番茄钟", "ok");
        await loadSchedules();
      } catch (e) {
        toast(`添加番茄钟失败: ${e.message}`, "err");
      }
    });

    $("#btn-alm-add").addEventListener("click", async () => {
      const [hh, mm] = ($("#alm-time").value || "07:30").split(":");
      const dt = new Date();
      dt.setHours(Number(hh) || 0, Number(mm) || 0, 0, 0);
      const repeat = WEEK_CHARS.map((_, idx) => $(`#alm-week-chips .wk-chip[data-idx="${idx}"]`).classList.contains("active") ? 1 : 0);
      const payload = {
        AlarmName: $("#alm-name").value.trim() || "闹钟",
        AlarmTime: Math.floor(dt.getTime() / 1000),
        Hour: Number(hh) || 0,
        Minute: Number(mm) || 0,
        RepeatArray: repeat,
        Volume: Number($("#alm-vol").value) || 70,
        EnableFlag: 1,
      };
      try {
        await api("/api/schedules/alarm", { method: "POST", body: payload });
        toast("已添加闹钟", "ok");
        await loadSchedules();
      } catch (e) {
        toast(`添加闹钟失败: ${e.message}`, "err");
      }
    });

    $("#btn-pln-add").addEventListener("click", async () => {
      const toSec = (hm) => {
        const [h, m] = (hm || "09:00").split(":");
        return (Number(h) || 0) * 3600 + (Number(m) || 0) * 60;
      };
      const cycle = WEEK_CHARS.map((_, idx) => ({
        Week: $(`#pln-week-chips .wk-chip[data-idx="${idx}"]`).classList.contains("active") ? 1 : 0,
      }));
      const payload = {
        PlanItemStart: toSec($("#pln-start").value),
        PlanItemEnd: toSec($("#pln-end").value),
        PlanItemClockId: Number($("#pln-clock").value) || 0,
        PlanItemVoiceStatus: Number($("#pln-voice").value),
        PlanItemCycle: cycle,
      };
      try {
        await api("/api/schedules/planner", { method: "POST", body: payload });
        toast("已添加每日日程", "ok");
        await loadSchedules();
      } catch (e) {
        toast(`添加日程失败: ${e.message}`, "err");
      }
    });

    $("#btn-mem-add").addEventListener("click", async () => {
      const [y, m, d] = ($("#mem-date").value || new Date().toISOString().slice(0, 10)).split("-");
      const payload = {
        MemorialName: $("#mem-name").value.trim() || "纪念日",
        MemorialMoon: Number(m) || 1,
        MemorialDay: Number(d) || 1,
        MemorialTime: `${y}-${m}-${d} ${$("#mem-time").value || "09:00"}:00`,
      };
      try {
        await api("/api/schedules/memorial", { method: "POST", body: payload });
        toast("已添加纪念日", "ok");
        await loadSchedules();
      } catch (e) {
        toast(`添加纪念日失败: ${e.message}`, "err");
      }
    });
  }

  async function loadSchedules(showToast = false) {
    try {
      const res = await api("/api/schedules");
      state.schedules.tomato = res.tomatoes || res.tomato || [];
      state.schedules.alarm = res.alarms || res.alarm || [];
      state.schedules.planner = res.time_plans || res.planner || res.planners || [];
      state.schedules.memorial = res.memorials || res.memorial || [];
      renderSchedules();
      if (showToast) toast("日程列表已刷新", "info");
    } catch (e) {
      if (showToast) toast(`刷新日程失败: ${e.message}`, "err");
    }
  }

  function renderSchedules() {
    $("#cnt-tomato").textContent = state.schedules.tomato.length;
    $("#cnt-alarm").textContent = state.schedules.alarm.length;
    $("#cnt-planner").textContent = state.schedules.planner.length;
    $("#cnt-memorial").textContent = state.schedules.memorial.length;

    const tomBox = $("#list-tomato");
    tomBox.innerHTML = state.schedules.tomato.length
      ? state.schedules.tomato.map((it) => {
          const id = it.TomatoId ?? it.id;
          return `<div class="list-item">
            <div>
              <div class="li-title">${escapeHtml(it.TomatoName || it.name || "番茄钟")}</div>
              <div class="li-meta">专注 ${it.WorkTime ?? 25}m · 短休 ${it.ShortRestTime ?? 5}m · 长休 ${it.LongRestTime ?? 15}m</div>
            </div>
            <div class="li-actions">
              <button class="btn btn-xs btn-mint" data-tom-start="${escapeHtml(id)}" type="button">开始</button>
              <button class="btn btn-xs btn-danger" data-del="tomato" data-id="${escapeHtml(id)}" type="button">删除</button>
            </div>
          </div>`;
        }).join("")
      : `<div class="empty-hint">暂无番茄钟条目</div>`;

    const almBox = $("#list-alarm");
    almBox.innerHTML = state.schedules.alarm.length
      ? state.schedules.alarm.map((it) => {
          const id = it.AlarmId ?? it.id;
          let hm = "--:--";
          if (it.Hour !== undefined) {
            hm = `${String(it.Hour).padStart(2, "0")}:${String(it.Minute ?? 0).padStart(2, "0")}`;
          } else if (it.AlarmTime) {
            const dt = new Date(Number(it.AlarmTime) * 1000);
            hm = `${String(dt.getHours()).padStart(2, "0")}:${String(dt.getMinutes()).padStart(2, "0")}`;
          }
          return `<div class="list-item">
            <div>
              <div class="li-title">${escapeHtml(it.AlarmName || it.name || "闹钟")}</div>
              <div class="li-meta">${hm} · 音量 ${it.Volume ?? 70}</div>
            </div>
            <div class="li-actions">
              <button class="btn btn-xs btn-danger" data-del="alarm" data-id="${escapeHtml(id)}" type="button">删除</button>
            </div>
          </div>`;
        }).join("")
      : `<div class="empty-hint">暂无闹钟条目</div>`;

    const plnBox = $("#list-planner");
    plnBox.innerHTML = state.schedules.planner.length
      ? state.schedules.planner.map((it) => {
          const id = it.ListId ?? it.PlanID ?? it.id;
          const fmtSec = (s) => {
            const n = Number(s) || 0;
            return `${String(Math.floor(n / 3600)).padStart(2, "0")}:${String(Math.floor((n % 3600) / 60)).padStart(2, "0")}`;
          };
          return `<div class="list-item">
            <div>
              <div class="li-title">日程 #${escapeHtml(id)} · 表盘 ${it.PlanItemClockId ?? 0}</div>
              <div class="li-meta">${fmtSec(it.PlanItemStart)} – ${fmtSec(it.PlanItemEnd)}</div>
            </div>
            <div class="li-actions">
              <button class="btn btn-xs btn-danger" data-del="planner" data-id="${escapeHtml(id)}" type="button">删除</button>
            </div>
          </div>`;
        }).join("")
      : `<div class="empty-hint">暂无每日日程</div>`;

    const memBox = $("#list-memorial");
    memBox.innerHTML = state.schedules.memorial.length
      ? state.schedules.memorial.map((it) => {
          const id = it.MemorialId ?? it.id;
          return `<div class="list-item">
            <div>
              <div class="li-title">${escapeHtml(it.MemorialName || it.name || "纪念日")}</div>
              <div class="li-meta">${it.MemorialMoon ?? "-"}/${it.MemorialDay ?? "-"} · ${escapeHtml(it.MemorialTime || "")}</div>
            </div>
            <div class="li-actions">
              <button class="btn btn-xs btn-danger" data-del="memorial" data-id="${escapeHtml(id)}" type="button">删除</button>
            </div>
          </div>`;
        }).join("")
      : `<div class="empty-hint">暂无纪念日条目</div>`;

    $$("[data-tom-start]", tomBox).forEach((btn) => {
      btn.addEventListener("click", async () => {
        try {
          await api("/api/schedules/tomato/start", { method: "POST", body: { id: btn.dataset.tomStart } });
          toast("已在 MiniToo 启动番茄钟", "ok");
        } catch (e) {
          toast(`启动番茄钟失败: ${e.message}`, "err");
        }
      });
    });

    $$("[data-del]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const kind = btn.dataset.del;
        const id = btn.dataset.id;
        try {
          await api(`/api/schedules/${kind}`, { method: "DELETE", body: { id } });
          toast("已删除条目", "info");
          await loadSchedules();
        } catch (e) {
          toast(`删除失败: ${e.message}`, "err");
        }
      });
    });
  }

  // ==================== TAB 5: AUDIO & MIXER ====================

  function initAudioTab() {
    // Source chips
    $$("[data-source]", $("#audio-source-chips")).forEach((btn) => {
      btn.addEventListener("click", async () => {
        const mode = btn.dataset.source;
        setActiveInGroup($("#audio-source-chips"), ".chip-btn", btn);
        try {
          await api("/api/audio/source", { method: "POST", body: { mode } });
          toast(`已切换音源 → ${mode.toUpperCase()}`, "ok");
        } catch (e) {
          toast(`切换音源失败: ${e.message}`, "err");
        }
      });
    });

    // Transport buttons
    $$("[data-audio-ctrl]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const action = btn.dataset.audioCtrl;
        try {
          await api("/api/audio/control", { method: "POST", body: { action } });
        } catch (e) {
          toast(`播控失败: ${e.message}`, "err");
        }
      });
    });

    // Master volume
    const vol = $("#master-volume");
    let volTimer = null;
    vol.addEventListener("input", () => {
      $("#master-volume-val").textContent = vol.value;
      clearTimeout(volTimer);
      volTimer = setTimeout(async () => {
        try {
          await api("/api/audio/volume", { method: "POST", body: { volume: Number(vol.value) } });
        } catch (e) {
          toast(`音量设置失败: ${e.message}`, "err");
        }
      }, 150);
    });

    $("#btn-vol-get").addEventListener("click", async () => {
      try {
        const res = await api("/api/audio/volume");
        const v = res.volume ?? res.vol;
        if (v !== undefined) {
          vol.value = v;
          $("#master-volume-val").textContent = v;
        }
        toast(`当前音量: ${v}`, "info");
      } catch (e) {
        toast(`读取音量失败: ${e.message}`, "err");
      }
    });

    // TF/SD Card (#22)
    $("#btn-sd-status").addEventListener("click", async () => {
      try {
        const res = await api("/api/audio/sd/status");
        const inserted = res.inserted ?? res.present ?? res.status === 1;
        $("#sd-info-bar").textContent = `卡状态: ${inserted ? "已插卡" : "未插卡"}`;
        toast(inserted ? "检测到 TF/SD 卡" : "未检测到 TF/SD 卡", "info");
      } catch (e) {
        toast(`查卡失败: ${e.message}`, "err");
      }
    });

    $("#btn-sd-info").addEventListener("click", async () => {
      try {
        const res = await api("/api/audio/sd/info");
        $("#sd-info-bar").textContent = `曲目 #${res.track_id ?? "-"} · ${res.cur_sec ?? 0}/${res.total_sec ?? 0}s · ${res.playing ? "播放中" : "暂停"} · 音量 ${res.volume ?? "-"}`;
      } catch (e) {
        toast(`读取 SD 信息失败: ${e.message}`, "err");
      }
    });

    $("#btn-sd-tracks").addEventListener("click", async () => {
      try {
        const res = await api("/api/audio/sd/tracks");
        const tracks = res.tracks || [];
        const box = $("#sd-track-list");
        if (!tracks.length) {
          box.innerHTML = `<div class="empty-hint">未读取到曲目</div>`;
          return;
        }
        $("#sd-info-bar").textContent = `已加载 ${tracks.length} 首 TF/SD 卡曲目`;
        box.innerHTML = tracks.map((t) => {
          const id = t.id ?? t.track_id;
          const name = t.name || t.title || `Track ${id}`;
          return `<div class="track-row" data-track-id="${escapeHtml(id)}">
            <span class="t-id">#${escapeHtml(id)}</span>
            <span class="flex-1">${escapeHtml(name)}</span>
            <span class="muted-text">播放</span>
          </div>`;
        }).join("");
        $$("[data-track-id]", box).forEach((row) => {
          row.addEventListener("click", async () => {
            const track_id = Number(row.dataset.trackId);
            try {
              await api("/api/audio/sd/play", { method: "POST", body: { track_id } });
              toast(`开始播放曲目 #${track_id}`, "ok");
            } catch (e) {
              toast(`播曲失败: ${e.message}`, "err");
            }
          });
        });
      } catch (e) {
        toast(`加载曲目失败: ${e.message}`, "err");
      }
    });

    $$("[data-sd-mode]", $("#sd-mode-chips")).forEach((btn) => {
      btn.addEventListener("click", async () => {
        const play_mode = Number(btn.dataset.sdMode);
        setActiveInGroup($("#sd-mode-chips"), ".chip-btn", btn);
        try {
          await api("/api/audio/sd/mode", { method: "POST", body: { play_mode } });
          toast("已切换循环模式", "ok");
        } catch (e) {
          toast(`切换循环模式失败: ${e.message}`, "err");
        }
      });
    });

    $("#btn-sd-seek").addEventListener("click", async () => {
      try {
        const seconds = Number($("#sd-seek-sec").value) || 0;
        await api("/api/audio/sd/seek", { method: "POST", body: { seconds } });
        toast(`已跳转至 ${seconds}s`, "ok");
      } catch (e) {
        toast(`Seek 失败: ${e.message}`, "err");
      }
    });

    // 8-Channel White Noise Mixer (#24)
    const faderBank = $("#wn-fader-bank");
    WHITE_NOISE_LABELS.forEach((lbl, idx) => {
      const col = document.createElement("div");
      col.className = "fader-col";
      col.innerHTML = `
        <span class="fader-val" id="wn-val-${idx}">0</span>
        <div class="fader-track-wrap">
          <input type="range" class="v-slider" id="wn-ch-${idx}" min="0" max="100" value="0" />
        </div>
        <span class="fader-name">${lbl}</span>`;
      faderBank.appendChild(col);
      const sl = $(`#wn-ch-${idx}`);
      sl.addEventListener("input", () => {
        state.wnVolumes[idx] = Number(sl.value);
        $(`#wn-val-${idx}`).textContent = sl.value;
      });
    });

    $$("[data-wn-time]", $("#wn-time-chips")).forEach((btn) => {
      btn.addEventListener("click", () => {
        state.wnTime = Number(btn.dataset.wnTime);
        setActiveInGroup($("#wn-time-chips"), ".chip-btn", btn);
      });
    });

    $("#btn-wn-get").addEventListener("click", async () => {
      try {
        const res = await api("/api/audio/whitenoise");
        const vols = res.volumes || res.Volume;
        if (Array.isArray(vols)) {
          vols.slice(0, 8).forEach((v, i) => {
            state.wnVolumes[i] = Number(v) || 0;
            $(`#wn-ch-${i}`).value = state.wnVolumes[i];
            $(`#wn-val-${i}`).textContent = state.wnVolumes[i];
          });
        }
        if (res.on_off !== undefined || res.OnOff !== undefined) {
          $("#wn-onoff").checked = Boolean(res.on_off ?? res.OnOff);
        }
        const t = res.time_min ?? res.Time;
        if (t !== undefined) {
          state.wnTime = Number(t);
          $$("[data-wn-time]", $("#wn-time-chips")).forEach((b) => b.classList.toggle("active", Number(b.dataset.wnTime) === state.wnTime));
        }
        if (res.end_status !== undefined || res.EndStatus !== undefined) {
          $("#wn-end-status").value = String(res.end_status ?? res.EndStatus);
        }
        toast("已读取白噪音配置", "ok");
      } catch (e) {
        toast(`读取白噪音失败: ${e.message}`, "err");
      }
    });

    $("#btn-wn-apply").addEventListener("click", async () => {
      const payload = {
        on_off: $("#wn-onoff").checked ? 1 : 0,
        volumes: state.wnVolumes.slice(0, 8),
        time_min: state.wnTime,
        end_status: Number($("#wn-end-status").value),
      };
      try {
        await api("/api/audio/whitenoise", { method: "POST", body: payload });
        toast("白噪音混音已应用", "ok");
      } catch (e) {
        toast(`应用白噪音失败: ${e.message}`, "err");
      }
    });

    // DJ Mixer / Beat Pads (#25)
    $("#btn-mixer-enter").addEventListener("click", async () => {
      try {
        await api("/api/audio/mixer", { method: "POST", body: { action: "enter" } });
        toast("已进入 DJ 混音模式", "ok");
      } catch (e) {
        toast(`进入混音失败: ${e.message}`, "err");
      }
    });
    $("#btn-mixer-exit").addEventListener("click", async () => {
      try {
        await api("/api/audio/mixer", { method: "POST", body: { action: "exit" } });
        toast("已退出 DJ 混音模式", "info");
      } catch (e) {
        toast(`退出混音失败: ${e.message}`, "err");
      }
    });

    const bank = $("#mixer-bank-grid");
    MIXER_TRACKS.forEach(([mode, zh, en]) => {
      const col = document.createElement("div");
      col.className = "mixer-track-col";
      col.innerHTML = `<div class="mt-label">${en} · ${zh}</div>`;
      for (let b = 0; b < 4; b++) {
        const pad = document.createElement("button");
        pad.type = "button";
        pad.className = "pad-btn";
        pad.textContent = `PAD ${b + 1}`;
        pad.addEventListener("click", async () => {
          const key = `${mode}:${b}`;
          const nextOn = !state.mixerPadState[key];
          state.mixerPadState[key] = nextOn;
          pad.classList.toggle("active", nextOn);
          try {
            await api("/api/audio/mixer", {
              method: "POST",
              body: { action: "pad", track: mode, button: b, on: nextOn },
            });
          } catch (e) {
            toast(`打击垫触发失败: ${e.message}`, "err");
          }
        });
        col.appendChild(pad);
      }
      bank.appendChild(col);
    });

    const instTabs = $("#mixer-inst-tabs");
    MIXER_INSTRUMENTS.forEach(([tab, name]) => {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = `chip-btn ${tab === state.mixerTab ? "active" : ""}`;
      btn.textContent = name;
      btn.addEventListener("click", async () => {
        state.mixerTab = tab;
        setActiveInGroup(instTabs, ".chip-btn", btn);
        try {
          await api("/api/audio/mixer", { method: "POST", body: { action: "tab", tab } });
        } catch (e) {
          toast(`切换乐器失败: ${e.message}`, "err");
        }
      });
      instTabs.appendChild(btn);
    });

    const noteGrid = $("#mixer-note-pads");
    const noteNames = ["C4", "D4", "E4", "F4", "G4", "A4", "B4", "C5"];
    noteNames.forEach((n, idx) => {
      const pad = document.createElement("button");
      pad.type = "button";
      pad.className = "note-pad";
      pad.textContent = `${n} (${idx})`;
      pad.addEventListener("click", async () => {
        pad.classList.add("lit");
        setTimeout(() => pad.classList.remove("lit"), 140);
        try {
          await api("/api/audio/mixer", {
            method: "POST",
            body: { action: "note", tab: state.mixerTab, note: idx },
          });
        } catch (e) {
          toast(`音色触发失败: ${e.message}`, "err");
        }
      });
      noteGrid.appendChild(pad);
    });
  }

  // ==================== TAB 6: MAC COMPANION & AI ====================

  function initCompanionTab() {
    initPlaceholderCanvas($("#dash-preview-canvas"), "DASHBOARD");
    initPlaceholderCanvas($("#agent-preview-canvas"), "AI PET");

    $$(".radio-key", $("#dash-mode-group")).forEach((lbl) => {
      lbl.addEventListener("click", () => {
        setActiveInGroup($("#dash-mode-group"), ".radio-key", lbl);
        lbl.querySelector("input").checked = true;
      });
    });

    $("#btn-dash-refresh").addEventListener("click", () => refreshDashboardStatus(true));

    $("#btn-dash-start").addEventListener("click", async () => {
      const mode = $('input[name="dash-mode"]:checked')?.value || "auto";
      const interval = Number($("#dash-interval").value) || 2.5;
      const auto_notify = Boolean($("#dash-auto-notify")?.checked);
      try {
        const res = await api("/api/dashboard/start", { method: "POST", body: { mode, interval, auto_notify } });
        toast(`桌面副屏已启动 (${mode})`, "ok");
        applyDashboardData(res);
      } catch (e) {
        toast(`启动副屏失败: ${e.message}`, "err");
      }
    });

    $("#btn-dash-stop").addEventListener("click", async () => {
      try {
        const res = await api("/api/dashboard/stop", { method: "POST", body: {} });
        toast("桌面副屏已停止", "info");
        applyDashboardData(res);
      } catch (e) {
        toast(`停止副屏失败: ${e.message}`, "err");
      }
    });

    $("#btn-dash-snapshot").addEventListener("click", async () => {
      const mode = $('input[name="dash-mode"]:checked')?.value || "auto";
      try {
        const res = await api("/api/dashboard/snapshot", { method: "POST", body: { mode } });
        applyDashboardData(res);
        toast("已推送单帧副屏画面", "ok");
      } catch (e) {
        toast(`单帧推送失败: ${e.message}`, "err");
      }
    });

    // AI Agent States
    const stGrid = $("#agent-state-grid");
    AGENT_STATES.forEach(([key, label]) => {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = `agent-btn ${key === state.agentState ? "active" : ""}`;
      btn.dataset.agentState = key;
      btn.innerHTML = `<span>${label}</span>`;
      btn.addEventListener("click", () => {
        state.agentState = key;
        setActiveInGroup(stGrid, ".agent-btn", btn);
        pushAgentState(key);
      });
      stGrid.appendChild(btn);
    });

    $("#btn-agent-push").addEventListener("click", () => pushAgentState(state.agentState));
    $("#btn-agent-refresh").addEventListener("click", () => refreshAgentStatus(true));

    $("#btn-fleet-refresh")?.addEventListener("click", () => refreshAgentFleet(true));
    $("#btn-fleet-to-screen")?.addEventListener("click", async () => {
      const interval = Number($("#dash-interval").value) || 2.5;
      const auto_notify = Boolean($("#dash-auto-notify")?.checked);
      try {
        const res = await api("/api/dashboard/start", {
          method: "POST",
          body: { mode: "agents", interval, auto_notify },
        });
        const radio = $('input[name="dash-mode"][value="agents"]');
        if (radio) {
          radio.checked = true;
          setActiveInGroup($("#dash-mode-group"), ".radio-key", radio.closest(".radio-key"));
        }
        applyDashboardData(res);
        toast("已切换为 AI 编队实时副屏", "ok");
      } catch (e) {
        toast(`切换失败: ${e.message}`, "err");
      }
    });
    refreshAgentFleet(false);
    setInterval(() => {
      if ($("#tab-mac")?.classList.contains("active")) refreshAgentFleet(false);
    }, 3000);
  }

  async function refreshAgentFleet(showToast = false) {
    const box = $("#agent-fleet-list");
    if (!box) return;
    try {
      const res = await api("/api/agents/live");
      const agents = res.agents || [];
      const colors = {
        coding: "var(--mint)",
        running: "var(--blue)",
        thinking: "var(--amber)",
        working: "var(--mint)",
        waiting: "var(--blue)",
        failing: "var(--coral)",
        offline: "var(--text-dim)",
      };
      const online = agents.filter((a) => a.running || a.active);
      const shown = online.length ? online : agents;
      box.style.gridTemplateColumns = `repeat(${Math.min(5, Math.max(1, shown.length))}, minmax(0, 1fr))`;
      box.innerHTML = shown
        .map((a) => {
          const col = colors[a.state] || "var(--text-muted)";
          const lbl = a.state_label || (a.state ? a.state[0].toUpperCase() + a.state.slice(1) : "Offline");
          const age = a.age_s != null ? (a.age_s < 60 ? `${a.age_s}s前` : `${Math.floor(a.age_s / 60)}m前`) : "无记录";
          const sub = a.detail || (a.running ? `CPU ${a.cpu}%` : "Offline");
          return `<div class="metric-cell" style="align-items:flex-start;gap:4px;border:1px solid ${a.active ? col : "var(--border)"};padding:10px;border-radius:8px;background:var(--bg-well)">
            <div style="display:flex;align-items:center;justify-content:space-between;width:100%">
              <span style="color:var(--text-main);font-weight:700">${escapeHtml(a.label)}</span>
              <span style="display:inline-block;width:8px;height:8px;border-radius:2px;background:${col};box-shadow:${a.active ? `0 0 8px ${col}` : "none"}"></span>
            </div>
            <strong style="color:${col};font-size:13px">${escapeHtml(lbl)}${a.active ? "..." : ""}</strong>
            <span style="font-size:11px;color:var(--text-muted)">${escapeHtml(sub)} · ${escapeHtml(age)}</span>
          </div>`;
        })
        .join("");
      if (showToast) toast(`已刷新 ${agents.length} 个 Agent 状态`, "info");
    } catch (e) {
      if (showToast) toast(`探测失败: ${e.message}`, "err");
    }
  }

  function applyDashboardData(res) {
    if (!res) return;
    if (res.running !== undefined) {
      $("#dash-run-badge").textContent = res.running ? `DASH: LIVE (${res.mode || "auto"})` : "DASH: STOPPED";
    }
    if (res.preview_b64) drawBase64ToCanvas($("#dash-preview-canvas"), res.preview_b64);
    const m = res.metrics;
    if (m) {
      $("#m-cpu").textContent = m.cpu_pct !== undefined ? `${Number(m.cpu_pct).toFixed(1)}%` : "--%";
      $("#m-mem").textContent = m.mem_pct !== undefined ? `${Number(m.mem_pct).toFixed(1)}%` : "--%";
      const rx = m.net_rx_kbs !== undefined ? `${Number(m.net_rx_kbs).toFixed(0)}K` : "--";
      const tx = m.net_tx_kbs !== undefined ? `${Number(m.net_tx_kbs).toFixed(0)}K` : "--";
      $("#m-net").textContent = `${rx} / ${tx}`;
      $("#m-bat").textContent = m.battery_pct != null ? `${m.battery_pct}%${m.charging ? "⚡" : ""}` : "AC";
    }
  }

  async function refreshDashboardStatus(showToast = false) {
    try {
      const res = await api("/api/dashboard/status");
      applyDashboardData(res);
      if (showToast) toast("已刷新副屏状态", "info");
    } catch (e) {
      if (showToast) toast(`获取副屏状态失败: ${e.message}`, "err");
    }
  }

  async function refreshAgentStatus(showToast = false) {
    try {
      const res = await api("/api/agent/status");
      if (res.state) {
        state.agentState = res.state;
        $("#agent-state-badge").textContent = `AI: ${res.state.toUpperCase()}`;
        $$(".agent-btn", $("#agent-state-grid")).forEach((el) => el.classList.toggle("active", el.dataset.agentState === res.state));
      }
      if (res.preview_b64) drawBase64ToCanvas($("#agent-preview-canvas"), res.preview_b64);
      if (res.updated_at) $("#agent-updated-meta").textContent = `更新于 ${res.updated_at}`;
      if (showToast) toast("已刷新 AI 伴侣状态", "info");
    } catch (e) {
      if (showToast) toast(`获取 AI 状态失败: ${e.message}`, "err");
    }
  }

  async function pushAgentState(agentState) {
    const message = $("#agent-msg").value.trim();
    const notify = $("#agent-notify").checked;
    const icon = Number($("#agent-icon-id").value) || 13;
    try {
      const res = await api("/api/agent/state", {
        method: "POST",
        body: { state: agentState, message, notify, icon },
      });
      $("#agent-state-badge").textContent = `AI: ${agentState.toUpperCase()}`;
      if (res.preview_b64) drawBase64ToCanvas($("#agent-preview-canvas"), res.preview_b64);
      toast(`AI 状态已切换 → ${agentState}`, "ok");
    } catch (e) {
      toast(`推送 AI 状态失败: ${e.message}`, "err");
    }
  }

  // ==================== TAB 7: SYSTEM SETTINGS ====================

  function initSettingsTab() {
    const langSel = $("#set-lang");
    LANGUAGES.forEach((name, idx) => {
      const opt = document.createElement("option");
      opt.value = String(idx);
      opt.textContent = `${idx}: ${name}`;
      langSel.appendChild(opt);
    });

    const fmtSel = $("#set-datefmt");
    DATE_FORMATS.forEach((fmt, idx) => {
      const opt = document.createElement("option");
      opt.value = String(idx);
      opt.textContent = `${idx}: ${fmt}`;
      fmtSel.appendChild(opt);
    });

    const sb = $("#set-bright");
    let sbTimer = null;
    sb.addEventListener("input", () => {
      $("#set-bright-val").textContent = `${sb.value}%`;
      $("#quick-bright").value = sb.value;
      $("#quick-bright-val").textContent = `${sb.value}%`;
      clearTimeout(sbTimer);
      sbTimer = setTimeout(async () => {
        try {
          await api("/api/settings/brightness", { method: "POST", body: { level: Number(sb.value) } });
        } catch (e) {
          toast(`亮度设置失败: ${e.message}`, "err");
        }
      }, 150);
    });

    $("#set-notify-vol").addEventListener("input", (e) => {
      $("#set-notify-vol-val").textContent = `${e.target.value}%`;
    });

    $("#btn-set-screen-on").addEventListener("click", async () => {
      try {
        await api("/api/settings/screen", { method: "POST", body: { on: true } });
        setScreenBtnUI(true);
        toast("屏幕已开启", "ok");
      } catch (e) {
        toast(`亮屏失败: ${e.message}`, "err");
      }
    });

    $("#btn-set-screen-off").addEventListener("click", async () => {
      try {
        await api("/api/settings/screen", { method: "POST", body: { on: false } });
        setScreenBtnUI(false);
        toast("屏幕已熄灭", "ok");
      } catch (e) {
        toast(`息屏失败: ${e.message}`, "err");
      }
    });

    $("#btn-set-sync-time").addEventListener("click", async () => {
      try {
        await api("/api/settings/sync-time", { method: "POST" });
        toast("系统时间已同步", "ok");
      } catch (e) {
        toast(`对时失败: ${e.message}`, "err");
      }
    });

    $$("[data-lock]", $("#set-lock-chips")).forEach((btn) => {
      btn.addEventListener("click", () => {
        state.lockTime = Number(btn.dataset.lock);
        setActiveInGroup($("#set-lock-chips"), ".chip-btn", btn);
      });
    });

    $$("[data-autooff]", $("#set-autooff-chips")).forEach((btn) => {
      btn.addEventListener("click", () => {
        state.autoOffMin = Number(btn.dataset.autooff);
        setActiveInGroup($("#set-autooff-chips"), ".chip-btn", btn);
      });
    });

    $("#btn-settings-load").addEventListener("click", () => loadSettings(true));

    $("#btn-settings-save").addEventListener("click", async () => {
      const payload = {
        Brightness: Number($("#set-bright").value),
        LockScreenTime: state.lockTime,
        Language: Number($("#set-lang").value),
        DateFormat: Number($("#set-datefmt").value),
        Time24Flag: $("#set-24h").checked ? 1 : 0,
        TemperatureMode: $("#set-temp-f").checked ? 1 : 0,
        AutoPowerOff: state.autoOffMin,
        NotificationSound: Number($("#set-notify-vol").value),
        BluetoothAutoConnect: $("#set-bt-auto").checked ? 1 : 0,
        OnOffVolume: $("#set-save-vol").checked ? 1 : 0,
        SongDisplay: $("#set-song-dis").checked ? 1 : 0,
      };
      try {
        await api("/api/settings/update", { method: "POST", body: payload });
        toast("系统设置已写入设备", "ok");
      } catch (e) {
        toast(`保存设置失败: ${e.message}`, "err");
      }
    });

    $("#btn-storage-check").addEventListener("click", async () => {
      try {
        const res = await api("/api/settings/storage");
        const full = res.full ?? res.Full;
        $("#storage-status-text").textContent = `存储状态: ${full ? "已满 (FULL)" : "正常 (OK)"}`;
        toast(full ? "设备存储已满" : "设备存储空间正常", full ? "err" : "ok");
      } catch (e) {
        toast(`查询存储失败: ${e.message}`, "err");
      }
    });

    // Double-confirm Clear Storage
    const clearBtn = $("#btn-storage-clear");
    clearBtn.addEventListener("click", async () => {
      if (!state.clearStorageArmed) {
        state.clearStorageArmed = true;
        clearBtn.textContent = "再次点击确认清除!";
        toast("警告：再次点击将清空 MiniToo 存储数据", "err");
        state.clearStorageTimer = setTimeout(() => {
          state.clearStorageArmed = false;
          clearBtn.textContent = "清除存储数据";
        }, 4500);
        return;
      }
      clearTimeout(state.clearStorageTimer);
      state.clearStorageArmed = false;
      clearBtn.textContent = "清除存储数据";
      try {
        await api("/api/settings/clear-storage", { method: "POST", body: { confirm: true } });
        toast("已发送清除设备存储指令", "ok");
      } catch (e) {
        toast(`清除存储失败: ${e.message}`, "err");
      }
    });
  }

  async function loadSettings(showToast = false) {
    try {
      const res = await api("/api/settings");
      const conf = res.sys_conf || res;
      if (conf.Brightness !== undefined) {
        $("#set-bright").value = conf.Brightness;
        $("#set-bright-val").textContent = `${conf.Brightness}%`;
        $("#quick-bright").value = conf.Brightness;
        $("#quick-bright-val").textContent = `${conf.Brightness}%`;
      }
      if (conf.LockScreenTime !== undefined) {
        state.lockTime = Number(conf.LockScreenTime);
        $$("[data-lock]", $("#set-lock-chips")).forEach((b) => b.classList.toggle("active", Number(b.dataset.lock) === state.lockTime));
      }
      if (conf.Language !== undefined) $("#set-lang").value = String(conf.Language);
      if (conf.DateFormat !== undefined) $("#set-datefmt").value = String(conf.DateFormat);
      if (conf.Time24Flag !== undefined) $("#set-24h").checked = Boolean(conf.Time24Flag);
      if (conf.TemperatureMode !== undefined) $("#set-temp-f").checked = Boolean(conf.TemperatureMode);
      if (conf.AutoPowerOff !== undefined) {
        state.autoOffMin = Number(conf.AutoPowerOff);
        $$("[data-autooff]", $("#set-autooff-chips")).forEach((b) => b.classList.toggle("active", Number(b.dataset.autooff) === state.autoOffMin));
      }
      if (conf.NotificationSound !== undefined) {
        $("#set-notify-vol").value = conf.NotificationSound;
        $("#set-notify-vol-val").textContent = `${conf.NotificationSound}%`;
      }
      if (conf.BluetoothAutoConnect !== undefined) $("#set-bt-auto").checked = Boolean(conf.BluetoothAutoConnect);
      if (conf.OnOffVolume !== undefined) $("#set-save-vol").checked = Boolean(conf.OnOffVolume);
      if (conf.SongDisplay !== undefined) $("#set-song-dis").checked = Boolean(conf.SongDisplay);
      if (showToast) toast("已加载当前系统设置", "info");
    } catch (e) {
      if (showToast) toast(`读取设置失败: ${e.message}`, "err");
    }
  }

  // ==================== LIVE TX/RX PROTOCOL LOG DRAWER ====================

  function toggleLogDrawer(forceOpen) {
    state.logOpen = forceOpen !== undefined ? forceOpen : !state.logOpen;
    $("#log-drawer").classList.toggle("collapsed", !state.logOpen);
    if (state.logOpen) pollLogs();
  }

  function initLogDrawer() {
    // Collapsed by default so main deck has max breathing room
    $("#log-drawer").classList.add("collapsed");

    $("#btn-log-close").addEventListener("click", () => toggleLogDrawer(false));

    $("#btn-log-pause").addEventListener("click", () => {
      state.logPaused = !state.logPaused;
      $("#btn-log-pause").textContent = state.logPaused ? "继续刷新" : "暂停刷新";
      $("#log-live-led").className = state.logPaused ? "led led-off" : "led led-mint";
    });

    $("#btn-log-clear").addEventListener("click", () => {
      state.clearedLogCount = state.lastLogs.length;
      renderLogs();
    });

    $$(".lf-btn", $("#log-filters")).forEach((btn) => {
      btn.addEventListener("click", () => {
        state.logFilter = btn.dataset.filter;
        setActiveInGroup($("#log-filters"), ".lf-btn", btn);
        renderLogs();
      });
    });

    setInterval(() => {
      if (!state.logPaused && state.logOpen) pollLogs();
    }, 1200);
  }

  async function pollLogs() {
    try {
      const res = await api("/api/logs");
      const logs = Array.isArray(res.logs) ? res.logs : [];
      state.lastLogs = logs;
      if (logs.length < state.clearedLogCount) state.clearedLogCount = 0;
      $("#log-count-badge").textContent = logs.length;
      renderLogs();
    } catch {
      // silent during transient backend restarts
    }
  }

  function renderLogs() {
    const body = $("#log-body");
    const visible = state.lastLogs.slice(state.clearedLogCount).filter((entry) => {
      if (state.logFilter === "ALL") return true;
      return String(entry.dir || "").toUpperCase() === state.logFilter;
    });

    if (!visible.length) {
      body.innerHTML = `<div class="log-empty">等待蓝牙协议帧…</div>`;
      return;
    }

    const nearBottom = body.scrollHeight - body.scrollTop - body.clientHeight < 60;
    body.innerHTML = visible.slice(-120).map((e) => {
      const dir = String(e.dir || "").toUpperCase();
      const dirCls = dir === "TX" ? "log-dir-tx" : "log-dir-rx";
      const detail = typeof e.detail === "string" ? e.detail : JSON.stringify(e.detail ?? "");
      return `<div class="log-row">
        <span class="log-ts">${escapeHtml(e.ts || "")}</span>
        <span class="${dirCls}">${escapeHtml(dir)}</span>
        <span class="log-hex" title="${escapeHtml(e.hex || "")}">${escapeHtml(e.hex || "")}</span>
        <span class="log-detail" title="${escapeHtml(detail)}">${escapeHtml(detail)}</span>
      </div>`;
    }).join("");

    if (nearBottom) body.scrollTop = body.scrollHeight;
  }

  // ==================== BOOTSTRAP ====================

  function init() {
    initTopbar();
    initNavigation();
    initVisualTab();
    initToolsTab();
    initArcadeTab();
    initSchedulesTab();
    initAudioTab();
    initCompanionTab();
    initSettingsTab();
    initLogDrawer();

    refreshStatus();
    setInterval(refreshStatus, 4000);
    setInterval(() => {
      if (state.activeTab === "companion") {
        refreshDashboardStatus();
      }
    }, 3500);
  }

  document.addEventListener("DOMContentLoaded", init);
})();

const bridge = window.AstrBotPluginPage;

const $ = (id) => document.getElementById(id);

function showToast(message) {
  const el = $("toast");
  el.textContent = message;
  el.classList.remove("hidden");
  clearTimeout(showToast._timer);
  showToast._timer = setTimeout(() => el.classList.add("hidden"), 3000);
}

function formatBytes(bytes) {
  const n = Number(bytes || 0);
  if (n < 1024) return `${n} B`;
  if (n < 1024 * 1024) return `${(n / 1024).toFixed(1)} KiB`;
  return `${(n / 1024 / 1024).toFixed(2)} MiB`;
}

function switchTab(tabName) {
  document.querySelectorAll(".tab").forEach((btn) => {
    btn.classList.toggle("active", btn.dataset.tab === tabName);
  });
  document.querySelectorAll(".tab-pane").forEach((pane) => {
    pane.classList.toggle("active", pane.id === `tab-${tabName}`);
  });
}

function setPreview({ image_data_uri, filename, size_bytes, elapsed_ms, description, method }) {
  const img = $("preview-image");
  const empty = $("preview-empty");
  const dl = $("btn-download");
  img.src = image_data_uri;
  img.classList.remove("hidden");
  empty.classList.add("hidden");
  dl.href = image_data_uri;
  dl.download = filename || "math_render.png";
  dl.classList.remove("hidden");
  const parts = [];
  if (elapsed_ms !== undefined) parts.push(`${elapsed_ms} ms`);
  if (size_bytes !== undefined) parts.push(formatBytes(size_bytes));
  if (method) parts.push(method);
  $("preview-meta").textContent = parts.join(" · ") || "渲染完成";
  $("preview-desc").textContent = description || filename || "";
}

async function loadStatus() {
  try {
    const res = await bridge.apiGet("status");
    const r = res.renderer || {};
    $("stat-backend").textContent = `${r.render_backend || "auto"} (${r.last_backend || "idle"})`;
    $("stat-browser").textContent = r.local_browser_connected
      ? "Playwright 浏览器常驻在线"
      : r.local_browser_executable
        ? "本地浏览器就绪（按需启动）"
        : "使用内置/远程浏览器";
    $("stat-renders").textContent = `${r.total_renders || 0} / ${r.cache_hits || 0}`;
    $("stat-latency").textContent = r.last_render_ms ? `最近耗时: ${r.last_render_ms} ms` : "最近耗时: --";
    $("stat-plotter").textContent = res.plotter_loaded ? "已加载 (Matplotlib)" : "按需懒加载中";
    $("stat-plot-cache").textContent = `绘图缓存: ${res.plot_cache_files || 0} 张 (${formatBytes(res.plot_cache_bytes)})`;
    $("stat-temp").textContent = `${r.temp_file_count || 0} 文件 · ${formatBytes(r.temp_total_bytes)}`;
    $("stat-version").textContent = `版本: ${res.version || "v1.0.0"} · 默认主题: ${res.default_style || "paper"}`;
  } catch (err) {
    showToast(`状态获取失败: ${err.message || err}`);
  }
}

async function loadPresets() {
  try {
    const res = await bridge.apiGet("presets");
    const list = $("preset-list");
    list.innerHTML = "";
    const presets = res.presets || [];
    presets.forEach((preset, index) => {
      const btn = document.createElement("button");
      btn.className = "preset-btn";
      btn.innerHTML = `<span class="preset-cat">${preset.category}</span><span class="preset-name">${preset.name}</span>`;
      btn.addEventListener("click", () => applyPreset(preset, true));
      list.appendChild(btn);
      if (index === 0 && !$("plot-json").value.trim()) {
        applyPreset(preset, false);
      }
    });
  } catch (err) {
    showToast(`预设加载失败: ${err.message || err}`);
  }
}

function applyPreset(preset, autoRender) {
  if (preset.mode === "formula") {
    switchTab("formula");
    $("formula-title").value = preset.title || "";
    $("formula-input").value = preset.formula || "";
    $("formula-note").value = preset.note || "";
    $("formula-style").value = preset.style_hint || "paper";
    if (autoRender) renderFormula();
  } else if (preset.mode === "solution") {
    switchTab("solution");
    $("sol-title").value = preset.title || "";
    $("sol-question").value = preset.question || "";
    $("sol-key-formula").value = preset.key_formula || "";
    $("sol-answer").value = preset.answer || "";
    $("sol-style").value = preset.style_hint || "notebook";
    $("sol-plot-spec").value = preset.plot_spec ? JSON.stringify(preset.plot_spec, null, 2) : "";
    if (autoRender) renderSolution();
  } else {
    switchTab("plot");
    $("plot-json").value = JSON.stringify(preset.spec || {}, null, 2);
    if (autoRender) renderPlot();
  }
}

async function renderPlot() {
  const btn = $("btn-render-plot");
  btn.disabled = true;
  btn.textContent = "渲染中...";
  try {
    const spec = JSON.parse($("plot-json").value);
    const res = await bridge.apiPost("render/plot", { spec });
    if (!res.ok) throw new Error(res.error || "渲染失败");
    setPreview(res);
    showToast(`绘图完成 (${res.elapsed_ms} ms)`);
    loadStatus();
    loadGallery();
  } catch (err) {
    showToast(`绘图失败: ${err.message || err}`);
  } finally {
    btn.disabled = false;
    btn.textContent = "渲染数学图像";
  }
}

async function renderFormula() {
  const btn = $("btn-render-formula");
  btn.disabled = true;
  btn.textContent = "渲染中...";
  try {
    const res = await bridge.apiPost("render/formula", {
      formula: $("formula-input").value,
      title: $("formula-title").value,
      note: $("formula-note").value,
      style_hint: $("formula-style").value,
      accent_color: $("formula-accent").value,
    });
    if (!res.ok) throw new Error(res.error || "渲染失败");
    setPreview(res);
    showToast(`公式图卡完成 (${res.elapsed_ms} ms)`);
    loadStatus();
    loadGallery();
  } catch (err) {
    showToast(`公式渲染失败: ${err.message || err}`);
  } finally {
    btn.disabled = false;
    btn.textContent = "渲染公式图卡";
  }
}

async function renderSolution() {
  const btn = $("btn-render-solution");
  btn.disabled = true;
  btn.textContent = "渲染中...";
  try {
    const plotText = $("sol-plot-spec").value.trim();
    const res = await bridge.apiPost("render/solution", {
      title: $("sol-title").value,
      question: $("sol-question").value,
      key_formula: $("sol-key-formula").value,
      answer: $("sol-answer").value,
      style_hint: $("sol-style").value,
      plot_spec: plotText ? JSON.parse(plotText) : null,
    });
    if (!res.ok) throw new Error(res.error || "渲染失败");
    setPreview(res);
    showToast(`解题图卡完成 (${res.elapsed_ms} ms)`);
    loadStatus();
    loadGallery();
  } catch (err) {
    showToast(`解题图卡失败: ${err.message || err}`);
  } finally {
    btn.disabled = false;
    btn.textContent = "渲染解题图卡";
  }
}

function openLightbox(dataUri, filename) {
  if (!dataUri) return;
  $("lightbox-image").src = dataUri;
  $("lightbox-title").textContent = filename || "图片预览";
  const dl = $("lightbox-download");
  dl.href = dataUri;
  dl.download = filename || "math_render.png";
  $("lightbox").classList.remove("hidden");
}

function closeLightbox() {
  $("lightbox").classList.add("hidden");
}

async function openGalleryItem(filename, openModal = true) {
  try {
    const res = await bridge.apiGet("image_preview", { name: filename });
    if (!res.ok) throw new Error(res.error || "加载图片失败");
    setPreview({
      image_data_uri: res.image_data_uri,
      filename: res.filename,
      size_bytes: res.size_bytes,
      description: `${res.kind} · ${res.filename}`,
    });
    if (openModal) {
      openLightbox(res.image_data_uri, res.filename);
    }
  } catch (err) {
    showToast(`查看失败: ${err.message || err}`);
  }
}

async function loadGallery() {
  try {
    const res = await bridge.apiGet("gallery");
    const grid = $("gallery-grid");
    grid.innerHTML = "";
    const items = res.items || [];
    if (!items.length) {
      grid.innerHTML = `<span class="hint">暂无缓存图片</span>`;
      return;
    }
    items.forEach((item) => {
      const card = document.createElement("div");
      card.className = "gallery-item";
      const dt = new Date(item.mtime * 1000).toLocaleString();
      card.innerHTML = `
        <div class="gallery-thumb-wrap" title="点击查看大图">
          <img class="gallery-thumb" src="${item.thumb_data_uri || ""}" alt="${item.filename}" loading="lazy" />
        </div>
        <span class="gallery-tag">${item.kind}</span>
        <strong class="gallery-name">${item.filename}</strong>
        <span class="gallery-meta">${formatBytes(item.size_bytes)} · ${dt}</span>
        <div class="gallery-actions">
          <button class="btn btn-primary btn-view">查看</button>
          <button class="btn btn-ghost btn-dl">下载</button>
        </div>
      `;
      card.querySelector(".gallery-thumb-wrap").addEventListener("click", () => openGalleryItem(item.filename, true));
      card.querySelector(".btn-view").addEventListener("click", () => openGalleryItem(item.filename, true));
      card.querySelector(".btn-dl").addEventListener("click", async () => {
        try {
          await bridge.download("image", { name: item.filename }, item.filename);
          showToast(`已触发下载: ${item.filename}`);
        } catch (err) {
          showToast(`下载失败: ${err.message || err}`);
        }
      });
      grid.appendChild(card);
    });
  } catch (err) {
    showToast(`画廊加载失败: ${err.message || err}`);
  }
}

async function clearCache(scope) {
  try {
    const res = await bridge.apiPost("cache/clear", { scope });
    showToast(`已清理 ${res.removed || 0} 个文件`);
    loadStatus();
    loadGallery();
  } catch (err) {
    showToast(`清理失败: ${err.message || err}`);
  }
}

async function init() {
  if (bridge && typeof bridge.ready === "function") {
    await bridge.ready();
  }

  document.querySelectorAll(".tab").forEach((btn) => {
    btn.addEventListener("click", () => switchTab(btn.dataset.tab));
  });
  $("btn-format-json").addEventListener("click", () => {
    try {
      $("plot-json").value = JSON.stringify(JSON.parse($("plot-json").value), null, 2);
    } catch (err) {
      showToast(`JSON 格式有误: ${err.message}`);
    }
  });
  $("btn-render-plot").addEventListener("click", renderPlot);
  $("btn-render-formula").addEventListener("click", renderFormula);
  $("btn-render-solution").addEventListener("click", renderSolution);
  $("btn-refresh").addEventListener("click", loadStatus);
  $("btn-reload-gallery").addEventListener("click", loadGallery);
  $("btn-clear-plot").addEventListener("click", () => clearCache("plot"));
  $("btn-clear-all").addEventListener("click", () => clearCache("all"));
  $("preview-image").addEventListener("click", () => {
    const src = $("preview-image").src;
    if (src) openLightbox(src, $("btn-download").download || "math_render.png");
  });
  $("lightbox-close").addEventListener("click", closeLightbox);
  $("lightbox-backdrop").addEventListener("click", closeLightbox);
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") closeLightbox();
  });

  await Promise.all([loadStatus(), loadPresets(), loadGallery()]);
}

init();

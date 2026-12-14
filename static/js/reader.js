/**
 * Personalização visual da página de leitura sem recarregar (RF05, RT03).
 * Persiste preferências de tamanho de fonte, tema e largura em localStorage.
 */
(function () {
  const STORAGE_KEY = "webnovels_reader_prefs_v1";
  const MIN_FONT = 14;
  const MAX_FONT = 28;
  const DEFAULT_PREFS = {
    fontSize: 19,
    theme: "claro",
    width: "media",
  };

  const surface = document.getElementById("reader-surface");
  const bodyEl = document.getElementById("chapter-body");
  const fontLabel = document.getElementById("font-size-label");
  const btnDec = document.getElementById("font-dec");
  const btnInc = document.getElementById("font-inc");
  const themeButtons = document.querySelectorAll("[data-theme]");
  const widthButtons = document.querySelectorAll("[data-width]");

  if (!surface || !bodyEl) return;

  function loadPrefs() {
    try {
      const raw = localStorage.getItem(STORAGE_KEY);
      if (!raw) return { ...DEFAULT_PREFS };
      const parsed = JSON.parse(raw);
      return {
        fontSize: Math.min(MAX_FONT, Math.max(MIN_FONT, Number(parsed.fontSize) || DEFAULT_PREFS.fontSize)),
        theme: ["claro", "sepia", "escuro"].includes(parsed.theme) ? parsed.theme : DEFAULT_PREFS.theme,
        width: ["estreita", "media", "larga"].includes(parsed.width) ? parsed.width : DEFAULT_PREFS.width,
      };
    } catch {
      return { ...DEFAULT_PREFS };
    }
  }

  function savePrefs(prefs) {
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(prefs));
    } catch {
      // Ignora erro caso armazenamento local esteja indisponível
    }
  }

  function applyPrefs(prefs) {
    bodyEl.style.fontSize = prefs.fontSize + "px";
    if (fontLabel) {
      fontLabel.textContent = prefs.fontSize + "px";
    }

    document.body.classList.remove("theme-claro", "theme-sepia", "theme-escuro");
    document.body.classList.add("theme-" + prefs.theme);

    surface.classList.remove("width-estreita", "width-media", "width-larga");
    surface.classList.add("width-" + prefs.width);

    themeButtons.forEach((btn) => {
      btn.classList.toggle("active", btn.dataset.theme === prefs.theme);
    });
    widthButtons.forEach((btn) => {
      btn.classList.toggle("active", btn.dataset.width === prefs.width);
    });
  }

  let prefs = loadPrefs();
  applyPrefs(prefs);

  if (btnDec) {
    btnDec.addEventListener("click", () => {
      prefs.fontSize = Math.max(MIN_FONT, prefs.fontSize - 1);
      applyPrefs(prefs);
      savePrefs(prefs);
    });
  }

  if (btnInc) {
    btnInc.addEventListener("click", () => {
      prefs.fontSize = Math.min(MAX_FONT, prefs.fontSize + 1);
      applyPrefs(prefs);
      savePrefs(prefs);
    });
  }

  themeButtons.forEach((btn) => {
    btn.addEventListener("click", () => {
      prefs.theme = btn.dataset.theme;
      applyPrefs(prefs);
      savePrefs(prefs);
    });
  });

  widthButtons.forEach((btn) => {
    btn.addEventListener("click", () => {
      prefs.width = btn.dataset.width;
      applyPrefs(prefs);
      savePrefs(prefs);
    });
  });
})();

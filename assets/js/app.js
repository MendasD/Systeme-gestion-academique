/* SGA — Scripts client */

/* Applique le thème IMMÉDIATEMENT avant tout rendu */
(function () {
  var theme = localStorage.getItem('sga_theme')
              || (window.matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light');
  document.documentElement.setAttribute('data-theme', theme);

  /* Maintient le thème lors des re-renders Dash */
  var _themeObserver = new MutationObserver(function () {
    var saved = localStorage.getItem('sga_theme');
    if (saved && document.documentElement.getAttribute('data-theme') !== saved) {
      document.documentElement.setAttribute('data-theme', saved);
    }
  });
  _themeObserver.observe(document.documentElement, { attributes: true, attributeFilter: ['data-theme'] });
  
})();

(function () {
  const THEME_KEY = "sga_theme";

  function applyTheme(theme) {
    document.documentElement.setAttribute("data-theme", theme);
    localStorage.setItem(THEME_KEY, theme);
    // Met à jour l'icône du bouton
    const btn = document.getElementById("theme-toggle-btn");
    if (btn) {
      btn.title = theme === "dark" ? "Passer en mode clair" : "Passer en mode sombre";
    }
  }

  function initTheme() {
    const saved = localStorage.getItem(THEME_KEY);
    const preferred = window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
    applyTheme(saved || preferred);
  }

  // Appelé depuis Dash via un clientside_callback
  window.sgaToggleTheme = function () {
    const current = document.documentElement.getAttribute("data-theme") || "light";
    applyTheme(current === "dark" ? "light" : "dark");
    return current === "dark" ? "light" : "dark";
  };

  window.sgaGetTheme = function () {
    return document.documentElement.getAttribute("data-theme") || "light";
  };

  // Sidebar mobile
  window.sgaToggleSidebar = function () {
    const sidebar = document.querySelector(".sga-sidebar");
    if (sidebar) sidebar.classList.toggle("open");
  };

  document.addEventListener("click", function (e) {
    if (window.innerWidth > 900) return;
    const sidebar = document.querySelector(".sga-sidebar");
    if (!sidebar || !sidebar.classList.contains("open")) return;
    if (!sidebar.contains(e.target)) sidebar.classList.remove("open");
  });

  // Init au chargement et après chaque navigation Dash
  document.addEventListener("DOMContentLoaded", initTheme);
  window.addEventListener("load", initTheme);

  // Observer pour ré-appliquer après re-render Dash
  const observer = new MutationObserver(function () {
    const stored = localStorage.getItem(THEME_KEY);
    if (stored) {
      const current = document.documentElement.getAttribute("data-theme");
      if (current !== stored) document.documentElement.setAttribute("data-theme", stored);
    }
  });
  observer.observe(document.body, { childList: true, subtree: false });
})();

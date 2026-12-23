// Aplica el tema antes de pintar la app para evitar un parpadeo de tema claro.
// Va en un archivo propio porque la CSP no permite scripts en linea.
(function () {
  var theme = null;
  try {
    theme = localStorage.getItem("zuapi-theme");
  } catch (e) {
    theme = null;
  }
  if (theme !== "light" && theme !== "dark") {
    theme =
      window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches
        ? "dark"
        : "light";
  }
  document.documentElement.dataset.theme = theme;
})();

// Sets the saved theme (css/themes.css) before the page is drawn. Not a module, unlike the
// other files: those run after the first drawing, and a dark page would flash white.
// The settings menu (theme-menu.js) changes the theme and saves it under the same key.
try {
  const theme = localStorage.getItem("tableauteur-libre.theme");
  if (theme) document.documentElement.dataset.theme = theme;
} catch { /* storage blocked: the light theme */ }

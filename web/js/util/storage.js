// localStorage, where a browser that blocks it means "nothing saved".

export function load(key) {
  try { return localStorage.getItem(key); } catch { return null; }
}

export function save(key, value) {
  try { localStorage.setItem(key, value); } catch { /* not kept */ }
}

// Bytes of all that this browser saved for Tableauteur Libre: each key starting with "tableauteur-libre.",
// and its value. Other keys may belong to another app at the same address.
export function savedSize() {
  try {
    return Object.keys(localStorage)
      .filter(key => key.startsWith("tableauteur-libre."))
      .reduce((total, key) => total + new Blob([key, localStorage.getItem(key)]).size, 0);
  } catch {
    return 0;
  }
}

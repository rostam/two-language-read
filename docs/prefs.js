// Applied before first paint. Settings live only in this browser.
window.store = {
  get(k, d) { try { return JSON.parse(localStorage.getItem("buddenbrooks." + k)) ?? d } catch { return d } },
  set(k, v) { try { localStorage.setItem("buddenbrooks." + k, JSON.stringify(v)) } catch {} },
};
window.applyPrefs = () => {
  const d = document.documentElement;
  const both = d.dataset.edition === "both";
  d.dataset.view = both ? store.get("view", "both") : "de";
  d.dataset.swap = both ? store.get("swap", 0) : 0;
  d.dataset.theme = store.get("theme", matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light");
  d.style.setProperty("--size", store.get("size", 1));
};
applyPrefs();

// Applied before first paint. Settings live only in this browser.
const prefix = window.storePrefix ?? "buddenbrooks.";
window.store = {
  get(k, d) { try { return JSON.parse(localStorage.getItem(prefix + k)) ?? d } catch { return d } },
  set(k, v) { try { localStorage.setItem(prefix + k, JSON.stringify(v)); return true } catch { return false } },
};
window.applyPrefs = () => {
  const d = document.documentElement, edition = d.dataset.edition.split(" ");
  const saved = store.get("langs", []);
  let langs = edition.filter(l => saved.includes(l));
  if (!langs.length) langs = edition.includes("fa") ? ["de", "fa"] : edition.slice(0, 2);
  const swap = langs.length > 1 && store.get("swap", 0) ? 1 : 0;
  Object.assign(d.dataset, { langs: langs.join(" "), count: langs.length, swap, lead: swap ? langs.at(-1) : langs[0] });
  d.dataset.theme = store.get("theme", matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light");
  d.style.setProperty("--size", store.get("size", 1));
  d.style.setProperty("--cols", langs.length);
};
applyPrefs();

const root = document.documentElement, chapter = document.body.dataset.chapter;

if (!chapter) {
  // Contents page: mark progress and offer to continue
  const showProgress = () => {
    const here = store.get("here"), read = store.get("read", []);
    document.querySelectorAll("[data-ch]").forEach(a => {
      a.classList.toggle("read", read.includes(a.dataset.ch));
      a.classList.toggle("here", here?.ch === a.dataset.ch);
    });
    if (here) {
      const s = document.getElementById("start");
      s.href = `${here.ch}.html${here.p ? "#" + here.p : ""}`;
      s.textContent = `Continue at ${here.label}`;
    }
  };
  showProgress();
  addEventListener("pageshow", showProgress); // also when returning with the Back button
} else {
  const rows = [...document.querySelectorAll("div.row")];

  // Row at the top of the window, used to keep and to save the reading position
  const shown = r => r.offsetHeight > 0;
  const topRow = () => {
    const bar = document.querySelector(".bar"), edge = Math.max(0, bar.getBoundingClientRect().bottom);
    return rows.find(r => shown(r) && r.getBoundingClientRect().bottom > edge + 8);
  };
  window.topRow = topRow; // also used by speech.js
  const keepPlace = change => {
    const r = scrollY > 0 && topRow(), y = r && r.getBoundingClientRect().top;
    change();
    const near = r && (shown(r) ? r : rows.slice(rows.indexOf(r)).find(shown));
    if (near) scrollBy({ top: near.getBoundingClientRect().top - y, behavior: "instant" });
  };

  // Paragraph peeking in single-language view
  const toggle = r => {
    if (root.dataset.count !== "1") return;
    r.querySelector(".peek").setAttribute("aria-expanded", r.classList.toggle("open"));
  };
  rows.forEach(r => {
    if ([...r.querySelectorAll(":scope > [lang]")].filter(c => c.firstElementChild).length < 2) return;
    const b = document.createElement("button");
    b.className = "peek"; b.textContent = "+"; b.setAttribute("aria-expanded", "false");
    b.setAttribute("aria-label", "Show the translation of this paragraph");
    r.prepend(b);
    r.addEventListener("click", () => { if (getSelection().isCollapsed) toggle(r) });
  });

  // Toolbar
  const tools = document.querySelector(".tools");
  tools.hidden = false;
  const sync = () => {
    const langs = root.dataset.langs.split(" ");
    tools.querySelectorAll("[data-lang]").forEach(b => b.setAttribute("aria-pressed", langs.includes(b.dataset.lang)));
    const swap = tools.querySelector("[data-act=swap]");
    if (swap) swap.hidden = langs.length < 2;
    tools.querySelector("[data-act=theme]").textContent = root.dataset.theme === "dark" ? "Light" : "Dark";
  };
  tools.addEventListener("click", e => {
    const b = e.target.closest("button"); if (!b) return;
    const size = store.get("size", 1), act = b.dataset.act;
    keepPlace(() => {
      if (b.dataset.lang) {
        const langs = root.dataset.langs.split(" "), l = b.dataset.lang;
        const next = langs.includes(l) ? langs.filter(x => x !== l) : [...langs, l];
        if (next.length) store.set("langs", next);
      }
      if (act === "swap") store.set("swap", root.dataset.swap === "1" ? 0 : 1);
      if (act === "theme") store.set("theme", root.dataset.theme === "dark" ? "light" : "dark");
      if (act === "smaller") store.set("size", Math.max(.8, +(size - .1).toFixed(1)));
      if (act === "larger") store.set("size", Math.min(1.8, +(size + .1).toFixed(1)));
      applyPrefs(); sync();
    });
  });
  sync();

  // Remember the place, and mark the chapter read at its end
  const save = () => {
    const r = topRow();
    store.set("here", { ch: chapter, p: scrollY > 100 && r ? r.id : "", label: document.body.dataset.label });
    if (rows.filter(shown).at(-1).getBoundingClientRect().bottom < innerHeight) {
      const read = store.get("read", []);
      if (!read.includes(chapter)) store.set("read", [...read, chapter]);
    }
  };
  let t;
  addEventListener("scroll", () => { clearTimeout(t); t = setTimeout(save, 200) }, { passive: true });
  addEventListener("pagehide", save);
  addEventListener("load", () => setTimeout(save, 300));

  // Left and right arrows turn chapters
  addEventListener("keydown", e => {
    if (e.altKey || e.ctrlKey || e.metaKey || e.shiftKey || e.target.closest?.("select")) return;
    const rel = { ArrowLeft: "prev", ArrowRight: "next" }[e.key];
    if (rel) document.querySelector(`.turn a[rel=${rel}]`)?.click();
  });
}

// Notes on selected text. They are kept in this browser only, like the reading place.
{
  const chapter = document.body.dataset.chapter, tools = document.querySelector(".tools");
  const el = (tag, props = {}, ...kids) => {
    const { data, ...rest } = props, e = Object.assign(document.createElement(tag), rest);
    Object.assign(e.dataset, data); e.append(...kids.filter(k => k != null)); return e;
  };
  const button = (text, onclick, props) => el("button", { type: "button", textContent: text, onclick, ...props });

  // A note: { id, ch, label, lang, at: [{ row, p, from, t }], quote, text, made, edited }
  // "at" has one entry for each paragraph the selection touches; t is its exact text there
  const all = () => { const n = store.get("notes", []); return Array.isArray(n) ? n : [] };
  const place = n => [...n.ch.split("-"), n.at[0].row.slice(1), n.at[0].p, n.at[0].from].map(Number);
  const inOrder = (a, b) => { const x = place(a), y = place(b), i = x.findIndex((v, k) => v !== y[k]); return i < 0 ? 0 : x[i] - y[i] };
  const write = notes => {
    const ok = store.set("notes", notes) !== false;
    if (ok) refresh();
    return ok;
  };
  const FULL = "Could not be saved: this browser’s storage is full or switched off.";

  /* Finding text */
  const paragraphs = lang => [...document.querySelectorAll(`div.row > .${lang} p`)];
  const rowOf = p => p.closest(".row"), indexOf = p => [...p.parentElement.children].indexOf(p);
  const rangeIn = (p, from, to) => {
    const walk = document.createTreeWalker(p, NodeFilter.SHOW_TEXT), range = new Range();
    let pos = 0, begun = false;
    while (walk.nextNode()) {
      const n = walk.currentNode, end = pos + n.length;
      if (!begun && from < end) { range.setStart(n, from - pos); begun = true }
      if (begun && to <= end) { range.setEnd(n, to - pos); return range }
      pos = end;
    }
  };
  // The text may have been corrected or renumbered since: look nearby, then in the whole chapter
  const locate = n => n.at.flatMap(({ row, p, from, t }) => {
    const home = document.getElementById(row)?.querySelectorAll(`:scope > .${n.lang} p`)[p];
    const near = q => {
      let best = -1;
      for (let i = q.textContent.indexOf(t); i >= 0; i = q.textContent.indexOf(t, i + 1))
        if (best < 0 || Math.abs(i - from) < Math.abs(best - from)) best = i;
      return best;
    };
    // Short words are common, so they are only looked for in their own paragraph
    for (const q of [home, ...(t.length > 20 ? paragraphs(n.lang) : [])]) {
      const i = q ? near(q) : -1;
      if (i >= 0) return [rangeIn(q, i, i + t.length)];
    }
    return [];
  });

  const fromSelection = () => {
    const s = getSelection();
    if (!s.rangeCount || s.isCollapsed) return;
    const r = s.getRangeAt(0), start = s.anchorNode.nodeType === 1 ? s.anchorNode : s.anchorNode.parentElement;
    const touched = lang => paragraphs(lang).filter(p => p.getClientRects().length && r.intersectsNode(p)).flatMap(p => {
      const text = p.textContent, offset = (node, o) => { const x = new Range(); x.selectNodeContents(p); x.setEnd(node, o); return x.toString().length };
      let from = p.contains(r.startContainer) ? offset(r.startContainer, r.startOffset) : 0;
      let to = p.contains(r.endContainer) ? offset(r.endContainer, r.endOffset) : text.length;
      while (from < to && /\s/.test(text[from])) from++;
      while (to > from && /\s/.test(text[to - 1])) to--;
      return to > from ? [{ row: rowOf(p).id, p: indexOf(p), from, t: text.slice(from, to) }] : [];
    });
    // Columns lie side by side, so a longer selection crosses the others: keep to the one it began in
    const began = start.closest("div.row > [lang]")?.lang;
    for (const lang of began ? [began] : document.documentElement.dataset.langs.split(" ")) {
      const at = touched(lang);
      if (!at.length) continue;
      const n = { ch: chapter, label: document.body.dataset.label, lang, at };
      n.quote = locate(n).map(x => {
        const f = x.cloneContents();
        f.querySelectorAll("br").forEach(b => b.replaceWith("\n"));
        return f.textContent.replace(/[\u2060\u00ad]/g, "");
      }).join("\n");
      return n;
    }
  };

  /* Writing a note */
  const editor = el("dialog", { className: "note-editor" });
  const quote = el("blockquote"), text = el("textarea", { id: "note-text", rows: 5, dir: "auto", placeholder: "Leave empty to only mark the text" });
  const said = el("p"), remove = button("Delete", () => { drop(editing); editor.close() }, { className: "end" });
  said.setAttribute("role", "status");
  let editing, warned;
  const quoted = (box, n) => { box.textContent = n.quote; box.lang = n.lang; box.className = n.lang; box.dir = n.lang === "fa" ? "rtl" : "ltr" };
  const edit = n => {
    editing = n; warned = false; said.textContent = "";
    quoted(quote, n); text.value = n.text ?? ""; remove.hidden = !n.id;
    adder.hidden = true;
    editor.showModal(); text.focus();
  };
  const keep = e => {
    e?.preventDefault();
    const now = Date.now(), notes = all(), old = notes.find(n => n.id === editing.id);
    const n = { ...editing, text: text.value.trim(), edited: now };
    if (!n.id) { n.id = now.toString(36) + Math.random().toString(36).slice(2, 7); n.made = now }
    if (!write(old ? notes.map(x => x === old ? n : x) : [...notes, n])) { said.textContent = FULL; return }
    navigator.storage?.persist?.().catch(() => {}); // ask the browser not to clear notes when space runs low
    getSelection().removeAllRanges();
    editor.close();
  };
  editor.append(el("form", { onsubmit: keep }, quote, el("label", { htmlFor: "note-text", textContent: "Note" }), text, said,
    el("div", { className: "acts" }, el("button", { textContent: "Save", className: "main" }), button("Cancel", () => editor.close()), remove)));
  editor.setAttribute("aria-label", "Note");
  editor.addEventListener("cancel", e => {
    if (warned || text.value.trim() === (editing.text ?? "")) return;
    e.preventDefault(); warned = true; said.textContent = "Not saved yet. Press Escape again to discard your changes.";
  });
  text.addEventListener("keydown", e => { if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) keep(e) });

  /* Going through the notes */
  const list = el("dialog", { className: "notes" }), items = el("div"), news = el("p"), find = el("input", { type: "search", placeholder: "Search notes" });
  news.setAttribute("role", "status"); find.setAttribute("aria-label", "Search notes"); list.setAttribute("aria-label", "Notes");
  const tell = (...x) => news.replaceChildren(...x);
  const drop = n => {
    if (!write(all().filter(x => x.id !== n.id))) return tell(FULL);
    tell("Note deleted. ", button("Undo", () => { tell(write([...all().filter(x => x.id !== n.id), n]) ? "Note restored." : FULL) }));
  };
  const show = () => {
    const want = find.value.trim().toLowerCase(), notes = all().sort(inOrder);
    const hits = notes.filter(n => `${n.quote}\n${n.text}`.toLowerCase().includes(want));
    find.hidden = !notes.length; save.hidden = !notes.length;
    items.replaceChildren(...hits.flatMap((n, i) => {
      const q = el("blockquote"); quoted(q, n);
      const go = el("a", { href: `${n.ch}.html#note-${n.id}`, textContent: "Go to text" });
      go.addEventListener("click", e => {
        if (n.ch !== chapter || e.ctrlKey || e.metaKey || e.shiftKey) return;
        e.preventDefault(); list.close(); goTo(n);
      });
      return [hits[i - 1]?.ch !== n.ch ? el("h3", { textContent: n.label }) : null,
        el("article", {}, q, n.text ? el("p", { textContent: n.text, dir: "auto" }) : null,
          el("div", { className: "acts" }, go, button("Edit", () => edit(n)), button("Delete", () => { drop(n); find.focus() }),
            el("time", { textContent: new Date(n.made).toLocaleDateString(undefined, { dateStyle: "medium" }) })))].filter(Boolean);
    }));
    if (!hits.length) items.append(el("p", { textContent: notes.length ? "No note contains that." : "No notes yet. In a chapter, select a word, a sentence or a paragraph, then choose Add note." }));
  };
  const save = button("Save a copy", () => {
    const url = URL.createObjectURL(new Blob([JSON.stringify(all().sort(inOrder), null, 1)], { type: "application/json" }));
    el("a", { href: url, download: `buddenbrooks-notes-${new Date().toLocaleDateString("sv")}.json` }).click();
    setTimeout(() => URL.revokeObjectURL(url), 5000);
  });
  const valid = n => n && /^\d+-\d+$/.test(n.ch) && /^\w+$/.test(n.id) && ["de", "en", "fa"].includes(n.lang)
    && [n.quote, n.text, n.label].every(x => typeof x === "string") && [n.made, n.edited].every(Number.isFinite)
    && Array.isArray(n.at) && n.at.length && n.at.every(a => /^p\d+$/.test(a?.row) && [a.p, a.from].every(Number.isInteger) && a.t && typeof a.t === "string");
  const file = el("input", { type: "file", accept: ".json,application/json", hidden: true });
  file.addEventListener("change", async () => {
    try {
      const come = JSON.parse(await file.files[0].text());
      if (!Array.isArray(come) || !come.every(valid)) throw 0;
      const notes = new Map(all().map(n => [n.id, n])); // where both have a note, the later edit wins
      let changed = 0;
      for (const n of come) if (!(notes.get(n.id)?.edited >= n.edited)) { notes.set(n.id, n); changed++ }
      tell(write([...notes.values()]) ? `${changed} ${changed === 1 ? "note" : "notes"} added or updated.` : FULL);
    } catch { tell("That file is not a copy of notes from this reader.") }
    file.value = "";
  });
  find.addEventListener("input", show);
  list.append(el("header", {}, el("h2", { textContent: "Notes" }), find, button("Close", () => list.close(), { autofocus: true })), news, items,
    el("footer", {}, el("p", { textContent: "Notes are kept in this browser only, and are lost if you clear its site data. Save a copy as a backup or to move them to another device." }),
      el("div", { className: "acts" }, save, button("Load a copy", () => file.click()), file)));
  const openList = () => { tell(); find.value = ""; show(); list.showModal() };

  /* In the chapter */
  let marks = [], pending, timer;
  const paint = () => {
    marks = chapter ? all().filter(n => n.ch === chapter).map(n => ({ n, ranges: locate(n) })) : [];
    if (!window.CSS?.highlights) return;
    const h = new Highlight(...marks.flatMap(m => m.ranges));
    h.priority = -1; // the sentence being read aloud stays on top
    CSS.highlights.set("noted", h);
  };
  const refresh = () => { paint(); if (list.open) show() };
  const goTo = n => {
    if (!n) return;
    document.querySelector(`.tools [data-lang=${n.lang}][aria-pressed=false]`)?.click(); // show its language
    const ranges = locate(n), box = (ranges[0] ?? document.getElementById(n.at[0].row))?.getBoundingClientRect();
    if (!box) return;
    scrollBy({ top: box.top - innerHeight / 4, behavior: "instant" });
    if (!window.CSS?.highlights) return;
    CSS.highlights.set("found", new Highlight(...ranges));
    setTimeout(() => CSS.highlights.delete("found"), 2500);
  };
  const adder = button("Add note", () => pending && edit(pending), { className: "add-note", hidden: true });

  document.body.append(adder, editor, list);
  paint();
  if (chapter) {
    tools.append(button("Notes", openList));
    adder.addEventListener("pointerdown", e => e.preventDefault()); // keep the selection
    adder.addEventListener("mousedown", e => e.preventDefault());
    document.addEventListener("selectionchange", () => {
      clearTimeout(timer);
      timer = setTimeout(() => { // on phones a tap on the button may clear the selection first
        if (editor.open || list.open) return;
        pending = fromSelection();
        adder.hidden = !pending;
        if (!pending) return;
        const box = locate(pending).at(-1)?.getBoundingClientRect(), bar = document.querySelector(".player:not([hidden])");
        if (!box) return;
        const gap = matchMedia("(pointer: coarse)").matches ? 32 : 8; // clear of the selection handles
        const low = (bar ? bar.getBoundingClientRect().top : innerHeight) - adder.offsetHeight - 8;
        const x = box.left + box.width / 2 - adder.offsetWidth / 2;
        adder.style.top = `${scrollY + Math.min(box.bottom + gap, low)}px`;
        adder.style.left = `${Math.max(8, Math.min(x, document.documentElement.clientWidth - adder.offsetWidth - 8))}px`;
      }, 250);
    });
    addEventListener("keydown", e => {
      if (e.key.toLowerCase() !== "n" || e.altKey || e.ctrlKey || e.metaKey || adder.hidden || document.querySelector("dialog[open]")) return;
      e.preventDefault(); edit(pending);
    });
    // A click on marked text opens its note; the shortest one where several overlap
    document.querySelector("main").addEventListener("click", e => {
      if (!getSelection().isCollapsed || e.target.closest("button, a")) return;
      const hit = marks.filter(m => m.ranges.some(r => [...r.getClientRects()].some(b =>
        e.clientX >= b.left && e.clientX <= b.right && e.clientY >= b.top && e.clientY <= b.bottom)))
        .sort((a, b) => a.n.quote.length - b.n.quote.length)[0];
      if (hit) { e.stopPropagation(); edit(hit.n) }
    }, true);
    const fromLink = () => { const id = location.hash.match(/^#note-(\w+)$/)?.[1]; if (id) goTo(all().find(n => n.id === id)) };
    document.readyState === "complete" ? fromLink() : addEventListener("load", fromLink);
    addEventListener("hashchange", fromLink);
  } else document.querySelector(".start").append(button("Notes", openList));
  addEventListener("storage", e => { if (e.key?.endsWith("notes")) refresh() }); // changed in another tab
  addEventListener("pageshow", e => { if (e.persisted) refresh() });
}

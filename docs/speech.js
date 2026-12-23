// Reads the chapter aloud with the voices built into the browser or system.
if (document.body.dataset.chapter && "speechSynthesis" in window) {
  const synth = speechSynthesis, LANG = { de: "German", en: "English" };
  const rows = [...document.querySelectorAll("div.row")];
  let voices = [], queue = [], at = 0, playing = false, run = 0, current;

  const player = document.createElement("section");
  player.className = "player"; player.hidden = true; player.setAttribute("aria-label", "Read aloud");
  player.innerHTML = `<div class="seg"><button data-do="back" aria-label="Previous paragraph">Back</button><button data-do="play">Play</button><button data-do="skip" aria-label="Next paragraph">Skip</button></div>
<label>Read <select data-set="speak"><option value="de,en">German, then English</option><option value="en,de">English, then German</option><option value="de">German only</option><option value="en">English only</option></select></label>
<label>Speed <select data-set="rate">${[.6, .7, .8, .9, 1, 1.1, 1.25, 1.5].map(r => `<option value="${r}">${r}×</option>`).join("")}</select></label>
<label>German voice <select data-voice="de"></select></label><label>English voice <select data-voice="en"></select></label>
<button data-do="close">Close</button><p role="status"></p>`;
  document.body.append(player);
  const $ = s => player.querySelector(s), say = t => { $("[role=status]").textContent = t };
  const speak = $("[data-set=speak]"), rate = $("[data-set=rate]");
  speak.value = store.get("speak", { de: "de", en: "en" }[document.documentElement.dataset.view] ?? "de,en");
  rate.value = store.get("rate", 1);

  if (document.documentElement.dataset.edition === "de") {
    speak.value = "de";
    speak.parentElement.hidden = $("[data-voice=en]").parentElement.hidden = true;
  }

  const loadVoices = () => {
    voices = synth.getVoices().filter(v => !v.name.includes("+")); // Linux lists novelty variants such as "German+Demonic"
    for (const l in LANG) {
      const list = voices.filter(v => v.lang.toLowerCase().startsWith(l)), sel = $(`[data-voice=${l}]`);
      const score = v => /natural|premium|enhanced|neural/i.test(v.name) * 4 + /google|online|siri/i.test(v.name) * 2 + v.default;
      list.sort((a, b) => score(b) - score(a));
      sel.replaceChildren(...list.map(v => new Option(v.name, v.voiceURI)));
      const saved = store.get("voice." + l);
      if (list.some(v => v.voiceURI === saved)) sel.value = saved;
      sel.disabled = !list.length;
    }
  };
  loadVoices();
  synth.addEventListener?.("voiceschanged", loadVoices);

  // Split a paragraph into sentences; long ones at commas, since some voices stop after about 15 seconds
  const pieces = (p, lang) => {
    const nodes = [], walk = document.createTreeWalker(p, NodeFilter.SHOW_TEXT);
    let text = "";
    while (walk.nextNode()) { nodes.push([text.length, walk.currentNode]); text += walk.currentNode.data + (walk.currentNode.nextSibling?.nodeName === "BR" ? "\n" : "") }
    const spans = [], sentences = window.Intl?.Segmenter
      ? [...new Intl.Segmenter(lang, { granularity: "sentence" }).segment(text)].map(s => s.segment)
      : text.match(/[^.!?…]+[.!?…]*\s*|[.!?…]+\s*/g) ?? [];
    let pos = 0;
    for (const s of sentences) {
      let rest = s;
      while (rest.length > 220) {
        const cut = Math.max(...[", ", "; ", ": ", " – ", "—"].map(c => { const i = rest.lastIndexOf(c, 200); return i < 60 ? -1 : i + c.length }));
        const n = cut > 0 ? cut : rest.lastIndexOf(" ", 200) + 1 || 200;
        spans.push([pos, pos += n]); rest = rest.slice(n);
      }
      if (rest) spans.push([pos, pos += rest.length]);
    }
    const point = i => { const [o, n] = nodes.findLast(([o]) => o <= i); return [n, Math.min(i - o, n.length)] };
    return spans.filter(([a, b]) => /[\p{L}\p{N}]/u.test(text.slice(a, b))).map(([a, b]) => {
      const range = new Range(); range.setStart(...point(a)); range.setEnd(...point(b - 1));
      const [n, o] = point(b - 1); range.setEnd(n, Math.min(o + 1, n.length));
      return { text: text.slice(a, b).replace(/\u2060/g, "").trim(), range };
    });
  };
  const build = () => {
    queue = rows.flatMap((row, r) => row.offsetHeight ? speak.value.split(",").flatMap(lang =>
      [...row.querySelectorAll(`:scope > .${lang} p`)].flatMap(p => pieces(p, lang).map(x => ({ ...x, r, lang })))) : []);
  };
  const seek = r => { const i = queue.findIndex(q => q.r >= r); at = i < 0 ? queue.length : i };

  const mark = q => {
    rows.forEach((r, i) => r.classList.toggle("speaking", i === q?.r));
    if (window.CSS?.highlights) q ? CSS.highlights.set("spoken", new Highlight(q.range)) : CSS.highlights.delete("spoken");
    if (!q) return;
    const box = q.range.getBoundingClientRect(), low = player.getBoundingClientRect().top - 20;
    const calm = matchMedia("(prefers-reduced-motion: reduce)").matches;
    if (box.height && (box.top < 70 || box.bottom > low)) scrollBy({ top: box.top - innerHeight / 4, behavior: calm ? "instant" : "smooth" });
  };
  // Pausing cancels and later repeats the sentence: native pause is unreliable on phones
  const halt = () => { run++; playing = false; synth.cancel(); $("[data-do=play]").textContent = "Play" };
  const next = id => {
    if (id !== run) return;
    const q = queue[at];
    if (!q) { halt(); mark(); say("End of the chapter."); return }
    const voice = voices.find(v => v.voiceURI === $(`[data-voice=${q.lang}]`).value);
    if (!voice) {
      halt(); mark(q);
      say(`This browser has no ${LANG[q.lang]} voice. Add one in your system’s speech settings, or open this page in Chrome or Edge.`);
      return;
    }
    mark(q);
    const u = current = new SpeechSynthesisUtterance(q.text); // kept in "current" so it is not garbage-collected
    u.voice = voice; u.lang = voice.lang; u.rate = +rate.value;
    u.onend = () => { if (id === run) { at++; next(id) } };
    u.onerror = e => { if (id === run) { halt(); say(`The voice “${voice.name}” stopped (${e.error}). Press Play to try again, or choose another voice.`) } };
    synth.speak(u);
  };
  const play = () => { halt(); say(""); playing = true; $("[data-do=play]").textContent = "Pause"; next(run) };
  const open = r => { player.hidden = false; document.body.classList.add("listening"); loadVoices(); build(); seek(r); play() };
  const close = () => { halt(); mark(); player.hidden = true; document.body.classList.remove("listening") };

  player.addEventListener("click", e => {
    const act = e.target.dataset.do; if (!act) return;
    if (act === "close") return close();
    if (act === "play") {
      if (playing) return halt();
      if (at >= queue.length) at = 0;
      return play();
    }
    const r = queue[Math.min(at, queue.length - 1)].r;
    if (act === "skip") seek(r + 1);
    else seek(queue.findLast(q => q.r < r)?.r ?? 0);
    playing ? play() : mark(queue[at]);
  });
  player.addEventListener("change", e => {
    const { set, voice } = e.target.dataset, r = queue[at]?.r ?? 0;
    store.set(set ?? "voice." + voice, set === "rate" ? +e.target.value : e.target.value);
    if (set === "speak") { build(); seek(r) }
    if (playing) play();
  });

  const listen = document.createElement("button");
  listen.textContent = "Listen";
  listen.addEventListener("click", () => player.hidden ? open(rows.indexOf(topRow())) : close());
  document.querySelector(".tools").prepend(listen);
  rows.forEach((row, r) => {
    const b = document.createElement("button");
    b.className = "from"; b.textContent = "▶"; b.setAttribute("aria-label", "Listen from this paragraph");
    b.addEventListener("click", e => { e.stopPropagation(); open(r) });
    row.append(b);
  });
  // Switching between one and two languages changes which paragraphs are on the page
  document.querySelector(".tools").addEventListener("click", e => {
    if (!e.target.dataset.view || player.hidden) return;
    const r = queue[at]?.r ?? 0; build(); seek(r); if (playing) play();
  });
  addEventListener("pagehide", close);
}

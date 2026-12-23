// Reads the chapter aloud with the voices built into the browser or system.
const speechBase = document.currentScript.src;
if (document.body.dataset.chapter && "speechSynthesis" in window) {
  const synth = speechSynthesis, LANG = { de: "German", en: "English", fa: "Persian" };
  const root = document.documentElement, edition = root.dataset.edition.split(" ");
  const rows = [...document.querySelectorAll("div.row")];
  let voices = [], queue = [], at = 0, playing = false, run = 0, current, notice = "";

  const player = document.createElement("section");
  player.className = "player"; player.hidden = true; player.setAttribute("aria-label", "Read aloud");
  player.innerHTML = `<div class="seg"><button data-do="back" aria-label="Previous paragraph">Back</button><button data-do="play">Play</button><button data-do="skip" aria-label="Next paragraph">Skip</button></div>
<label>Read <select data-set="speak"><option value="shown">Languages shown, in turn</option>${edition.map(l => `<option value="${l}">${LANG[l]} only</option>`).join("")}</select></label>
<label>Speed <select data-set="rate">${[.6, .7, .8, .9, 1, 1.1, 1.25, 1.5].map(r => `<option value="${r}">${r}×</option>`).join("")}</select></label>
${edition.map(l => `<label>${LANG[l]} voice <select data-voice="${l}"></select></label>`).join("")}
<button data-do="close">Close</button><p role="status"></p>`;
  document.body.append(player);
  const $ = s => player.querySelector(s), say = t => { $("[role=status]").textContent = t };
  const speak = $("[data-set=speak]"), rate = $("[data-set=rate]");
  speak.value = store.get("speak", "shown");
  if (speak.selectedIndex < 0) speak.value = "shown";
  rate.value = store.get("rate", 1);

  speak.parentElement.hidden = edition.length < 2;

  // Built-in Persian voice: pronunciations come with the page, speech is made on this device
  const sounds = document.getElementById("phonemes"), spoken = sounds && JSON.parse(sounds.textContent);
  const BUILTIN = spoken && location.protocol !== "file:" && window.Worker && window.AudioContext
    ? [["Mana", "mana"], ["Parisa", "parisa"]].map(([name, v]) => ({ name: `${name} (built in)`, voiceURI: "builtin-" + v, lang: "fa-IR", builtin: v })) : [];
  let worker, audio, source, jobs = new Map(), serial = 0;
  const persian = spoken && [...document.querySelectorAll("main .row > .fa p")];
  // Each word's pronunciation in its sentence, with the punctuation that follows it
  const pronounce = q => q.text.split(/\s+/).map((w, i) => {
    const end = /[؟?]/.test(w) ? "?" : /!/.test(w) ? "!" : /[.…]/.test(w) ? "." : /:/.test(w) ? ":" : /[،؛,;–—]/.test(w) ? "," : "";
    return [spoken[persian.indexOf(q.p)]?.[q.word + i] ?? "", end];
  });
  const synthesize = (q, speed, voice) => {
    const id = [voice, speed, persian.indexOf(q.p), q.word].join("|");
    if (jobs.has(id)) return jobs.get(id).promise;
    if (!worker) {
      worker = new Worker(new URL("voice/worker.js", speechBase), { type: "module" });
      worker.onmessage = ({ data }) => {
        if (data.progress) { if (playing) say(`Loading the Persian voice, 34 MB, once on this device: ${Math.round(data.progress * 100)}%`); return }
        const job = [...jobs.values()].find(j => j.n === data.id);
        data.error ? job?.no(new Error(data.error)) : job?.ok(data);
      };
      worker.onerror = () => { jobs.forEach(j => j.no(new Error("the voice could not start"))); jobs.clear(); worker = null };
    }
    const job = { n: ++serial };
    job.promise = new Promise((ok, no) => Object.assign(job, { ok, no }));
    job.promise.catch(() => jobs.delete(id));
    jobs.set(id, job);
    if (jobs.size > 6) jobs.delete(jobs.keys().next().value);
    worker.postMessage({ id: job.n, words: pronounce(q), rate: speed, voice });
    return job.promise;
  };
  const speakBuiltin = async (q, id, voice, done, fail) => {
    try {
      const { pcm, sampleRate } = await synthesize(q, +rate.value, voice);
      if (id !== run) return;
      say(notice);
      const later = queue.slice(at + 1, at + 12).find(x => voiceOf(x.lang)?.builtin); // have the next sentence ready
      if (later) synthesize(later, +rate.value, voice).catch(() => {});
      const buffer = audio.createBuffer(1, pcm.length, sampleRate);
      buffer.copyToChannel(pcm, 0);
      source = new AudioBufferSourceNode(audio, { buffer });
      source.connect(audio.destination); source.onended = done; source.start();
    } catch (e) { fail({ error: e.message }) }
  };

  const loadVoices = () => {
    voices = synth.getVoices().filter(v => !v.name.includes("+")); // Linux lists novelty variants such as "German+Demonic"
    voices.push(...BUILTIN);
    for (const l of edition) {
      const list = voices.filter(v => v.lang.toLowerCase().startsWith(l)), sel = $(`[data-voice=${l}]`);
      const score = v => /natural|premium|enhanced|neural/i.test(v.name) * 4 + /google|online|siri/i.test(v.name) * 2 + !!v.builtin * 3 + v.default;
      list.sort((a, b) => score(b) - score(a));
      sel.replaceChildren(...list.map(v => new Option(v.name, v.voiceURI)));
      const saved = store.get("voice." + l);
      if (list.some(v => v.voiceURI === saved)) sel.value = saved;
      if (!list.length) sel.replaceChildren(new Option("None on this device", ""));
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
        const cut = Math.max(...[", ", "; ", ": ", " – ", "—", "، ", "؛ "].map(c => { const i = rest.lastIndexOf(c, 200); return i < 60 ? -1 : i + c.length }));
        const n = cut > 0 ? cut : rest.lastIndexOf(" ", 200) + 1 || 200;
        spans.push([pos, pos += n]); rest = rest.slice(n);
      }
      if (rest) spans.push([pos, pos += rest.length]);
    }
    const point = i => { const [o, n] = nodes.findLast(([o]) => o <= i); return [n, Math.min(i - o, n.length)] };
    return spans.filter(([a, b]) => /[\p{L}\p{N}]/u.test(text.slice(a, b))).map(([a, b]) => {
      const range = new Range(); range.setStart(...point(a)); range.setEnd(...point(b - 1));
      const [n, o] = point(b - 1); range.setEnd(n, Math.min(o + 1, n.length));
      return { text: text.slice(a, b).replace(/\u2060/g, "").trim(), range, p, word: text.slice(0, a).split(/\s+/).filter(Boolean).length };
    });
  };
  const voiceOf = l => voices.find(v => v.voiceURI === $(`[data-voice=${l}]`).value);
  const build = () => {
    const shown = root.dataset.langs.split(" ");
    if (root.dataset.swap === "1") shown.reverse();
    const want = speak.value === "shown" ? shown : [speak.value], missing = want.filter(l => !voiceOf(l)).map(l => LANG[l]);
    const spoken = want.filter(voiceOf);
    notice = missing.length ? `This browser has no ${missing.join(" or ")} voice${spoken.length ? ", so it is skipped" : ""}.${sounds && missing.includes("Persian") ? " The built-in Persian voice works in your online copy." : ""} Add one in your system’s speech settings, or try this page in Microsoft Edge.` : "";
    queue = rows.flatMap((row, r) => row.offsetHeight ? spoken.flatMap(lang =>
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
  const halt = () => { run++; playing = false; synth.cancel(); if (source) { source.onended = null; try { source.stop() } catch {} source = null } $("[data-do=play]").textContent = "Play" };
  const next = id => {
    if (id !== run) return;
    const q = queue[at];
    if (!q) { halt(); mark(); say(queue.length ? "End of the chapter." : notice); return }
    const voice = voiceOf(q.lang);
    mark(q);
    const done = () => { if (id === run) { at++; next(id) } };
    const fail = e => { if (id === run) { halt(); say(`The voice “${voice.name}” stopped (${e.error}). Press Play to try again, or choose another voice.`) } };
    if (voice.builtin) return speakBuiltin(q, id, voice.builtin, done, fail);
    const u = current = new SpeechSynthesisUtterance(q.text); // kept in "current" so it is not garbage-collected
    u.voice = voice; u.lang = voice.lang; u.rate = +rate.value;
    u.onend = done; u.onerror = fail;
    synth.speak(u);
  };
  const play = () => {
    if (BUILTIN.length) { audio ??= new AudioContext(); audio.resume() } // browsers allow sound only after a click
    halt(); build(); say(notice); playing = true; $("[data-do=play]").textContent = "Pause"; next(run) };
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
    if (!queue.length) return;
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
  // Changing languages changes what there is to read
  document.querySelector(".tools").addEventListener("click", e => {
    if (!(e.target.dataset.lang || e.target.dataset.act === "swap") || player.hidden) return;
    const r = queue[at]?.r ?? 0; build(); seek(r); if (playing) play();
  });
  addEventListener("pagehide", close);
}

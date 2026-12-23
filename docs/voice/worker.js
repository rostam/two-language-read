// tiny-ava voice in the browser. Everything runs on this device; no text is sent anywhere.
import * as ort from "./ort.wasm.bundle.min.mjs";
const CACHE = "buddenbrooks-voice-2", SIZES = { "tiny-ava-v2.onnx": 19e6, "ort-wasm-simd-threaded.wasm": 15e6 };
let ready, loaded = 0, chain = Promise.resolve();

async function load(name) {
  const url = new URL(name, import.meta.url).href, store = await caches.open(CACHE).catch(() => null);
  const hit = await store?.match(url);
  if (hit) return hit.arrayBuffer();
  const r = await fetch(url);
  if (!r.ok) throw new Error(`${name}: ${r.status}`);
  const parts = [], body = r.body.getReader(), total = Object.values(SIZES).reduce((a, b) => a + b);
  for (let c; !(c = await body.read()).done;) { parts.push(c.value); loaded += c.value.length; postMessage({ progress: Math.min(.99, loaded / total) }) }
  const blob = new Blob(parts);
  await store?.put(url, new Response(blob)).catch(() => {});
  return blob.arrayBuffer();
}
async function start() {
  const [model, wasm, cfg] = await Promise.all([load("tiny-ava-v2.onnx"), load("ort-wasm-simd-threaded.wasm"), fetch(new URL("tiny-ava-v2.json", import.meta.url)).then(r => r.json())]);
  ort.env.wasm.numThreads = self.crossOriginIsolated ? Math.min(4, navigator.hardwareConcurrency || 1) : 1;
  ort.env.wasm.wasmBinary = wasm;
  return { cfg, session: await ort.InferenceSession.create(model, { executionProviders: ["wasm"] }) };
}
const IPA = { a: "a", A: "ɑ", e: "e", o: "o", i: "i", u: "u", p: "p", b: "b", t: "t", d: "d", k: "k", g: "ɡ", q: "q", "?": "ʔ", f: "f", v: "v",
  s: "s", z: "z", S: "ʃ", Z: "ʒ", x: "x", h: "h", C: "tʃ", j: "dʒ", m: "m", n: "n", l: "l", r: "r", y: "j" };
const vowel = c => "aAeoiu".includes(c);
// "ketAb-e" -> sounds with stress on the last vowel before the ezafe
function sounds(word) {
  const [, stem, ezafe = ""] = word.match(/^(.*?)(?:-(y?e))?$/), s = [...stem.replace(/^\?(?=[aAeoiu])/, "")].filter(c => IPA[c]);
  const main = s.findLastIndex(vowel);
  return [...s.map((c, i) => [IPA[c], i === main ? 1 : 0]), ...[...ezafe].map(c => [IPA[c], vowel(c) ? 2 : 0])];
}
async function speak({ id, words, rate, voice }) {
  try {
    const { cfg, session } = await (ready ??= start().catch(e => { ready = null; loaded = 0; throw e }));
    const seq = [["<bos>", 0]], mark = () => ",.?!:".includes(seq.at(-1)[0]), first = () => seq.length === 1;
    for (const [said, end] of words) {
      for (const w of said.split("_")) {
        const s = sounds(w);
        if (s.length) seq.push(...(first() || mark() ? [] : [["<sp>", 0]]), ...s);
      }
      if (end && !first() && !mark()) seq.push([end, 0]);
    }
    if (first()) { const pcm = new Float32Array(2400); return postMessage({ id, pcm, sampleRate: cfg.sample_rate }, [pcm.buffer]) }
    if (!mark()) seq.push([",", 0]);
    seq.push(["<eos>", 0]);
    const ints = a => new ort.Tensor("int64", BigInt64Array.from(a, BigInt), [1, a.length]), one = x => new ort.Tensor("float32", Float32Array.of(x), [1]);
    const { audio } = await session.run({ tokens: ints(seq.map(([s]) => cfg.symbols.indexOf(s))), stress: ints(seq.map(([, n]) => n)),
      voice: new ort.Tensor("int64", BigInt64Array.of(BigInt(cfg.voices.indexOf(voice))), [1]), speed: one(rate), pitch_shift: one(0), pitch_range: one(1.05) });
    const top = audio.data.reduce((m, x) => Math.max(m, Math.abs(x)), 0), pcm = Float32Array.from(audio.data, top > .97 ? x => x * .97 / top : undefined);
    postMessage({ id, pcm, sampleRate: cfg.sample_rate }, [pcm.buffer]);
  } catch (e) { postMessage({ id, error: String(e.message ?? e) }) }
}
onmessage = e => { chain = chain.then(() => speak(e.data)) };

// Piper voice in the browser. Everything runs on this device; no text is sent anywhere.
import * as ort from "./ort.wasm.bundle.min.mjs";
const CACHE = "buddenbrooks-voice-1", SIZES = { "fa.onnx": 32e6, "ort-wasm-simd-threaded.wasm": 15e6 };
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
  const [model, wasm, cfg] = await Promise.all([load("fa.onnx"), load("ort-wasm-simd-threaded.wasm"), fetch(new URL("fa.json", import.meta.url)).then(r => r.json())]);
  ort.env.wasm.numThreads = self.crossOriginIsolated ? Math.min(4, navigator.hardwareConcurrency || 1) : 1;
  ort.env.wasm.wasmBinary = wasm;
  return { cfg, session: await ort.InferenceSession.create(model, { executionProviders: ["wasm"] }) };
}
async function speak({ id, phonemes, rate }) {
  try {
    const { cfg, session } = await (ready ??= start().catch(e => { ready = null; loaded = 0; throw e }));
    const ids = [1, 0];
    for (const p of phonemes) for (const i of cfg.ids[p] ?? []) ids.push(i, 0);
    ids.push(2);
    const out = await session.run({
      input: new ort.Tensor("int64", BigInt64Array.from(ids, BigInt), [1, ids.length]),
      input_lengths: new ort.Tensor("int64", BigInt64Array.of(BigInt(ids.length)), [1]),
      scales: new ort.Tensor("float32", Float32Array.of(cfg.noise, cfg.length / rate, cfg.noiseW), [3]),
    });
    const pcm = Float32Array.from(Object.values(out)[0].data);
    postMessage({ id, pcm, sampleRate: cfg.rate }, [pcm.buffer]);
  } catch (e) { postMessage({ id, error: String(e.message ?? e) }) }
}
onmessage = e => { chain = chain.then(() => speak(e.data)) };

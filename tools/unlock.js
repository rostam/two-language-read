// Decrypts the page in the browser. The password is never sent anywhere.
(() => {
  const { salt, rounds } = document.currentScript.dataset;
  const name = location.pathname.split("/").pop().replace(/\.html$/, "") || "index";
  const SLOT = "buddenbrooks.unlock", main = document.querySelector(".unlock"), $ = s => main.querySelector(s);
  const bytes = b64 => Uint8Array.from(atob(b64), c => c.charCodeAt(0));
  const useKey = raw => crypto.subtle.importKey("raw", raw, "AES-GCM", false, ["decrypt"]);

  // Remembered devices keep a key that scripts can use but not read out
  const db = (mode, act) => new Promise((ok, no) => {
    const o = indexedDB.open(SLOT, 1);
    o.onupgradeneeded = () => o.result.createObjectStore("keys");
    o.onerror = () => no(o.error);
    o.onsuccess = () => {
      const t = o.result.transaction("keys", mode), r = act(t.objectStore("keys"));
      t.oncomplete = () => { o.result.close(); ok(r.result) }; t.onerror = () => no(t.error);
    };
  });
  const forget = async () => { sessionStorage.removeItem(SLOT); await db("readwrite", s => s.clear()).catch(() => {}) };
  const saved = async () => {
    const s = sessionStorage.getItem(SLOT);
    return s ? useKey(bytes(s)) : db("readonly", s => s.get("key")).catch(() => null);
  };

  const file = fetch(name + ".bin", { cache: "no-cache" }).then(r => { if (!r.ok) throw new Error("load"); return r.arrayBuffer() });
  file.catch(() => {});
  const open = async key => {
    const f = new Uint8Array(await file);
    const zip = await crypto.subtle.decrypt({ name: "AES-GCM", iv: f.slice(0, 12), additionalData: new TextEncoder().encode(name) }, key, f.slice(12));
    return new Response(new Blob([zip]).stream().pipeThrough(new DecompressionStream("gzip"))).text();
  };
  const show = html => {
    window.storePrefix = "buddenbrooks.private."; // keep the place apart from the public edition
    document.open(); document.write(html); document.close();
  };
  const problem = e => e.name === "OperationError" ? "That password is not right. Check the words and the spaces between them."
    : "The page could not be loaded. Check your connection and reload.";

  $("form").addEventListener("submit", async e => {
    e.preventDefault();
    const b = $("button"), status = $("[role=status]");
    b.disabled = true; status.textContent = "Unlocking…";
    try {
      const pw = $("#pw").value.trim().toLowerCase().split(/\s+/).join(" ");
      const base = await crypto.subtle.importKey("raw", new TextEncoder().encode(pw), "PBKDF2", false, ["deriveBits"]);
      const raw = await crypto.subtle.deriveBits({ name: "PBKDF2", hash: "SHA-256", salt: bytes(salt), iterations: +rounds }, base, 256);
      const key = await useKey(raw), html = await open(key);
      await forget();
      const session = () => sessionStorage.setItem(SLOT, btoa(String.fromCharCode(...new Uint8Array(raw))));
      if ($("#keep").checked) await db("readwrite", s => s.put(key, "key")).catch(session); else session();
      show(html);
    } catch (err) { status.textContent = problem(err); b.disabled = false; $("#pw").select() }
  });

  (async () => {
    if (location.search === "?lock") { await forget(); history.replaceState(null, "", location.pathname) }
    try {
      const key = await saved();
      if (key) return show(await open(key));
    } catch (err) {
      if (err.name !== "OperationError") $("[role=status]").textContent = problem(err);
    }
    main.hidden = false; $("#pw").focus();
  })();
})();

// Encrypt private/site for reading online: node tools/encrypt.mjs
// Writes docs/private/. The password is in private/password.txt and never leaves this computer.
// AES-256-GCM, one random nonce per file; key from PBKDF2-SHA-256. The file name is authenticated too.
import { readFileSync, writeFileSync, readdirSync, existsSync, mkdirSync, rmSync, copyFileSync } from "node:fs";
import { gzipSync } from "node:zlib";
import { webcrypto as crypto } from "node:crypto";

const root = new URL("..", import.meta.url).pathname, site = root + "private/site/", out = root + "docs/private/";
const ROUNDS = 1_000_000;
const password = readFileSync(root + "private/password.txt", "utf8").trim();
if (password.split(/\s+/).length < 6) throw new Error("Use at least six random words: anyone can download the files and guess offline.");
const saltFile = root + "private/salt.txt"; // kept, so devices stay unlocked after an update
if (!existsSync(saltFile)) writeFileSync(saltFile, Buffer.from(crypto.getRandomValues(new Uint8Array(16))).toString("base64"));
const salt = readFileSync(saltFile, "utf8").trim(), utf8 = t => new TextEncoder().encode(t);

const base = await crypto.subtle.importKey("raw", utf8(password), "PBKDF2", false, ["deriveKey"]);
const key = await crypto.subtle.deriveKey({ name: "PBKDF2", hash: "SHA-256", salt: Buffer.from(salt, "base64"), iterations: ROUNDS },
  base, { name: "AES-GCM", length: 256 }, false, ["encrypt"]);

rmSync(out, { recursive: true, force: true }); mkdirSync(out);
const stub = `<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex, nofollow">
<title>Private reader</title>
<link rel="stylesheet" href="../style.css">
<script src="unlock.js" data-salt="${salt}" data-rounds="${ROUNDS}" defer></script>
</head>
<body><main class="unlock" hidden>
<h1>Private reader</h1>
<form><label for="pw">Password</label>
<input id="pw" type="password" autocomplete="current-password" autocapitalize="none" spellcheck="false" required>
<label class="check"><input id="keep" type="checkbox" checked> Remember on this device</label>
<button>Unlock</button><p role="status"></p></form>
</main><noscript>This page needs JavaScript.</noscript></body>
</html>
`;
let n = 0;
for (const f of readdirSync(site).filter(f => f.endsWith(".html"))) {
  const name = f.slice(0, -5);
  const page = readFileSync(site + f, "utf8")
    .replace(/(href|src)="(style\.css|prefs\.js|reader\.js|speech\.js|icon\.svg|fonts\/)/g, '$1="../$2')
    .replace("</footer>", '<p><a href="index.html?lock">Lock this device</a></p></footer>')
    .replace("</body>", `<script>addEventListener("load", () => { if (location.hash) document.getElementById(location.hash.slice(1))?.scrollIntoView() })</script></body>`);
  const iv = crypto.getRandomValues(new Uint8Array(12));
  const data = await crypto.subtle.encrypt({ name: "AES-GCM", iv, additionalData: utf8(name) }, key, gzipSync(page, { level: 9 }));
  writeFileSync(out + name + ".bin", Buffer.concat([iv, Buffer.from(data)]));
  writeFileSync(out + f, stub); n++;
}
copyFileSync(root + "tools/unlock.js", out + "unlock.js");
copyFileSync(root + "private/fonts/naskh.woff2", root + "docs/fonts/naskh.woff2");
console.log("encrypted", n, "pages");

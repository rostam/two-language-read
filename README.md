# Buddenbrooks in German

Read or listen to Thomas Mann's *Buddenbrooks* in German: https://rostam.github.io/two-language-read/

- Listen with the voices built into your browser or system, with the current sentence highlighted
- Change the text size, switch between light and dark
- Left and right arrow keys turn chapters
- Your place and finished chapters are remembered in your browser only

## How it is made

`docs/` is a static site served by GitHub Pages. `python3 tools/build.py` regenerates it from `data/` using only the standard library.

The tools can also build a private edition with an English translation beside the German, matched paragraph by paragraph. The translation is not included here, because it is probably still in copyright in Germany and other countries with a term of life plus 70 years. With your own copy of the two source files:

```sh
pip install beautifulsoup4 lxml fastembed numpy
mkdir -p private
python3 tools/extract.py EN.html DE.html private/blocks.json
python3 tools/align.py private/blocks.json data/align.json   # several minutes on a CPU
python3 tools/build.py                                       # also writes private/site/
```

A scanned Persian translation can be added as a third language. `heads_fa.py`, `ocr_fa.py`, `stops_fa.py` and `extract_fa.py` turn the scan into `private/fa.json`; then run `align.py private/fa.json private/align-fa.json fa` and rebuild. Each script explains its arguments at the top, and corrections go in `private/fixes-fa.json`.

Spelling of the scanned Persian text: `extract_fa.py … --raw`, then `spell_fa.py` (once with `words`, once with `real`), `choose_fa.py`, and `extract_fa.py` again without `--raw`. The method follows [Context-aware Persian Spell Checker for OCR post-processing](https://github.com/NajmeHabibi/Context-aware-Persian-Spell-Checker-for-OCR-post-processing) by Najme Habibi (dictionary, masking, ParsBERT), and adds a second look at the scan (`alternatives_fa.py`) and protection for names.

`tools/voice_fa.py` prepares a Persian voice that runs in the browser: the [Piper](https://github.com/rhasspy/piper) voice `fa_IR-ganji_adabi` (dataset CC0), run with ONNX Runtime Web (MIT).

`node tools/encrypt.mjs` encrypts the private edition into `docs/private/` for its owner to read online. It needs a password of at least six random words in `private/password.txt`.

`private/` is ignored by git. To correct a wrong pair, add it to `FIXES` in `tools/build.py` and rebuild.

German text: [Project Gutenberg eBook 34811](https://www.gutenberg.org/ebooks/34811). Fonts: Literata and UnifrakturMaguntia, both under the SIL Open Font License.

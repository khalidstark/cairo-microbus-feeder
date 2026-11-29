# Vendored third-party code

## HiGHS (WebAssembly build) - `vendor/highs/`
- Source: npm package `highs` 1.16.0 (https://www.npmjs.com/package/highs, build of https://github.com/ERGO-Code/HiGHS via Emscripten), files `build/highs.js` and `build/highs.wasm`.
- Licence: MIT (see `vendor/highs/LICENSE`).
- sha256: `highs.js` 4e21caba96b452eb70c7796779082b7997727850a468d8ce5b0a3ee82e030e6e, `highs.wasm` 69a85477acde13876c8fe83357959724e795abdfd144af0531f920d41b5f813e
- Used by `js/exact.js`, same origin, hash-verified with `crypto.subtle.digest` before execution/instantiation (fails closed to the CLIPPER-only path with a visible message). Works offline.
- To update: replace the files, update the hashes in `js/exact.js` and here.

## CDN scripts in index.html
MapLibre GL 4.7.1 and deck.gl 9.0.38 are pinned to exact versions with `integrity="sha384-..."` and `crossorigin="anonymous"`. Map tiles and fonts are not executable code.

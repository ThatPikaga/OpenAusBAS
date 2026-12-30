# Self-hosted Tesseract.js (receipt OCR)

These files are vendored so that OpenAusBAS can read receipt photos **without any
internet access at runtime**: the phone talks only to the computer that serves
the app, over the home network. Nothing here is loaded from a CDN.

Tesseract.js is Apache-2.0. `eng.traineddata` comes from the Tesseract
`tessdata_fast` repository (Apache-2.0).

## Exact versions and upstream URLs

| File | Version / source | URL |
| --- | --- | --- |
| `tesseract.min.js` | Tesseract.js **6.0.1**, browser UMD bundle | `https://cdn.jsdelivr.net/npm/tesseract.js@6.0.1/dist/tesseract.min.js` |
| `worker.min.js` | Tesseract.js **6.0.1**, worker script | `https://cdn.jsdelivr.net/npm/tesseract.js@6.0.1/dist/worker.min.js` |
| `tesseract-core-simd-lstm.wasm.js` | tesseract.js-core **6.1.2**, SIMD + LSTM core (the one a `tessdata_fast` model needs) | `https://cdn.jsdelivr.net/npm/tesseract.js-core@6.1.2/tesseract-core-simd-lstm.wasm.js` |
| `tesseract-core-lstm.wasm.js` | tesseract.js-core **6.1.2**, non-SIMD LSTM fallback for older CPUs | `https://cdn.jsdelivr.net/npm/tesseract.js-core@6.1.2/tesseract-core-lstm.wasm.js` |
| `eng.traineddata.gz` | `tessdata_fast` `eng.traineddata` @ `main`, gzipped locally | `https://github.com/tesseract-ocr/tessdata_fast/raw/main/eng.traineddata` |

`tesseract.js@6.0.1` declares a dependency on `tesseract.js-core@^6.0.0`; the
core files above are the 6.1.2 build of that same major, which is the version
`worker.min.js` resolves from its default CDN path. They are API compatible
(the SIMD and non-SIMD variants are selected automatically by the worker).

**The `-lstm` cores are the required ones.** `worker.min.js` asks for
`tesseract-core-simd-lstm.wasm.js` whenever the model is LSTM-only, which every
`tessdata_fast`/`tessdata_best` model is. Shipping only the non-LSTM cores
(`tesseract-core-simd.wasm.js`) makes recognition fail with an `importScripts`
NetworkError. The non-LSTM variants were therefore dropped to stay inside the
size budget.

Sizes (total ≈ 9.7 MB, under the 16 MB budget):

| File | Size |
| --- | --- |
| `tesseract.min.js` | 62 KB |
| `worker.min.js` | 111 KB |
| `tesseract-core-simd-lstm.wasm.js` | 3.8 MB |
| `tesseract-core-lstm.wasm.js` | 3.8 MB |
| `eng.traineddata.gz` | 1.97 MB (4.11 MB uncompressed) |

## Regenerating

```bash
cd web/tesseract
curl -sSL -o tesseract.min.js "https://cdn.jsdelivr.net/npm/tesseract.js@6.0.1/dist/tesseract.min.js"
curl -sSL -o worker.min.js "https://cdn.jsdelivr.net/npm/tesseract.js@6.0.1/dist/worker.min.js"
curl -sSL -o tesseract-core-simd.wasm.js "https://cdn.jsdelivr.net/npm/tesseract.js-core@6.1.2/tesseract-core-simd.wasm.js"
curl -sSL -o tesseract-core.wasm.js "https://cdn.jsdelivr.net/npm/tesseract.js-core@6.1.2/tesseract-core.wasm.js"

curl -sSL -o /tmp/eng.traineddata "https://github.com/tesseract-ocr/tessdata_fast/raw/main/eng.traineddata"
gzip -9 -c /tmp/eng.traineddata > eng.traineddata.gz
gunzip -t eng.traineddata.gz          # sanity check
```

The `tessdata_fast` repo does not publish an `eng.traineddata.gz.md5` next to
the raw file (the CDN file is a plain 404), so no `.md5` sidecar is vendored.

## How the app must load these (wiring note for the Dart side)

Because `web/` is copied verbatim into `build/web/`, these files are served at
`/tesseract/...`. Create the worker with **explicit local paths** so
Tesseract.js never falls back to its CDN defaults:

```dart
// dart:js_interop / package:web, roughly:
final worker = await Tesseract.createWorker(
  'eng',
  1,
  {
    'workerPath': 'tesseract/worker.min.js',
    'corePath': 'tesseract',           // worker appends tesseract-core[-simd].wasm.js
    'langPath': 'tesseract',           // fetches tesseract/eng.traineddata.gz
    'workerBlobURL': false,            // the worker must be same-origin; keeps CSP simple
    'gzip': true,
  },
);
```

`corePath` is a *directory*: the worker appends `/tesseract-core-simd.wasm.js`
when the CPU supports SIMD (every phone from the last few years) and
`/tesseract-core.wasm.js` otherwise, which is why both cores are vendored.

If `web/tesseract/tesseract.min.js` is missing the shell logs a warning and the
app keeps working: the expense is simply typed in by hand. The service worker
precaches every file above, so OCR also works offline after the first visit.

## Notes

- `tessdata_fast` is used rather than `tessdata_best`: it is ~5x smaller and
  accurate enough for printed receipt totals, which is the only OCR in the app.
- Only English is vendored. Australian receipts are English.
- Tesseract.js 6 also ships `tesseract-core-simd-lstm.wasm.js` /
  `tesseract-core-lstm.wasm.js` for `lstmOnly: true`. They are not vendored: the
  full cores already include the LSTM engine and keep the worker options simple.

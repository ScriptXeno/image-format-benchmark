# image-format-benchmark

JPEG, WebP, AVIF and JPEG XL on 65 photos: 4,550 encodes, scored with SSIMULACRA2 and Butteraugli.

Post: https://scriptxeno.github.io/posts/avif-vs-webp-vs-jpeg-xl/

| File | What it holds |
|---|---|
| `results.jsonl` | One line per encode: image, setting, quality, bytes, encode and decode CPU seconds, `s2` (SSIMULACRA2), `ba_max` and `ba_3n` (Butteraugli) |
| `summary.csv` | Median size and time to reach a SSIMULACRA2 score of 50 to 90, by photo set |
| `dims.json` | Width and height of each photo |
| `match.py` | The post's tables: size and quality number that match JPEG 60, 75, 80, 85 and 90 |
| `bench.py`, `analyze.py` | The benchmark and the summary |

Don't compare the decode times: `djpeg` writes PPM and the other decoders write PNG, so they mostly measure file writing.

Photos: the 24 Kodak test images and the 41 professional validation photos of CLIC 2020. They aren't in this repository; download them from their own pages, put them in `corpus/` as PNG, and run `bench.py 3`, then `analyze.py results.jsonl corpus out`.

Encoders: libjpeg-turbo 2.1.5, libwebp 1.5.0, libavif 1.2.1 (aom 3.12.1), libjxl 0.11.2, on an Intel i7-4600U, December 2026.

Code: MIT. Data: CC BY 4.0, credit ScriptXeno with a link to the post.

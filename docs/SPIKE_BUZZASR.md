# Spike: BuzzASR/korean as a drop-in Whisper model

Question: BuzzASR/korean is Whisper large-v3 fine-tuned for Korean (MIT, arXiv 2609.09554). It
keeps Whisper's architecture, so it could ship as a third WhisperKit model with no new dependency.
Is it better than the large-v3 the app ships today?

Status (2026-12-08): **measured. Not worth shipping.** No app code changed.

## Answer

Once two artefacts are taken out, BuzzASR transcribes Korean **no better than large-v3**. What
it does change is mostly bad for captions:

- **Better:** it almost never appends speech nobody said. large-v3 ended 29 of 382 FLEURS
  sentences with `감사합니다.` (once with `MBC 뉴스 김성현입니다.`); BuzzASR did it once. This
  is the whole of its lead in raw CER.
- **Worse: it drops punctuation.** 4 of 382 FLEURS sentences carried any `. , ? !`, against 304
  for large-v3. `CaptionBuilder` splits after sentence punctuation and after commas (spec §8,
  rules 2 and 3), so captions would lose two of their four split rules and lean on silence and
  length alone.
- **Worse:** Latin text comes out lower-cased (`faa`, `xdr-tb`, `de information`).
- **Worse:** one FLEURS sentence decoded as nothing but `"""""…` — a collapsed decode that would
  have become a caption of quote marks.
- **Same:** speed. 7.27 s vs 7.46 s per clip (25 FLEURS clips, nothing else running). Same
  architecture, same tensor shapes.

Shipping it would also mean hosting a 3 GB CoreML conversion ourselves on Hugging Face.

The one real win — no phantom `감사합니다` — is a problem worth attacking in the app directly,
on the model we already ship.

## Setup

- **Model:** `BuzzASR/korean` at revision `ee4634aaaf3d5d0cf26c5e59e676b83bb0aa2d4d` (2026-11-02),
  `vocab_size` 51866, 128 mel bins, 32+32 layers: plain large-v3 shapes.
- **Conversion:** argmaxinc/whisperkittools `84f77a8` (installed from GitHub, not on PyPI), torch
  2.5.0, coremltools 9.0:

  ```
  whisperkit-generate-model --model-version <local snapshot> --output-dir <out> \
    --generate-decoder-context-prefill-data --text-decoder-max-sequence-length 224
  ```

  `--text-decoder-max-sequence-length 224` matters: the default is the model's 448, while the
  shipped `openai_whisper-large-v3_turbo` folder uses 224. Every input shape of the result matches
  the shipped folder. The built-in torch-vs-CoreML checks passed (PSNR 55–63 on the encoder).
  About 29 minutes on this Mac. `config.json` and `generation_config.json` are copied in from the
  snapshot, as in Argmax's folders. **Nothing was uploaded** (`--upload-results` was not passed).
- **Decoding:** [`Tools/asr-eval`](../Tools/asr-eval), a WhisperKit 1.1.0 harness at the revision
  FCPCaptionCore resolves, with `WhisperKitEngine`'s defaults: `language: "ko"`, 5 temperature
  fallbacks, word timestamps, 16 workers, encoder and decoder on the Neural Engine. Greedy only:
  WhisperKit has no beam search, although BuzzASR's card recommends `num_beams=5`.
- **Baseline:** the app's own `large-v3` (`openai_whisper-large-v3_turbo`, already on disk).

## Test sets

| Set | Clips | Audio | Reference style | In BuzzASR's training domain? |
|---|---|---|---|---|
| FLEURS `ko_kr` test, all rows | 382 | 80 min | `raw_transcription`; numbers as digits | Yes — trained on FLEURS train |
| Zeroth-Korean test | 457 | 72 min | numbers spelled in Hangul (`마흔 일곱 주`) | No |

CER uses the rules from [SPIKE_QWEN3_ASR.md](SPIKE_QWEN3_ASR.md): NFC, parenthesised non-Hangul
glosses removed, letters and digits only.

## Results

| | FLEURS CER | FLEURS, no digits | Zeroth CER | Zeroth, no digits |
|---|---|---|---|---|
| large-v3 (shipped) | 3.60% | 2.95% | **4.56%** | 3.29% |
| large-v3, trailing `감사합니다` removed | 2.79% | 2.15% | 4.54% | 3.26% |
| BuzzASR/korean | **2.94%** | 2.65% | 5.96% | 3.30% |
| B − A, 95% bootstrap CI | −0.66 pt [−1.34, +0.32] | −0.30 pt [−1.07, +0.94] | +1.40 pt [+0.86, +1.92] | +0.01 pt [−0.29, +0.30] |

"No digits" keeps only sentences where no digit appears in the reference or either hypothesis
(292 of 382, 324 of 457). It exists because number style moves CER on its own: BuzzASR writes
`1344조 3천억`, `13%`, which Zeroth's Hangul references count as errors, and FLEURS's digit
references reward. With numbers and the phantom phrase both out of the way, neither set separates
the two models.

| | Sentences with an unspoken phrase or a collapsed decode | Sentences with any punctuation |
|---|---|---|
| large-v3, FLEURS | 29 / 382 | 304 / 382 |
| BuzzASR, FLEURS | 1 / 382 (the `"""` collapse) | 4 / 382 |
| large-v3, Zeroth | 4 / 457 | 237 / 457 |
| BuzzASR, Zeroth | 2 / 457 | 13 / 457 |

FLEURS ends every clip right after the speech, which is where Whisper appends `감사합니다`, so
7.6% overstates how often it lands in a long clip. How often it does in real footage has not been
measured.

### Not comparable with earlier numbers

SPIKE_QWEN3_ASR.md has large-v3 at 3.13% on FLEURS. That was the first 100 rows; this is all 382,
and run-to-run variance with temperature fallbacks is large (see PROGRESS.md, 2026-09-09). Compare
models only inside one table.

## Reproducing

1. Download into one data directory: `google/fleurs` `data/ko_kr/test.tsv` and
   `data/ko_kr/audio/test.tar.gz` (unpacked to `fleurs/audio/test/`), and
   `kresnik/zeroth_korean` `data/test-00000-of-00001.parquet` as `zeroth/test.parquet`.
2. `python3 -I Tools/asr-eval/prep.py <data-dir>` (needs `pyarrow`, `soundfile`) writes
   `fleurs.jsonl` and `zeroth.jsonl`.
3. `cd Tools/asr-eval && swift build -c release`, then for each model and set:
   `.build/release/asr-eval <model folder> <data-dir>/<set>.jsonl <label>.<set>.jsonl`.
   It appends and skips clips already written, so an interrupted run resumes. Do not pipe its
   stderr through `head`: SIGPIPE kills it mid-run.
4. `python3 -I Tools/asr-eval/score.py <a>.<set>.jsonl <b>.<set>.jsonl`. It refuses two files
   that cover different clips.

"""Builds the two Korean test manifests asr-eval reads: one JSON line per clip, {id, path, ref}.

Usage: python3 -I prep.py <data-dir>

<data-dir> must already hold, downloaded by hand (see docs/SPIKE_BUZZASR.md):
  fleurs/test.tsv, fleurs/audio/test/*.wav   google/fleurs data/ko_kr (test.tsv, audio/test.tar.gz)
  zeroth/test.parquet                        kresnik/zeroth_korean data/test-00000-of-00001.parquet
Writes fleurs.jsonl and zeroth.jsonl into <data-dir>, and zeroth/audio/*.wav (16 kHz PCM).
Needs pyarrow and soundfile.
"""
import csv, io, json, os, sys

import pyarrow.parquet as pq
import soundfile as sf

D = os.path.abspath(sys.argv[1])

# FLEURS ko_kr test, every row. Reference = raw_transcription (column 3), as in SPIKE_QWEN3_ASR.md.
n, secs = 0, 0.0
with open(f"{D}/fleurs.jsonl", "w") as out, open(f"{D}/fleurs/test.tsv", newline="") as f:
    for row in csv.reader(f, delimiter="\t", quoting=csv.QUOTE_NONE):
        path = f"{D}/fleurs/audio/test/{row[1]}"
        if not os.path.exists(path):
            sys.exit(f"missing audio for a manifest row: {path}")
        out.write(json.dumps({"id": row[1], "path": path, "ref": row[2]}, ensure_ascii=False) + "\n")
        n += 1
        secs += int(row[5]) / 16000
if n == 0:
    sys.exit("fleurs/test.tsv has no rows")
print(f"fleurs: {n} clips, {secs / 60:.1f} min")

# Zeroth-Korean test. FLAC bytes inside the parquet, written out as 16 kHz WAV.
os.makedirs(f"{D}/zeroth/audio", exist_ok=True)
rows = pq.read_table(f"{D}/zeroth/test.parquet").to_pylist()
if not rows:
    sys.exit("zeroth/test.parquet has no rows")
secs = 0.0
with open(f"{D}/zeroth.jsonl", "w") as out:
    for r in rows:
        data, sr = sf.read(io.BytesIO(r["audio"]["bytes"]))
        if sr != 16000:
            sys.exit(f"{r['id']}: expected 16 kHz, got {sr}")
        path = f"{D}/zeroth/audio/{r['id']}.wav"
        sf.write(path, data, sr, subtype="PCM_16")
        secs += len(data) / sr
        out.write(json.dumps({"id": r["id"], "path": path, "ref": r["text"]}, ensure_ascii=False) + "\n")
print(f"zeroth: {len(rows)} clips, {secs / 60:.1f} min")

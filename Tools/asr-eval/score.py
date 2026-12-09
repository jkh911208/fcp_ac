"""Scores asr-eval output. Same CER rules as docs/SPIKE_QWEN3_ASR.md: NFC, parenthesised
non-Hangul glosses removed from both sides, letters and digits only. Corpus CER = total edits /
total reference characters.

Usage: python3 -I score.py <a.jsonl> <b.jsonl>

Prints, for each file: CER, sentences with an unspoken phrase or a collapsed decode, punctuation
coverage. Then B against A: per-sentence wins/losses with a bootstrap 95% CI, and the same on the
sentences where no digit appears anywhere (reference conventions for numbers differ between test
sets: FLEURS writes 47, Zeroth writes 마흔 일곱, so a model's number style moves CER on its own).
"""
import json, random, re, sys, unicodedata

GLOSS = re.compile(r"\([^()가-힣]*\)")
# Phrases Whisper appends to Korean audio that nobody said: the end of a broadcast, in its training data.
UNSPOKEN = ("감사합니다", "시청", "구독", "MBC", "자막")


def norm(s):
    s = GLOSS.sub("", unicodedata.normalize("NFC", s))
    return "".join(c for c in s if c.isalnum())


def edits(a, b):
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1]


def load(path):
    rows = {}
    for line in open(path):
        r = json.loads(line)
        rows[r["id"]] = r
    if not rows:
        sys.exit(f"{path} is empty")
    return rows


def is_bad(r):
    ref, hyp = norm(r["ref"]), norm(r["hyp"])
    unspoken = any(w in r["hyp"] and w not in r["ref"] for w in UNSPOKEN)
    return unspoken or not hyp or len(hyp) > 1.5 * len(ref) + 5


def compare(ids, A, B, label):
    n = [len(norm(A[i]["ref"])) for i in ids]
    ea = [edits(norm(A[i]["ref"]), norm(A[i]["hyp"])) for i in ids]
    eb = [edits(norm(B[i]["ref"]), norm(B[i]["hyp"])) for i in ids]
    random.seed(0)
    boot = []
    for _ in range(2000):
        s = [random.randrange(len(ids)) for _ in ids]
        boot.append(100 * (sum(ea[k] for k in s) - sum(eb[k] for k in s)) / sum(n[k] for k in s))
    boot.sort()
    better = sum(x > y for x, y in zip(ea, eb))
    worse = sum(x < y for x, y in zip(ea, eb))
    print(f"  {label}: n={len(ids)}  A {100 * sum(ea) / sum(n):.2f}%  B {100 * sum(eb) / sum(n):.2f}%  "
          f"B better on {better}, worse on {worse}; "
          f"B lower by {100 * (sum(ea) - sum(eb)) / sum(n):.2f}pt, 95% CI [{boot[50]:.2f}, {boot[1949]:.2f}]")


a_path, b_path = sys.argv[1], sys.argv[2]
A, B = load(a_path), load(b_path)
if A.keys() != B.keys():
    sys.exit(f"the two files cover different clips ({len(A)} vs {len(B)}): finish both runs first")
ids = sorted(A)
for name, rows in (("A", A), ("B", B)):
    r = list(rows.values())
    punct = sum(bool(re.search(r"[.,?!]", x["hyp"])) for x in r)
    secs = sum(x["seconds"] for x in r) / len(r)
    print(f"{name} {name == 'A' and a_path or b_path}: bad sentences {sum(map(is_bad, r))}/{len(r)}, "
          f"punctuated {punct}/{len(r)}, {secs:.2f}s/clip")
compare(ids, A, B, "all")
compare([i for i in ids if not re.search(r"[0-9]", A[i]["hyp"] + B[i]["hyp"] + A[i]["ref"])], A, B, "no digits")

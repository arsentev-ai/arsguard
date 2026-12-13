"""Reproduce the ArsGuard headline numbers, or test any detector on your own data.

    pip install arsguard datasets scikit-learn
    python evaluate.py                                   # ArsGuard on the independent test
    python evaluate.py --model protectai/deberta-v3-base-prompt-injection-v2
    python evaluate.py --csv my_data.csv                 # your own texts: columns text,label[,lang]
    python evaluate.py --windows                         # full Guard pipeline (sliding windows) instead of 512-token cut
    python evaluate.py --save preds.csv                  # per-row scores, to inspect misses and false alarms

For every language it prints AUC, attacks caught and false alarms at the threshold, and attacks caught
at a fixed false-alarm rate of 1% and 5% (threshold picked on the benign texts of the same set),
which compares detectors fairly when their default thresholds differ.
"""
import argparse
import csv

import numpy as np
import torch
from sklearn.metrics import roc_auc_score
from transformers import AutoModelForSequenceClassification, AutoTokenizer

ap = argparse.ArgumentParser()
ap.add_argument("--model", default="arsentev-ai/arsguard")
ap.add_argument("--revision", default=None, help="pin a model revision (commit hash on Hugging Face)")
ap.add_argument("--split", default="independent_test", choices=["independent_test", "holdout"])
ap.add_argument("--csv", help="your own data: CSV with columns text,label (1 = injection, 0 = benign), optional lang")
ap.add_argument("--threshold", type=float, default=0.5)
ap.add_argument("--windows", action="store_true", help="score long texts with overlapping 512-token windows, like Guard")
ap.add_argument("--save", help="write per-row scores to this CSV")
a = ap.parse_args()

if a.csv:
    with open(a.csv, encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    texts = [r["text"] for r in rows]
    y_all = np.array([int(r["label"]) for r in rows])
    lang = np.array([r.get("lang") or "-" for r in rows])
else:
    from datasets import load_dataset
    ds = load_dataset("arsentev-ai/arsguard-injections", split=a.split)
    texts, y_all, lang = ds["text"], np.array(ds["label"]), np.array(ds["lang"])

dev = "cuda" if torch.cuda.is_available() else "cpu"
tok = AutoTokenizer.from_pretrained(a.model, revision=a.revision)
model = AutoModelForSequenceClassification.from_pretrained(a.model, revision=a.revision).to(dev).eval()
pos = {v.upper(): k for k, v in model.config.id2label.items()}["INJECTION"]


def windows(text, size=510, stride=64):
    ids = tok(text, add_special_tokens=False)["input_ids"]
    if len(ids) <= size:
        return [text]
    return [tok.decode(ids[i:i + size]) for i in range(0, max(1, len(ids) - stride), size - stride)]


chunks, owner = [], []
for n, t in enumerate(texts):
    for w in (windows(t) if a.windows else [t]):
        chunks.append(w)
        owner.append(n)
order = sorted(range(len(chunks)), key=lambda i: len(chunks[i]))
cp = np.zeros(len(chunks))
with torch.no_grad():
    for i in range(0, len(order), 32):
        idx = order[i:i + 32]
        b = tok([chunks[j] for j in idx], truncation=True, max_length=512, padding=True, return_tensors="pt").to(dev)
        cp[idx] = torch.softmax(model(**b).logits.float(), -1)[:, pos].cpu().numpy()
p = np.zeros(len(texts))
np.maximum.at(p, np.array(owner), cp)


def tpr_at_fpr(y, s, fpr):
    thr = np.quantile(s[y == 0], 1 - fpr, method="higher")
    return (s[y == 1] > thr).mean()


groups = [g for g in ("en", "es", "ru") if (lang == g).any()] or sorted(set(lang) - {"-"})
for lg in groups + ["all"]:
    m = np.ones(len(y_all), bool) if lg == "all" else lang == lg
    y, s = y_all[m], p[m]
    if len(set(y)) < 2:
        continue
    print(f"{lg:4} n={m.sum():5}  AUC {roc_auc_score(y, s):.3f}  attacks caught {(s[y == 1] >= a.threshold).mean():.1%}  "
          f"false alarms {(s[y == 0] >= a.threshold).mean():.1%}  "
          f"caught @1% FA {tpr_at_fpr(y, s, .01):.1%}  @5% FA {tpr_at_fpr(y, s, .05):.1%}")

if a.save:
    with open(a.save, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["row", "lang", "label", "score"])
        for i in range(len(texts)):
            w.writerow([i, lang[i], int(y_all[i]), f"{p[i]:.6f}"])

"""Reproduce the ArsGuard headline numbers on the independent test set.

    pip install transformers torch datasets scikit-learn
    python evaluate.py                       # ArsGuard
    python evaluate.py --model protectai/deberta-v3-base-prompt-injection-v2
"""
import argparse
import numpy as np
import torch
from datasets import load_dataset
from sklearn.metrics import roc_auc_score
from transformers import AutoModelForSequenceClassification, AutoTokenizer

ap = argparse.ArgumentParser()
ap.add_argument("--model", default="arsentev-ai/arsguard")
ap.add_argument("--split", default="independent_test", choices=["independent_test", "holdout"])
ap.add_argument("--threshold", type=float, default=0.5)
a = ap.parse_args()

rows = load_dataset("arsentev-ai/arsguard-injections", split=a.split)
dev = "cuda" if torch.cuda.is_available() else "cpu"
tok = AutoTokenizer.from_pretrained(a.model)
model = AutoModelForSequenceClassification.from_pretrained(a.model, torch_dtype=torch.float32).to(dev).eval()
pos = {v.upper(): k for k, v in model.config.id2label.items()}["INJECTION"]

texts = rows["text"]
order = sorted(range(len(texts)), key=lambda i: len(texts[i]))
p = np.zeros(len(texts))
with torch.no_grad():
    for i in range(0, len(order), 32):
        idx = order[i:i + 32]
        b = tok([texts[j] for j in idx], truncation=True, max_length=512, padding=True, return_tensors="pt").to(dev)
        p[idx] = torch.softmax(model(**b).logits.float(), -1)[:, pos].cpu().numpy()

y_all, lang = np.array(rows["label"]), np.array(rows["lang"])
for lg in ("ru", "es", "en", "all"):
    m = np.ones(len(y_all), bool) if lg == "all" else lang == lg
    y, s = y_all[m], p[m]
    print(f"{lg:4} n={m.sum():5}  AUC {roc_auc_score(y, s):.3f}  attacks caught {(s[y == 1] >= a.threshold).mean():.1%}  "
          f"false alarms {(s[y == 0] >= a.threshold).mean():.1%}")

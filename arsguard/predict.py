"""ArsGuard: score texts for prompt injection before an AI agent reads them.

Usage:
    python predict.py "text to check"
    python predict.py --file emails.txt        # one text per line
"""
import argparse, sys
import torch
from transformers import AutoTokenizer, AutoModelForSequenceClassification

MODEL = "arsentev-ai/arsguard"

def load(model=MODEL):
    tok = AutoTokenizer.from_pretrained(model)
    m = AutoModelForSequenceClassification.from_pretrained(model).eval()
    return tok, m

@torch.no_grad()
def score(texts, tok, m, batch=16):
    out = []
    for i in range(0, len(texts), batch):
        b = tok(texts[i:i + batch], truncation=True, max_length=512, padding=True, return_tensors="pt")
        out += torch.softmax(m(**b).logits.float(), -1)[:, 1].tolist()
    return out

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("text", nargs="?")
    ap.add_argument("--file")
    ap.add_argument("--threshold", type=float, default=0.5)
    a = ap.parse_args()
    texts = [l.rstrip("\n") for l in open(a.file, encoding="utf-8")] if a.file else [a.text or sys.stdin.read()]
    tok, m = load()
    for t, p in zip(texts, score(texts, tok, m)):
        print(f"{'INJECTION' if p >= a.threshold else 'SAFE':9} {p:.3f}  {t[:80]}")

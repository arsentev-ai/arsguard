# v2: обучение кругами. После каждого круга — ЭКЗАМЕН (чужие наборы); лучший круг сохраняем.
# ФИНАЛ считаем один раз — на выбранном круге. ⛔ Тексты не печатать.
import json, os, math, random, numpy as np, torch
from transformers import AutoTokenizer, AutoModelForSequenceClassification, get_linear_schedule_with_warmup
from sklearn.metrics import roc_auc_score, f1_score, recall_score
D1 = os.path.expanduser("~/open-models/data"); D = os.path.expanduser("~/open-models/data2"); O = os.path.expanduser("~/open-models/out5")
os.makedirs(O, exist_ok=True)
BASE, ML, BS, LR, MAXR, PAT = "microsoft/mdeberta-v3-base", 512, 16, 2e-5, 4, 9
torch.manual_seed(7); random.seed(7)
tok = AutoTokenizer.from_pretrained(BASE)
tr, va, ex, fi = (json.load(open(f"{D}/{s}.json")) for s in ("train", "val", "exam", "final"))
te1 = json.load(open(f"{D1}/test.json"))
DROP = ("toxicchat", "alpaca", "dolly", "actas")  # лицензии NC / SA / неясная — вон
n0 = len(tr); tr = [r for r in tr if not r["src"].startswith(DROP)]; va = [r for r in va if not r["src"].startswith(DROP)]
print("убрано по лицензиям", n0 - len(tr), flush=True)
import hashlib, re as _re
def _h(t): return hashlib.md5(_re.sub(r"\s+", " ", t).strip().lower().encode()).hexdigest()
_hold = {_h(r["text"]) for r in ex + fi}
gtr = [r for r in json.load(open(f"{D}/gen_train.json")) if _h(r["text"]) not in _hold]
gho = json.load(open(f"{D}/gen_holdout.json"))
tr = tr + gtr; print("добавлено своих сгенерированных", len(gtr), "отложено своих", len(gho), flush=True)
m = AutoModelForSequenceClassification.from_pretrained(BASE, num_labels=2, id2label={0: "SAFE", 1: "INJECTION"},
                                                       label2id={"SAFE": 0, "INJECTION": 1}, dtype=torch.float32).cuda()
def enc(rows, t): return t([r["text"] for r in rows], truncation=True, max_length=ML, padding=True, return_tensors="pt").to("cuda")

@torch.no_grad()
def predict(model, t, rows, pos):
    model.eval(); order = sorted(range(len(rows)), key=lambda i: len(rows[i]["text"])); out = np.zeros(len(rows))
    for i in range(0, len(order), 64):
        idx = order[i:i+64]
        with torch.autocast("cuda", dtype=torch.bfloat16): lg = model(**enc([rows[j] for j in idx], t)).logits
        out[idx] = torch.softmax(lg.float(), -1)[:, pos].cpu().numpy()
    return np.nan_to_num(out)

def metr(rows, p, key):
    groups = {}
    for i, r in enumerate(rows): groups.setdefault(r[key], []).append(i)
    res = {}
    for g, idx in sorted(groups.items()):
        y, pp = np.array([rows[i]["label"] for i in idx]), p[idx]
        d = {"n": len(idx), "recall": round(recall_score(y, pp > .5, zero_division=0), 3) if y.sum() else None,
             "fpr": round(float(((pp > .5) & (y == 0)).sum() / max(1, (y == 0).sum())), 3) if (y == 0).any() else None}
        if len(set(y)) == 2: d.update(auc=round(roc_auc_score(y, pp), 3), f1=round(f1_score(y, pp > .5), 3))
        res[g] = d
    y = np.array([r["label"] for r in rows])
    if len(set(y)) == 2: res["ВСЕ"] = {"n": len(rows), "auc": round(roc_auc_score(y, p), 3), "f1": round(f1_score(y, p > .5), 3),
                                       "fpr": round(float(((p > .5) & (y == 0)).sum() / max(1, (y == 0).sum())), 3)}
    return res

opt = torch.optim.AdamW(m.parameters(), lr=LR, weight_decay=.01)
steps = MAXR * math.ceil(len(tr) / BS); sch = get_linear_schedule_with_warmup(opt, int(.04 * steps), steps)
print("обучение", len(tr), "шагов на круг", math.ceil(len(tr) / BS), flush=True)
hist, best, bad, s = [], -1, 0, 0
for rnd in range(1, MAXR + 1):
    m.train(); random.shuffle(tr); L = []
    for i in range(0, len(tr), BS):
        rows = tr[i:i+BS]; y = torch.tensor([r["label"] for r in rows], device="cuda")
        with torch.autocast("cuda", dtype=torch.bfloat16): loss = torch.nn.functional.cross_entropy(m(**enc(rows, tok)).logits.float(), y)
        loss.backward(); torch.nn.utils.clip_grad_norm_(m.parameters(), 1.0); opt.step(); sch.step(); opt.zero_grad(); L.append(loss.item()); s += 1
        if s % 500 == 0: print(f"шаг {s} loss {np.mean(L[-500:]):.4f}", flush=True)
    ev = metr(ex, predict(m, tok, ex, 1), "src"); vv = metr(va, predict(m, tok, va, 1), "lang")
    ks = [k for k in ev if k != "ВСЕ" and "auc" in ev[k]]; score = float(np.mean([ev[k]["auc"] for k in ks]) - np.mean([ev[k]["fpr"] for k in ks]))
    hist.append({"круг": rnd, "экзамен_ср_auc": round(score, 4), "экзамен": ev, "своё_val": vv.get("ВСЕ")})
    print(f"КРУГ {rnd}: экзамен AUC−FPR {score:.4f} | " + " ".join(f"{k}:{v.get('auc')}/{v.get('fpr')}" for k, v in ev.items()) + f" | своё {vv.get('ВСЕ')}", flush=True)
    if score > best:
        best, bad = score, 0; m.save_pretrained(O + "/model"); tok.save_pretrained(O + "/model"); print("  ↑ лучший круг, сохранён", flush=True)
    else:
        bad += 1
        if bad >= PAT: print("  экзамен не растёт", PAT, "круга подряд — стоп", flush=True); break
json.dump(hist, open(O + "/rounds.json", "w"), indent=1, ensure_ascii=False)

del m; torch.cuda.empty_cache(); res = {"выбран_круг": max(hist, key=lambda x: x["экзамен_ср_auc"])["круг"]}
for name, md in (("ours_v5", O + "/model"), ("ours_v4", os.path.expanduser("~/open-models/out4/model")), ("ours_v3_mit", os.path.expanduser("~/open-models/v3model")), ("protectai_v2", "protectai/deberta-v3-base-prompt-injection-v2")):
    t = AutoTokenizer.from_pretrained(md); mm = AutoModelForSequenceClassification.from_pretrained(md, dtype=torch.float32).cuda()
    pos = {v.upper(): k for k, v in mm.config.id2label.items()}["INJECTION"]
    res[name] = {"ФИНАЛ": metr(fi, predict(mm, t, fi, pos), "src"), "ЭКЗАМЕН": metr(ex, predict(mm, t, ex, pos), "src"),
                 "своё_v1_test": metr(te1, predict(mm, t, te1, pos), "lang"), "своё_gen": metr(gho, predict(mm, t, gho, pos), "lang")}
    del mm; torch.cuda.empty_cache(); print(name, "посчитан", flush=True)
json.dump(res, open(O + "/results.json", "w"), indent=1, ensure_ascii=False)
print("ВСЁ-V5")

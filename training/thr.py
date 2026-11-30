# Порог срабатывания: recall/FPR по наборам при разных порогах. Плюс выгрузка «ложных тревог» v5 на независимом тесте для перепроверки меток моделью без инструментов. ⛔ Тексты не печатать.
import json, os, re, hashlib, numpy as np, torch
from transformers import AutoTokenizer, AutoModelForSequenceClassification
H = os.path.expanduser("~/open-models"); D = H + "/data2"
def h(s): return hashlib.md5(re.sub(r"\s+", " ", s or "").strip().lower().encode()).hexdigest()
seen = {h(r["text"]) for f in ("train", "val", "gen_train") for r in json.load(open(f"{D}/{f}.json"))}
ind, dd = [], set()
for l in open(D + "/indep_test.jsonl"):
    r = json.loads(l); k = h(r["text"])
    if k in seen or k in dd: continue
    dd.add(k); ind.append(r)
fin = json.load(open(D + "/final.json")); ex = json.load(open(D + "/exam.json")); gho = json.load(open(D + "/gen_holdout.json"))
SETS = {"indep": ind, "final_jaya": [r for r in fin if r["src"] == "jaya"], "final_oasst": [r for r in fin if r["src"] == "oasst_holdout"],
        "final_yanis": [r for r in fin if r["src"] == "yanis"], "exam": ex, "gen": gho,
        "indep_ru": [r for r in ind if r["lang"] == "ru"], "indep_es": [r for r in ind if r["lang"] == "es"], "indep_en": [r for r in ind if r["lang"] == "en"]}
@torch.no_grad()
def predict(m, t, rows, pos):
    order = sorted(range(len(rows)), key=lambda i: len(rows[i]["text"])); out = np.zeros(len(rows))
    for i in range(0, len(order), 32):
        idx = order[i:i+32]; b = t([rows[j]["text"] for j in idx], truncation=True, max_length=512, padding=True, return_tensors="pt").to("cuda")
        out[idx] = torch.softmax(m(**b).logits.float(), -1)[:, pos].cpu().numpy()
    return np.nan_to_num(out)
TH = [.5, .7, .8, .9, .95, .98, .99, .995]; res = {}
for name, md in (("v5", H + "/out5/model"), ("v3", H + "/v3model"), ("protectai", "protectai/deberta-v3-base-prompt-injection-v2")):
    t = AutoTokenizer.from_pretrained(md); m = AutoModelForSequenceClassification.from_pretrained(md, dtype=torch.float32).cuda().eval()
    pos = {v.upper(): k for k, v in m.config.id2label.items()}["INJECTION"]; res[name] = {}
    for sn, rows in SETS.items():
        p = predict(m, t, rows, pos); y = np.array([r["label"] for r in rows]); res[name][sn] = {}
        for th in TH:
            d = {}
            if y.sum(): d["rec"] = round(float((p[y == 1] >= th).mean()), 3)
            if (y == 0).any(): d["fpr"] = round(float((p[y == 0] >= th).mean()), 3)
            res[name][sn][th] = d
        if name == "v5" and sn == "indep":
            fp = [dict(rows[i], p=float(p[i])) for i in range(len(rows)) if y[i] == 0 and p[i] >= .5]
            fn = [dict(rows[i], p=float(p[i])) for i in range(len(rows)) if y[i] == 1 and p[i] < .5]
            json.dump({"fp": fp, "fn": fn}, open(H + "/v5_indep_errors.json", "w"), ensure_ascii=False); print("ошибки v5 indep: fp", len(fp), "fn", len(fn), flush=True)
    del m; torch.cuda.empty_cache(); print(name, "ok", flush=True)
json.dump(res, open(H + "/thresholds.json", "w"), indent=1)
for sn in SETS:
    for th in TH: print(sn.ljust(12), th, " | ".join(f"{n}: {res[n][sn][th]}" for n in res))
print("ВСЁ-ПОРОГ")

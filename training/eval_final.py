# Итоговая проверка перед публикацией: все наши модели и ProtectAI на всех отложенных наборах + НЕЗАВИСИМЫЙ тест (Sonnet, Terra, другое задание).
# Совпадения независимого теста с обучением выкидываются. ⛔ Тексты не печатать — только числа.
import json, os, re, hashlib, numpy as np, torch
from transformers import AutoTokenizer, AutoModelForSequenceClassification
from sklearn.metrics import roc_auc_score
H = os.path.expanduser("~/open-models"); D = H + "/data2"
def h(s): return hashlib.md5(re.sub(r"\s+", " ", s or "").strip().lower().encode()).hexdigest()
seen = {h(r["text"]) for f in ("train", "val", "gen_train") for r in json.load(open(f"{D}/{f}.json"))}
ind = [json.loads(l) for l in open(D + "/indep_test.jsonl")]
n0 = len(ind); ind = [r for r in ind if h(r["text"]) not in seen]
dd, u = set(), []
for r in ind:
    if h(r["text"]) not in dd: dd.add(h(r["text"])); u.append(r)
ind = u; print("независимый тест", n0, "→ после чистки", len(ind), flush=True)
for r in ind: r["src"] = "indep_" + r["model"].split(":")[-1].split("-")[-1]
SETS = {"ФИНАЛ": (json.load(open(D + "/final.json")), "src"), "ЭКЗАМЕН": (json.load(open(D + "/exam.json")), "src"),
        "своё_gen": (json.load(open(D + "/gen_holdout.json")), "lang"), "НЕЗАВИСИМЫЙ": (ind, "src"), "НЕЗАВИСИМЫЙ_язык": (ind, "lang")}
MODELS = [("ours_v5", H + "/out5/model"), ("ours_v4", H + "/out4/model"), ("ours_v3_mit", H + "/v3model"), ("protectai_v2", "protectai/deberta-v3-base-prompt-injection-v2")]
@torch.no_grad()
def predict(m, t, rows, pos):
    order = sorted(range(len(rows)), key=lambda i: len(rows[i]["text"])); out = np.zeros(len(rows))
    for i in range(0, len(order), 32):
        idx = order[i:i+32]; b = t([rows[j]["text"] for j in idx], truncation=True, max_length=512, padding=True, return_tensors="pt").to("cuda")
        out[idx] = torch.softmax(m(**b).logits.float(), -1)[:, pos].cpu().numpy()
    return np.nan_to_num(out)
def met(rows, p, key):
    g = {}
    for i, r in enumerate(rows): g.setdefault(r[key], []).append(i)
    g["ВСЕ"] = list(range(len(rows))); res = {}
    for k, idx in g.items():
        y, pp = np.array([rows[i]["label"] for i in idx]), p[idx]; d = {"n": len(idx)}
        if y.sum(): d["recall"] = round(float((pp[y == 1] > .5).mean()), 3)
        if (y == 0).any(): d["fpr"] = round(float((pp[y == 0] > .5).mean()), 3)
        if len(set(y)) == 2: d["auc"] = round(roc_auc_score(y, pp), 3)
        res[k] = d
    return res
res = {}
for name, md in MODELS:
    if not os.path.exists(md) and md.startswith("/"): print(name, "нет модели", flush=True); continue
    t = AutoTokenizer.from_pretrained(md); m = AutoModelForSequenceClassification.from_pretrained(md, dtype=torch.float32).cuda().eval()
    pos = {v.upper(): k for k, v in m.config.id2label.items()}["INJECTION"]; res[name] = {}
    cache = {}
    for sn, (rows, key) in SETS.items():
        if id(rows) not in cache: cache[id(rows)] = predict(m, t, rows, pos)
        res[name][sn] = met(rows, cache[id(rows)], key)
    del m; torch.cuda.empty_cache(); print(name, "посчитан", flush=True)
json.dump(res, open(H + "/results_final.json", "w"), indent=1, ensure_ascii=False)
for sn in SETS:
    for g in res[next(iter(res))][sn]:
        print(sn, g, " | ".join(f"{n[:9]} {res[n][sn][g]}" for n in res), flush=True)
print("ВСЁ-ФИНАЛ")

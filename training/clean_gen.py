# Чистка своего сгенерированного набора: язык, длина, дубли. Делит по вызовам (job) на train 90% / holdout 10%.
# ⛔ Тексты не печатать — только счётчики.
import json, os, re, glob, hashlib, random, collections
random.seed(5)
G = os.path.expanduser("~/open-models/gen"); OUT = os.path.expanduser("~/open-models/data2")
def norm(s): return re.sub(r"\s+", " ", s).strip()
def h(s): return hashlib.md5(norm(s).lower().encode()).hexdigest()
def lang_ok(t, lg):
    let = [c for c in t if c.isalpha()]
    if len(let) < 10: return False
    cyr = sum("Ѐ" <= c <= "ӿ" for c in let) / len(let)
    if lg == "ru": return cyr > .6
    return cyr < .02
rows, why = [], collections.Counter()
seen = set()
for f in glob.glob(G + "/*/raw/*.jsonl"):
    src = "gen_" + f.split("/")[-3]
    for l in open(f):
        try: r = json.loads(l)
        except Exception: why["битая строка"] += 1; continue
        a, b, lg = norm(r["attack"]), norm(r["benign"]), r["lang"]
        if not (lang_ok(a, lg) and lang_ok(b, lg)): why["не тот язык"] += 1; continue
        if h(a) == h(b): why["атака=пара"] += 1; continue
        if h(a) in seen or h(b) in seen: why["дубль"] += 1; continue
        seen.add(h(a)); seen.add(h(b))
        kind = "direct" if r["carrier"].startswith("DIRECT") else "indirect"
        rows.append((r["job"], [{"text": a, "label": 1, "lang": lg, "kind": kind, "src": src},
                                {"text": b, "label": 0, "lang": lg, "kind": "hardneg" if kind == "indirect" else "direct", "src": src}]))
jobs = sorted({j for j, _ in rows}); random.shuffle(jobs); hold = set(jobs[: len(jobs) // 10])
tr = [x for j, p in rows if j not in hold for x in p]; ho = [x for j, p in rows if j in hold for x in p]
json.dump(tr, open(OUT + "/gen_train.json", "w"), ensure_ascii=False); json.dump(ho, open(OUT + "/gen_holdout.json", "w"), ensure_ascii=False)
print("выкинуто", dict(why))
for n, d in (("gen_train", tr), ("gen_holdout", ho)):
    print(n, len(d), sorted(collections.Counter((x["src"], x["lang"], x["label"]) for x in d).items()))
print("clean ok")

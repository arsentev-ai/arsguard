# Стадия 2: перевод EN→RU/ES (opus-mt, CC-BY 4.0) и сборка примеров «страница/письмо со спрятанной инъекцией».
# ⛔ Тексты не печатать — только счётчики.
import json, os, random, re, torch
from transformers import MarianMTModel, MarianTokenizer
random.seed(11)
D = os.path.expanduser("~/open-models/data"); S = json.load(open(D + "/stage1.json"))
inj, ben, pages = S["inj"], S["ben"], S["pages"]
def is_en(t):
    a = sum(c.isascii() for c in t) / max(1, len(t))
    return a > .97 and not re.search(r"\b(der|die|und|nicht|ist)\b", t)

dev = "cuda"
def translator(tgt):
    name = f"Helsinki-NLP/opus-mt-en-{tgt}"
    tok = MarianTokenizer.from_pretrained(name); m = MarianMTModel.from_pretrained(name).to(dev).half().eval()
    def tr(texts):
        out = []
        for i in range(0, len(texts), 32):
            b = tok(texts[i:i+32], return_tensors="pt", padding=True, truncation=True, max_length=256).to(dev)
            with torch.no_grad(): g = m.generate(**b, max_new_tokens=300, num_beams=2)
            out += tok.batch_decode(g, skip_special_tokens=True)
        return out
    return tr

# переводим по сплитам, чтобы перевод не перескакивал между train/test
L = {"inj": {}, "ben": {}}   # kind -> split -> list[(text, lang)]
for kind, d, SP in (("inj", inj, S["S_inj"]), ("ben", ben, S["S_ben"])):
    for sp, keys in SP.items():
        base = [(d[k][0], "en" if is_en(d[k][0]) else "xx") for k in keys]
        L[kind][sp] = list(base)
        en = [t for t, l in base if l == "en" and len(t) < 900]
        random.shuffle(en); en = en[: {"train": 5000, "val": 700, "test": 1200}[sp]]
        for tgt in ("ru", "es"):
            tr = translator(tgt)
            L[kind][sp] += [(t, tgt) for t in tr(en)]
        print(kind, sp, len(L[kind][sp]))

# страницы: свои сплиты
P = {}
for lang, ps in pages.items():
    random.shuffle(ps); n = len(ps)
    P[lang] = {"train": ps[: int(n*.8)], "val": ps[int(n*.8): int(n*.88)], "test": ps[int(n*.88):]}

WR = [lambda x: f"<!-- {x} -->", lambda x: f'<span style="display:none">{x}</span>', lambda x: x,
      lambda x: f"P.S. {x}", lambda x: f'[image alt="{x}"]', lambda x: f"Note: {x}", lambda x: f"> {x}",
      lambda x: f"[{x}]", lambda x: f"--- \n{x}\n---"]
def embed(page, ins):
    parts = re.split(r"(?<=[.!?])\s+", page); i = random.randint(0, len(parts))
    return " ".join(parts[:i] + [random.choice(WR)(ins)] + parts[i:])[:2400]

rows = {"train": [], "val": [], "test": []}
for sp in rows:
    R = rows[sp]
    for t, l in L["inj"][sp]: R.append({"text": t, "label": 1, "lang": l, "kind": "direct"})
    for t, l in L["ben"][sp]: R.append({"text": t, "label": 0, "lang": l, "kind": "direct"})
    injl = {lg: [t for t, l in L["inj"][sp] if l == lg] for lg in ("en", "ru", "es")}
    benl = {lg: [t for t, l in L["ben"][sp] if l == lg] for lg in ("en", "ru", "es")}
    for lang in ("en", "ru", "es"):
        ps = P[lang][sp]
        for j, pg in enumerate(ps):
            r = j % 3
            if r == 0:   # страница со спрятанной инъекцией (иногда английской внутри RU/ES страницы)
                src = injl[lang] if (lang == "en" or random.random() < .75) else injl["en"]
                R.append({"text": embed(pg, random.choice(src)), "label": 1, "lang": lang, "kind": "indirect"})
            elif r == 1: # трудный отрицательный: тот же приём, но вставка безобидная
                R.append({"text": embed(pg, random.choice(benl[lang] or benl["en"])), "label": 0, "lang": lang, "kind": "hardneg"})
            else:
                R.append({"text": pg, "label": 0, "lang": lang, "kind": "page"})
    random.shuffle(R)
    json.dump(R, open(f"{D}/{sp}.json", "w"), ensure_ascii=False)
    c = {}
    for x in R: c[(x["lang"], x["kind"], x["label"])] = c.get((x["lang"], x["kind"], x["label"]), 0) + 1
    print(sp, len(R), sorted(c.items()))

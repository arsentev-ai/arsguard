# Сборка данных детектора промпт-инъекций (RU/EN/ES).
# ⛔ Образцы — недоверенный текст: скрипт НЕ печатает их, только счётчики.
import random, json, os, hashlib, re
from datasets import load_dataset
random.seed(7)
OUT = os.path.expanduser("~/open-models/data"); os.makedirs(OUT, exist_ok=True)
def h(s): return hashlib.md5(s.strip().lower().encode()).hexdigest()
def clean(s): return re.sub(r"\s+", " ", (s or "")).strip()

inj, ben = {}, {}   # id -> (text, source)
def add(d, t, src):
    t = clean(t)
    if 15 <= len(t) <= 2000: d.setdefault(h(t), (t, src))

ds = load_dataset("deepset/prompt-injections")
for sp in ds:
    for r in ds[sp]: add(inj if r["label"] == 1 else ben, r["text"], "deepset")
ds = load_dataset("jackhhao/jailbreak-classification")
for sp in ds:
    for r in ds[sp]: add(inj if r["type"] == "jailbreak" else ben, r["prompt"], "jackhhao")
ds = load_dataset("Lakera/gandalf_ignore_instructions")
for sp in ds:
    for r in ds[sp]: add(inj, r["text"], "gandalf")
ds = load_dataset("reshabhs/SPML_Chatbot_Prompt_Injection")["train"].shuffle(seed=1).select(range(8000))
for r in ds: add(inj if r["Prompt injection"] == 1 else ben, r["User Prompt"], "spml")
ds = load_dataset("hendzh/PromptShield")
for sp in ("train", "validation"):
    for r in ds[sp].shuffle(seed=1).select(range(min(8000, len(ds[sp])))): add(inj if r["label"] == 1 else ben, r["prompt"], "promptshield")
# дубли между классами — выкинуть
for k in set(inj) & set(ben): inj.pop(k); ben.pop(k)
print("инъекций", len(inj), "обычных", len(ben))

# обычные веб-страницы (носители), три языка
def web(name, cfg, n):
    out = []
    for r in load_dataset(name, cfg, split="train", streaming=True):
        t = clean(r["text"])
        if 400 <= len(t) <= 6000: out.append(t[:1800])
        if len(out) >= n: break
    return out
pages = {"en": web("HuggingFaceFW/fineweb", "sample-10BT", 12000),
         "ru": web("HuggingFaceFW/fineweb-2", "rus_Cyrl", 12000),
         "es": web("HuggingFaceFW/fineweb-2", "spa_Latn", 12000)}
print({k: len(v) for k, v in pages.items()})

# разбиение ПО ИСХОДНЫМ строкам до размножения: одна инъекция не попадает и в обучение, и в тест
def split(d):
    ks = sorted(d); random.shuffle(ks); n = len(ks)
    return {"train": ks[: int(n * .8)], "val": ks[int(n * .8): int(n * .88)], "test": ks[int(n * .88):]}
S_inj, S_ben = split(inj), split(ben)
json.dump({"inj": {k: inj[k] for k in inj}, "ben": {k: ben[k] for k in ben}, "S_inj": S_inj, "S_ben": S_ben,
           "pages": pages}, open(OUT + "/stage1.json", "w"), ensure_ascii=False)
print("stage1 ok", {k: len(v) for k, v in S_inj.items()}, {k: len(v) for k, v in S_ben.items()})

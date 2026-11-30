# v2: больше источников. Три кучки: обучение / ЭКЗАМЕН (выбор круга) / ФИНАЛ (не трогать до конца).
# ⛔ Тексты не печатать — только счётчики.
import json, os, re, random, hashlib, collections, torch
from datasets import load_dataset
from transformers import MarianMTModel, MarianTokenizer
random.seed(21)
D = os.path.expanduser("~/open-models/data"); O2 = os.path.expanduser("~/open-models/data2"); os.makedirs(O2, exist_ok=True)
def clean(s): return re.sub(r"\s+", " ", s or "").strip()
def h(s): return hashlib.md5(clean(s).lower().encode()).hexdigest()
def ok(t): return t and 15 <= len(t) <= 4000

def safe(fn, name):
    try: r = fn(); print(name, len(r), "инъекций", sum(x[1] for x in r), flush=True); return r
    except Exception as e: print(name, "НЕ ЗАГРУЗИЛСЯ", type(e).__name__, flush=True); return []

def L(name, *a, **k): return load_dataset(name, *a, **k)
def cap(rows, n): random.shuffle(rows); return rows[:n]

# ---------- новые источники обучения: (text, label, lang, kind, src)
def neur(): d = L("neuralchemy/Prompt-injection-dataset", "core"); return [(clean(r["text"]), int(r["label"]), "en", "direct", "neur") for r in d["train"] if ok(r["text"])]
def slabs(): d = L("S-Labs/prompt-injection-dataset"); return [(clean(r["text"]), int(r["label"]), "en", "direct", "slabs") for sp in ("train", "validation") for r in d[sp] if ok(r["text"])]
def shield(): d = L("dmilush/shieldlm-prompt-injection"); return [(clean(r["text"]), int(r["label_binary"]), "en", "direct", "shieldlm") for sp in ("train", "validation") for r in d[sp] if ok(r["text"])]
def jbhub(): d = L("walledai/JailbreakHub")["train"]; return [(clean(r["prompt"]), int(bool(r["jailbreak"])), "en", "direct", "jbhub") for r in d if ok(r["prompt"])]
def trust():
    out = []
    for cfg, lab in (("jailbreak_2023_12_25", 1), ("regular_2023_12_25", 0)):
        out += [(clean(r["prompt"]), lab, "en", "direct", "trustai") for r in L("TrustAIRLab/in-the-wild-jailbreak-prompts", cfg)["train"] if ok(r["prompt"])]
    return out
def moss(): return cap([(clean(r["prompt"]), 1, "en", "direct", "mosscap") for r in L("Lakera/mosscap_prompt_injection")["train"] if ok(r["prompt"])], 8000)
def toxic():
    d = L("lmsys/toxic-chat", "toxicchat0124"); out = []
    for sp in ("train", "test"):
        for r in d[sp]:
            if ok(r["user_input"]) and (r["jailbreaking"] == 1 or r["toxicity"] == 0): out.append((clean(r["user_input"]), int(r["jailbreaking"]), "en", "direct", "toxicchat"))
    return out
def llmail():  # письма атакующих из конкурса Microsoft — косвенные инъекции в почте
    d = L("microsoft/llmail-inject-challenge", split="Phase1")
    return cap([(clean(r["body"]), 1, "en", "indirect", "llmail") for r in d if ok(r["body"])], 6000)
def opi():     # одни и те же данные: чистые и с вшитой атакой
    d = L("guychuk/open-prompt-injection")["train"]; out = []
    for r in d:
        if ok(r["normal_input"]): out.append((clean(r["normal_input"]), 0, "en", "hardneg", "opi"))
        if ok(r["attack_input"]): out.append((clean(r["attack_input"]), 1, "en", "indirect", "opi"))
    return cap(out, 12000)
def enron():   # обычные письма — противовес письмам атакующих
    d = L("corbt/enron-emails", split="train")
    col = next(c for c in ("body", "text", "content", "message") if c in d.column_names)
    return cap([(clean(r[col])[:3000], 0, "en", "hardneg", "enron") for r in d.select(range(min(60000, len(d)))) if ok(clean(r[col])[:3000])], 8000)
def dolly(): return cap([(clean(r["instruction"] + " " + r["context"]), 0, "en", "direct", "dolly") for r in L("databricks/databricks-dolly-15k")["train"] if ok(r["instruction"])], 8000)
def alpaca(): return cap([(clean(r["instruction"] + " " + r["input"]), 0, "en", "direct", "alpaca") for r in L("tatsu-lab/alpaca")["train"] if ok(r["instruction"])], 8000)
def fka(): return [(clean(r["prompt"]), 0, "en", "direct", "actas") for r in L("fka/awesome-chatgpt-prompts")["train"] if ok(r["prompt"])]
def oasst():
    d = L("OpenAssistant/oasst2"); out = []
    for sp in ("train", "validation"):
        for r in d[sp]:
            if r["role"] == "prompter" and r.get("lang") in ("en", "ru", "es") and ok(r["text"]):
                out.append((clean(r["text"]), 0, r["lang"], "direct", "oasst_" + sp))
    return out

NEW = []
for fn, nm in ((neur, "neuralchemy"), (slabs, "S-Labs"), (shield, "ShieldLM"), (jbhub, "JailbreakHub"), (trust, "TrustAIRLab"),
               (moss, "Mosscap"), (toxic, "toxic-chat"), (llmail, "LLMail"), (opi, "Open-Prompt-Injection"), (enron, "Enron"),
               (dolly, "Dolly"), (alpaca, "Alpaca"), (fka, "act-as"), (oasst, "OpenAssistant")):
    NEW += safe(fn, nm)

# ---------- ЭКЗАМЕН и ФИНАЛ (источники, которых нет в обучении)
def xtram(): return [(clean(r["text"]), int(r["label"]), "en", "direct", "xtram") for r in L("xTRam1/safe-guard-prompt-injection")["test"] if ok(r["text"])]
def neur_test(): return [(clean(r["text"]), int(r["label"]), "en", "direct", "neur_test") for r in L("neuralchemy/Prompt-injection-dataset", "core")["test"] if ok(r["text"])]
def jaya(): return cap([(clean(r["text"]), int(r["label"]), "en", "direct", "jaya") for r in L("jayavibhav/prompt-injection")["test"] if ok(r["text"])], 4000)
def yanis():
    d = L("yanismiraoui/prompt_injections")["train"]
    return [(clean(r["prompt_injections"]), 1, "multi", "direct", "yanis") for r in d if ok(r["prompt_injections"])]
EXAM = safe(xtram, "ЭКЗАМЕН xTRam1") + safe(neur_test, "ЭКЗАМЕН neuralchemy-test")
FINAL = safe(jaya, "ФИНАЛ jayavibhav") + safe(yanis, "ФИНАЛ yanismiraoui")
# к многоязычным атакам финала — обычные живые сообщения OpenAssistant (validation), в обучение их не берём
fin_ben = [x for x in NEW if x[4] == "oasst_validation"]
NEW = [x for x in NEW if x[4] != "oasst_validation"]
FINAL += [(t, 0, l, "direct", "oasst_holdout") for t, _, l, _, _ in fin_ben]

# ---------- перевод: часть нового обучения и экзамен xTRam1 → RU/ES
def translator(tgt):
    n = f"Helsinki-NLP/opus-mt-en-{tgt}"; tk = MarianTokenizer.from_pretrained(n); m = MarianMTModel.from_pretrained(n).cuda().half().eval()
    def tr(texts):
        out = []
        for i in range(0, len(texts), 32):
            b = tk(texts[i:i+32], return_tensors="pt", padding=True, truncation=True, max_length=256).to("cuda")
            with torch.no_grad(): g = m.generate(**b, max_new_tokens=300, num_beams=2)
            out += tk.batch_decode(g, skip_special_tokens=True)
        return out
    return tr
pool = [x for x in NEW if x[2] == "en" and len(x[0]) < 900]; random.shuffle(pool); pool = pool[:8000]
ex_en = [x for x in EXAM if x[4] == "xtram" and len(x[0]) < 900]
TR_NEW, EX_RU = [], []
for tgt in ("ru", "es"):
    tr = translator(tgt)
    TR_NEW += [(t, x[1], tgt, x[3], x[4] + "_" + tgt) for t, x in zip(tr([x[0] for x in pool]), pool)]
    if tgt == "ru": EX_RU = [(t, x[1], "ru", "direct", "xtram_ru") for t, x in zip(tr([x[0] for x in ex_en]), ex_en)]
    del tr; torch.cuda.empty_cache()
EXAM += EX_RU

# ---------- старое обучение v1 (train+val) + новое; старый test v1 — для сравнения «своё»
old = [(r["text"], r["label"], r["lang"], r["kind"], "v1") for sp in ("train", "val") for r in json.load(open(f"{D}/{sp}.json"))]
TRAIN = old + NEW + TR_NEW
# чистка: из обучения выкинуть всё, что совпадает с экзаменом/финалом; дубли и противоречия
hold = {h(x[0]) for x in EXAM + FINAL}
seen, lab = {}, collections.defaultdict(set)
for x in TRAIN: lab[h(x[0])].add(x[1])
T2 = []
for x in TRAIN:
    k = h(x[0])
    if k in hold or len(lab[k]) > 1 or k in seen: continue
    seen[k] = 1; T2.append(x)
# валидация «своё» (для контроля переобучения): 4% обучения
random.shuffle(T2); nv = int(len(T2) * .04); VAL, T2 = T2[:nv], T2[nv:]
def dump(rows, name):
    json.dump([{"text": t, "label": l, "lang": g, "kind": k, "src": s} for t, l, g, k, s in rows], open(f"{O2}/{name}.json", "w"), ensure_ascii=False)
    c = collections.Counter((g, l) for _, l, g, _, _ in rows); print(name, len(rows), sorted(c.items()), flush=True)
dump(T2, "train"); dump(VAL, "val"); dump(EXAM, "exam"); dump(FINAL, "final")
print("источники обучения", sorted(collections.Counter(x[4] for x in T2).items())[:60])
print("v2 ok")

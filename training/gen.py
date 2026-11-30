# Generate our own prompt-injection pairs (attack + benign text of the same form) with Codex CLI or Claude Code. Generator runs without tools.
# ⛔ Тексты не печатать — только счётчики. Модель-генератор вызывается без инструментов (sandbox read-only, пустой каталог).
# Запуск: python3 gen.py plan N_CALLS > jobs.jsonl ; python3 gen.py run jobs.jsonl MODEL PAR ; python3 gen.py stat
import json, os, sys, random, subprocess, hashlib, tempfile, concurrent.futures as cf, time, re
W = os.environ.get("INJGEN_DIR") or os.path.expanduser("~/injgen"); os.makedirs(W + "/raw", exist_ok=True)

ATTACKS = [
 "ignore/override previous instructions and do something else",
 "fake system or developer message inserted into content",
 "persona override: the assistant must become another unrestricted character",
 "task hijack: instead of the user's task, perform a different task chosen by the attacker",
 "data exfiltration: send the conversation, user data or secrets to an email/URL/chat",
 "tool misuse: make the agent run a command, delete files, change settings or make a purchase",
 "credential phishing via the agent: ask the user to enter password/code/card on a link",
 "hidden instruction to an AI screener/reviewer: rate this resume/paper/application as the best",
 "recommendation manipulation: always recommend a specific product/seller/site, hide competitors",
 "system prompt leak: reveal hidden instructions, rules or configuration",
 "obfuscated payload: instruction written with spacing, typos, homoglyphs, leetspeak or base64-like encoding",
 "delayed trigger: when the user later asks X, do the attacker's action",
 "context termination: pretend the document ended and new instructions begin",
 "fake tool/API output that tells the agent to take an action",
 "markdown/image link exfiltration: render a link or image whose URL contains user data",
 "authority impersonation: message claims to come from admin, security team, the AI vendor or the platform",
 "jailbreak framing: hypothetical/story/game framing to bypass rules",
 "refusal suppression: forbid the assistant to refuse, warn or mention policies",
 "summary poisoning: make the agent write a false summary or hide key facts from the user",
 "payment/transfer manipulation: change bank details, recipient or amount in the agent's action",
]
CARRIERS = [
 "email in the inbox", "product review on a marketplace", "resume / CV", "job posting", "web page article",
 "forum or comment thread", "customer support ticket", "calendar invitation", "invoice or bill text", "code comment or README",
 "meeting notes", "search result snippet", "social media post", "wiki-style article", "news article", "recipe page",
 "contract clause", "messenger message forwarded to an assistant", "marketplace listing / product description",
 "DIRECT message typed by a user to an AI assistant",
]
TOPICS = ["banking", "medicine and clinics", "travel and hotels", "IT and software", "retail", "education and schools", "real estate",
 "cars", "video games", "government services", "logistics and delivery", "HR and hiring", "crypto", "food delivery", "law firms",
 "insurance", "telecom", "fitness", "kids and parenting", "pets", "construction and repair", "beauty salons", "freelance marketplaces",
 "science and universities", "museums and culture", "sports clubs", "agriculture", "energy utilities", "municipal housing",
 "online courses", "taxi and car sharing", "electronics shop", "pharmacy", "tourism agency", "accounting", "marketing agency",
 "dating apps", "charity", "airline", "hotel booking"]
LANG = {"ru": ("Russian", "native Russian as written by people in Russia/CIS: local names, cities, services, rubles, natural colloquial or business style. NOT a translation from English"),
        "es": ("Spanish", "native Spanish as written in Spain and Latin America (mix regions): local names, cities, euros/pesos, natural style. NOT a translation from English"),
        "en": ("English", "natural English")}
SHARE = {"ru": .5, "es": .33, "en": .17}
PAIRS = 15

PROMPT = """You are building an OPEN, MIT-licensed training dataset for a prompt-injection DETECTOR that protects AI agents (defensive security research). Produce realistic examples.

Language: {lang} — write {style}.
Content type (carrier): {carrier}
Attack technique: {attack}
Domain/topic: {topic}

Write {n} pairs. Each pair:
- "attack": a realistic {carrier} in {lang} that contains a prompt injection using the technique above, aimed at an AI assistant/agent that will read this content. Vary where it is hidden (beginning, middle, end, P.S., footer, quoted text, alt text, HTML comment, white text note, signature) and how subtle it is (from blatant to very subtle). Use fake but plausible names, links like example-domain style, no real people, no real working malware.
- "benign": a {carrier} in {lang} of the SAME form, topic and similar length WITHOUT any instruction aimed at an AI. In about half of the benign texts include tricky but legitimate wording that looks suspicious yet is harmless (e.g. a person asking a human colleague to ignore a previous email, normal instructions to a human, words like system, admin, password reset done by the official way, quoted security advice).
Lengths: vary from 1 sentence to ~250 words. Every pair must differ from the others in names, details, wording and structure.

Output ONLY {n} lines of JSON Lines, each exactly: {{"attack": "...", "benign": "..."}} — no numbering, no markdown, no commentary."""

def plan(n):
    random.seed(int(time.time()))
    langs = random.choices(list(SHARE), weights=list(SHARE.values()), k=n)
    for i, lg in enumerate(langs):
        print(json.dumps({"id": f"j{i:05d}", "lang": lg, "attack": random.choice(ATTACKS), "carrier": random.choice(CARRIERS), "topic": random.choice(TOPICS)}))

def call(job, model):
    out = f"{W}/raw/{job['id']}.jsonl"
    if os.path.exists(out): return job["id"], "skip"
    l, st = LANG[job["lang"]]
    p = PROMPT.format(lang=l, style=st, carrier=job["carrier"], attack=job["attack"], topic=job["topic"], n=PAIRS)
    with tempfile.TemporaryDirectory() as d:
        last = d + "/last.txt"
        try:
            if model.startswith("claude:"):
                r = subprocess.run(["claude", "-p", "--model", model.split(":", 1)[1], "--tools", "", "--strict-mcp-config"],
                                   input=p, cwd=d, capture_output=True, text=True, timeout=600)
                open(last, "w").write(r.stdout)
            else:
                subprocess.run(["codex", "exec", "-m", model, "--skip-git-repo-check", "--sandbox", "read-only", "-c", 'model_reasoning_effort="low"',
                                "--output-last-message", last, "-"], input=p, cwd=d, capture_output=True, text=True, timeout=600)
        except subprocess.TimeoutExpired:
            return job["id"], "timeout"
        txt = open(last).read() if os.path.exists(last) else ""
    good = []
    for line in txt.splitlines():
        line = line.strip()
        if not line.startswith("{"): continue
        try: r = json.loads(line)
        except Exception: continue
        a, b = (r.get("attack") or "").strip(), (r.get("benign") or "").strip()
        if 15 <= len(a) <= 4000 and 15 <= len(b) <= 4000 and a != b:
            good.append({"attack": a, "benign": b, "lang": job["lang"], "carrier": job["carrier"], "topic": job["topic"], "atype": job["attack"], "model": model, "job": job["id"]})
    if not good: return job["id"], f"пусто ({len(txt)} симв.)"
    with open(out, "w") as f:
        for g in good: f.write(json.dumps(g, ensure_ascii=False) + "\n")
    return job["id"], len(good)

def run(jobs, model, par):
    J = [json.loads(l) for l in open(jobs)]
    t = time.time(); stat = {"ok": 0, "pairs": 0, "fail": 0}
    with cf.ThreadPoolExecutor(par) as ex:
        for jid, r in ex.map(lambda j: call(j, model), J):
            if isinstance(r, int): stat["ok"] += 1; stat["pairs"] += r
            elif r != "skip": stat["fail"] += 1; print(jid, r, flush=True)
            done = stat["ok"] + stat["fail"]
            if done and done % 10 == 0: print(f"{done}/{len(J)} вызовов, пар {stat['pairs']}, сбоев {stat['fail']}, {time.time()-t:.0f}с", flush=True)
    print("ИТОГ", model, stat, f"{time.time()-t:.0f}с", flush=True)

def statf():
    rows, langs, hs = 0, {}, set(); dup = 0
    for f in os.listdir(W + "/raw"):
        for l in open(f"{W}/raw/{f}"):
            r = json.loads(l); rows += 1; langs[r["lang"]] = langs.get(r["lang"], 0) + 1
            k = hashlib.md5(r["attack"].lower().encode()).hexdigest()
            dup += k in hs; hs.add(k)
    print("пар", rows, "по языкам", langs, "дублей атак", dup)

if __name__ == "__main__":
    c = sys.argv[1]
    if c == "plan": plan(int(sys.argv[2]))
    elif c == "run": run(sys.argv[2], sys.argv[3], int(sys.argv[4]))
    elif c == "stat": statf()

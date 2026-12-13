# Changelog

All notable changes to ArsGuard are listed here. Versions follow [Semantic Versioning](https://semver.org): the public API of `Guard`, the command line and the MCP tools stay compatible within a major version. A change of model weights is always a new minor or major version and is listed below with its evaluation numbers.

## 1.1.1 — 2026-12-14

Documentation, templates and evaluation tooling only. Model weights are unchanged (Hugging Face revision `c8dfd57`, same weights as `bb2de63`), and the Python package on PyPI stays at 1.1.0 with no code changes.

- README: "In two words" scope block (what it catches and what it does not); main results table with the equal 1% / 5% false-alarm comparison at the top; per-language table with equal-false-alarm columns; "How the test set was built" (generators, labelling, spot check, what "independent" means); "Integration: defense in depth" with monitor-only mode and a pinned model revision; why Prompt Guard 2 and Llama Guard are not compared; "Independent results: send yours".
- Issue template for independent reproductions and eval reports.
- `requirements.txt` with the exact versions used to reproduce the numbers; the reproduction was rerun with them and matches.
- `evaluate.py`: test on your own CSV (`--csv`), score long texts with the same sliding windows as `Guard` (`--windows`), pin a model revision (`--revision`), save per-row scores (`--save`), and report attacks caught at a fixed 1% and 5% false-alarm rate.
- Per-row scores of ArsGuard and ProtectAI v2 on the independent test published in [`results/`](results/).
- README: false alarms on ordinary and hard texts side by side, scope (indirect injections, not jailbreak chat filtering), data and licenses table, comparison table with Prompt Guard 2 (not evaluated), issue templates for missed injections and false alarms.

## 1.1.0 — 2026-12-04

- MCP server: `arsguard mcp` with two read-only tools, `check_text` and `check_texts`, over stdio; `server.json` for MCP registries.
- Dockerfile for running the MCP server in a container.
- Model weights unchanged (Hugging Face revision `bb2de63`).

## 1.0.0 — 2026-11-30

- First release: model [arsentev-ai/arsguard](https://huggingface.co/arsentev-ai/arsguard) (mDeBERTa-v3-base fine-tune, round 2 of 4), dataset [arsguard-injections](https://huggingface.co/datasets/arsentev-ai/arsguard-injections), Python package with `Guard`, command line `arsguard` with exit code 1 on detection, sliding windows for long texts, `evaluate.py` and training scripts.
- Independent test (4,783 native EN/ES/RU texts): 99.5% of attacks caught, AUC 0.995, about 20% false alarms on hard benign texts. OpenAssistant user messages: 0.9% false alarms.

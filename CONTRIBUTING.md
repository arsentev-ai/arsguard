# Contributing to ArsGuard

Issues and pull requests are welcome. The most useful contributions are examples: attacks that slip through and ordinary texts that are flagged by mistake, in any of the three languages. Please mark every example as an attack or as benign, and make sure you have the right to share it. For code changes, keep the public API of `Guard` stable and run `python evaluate.py` before and after your change.

If you evaluated ArsGuard on your own data or a public benchmark, please open an [eval report](https://github.com/arsentev-ai/arsguard/issues/new?template=eval_report.yml). To reproduce the published numbers: `pip install -r requirements.txt`, then `python evaluate.py`.

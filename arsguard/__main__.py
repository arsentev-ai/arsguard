"""Command line: arsguard "text" | arsguard --file inbox.txt (one text per line) | echo "text" | arsguard"""
import argparse
import sys

from . import validate_threshold


def main():
    if sys.argv[1:] == ["mcp"]:  # arsguard mcp -> MCP server over stdio
        from .mcp_server import main as mcp_main
        return mcp_main()
    ap = argparse.ArgumentParser(prog="arsguard", description="Detect prompt injections in English, Spanish and Russian text.")
    ap.add_argument("text", nargs="?", help="text to check (or use --file, or pipe text in)")
    ap.add_argument("--file", help="file with one text per line")
    ap.add_argument("--threshold", type=float, default=0.5,
                    help="decision threshold, a number in [0, 1] (default 0.5)")
    a = ap.parse_args()
    try:
        a.threshold = validate_threshold(a.threshold)  # before Guard loads the model
    except ValueError:
        ap.error("--threshold must be a finite number in [0, 1]")
    if a.file:
        texts = [l.rstrip("\n") for l in open(a.file, encoding="utf-8") if l.strip()]
    else:
        texts = [a.text if a.text is not None else sys.stdin.read()]
    from . import Guard
    guard = Guard(threshold=a.threshold)
    flagged = 0
    for t, r in zip(texts, guard.check_many(texts)):
        flagged += r.is_injection
        print(f"{r.label:9} {r.score:.4f}  {t[:80]!r}")
    sys.exit(1 if flagged else 0)


if __name__ == "__main__":
    main()

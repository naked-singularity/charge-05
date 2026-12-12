"""Check repository-local inline Markdown link targets (not URL/anchor validity)."""
import pathlib
import re
import subprocess
import sys
from urllib.parse import unquote, urlsplit

root = pathlib.Path(__file__).resolve().parents[2]
paths = subprocess.check_output(["git", "ls-files", "-z", "--", "*.md"], cwd=root)
errors = []
for name in paths.decode().split("\0"):
    if not name:
        continue
    path = root / name
    for match in re.finditer(r"\]\(([^)\s]+)\)", path.read_text(encoding="utf-8")):
        url = urlsplit(match[1])
        if url.scheme or url.netloc or not url.path:
            continue
        target = (path.parent / unquote(url.path)).resolve()
        if not target.is_relative_to(root) or not target.exists():
            errors.append(f"{name}: {match[1]}")
if errors:
    print("\n".join(errors), file=sys.stderr)
    sys.exit(1)
print("Markdown local link paths PASS")

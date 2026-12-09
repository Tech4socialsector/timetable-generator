"""Fail only on ruff findings that a change adds, not on findings its files already had.

Compares each changed Python file with its version at the base commit (findings counted by rule and message, so
moved lines do not count as new). Usage, from the app root: python .github/helper/ruff_new.py <base-commit>
"""

import json
import shutil
import subprocess
import sys
from collections import Counter

RUFF = [shutil.which("ruff")] if shutil.which("ruff") else ["uvx", "ruff"]


def findings(path: str, source: str | None) -> list[dict]:
	"""ruff findings for a file's text (None: the file did not exist)."""
	if source is None:
		return []
	cmd = [*RUFF, "check", "--output-format", "json", "--no-fix", "--stdin-filename", path, "-"]
	out = subprocess.run(cmd, input=source, capture_output=True, text=True, check=False)
	if out.returncode not in (0, 1):
		sys.exit(f"ruff failed on {path}: {out.stderr}")
	return json.loads(out.stdout or "[]")


def git(*args: str) -> subprocess.CompletedProcess:
	return subprocess.run(["git", *args], capture_output=True, text=True, check=False)


def main(base: str) -> int:
	changed = git("diff", "--name-only", "--diff-filter=ACMR", base, "--", "*.py").stdout.split()
	new_total = 0
	for path in changed:
		before = git("show", f"{base}:{path}")
		old = Counter((f["code"], f["message"]) for f in findings(path, before.stdout if before.returncode == 0 else None))
		with open(path) as fh:
			current = findings(path, fh.read())
		for f in current:
			key = (f["code"], f["message"])
			if old[key]:
				old[key] -= 1  # already there before this change
				continue
			new_total += 1
			row = f["location"]["row"]
			print(f"::error file={path},line={row}::{f['code']} {f['message']}")
			print(f"{path}:{row}: {f['code']} {f['message']}")
	print(f"ruff: {len(changed)} changed file(s), {new_total} new finding(s)")
	return 1 if new_total else 0


if __name__ == "__main__":
	sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else "HEAD~1"))

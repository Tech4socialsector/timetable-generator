"""Static checks that catch what would only fail at `bench migrate` time.

- every module listed in patches.txt exists and defines execute()
- every DocType JSON parses, names itself after its folder and has a `modified` timestamp
- no merge-conflict markers in the app

Run from the app root: python .github/helper/check_app.py
"""

import ast
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
APP = ROOT / "timetable_app"
errors: list[str] = []


def check_patches():
	for line in (APP / "patches.txt").read_text().splitlines():
		line = line.split("#", 1)[0].strip()
		if not line or line.startswith("["):
			continue
		module = line.split()[0]
		path = ROOT / (module.replace(".", "/") + ".py")
		if not path.exists():
			errors.append(f"patches.txt: {module} has no file {path.relative_to(ROOT)}")
			continue
		tree = ast.parse(path.read_text())
		if not any(isinstance(n, ast.FunctionDef) and n.name == "execute" for n in tree.body):
			errors.append(f"{path.relative_to(ROOT)}: patch has no execute()")


def check_doctypes():
	for path in APP.glob("*/doctype/*/*.json"):
		if path.stem != path.parent.name:
			continue  # not the DocType definition itself
		try:
			doc = json.loads(path.read_text())
		except ValueError as e:
			errors.append(f"{path.relative_to(ROOT)}: invalid JSON ({e})")
			continue
		if doc.get("doctype") != "DocType":
			continue
		if doc.get("name", "").lower().replace(" ", "_") != path.stem:
			errors.append(f"{path.relative_to(ROOT)}: name {doc.get('name')!r} does not match the folder")
		if not doc.get("modified"):
			errors.append(f"{path.relative_to(ROOT)}: missing 'modified' (migrate would skip changes)")


def check_conflicts():
	for path in APP.rglob("*"):
		if path.is_file() and path.suffix in {".py", ".json", ".js", ".vue", ".txt", ".html"} and "node_modules" not in path.parts:
			if any(line.startswith(("<<<<<<< ", ">>>>>>> ")) for line in path.read_text(errors="ignore").splitlines()):
				errors.append(f"{path.relative_to(ROOT)}: merge-conflict marker")


check_patches()
check_doctypes()
check_conflicts()
for e in errors:
	print(f"::error::{e}")
print(f"check_app: {len(errors)} problem(s)")
sys.exit(1 if errors else 0)

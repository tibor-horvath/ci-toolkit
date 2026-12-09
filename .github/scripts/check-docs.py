"""Fail when the README or docs/ drift from the reusable workflows.

For every workflow that exposes `workflow_call`:
  * README.md must mention its filename;
  * docs/<name>.md must exist;
  * that page must mention every declared input, secret and output by name.

Every `tibor-horvath/ci-toolkit/...@vN` reference in the README, CONTRIBUTING,
docs/ and the workflow/action header examples must name the current major
version from .release-please-manifest.json, so readers never copy a frozen tag.
"""
import json
import pathlib
import re
import sys

import yaml

root = pathlib.Path(".")
readme = (root / "README.md").read_text(encoding="utf-8")
errors = []

for wf in sorted((root / ".github" / "workflows").glob("*.yml")):
    data = yaml.safe_load(wf.read_text(encoding="utf-8"))
    # PyYAML follows YAML 1.1, where the bare key `on` parses as boolean True.
    triggers = data.get("on", data.get(True))
    call = triggers.get("workflow_call") if isinstance(triggers, dict) else None
    if call is None:
        continue

    if wf.name not in readme:
        errors.append(f"README.md does not mention {wf.name}")

    page = root / "docs" / f"{wf.stem}.md"
    if not page.is_file():
        errors.append(f"{wf.name}: missing docs page {page}")
        continue
    text = page.read_text(encoding="utf-8")

    for kind in ("inputs", "secrets", "outputs"):
        for name in (call.get(kind) or {}):
            if name not in text:
                errors.append(f"{page}: {kind[:-1]} `{name}` of {wf.name} is not documented")

# Major-tag references. Only full `tibor-horvath/ci-toolkit/...@vN` refs are
# checked, so prose such as "`@v1` stays on v1.17.0" is allowed. SHA pins
# (`@<sha> # vX.Y.Z`) and full versions (`@v2.1.0`) don't match.
version = json.loads((root / ".release-please-manifest.json").read_text(encoding="utf-8"))["."]
major = f"v{version.split('.')[0]}"
ref = re.compile(r"tibor-horvath/ci-toolkit/[^\s@`'\"]+@(v\d+)(?![\w.])")
sources = [root / "README.md", root / "CONTRIBUTING.md", *sorted((root / "docs").rglob("*.md")),
           *sorted((root / ".github" / "workflows").glob("*.yml")),
           *sorted((root / ".github" / "actions").glob("*/action.yml"))]
for src in sources:
    for lineno, line in enumerate(src.read_text(encoding="utf-8").splitlines(), 1):
        for m in ref.finditer(line):
            if m.group(1) != major:
                errors.append(f"{src}:{lineno}: references @{m.group(1)}, current major is @{major}")

for e in errors:
    print(f"::error::{e}")
print(f"{len(errors)} problem(s)")
sys.exit(1 if errors else 0)

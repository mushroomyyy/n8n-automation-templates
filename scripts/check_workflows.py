"""Check that every workflow file is safe to share and imports cleanly.

Usage: python3 scripts/check_workflows.py
"""
import json
import re
import sys
from pathlib import Path

FOLDER = Path(__file__).resolve().parent.parent / "workflows"
SECRET = re.compile(
    r"AKIA[0-9A-Z]{16}|gh[pousr]_[A-Za-z0-9]{20,}|sk-[A-Za-z0-9_-]{20,}"
    r"|xox[abpr]-[A-Za-z0-9-]{10,}|\b\d{8,10}:[A-Za-z0-9_-]{35}\b|hooks\.slack\.com/services/\w+"
)


def check(path):
    text = path.read_text(encoding="utf-8")
    try:
        workflow = json.loads(text)
    except json.JSONDecodeError as error:
        return [f"is not valid JSON: {error}"]

    problems = []
    names = [node["name"] for node in workflow.get("nodes", [])]
    if len(names) != len(set(names)):
        problems.append("has two nodes with the same name")
    if workflow.get("active"):
        problems.append("is saved as active, so it would start on import")
    if workflow.get("pinData"):
        problems.append("contains pinned data, which can hold real records")
    if SECRET.search(text):
        problems.append("contains something that looks like a secret")
    problems += [f'node "{n["name"]}" has a saved credential' for n in workflow["nodes"] if n.get("credentials")]

    linked = set()
    for source, outputs in workflow["connections"].items():
        targets = {link["node"] for group in outputs["main"] for link in group or []}
        problems += [f'connects to a missing node "{t}"' for t in sorted((targets | {source}) - set(names))]
        linked |= targets | {source}
    for node in workflow["nodes"]:
        if node["name"] not in linked and not node["type"].endswith("stickyNote"):
            problems.append(f'node "{node["name"]}" is not connected')
        for name in re.findall(r"\$\('([^']+)'\)", json.dumps(node["parameters"], ensure_ascii=False)):
            if name not in names:
                problems.append(f'node "{node["name"]}" reads from a missing node "{name}"')
    return problems


def main():
    files = sorted(FOLDER.glob("*.json"))
    if not files:
        sys.exit("No workflow files found")
    failed = False
    for path in files:
        problems = check(path)
        failed |= bool(problems)
        print(f"{'FAIL' if problems else 'ok  '} {path.name}")
        for problem in problems:
            print(f"     {problem}")
    sys.exit(failed)


if __name__ == "__main__":
    main()

"""Size budget for fetchwright. Run from the repository root: python scripts/budget.py [--json]

What every session loads (the two skill descriptions), what a use loads (SKILL.md, a reference), and the markdown an
agent may read must stay small enough that nobody thinks twice about installing the plugin. Exit 2 at red,
0 otherwise; a yellow is printed so the maintainer can be told before the next feature. Tokens are bytes / 4.
"""
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILLS = sorted(p for p in (ROOT / "skills").iterdir() if (p / "SKILL.md").is_file())

# measure, green <=, yellow <= (above yellow is red)
BUDGETS = [
    ("longest skill description, characters (always loaded; cut at 1,536)", 1000, 1300),
    ("both skill descriptions, characters", 1800, 2400),
    ("largest SKILL.md, tokens (loaded on every use)", 2500, 3500),
    ("largest reference file, tokens (loaded on demand)", 2000, 3000),
    # only on-demand reading counts; green is today's 65 KB plus headroom
    ("readable markdown in skills/, KB (evals and fixtures excluded)", 100, 175),
]


# Size rule (2026-12-05): only text an agent reads counts against the budget. Raw installed size, tracked repository
# size and script size are info rows: printed, never yellow, red only past a ceiling that signals an accident.
READABLE = {".md", ".markdown", ".txt"}
NOT_LOADED = {"evals", "fixtures", "__pycache__"}
CEIL_INSTALLED_KB, CEIL_REPO_KB, CEIL_FILE_KB = 5 * 1024, 20 * 1024, 1024


def skill_files(skills):
    return [p for p in skills.rglob("*") if p.is_file() and "__pycache__" not in p.parts]


def readable_kb(skills):
    """KB of markdown and kb text under skills/ that an agent may read; evals and fixtures excluded."""
    return sum(p.stat().st_size for p in skill_files(skills) if p.suffix.lower() in READABLE
               and not NOT_LOADED & set(p.relative_to(skills).parts)) // 1024


def tracked_kb(root, fallback):
    try:
        out = subprocess.run(["git", "ls-files", "-z"], cwd=root, capture_output=True, check=True).stdout.split(b"\0")
        return sum((root / t.decode()).stat().st_size for t in out if t and (root / t.decode()).exists()) // 1024
    except (OSError, subprocess.CalledProcessError):
        return fallback


def info_row(label, value, ceiling, where=""):
    """A row that is printed but never yellow (green and yellow both show the ceiling); red only above it."""
    return {"measure": label, "value": value, "green": ceiling, "yellow": ceiling,
            "status": "red" if value > ceiling else "info", "worst": where}


def size_info_rows(root, skills):
    files = skill_files(skills)
    big = max(files, key=lambda p: p.stat().st_size)
    inst = sum(p.stat().st_size for p in files) // 1024
    return [info_row("installed skills folder KB (info: scripts run, not read)", inst, CEIL_INSTALLED_KB),
            info_row("tracked repository KB (info)", tracked_kb(root, inst), CEIL_REPO_KB),
            info_row("largest file under skills/ KB (info)", big.stat().st_size // 1024, CEIL_FILE_KB,
                     big.relative_to(skills).as_posix())]


def measure():
    descs, skill_md, refs, files = [], [], [], []
    for skill in SKILLS:
        text = (skill / "SKILL.md").read_text(encoding="utf-8")
        m = re.search(r'^description:\s*"(.*)"\s*$', text, re.M)
        descs.append((len(m.group(1)) if m else 0, skill.name))
        skill_md.append((len(text.encode("utf-8")) // 4, skill.name))
        refs += [(p.stat().st_size // 4, f"{skill.name}/{p.name}") for p in (skill / "references").glob("*.md")]
        files += [p for p in skill.rglob("*") if p.is_file() and "__pycache__" not in p.parts]
    cli = ROOT / "skills" / "fetchwright" / "scripts" / "fetchwright.py"
    cli_lines = len(cli.read_text(encoding="utf-8").splitlines())
    return ([max(descs), (sum(d for d, _ in descs), ""), max(skill_md), max(refs or [(0, "")]),
            (readable_kb(ROOT / "skills"), "")], [info_row("fetchwright.py, lines (info: run, not read)", cli_lines, CEIL_FILE_KB * 20)])


def main():
    rows = []
    measured, extra_info = measure()
    for (label, g, y), (v, where) in zip(BUDGETS, measured):
        status = "green" if v <= g else ("yellow" if v <= y else "red")
        rows.append({"measure": label, "value": v, "green": g, "yellow": y, "status": status, "worst": where})
    rows += size_info_rows(ROOT, ROOT / "skills") + extra_info
    overall = "red" if any(r["status"] == "red" for r in rows) else ("yellow" if any(r["status"] == "yellow" for r in rows) else "green")
    if "--json" in sys.argv:
        print(json.dumps({"overall": overall, "rows": rows}, indent=2))
    else:
        for r in rows:
            print("%-70s %6s  green<=%-5s yellow<=%-5s %-6s %s" % (r["measure"], r["value"], r["green"], r["yellow"], r["status"], r["worst"]))
        print("budget: %s" % overall.upper())
    return 2 if overall == "red" else 0


if __name__ == "__main__":
    sys.exit(main())

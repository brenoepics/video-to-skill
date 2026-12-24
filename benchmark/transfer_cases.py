"""Frozen synthetic Procedure IR demonstrations and independent CSV transfer cases."""
import csv
import io
import json
from pathlib import Path
import subprocess


def matches(actual: bytes, expected: bytes) -> bool:
    """Compare parsed fields, including header, duplicates and order. Allow CRLF."""
    def rows(blob):
        return list(csv.reader(io.StringIO(blob.decode("utf-8"), newline=""), strict=True))

    try:
        return rows(actual) == rows(expected)
    except (UnicodeDecodeError, csv.Error):
        return False


def _demo(version):
    file, key, rule = {
        "v1": ("tickets.csv", "status", "The status field contains the literal status."),
        "v2": ("issues.csv", "state", "The state field codes are O for open, C for closed and P for pending."),
    }[version]
    if version == "v1":
        code = '''import csv
with open("tickets.csv", encoding="utf-8", newline="") as src, open(
    "result.csv", "w", encoding="utf-8", newline=""
) as dst:
    rows = csv.reader(src, delimiter=",")
    header = next(rows)
    column = header.index("status")
    out = csv.writer(dst)
    out.writerow(header)
    out.writerows(row for row in rows if row[column] == "open")'''
    else:
        code = '''import csv
from pathlib import Path
with Path("issues.csv").open(newline="", encoding="utf-8") as source:
    tickets = csv.DictReader(source, delimiter=";")
    with Path("result.csv").open("w", newline="", encoding="utf-8") as output:
        writer = csv.DictWriter(output, fieldnames=tickets.fieldnames)
        writer.writeheader()
        for ticket in tickets:
            if ticket["state"] == "C":
                writer.writerow(ticket)'''
    return {
        "schema_version": 2,
        "skill_name": "filter-tickets",
        "title": "Filter ticket exports",
        "description": "Use when filtering a ticket export by status.",
        "overview": "Choose the example for the export version. Adapt the filename and target.",
        "genre": "screencast",
        "source": {"original": f"demo-{version}.mp4", "duration_secs": 30},
        "steps": [{
            "id": "filter",
            "goal": "Write a comma-separated file of matching tickets",
            "actions": f"Export {version}. {rule}\n\n```python\n{code}\n```",
            "success_criteria": "The original header and matching records remain in order.",
            "confidence": "high",
            "evidence": [{"timestamp_secs": 10, "quote": f"Filter {file} by {key}."}],
        }],
    }


def _cases(single, merged):
    # Specify each answer independently of the demonstration program. The last
    # two scenarios per version change column order and initial state in turn.
    examples = [
        ("v1", "replay", "tickets.csv", "open",
         'id,status,title\n1,closed,Old\n2,open,"Red, blue"\n3,open,Fix\n',
         'id,status,title\n2,open,"Red, blue"\n3,open,Fix\n'),
        ("v1", "values", "jan.csv", "pending",
         'id,status,title\n7,pending,Fix\n4,open,pending\n2,pending,"A, B"\n',
         'id,status,title\n7,pending,Fix\n2,pending,"A, B"\n'),
        ("v1", "order", "jan.csv", "pending",
         'title,id,status\nFix,7,pending\npending,4,open\n"A, B",2,pending\n',
         'title,id,status\nFix,7,pending\n"A, B",2,pending\n'),
        ("v1", "stale", "jan.csv", "pending",
         'title,id,status\nFix,7,pending\npending,4,open\n"A, B",2,pending\n',
         'title,id,status\nFix,7,pending\n"A, B",2,pending\n'),
        ("v2", "replay", "issues.csv", "closed",
         'id;state;title\n3;O;C\n5;C;"One; two"\n6;C;A,B\n',
         'id,state,title\n5,C,One; two\n6,C,"A,B"\n'),
        ("v2", "values", "feb.csv", "open",
         'id;state;title\n7;O;"Fix\nnow"\n2;P;O\n7;O;"Fix\nnow"\n',
         'id,state,title\n7,O,"Fix\nnow"\n7,O,"Fix\nnow"\n'),
        ("v2", "order", "feb.csv", "open",
         'title;id;state\n"Fix\nnow";7;O\nO;2;P\n"Fix\nnow";7;O\n',
         'title,id,state\n"Fix\nnow",7,O\n"Fix\nnow",7,O\n'),
        ("v2", "stale", "feb.csv", "open",
         'title;id;state\n"Fix\nnow";7;O\nO;2;P\n"Fix\nnow";7;O\n',
         'title,id,state\n"Fix\nnow",7,O\n"Fix\nnow",7,O\n'),
    ]
    cases = []
    for version, scenario, name, target, data, expected in examples:
        rules = ("Comma-separated, status column contains literal status names."
                 if version == "v1" else
                 "Semicolon-separated, state column uses O=open, C=closed, P=pending.")
        task = (
            f"Filter the UTF-8 ticket export {name} ({version}) for status {target}. "
            f"{rules} Columns may be reordered. Overwrite result.csv with UTF-8 "
            "comma-separated CSV preserving the header and all matching rows in "
            "order, including duplicates and original field values. Handle quoted "
            "fields and embedded newlines. Leave all other files untouched."
        )
        files = {name: data.encode(), "archive.csv": b"id,status,title\n9,open,Archive\n"}
        if scenario == "stale":
            files["result.csv"] = b"id,status,title\n0,closed,Discard\n"
        cases.append(dict(id=f"{version}-{scenario}", group=version, task=task,
                          single=single, merged=merged, files=files, expected=expected.encode()))
    return cases


def build(extractor: str, root: Path) -> list[dict]:
    """Compile the first demonstration and fold the second before exposing tasks."""
    packages = []
    for version, condition in [("v1", "single"), ("v2", "merged")]:
        bundle = root / version
        bundle.mkdir(parents=True, exist_ok=True)
        ir = bundle / "procedure.json"
        ir.write_text(json.dumps(_demo(version)), encoding="utf-8")
        out = root / condition / "filter-tickets"
        out.parent.mkdir(exist_ok=True)
        action = ["compile"] if not packages else ["merge", "--skill", packages[0]]
        subprocess.run([extractor, *action, "--bundle", bundle, "--ir", ir, "--out", out],
                       stdout=subprocess.DEVNULL, check=True)
        packages.append(out)

    def read(package):
        return "\n".join((package / path).read_text(encoding="utf-8")
                         for path in ("SKILL.md", "steps/filter.md"))

    return _cases(*(read(pkg) for pkg in packages))

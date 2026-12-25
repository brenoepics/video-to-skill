"""Export allowlisted Atlas templates, or verify a frozen export entirely offline."""
import argparse
import json
from pathlib import Path
import re

import atlas
import atlas_cases
import settled_replay as replay
import terminal
import watch


def sanitize(row):
    if row.get("changed") in ("rejected", "incomplete"):
        return dict(template=[], status=row["changed"])
    actions = terminal.script(row["template"])
    if not actions or "ITEM" not in actions or actions.splitlines() != row["template"]:
        raise ValueError("invalid template")
    return dict(template=row["template"], status="ready")


def export(work):
    rows = []
    for case in atlas_cases.cases():
        root = work / case["id"]
        sha = replay.read(root / "frames.json")["sha256"]
        if not re.fullmatch("[0-9a-f]{64}", sha):
            raise ValueError("invalid video identifier")
        for model in replay.MODELS:
            row = replay.read(root / (model + ".json"))
            rows.append(dict(id=case["id"], model=model, video_sha256=sha, **sanitize(row)))
    return dict(manifest=atlas_cases.SHA256, rows=rows)


def digest(data):
    return watch.digest(json.dumps(data, sort_keys=True, separators=(",", ":")).encode())


def verify(data, extractor):
    cases = atlas_cases.cases()
    if data["manifest"] != atlas_cases.SHA256:
        raise ValueError("wrong Atlas manifest")
    expected = [(c, model) for c in cases for model in replay.MODELS]
    for case in cases:
        watch.controls(extractor, case)
    results = []
    for (case, model), record in zip(expected, data["rows"], strict=True):
        if record["id"] != case["id"] or record["model"] != model:
            raise ValueError("wrong template order")
        sha = record["video_sha256"]
        if not re.fullmatch("[0-9a-f]{64}", sha):
            raise ValueError("invalid video identifier")
        status = record["status"]
        row = dict(id=case["id"], model=model)
        if status == "ready":
            row["template"] = sanitize(record)["template"]
            watch.grade(extractor, row, case, "item_" + sha[:10])
            if row["exact"] and (row["original"] != "pass" or row["changed"] != "pass"):
                raise RuntimeError("exact template failed, check sandbox health")
            del row["template"]
        elif status in ("rejected", "incomplete") and record["template"] == []:
            row.update(changed=status, original=status, exact=False)
        else:
            raise ValueError("invalid template status")
        results.append(row)
    watch.controls(extractor, cases[-1])
    return dict(templates_sha256=digest(data), rows=results)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--templates", type=Path, required=True)
    parser.add_argument("--export", type=Path, help="private replay work directory")
    parser.add_argument("--extractor", type=Path)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    if args.export:
        atlas.save(args.templates, export(args.export))
    elif args.extractor and args.out:
        atlas.save(args.out, verify(replay.read(args.templates), args.extractor))
    else:
        parser.error("provide --export or both --extractor and --out")


if __name__ == "__main__":
    main()

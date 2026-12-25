"""Score all records against the pinned uniform baseline without any API calls."""
import argparse
import json
from pathlib import Path

import atlas
import gui
import gui_report
import screen_study as study

ORIGINAL = "6f6388c95f8176391bb1273d3ce6444e07c3a94a7014d69c3455d17707587522"


def validate(case, model, frames, hashes, record):
    expected = dict(prompt=gui.digest(study.question(case, frames).encode()),
                    model=model, hashes=hashes, effort=study.EFFORT[model])
    if any(record.get(k, object()) != v for k, v in expected.items()):
        raise ValueError(f"stale or mispaired record for {case['id']} {model}")


def results(root, case, arm, models):
    meta, images = study.load(root)
    frames = meta["frames"]
    stamps = [f["timestamp_secs"] for f in frames]
    if not 1 <= len(images) <= gui.CAP or stamps != sorted(set(stamps)):
        raise ValueError("invalid evidence count or order")
    if arm == "uniform" and len(images) != gui.CAP:
        raise ValueError("incomplete uniform control")
    for model in models:
        rec = json.loads((root / (model + ".json")).read_bytes())
        validate(case, model, frames, meta["hashes"], rec)
        answer = rec["answer"]
        usage = rec["usage"]
        yield dict(id=case["id"], model=model, arm=arm, images=len(images), times=stamps,
                   scroll=[f.get("scroll") for f in frames], seconds=rec["seconds"],
                   input_tokens=atlas.input_tokens(usage), output_tokens=usage["output_tokens"],
                   cost=atlas.cost(usage, *atlas.MODELS[model][1:]),
                   **gui.grade(case, answer), **gui.decoded(case, answer))


def pooled(cases, rows, models):
    """Weight models equally and keep all responses to each source together."""
    index = {(r["id"], r["model"], r["arm"]): r for r in rows}
    pooled_scores = {}
    for arm in ("bare", "uniform", "coverage"):
        records = [index[c["id"], m, arm] for c in cases for m in models]
        pooled_scores[arm] = dict(passes=sum(r["both"] for r in records),
                                  cost=sum(r["cost"] for r in records), n=len(records))
    contrasts = {}
    for baseline in ("bare", "uniform"):
        groups = {}
        for c in cases:
            group = groups.setdefault(c["group"], [])
            for m in models:
                group.append(index[c["id"], m, "coverage"]["both"]
                             - index[c["id"], m, baseline]["both"])
        contrasts[baseline] = dict(ci=gui_report.interval(groups))
    pooled_scores["coverage"]["against"] = contrasts
    return pooled_scores


def summarize(cases, rows, models):
    ids = {c["id"] for c in cases}
    subset = [r for r in rows if r["id"] in ids]
    summary = []
    for model in models:
        for arm in ("bare", "uniform", "coverage"):
            item = gui_report.summary(cases, subset, model, arm)
            if arm == "coverage":
                item["matched"] = gui_report.summary(cases, subset, model, arm, "uniform")
            summary.append(item)
    return dict(n=len(ids), summary=summary, pooled=pooled(cases, subset, models))


def build(coverage, uniform, original):
    raw = original.read_bytes()
    if gui.digest(raw) != ORIGINAL:
        raise ValueError("expected the published GUI-World run")
    baseline = json.loads(raw)
    cases = json.loads(gui.MANIFEST.read_bytes())
    if baseline["config"] != gui.settings():
        raise ValueError("mismatched original study")
    models = list(study.EFFORT)
    rows = [r for r in baseline["rows"] if r["arm"] == "bare"]
    config = json.loads((coverage / "config.json").read_bytes())
    control = json.loads((uniform / "config.json").read_bytes())
    if (control != dict(config, uniform=True)
            or config != dict(**gui.settings(), width=768, extractor=config["extractor"])):
        raise ValueError("mismatched experiment settings")
    dev, evaluation = study.split(cases)
    for case in cases:
        for work, arm in ((coverage, "coverage"), (uniform, "uniform")):
            rows.extend(results(work / case["id"], case, arm, models))
    groups = {name: summarize(group, rows, models) for name, group in
              (("dev", dev), ("evaluation", evaluation), ("all", cases))}
    return dict(groups=groups, models=baseline["models"], effort=study.EFFORT,
                development=[c["id"] for c in dev], rows=rows, config=config,
                baseline_sha256=ORIGINAL)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("coverage", "uniform", "original", "out"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    output = build(args.coverage, args.uniform, args.original)
    atlas.save(args.out, output)
    for name, group in output["groups"].items():
        for row in group["summary"]:
            print(name, row["model"], row["arm"], row["passes"], round(row["cost"], 4))

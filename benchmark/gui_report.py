"""Validate and summarize complete GUI-World checkpoints. No network calls."""
import argparse
from collections import defaultdict
import json
from pathlib import Path
import random

import atlas
import gui

ARMS = gui.ARMS


def interval(groups):
    """Paired percentage-point bootstrap with the source directory as unit."""
    rng = random.Random(106)
    values = [(sum(v), len(v)) for v in groups.values()]
    draws = []
    for _ in range(10000):
        sample = rng.choices(values, k=len(values))
        draws.append(100 * sum(i for i, _ in sample) / sum(n for _, n in sample))
    draws.sort()
    return [round(draws[i], 2) for i in (249, 9749)]


def summary(cases, rows, model, arm, baseline="bare"):
    def select(name):
        records = [r for r in rows if r["model"] == model and r["arm"] == name]
        index = {r["id"]: r for r in records}
        if len(records) != len(cases) or set(index) != {c["id"] for c in cases}:
            raise ValueError(f"missing or duplicate results: {model} {name}")
        return index

    target = select(arm)
    control = select(baseline)
    groups = defaultdict(list)
    wins = losses = 0
    for case in cases:
        code = case["id"]
        diff = target[code]["both"] - control[code]["both"]
        groups[case["group"]].append(diff)
        wins += diff > 0
        losses += diff < 0
    totals = {field: sum(r[field] for r in target.values())
              for field in ("order", "detail", "both", "images", "cost")}
    return dict(model=model, arm=arm, baseline=baseline, wins=wins, losses=losses,
                ci=interval(groups) if wins or losses else [0, 0],
                passes=totals.pop("both"), **totals)


def read_case(case, root, models):
    def read(name):
        return json.loads((root / (name + ".json")).read_bytes())

    evidence = {arm: read(arm) for arm in ARMS}
    count = len(evidence["settled"]["times"])
    if len(evidence["matched"]["times"]) != count or len(evidence["bare"]["times"]) != gui.CAP:
        raise ValueError("mismatched frame counts")
    rows = []
    for arm, meta in evidence.items():
        actual = gui.control(arm, count)
        hashes = [gui.digest((root / f"{actual}-{i}.jpg").read_bytes())
                  for i in range(len(meta["times"]))]
        if hashes != meta["hashes"] or not 0 < len(hashes) <= gui.CAP:
            raise ValueError("missing or changed image")
        for model in models:
            record = read(f"{model}-{actual}")
            gui.check_inputs(case, record, hashes)
            scores = gui.grade(case, record["answer"])
            if any(record[k] != v for k, v in scores.items()):
                raise ValueError("grade mismatch")
            _, input_rate, output_rate = atlas.MODELS[model]
            usage = record["usage"]
            rows.append(dict(id=case["id"], arm=arm, model=model, images=len(hashes),
                             times=meta["times"], seconds=record["seconds"],
                             reused=actual != arm, input_tokens=atlas.input_tokens(usage),
                             output_tokens=usage["output_tokens"],
                             **gui.decoded(case, record["answer"]),
                             cost=atlas.cost(usage, input_rate, output_rate), **scores))
    return dict(case, duration=evidence["bare"]["duration"]), rows


def report(work, models):
    manifest = json.loads(gui.MANIFEST.read_bytes())
    config = json.loads((work / "config.json").read_bytes())
    if config != gui.settings():
        raise ValueError("manifest or settings mismatch")
    cases, rows = [], []
    for case in manifest:
        info, records = read_case(case, work / case["id"], models)
        cases.append(info)
        rows.extend(records)
    if len(set(models)) != len(models) or len({c["sha256"] for c in cases}) != 200:
        raise ValueError("expected distinct models and 200 unique videos")
    specs = [dict(id=m, label=atlas.MODELS[m][0], input=atlas.MODELS[m][1],
                  output=atlas.MODELS[m][2]) for m in models]
    return dict(cases=cases, models=specs, rows=rows, config=config,
                summary=[summary(cases, rows, m, a) for m in models for a in ARMS],
                equal_count=[summary(cases, rows, m, "settled", "matched") for m in models],
                requests=sum(not r["reused"] for r in rows),
                estimated_usd=sum(r["cost"] for r in rows if not r["reused"]))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--models", nargs="+", required=True, choices=atlas.MODELS)
    args = parser.parse_args()
    result = report(args.work, args.models)
    atlas.save(args.out, result)
    for comparison in result["summary"]:
        print(comparison)
    print(result["requests"], "requests, estimated USD", round(result["estimated_usd"], 4))

"""Export only verified templates, usage and per-case metrics. Never publish raw responses."""
import argparse
from collections import defaultdict
import random
import json
from pathlib import Path

import atlas
import atlas_cases


def interval(observations):
    """Paired percentile bootstrap. Draw families together, weight clips equally."""
    groups = defaultdict(list)
    for family, delta in observations:
        groups[family].append(delta)
    population = list(groups.values())
    rng = random.Random(731957)
    estimates = []
    for _ in range(10000):
        sample = rng.choices(population, k=len(population))
        estimates.append(100 * sum(map(sum, sample)) / sum(map(len, sample)))
    estimates.sort()
    return [round(estimates[i], 2) for i in (249, 9749)]


def validate(work, models):
    if len(set(models)) != len(models):
        raise ValueError("duplicate models")
    config = json.loads((work / "config.json").read_bytes())
    for key, expected in atlas.settings(atlas_cases.cases()).items():
        if config.get(key) != expected:
            raise ValueError("incompatible checkpoint: " + key)
    return config


def export(work, models, cases):
    output = dict(frames=atlas.FRAMES, cases=cases, models=[], rows=[], intervals={},
                  manifest_sha256=atlas_cases.SHA256)
    for model in models:
        label, price_in, price_out = atlas.MODELS[model]
        output["models"].append(dict(id=model, label=label, input=price_in, output=price_out))
        observations = []
        for case in cases:
            folder = work / case["id"]
            frames = json.loads((folder / "frames.json").read_bytes())
            for arm in atlas.order(0):
                row = json.loads((folder / f"{model}-{arm}.json").read_bytes())
                times = frames[arm]["times"]
                usage = row["usage"]
                output["rows"].append(dict(
                    id=case["id"], model=model, arm=arm, status=row["changed"],
                    seconds=round(row["seconds"], 3), images=len(times),
                    cost=atlas.cost(usage, price_in, price_out), times=times,
                    template=row["template"], output_tokens=usage["output_tokens"],
                    input_tokens=atlas.input_tokens(usage)))
            bare, vts = output["rows"][-2:]
            delta = (vts["status"] == "pass") - (bare["status"] == "pass")
            observations.append((case["family"], delta))
        output["intervals"][model] = interval(observations)
    return output


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--models", nargs="+", choices=atlas.MODELS, required=True)
    args = parser.parse_args()
    config = validate(args.work, args.models)
    cases = atlas_cases.cases()
    report = export(args.work, args.models, cases)
    report["config"] = config
    for case in cases:
        folder = args.work / case["id"]
        frames = json.loads((folder / "frames.json").read_bytes())
        case["video_sha256"] = frames["sha256"]
        for arm in ("bare", "vts"):
            hashes = frames[arm]["hashes"]
            if not 1 <= len(hashes) == len(frames[arm]["times"]) <= atlas.FRAMES:
                parser.error("incorrect frame count")
            for i, expected in enumerate(hashes):
                data = (folder / f"{arm}-{i}.jpg").read_bytes()
                if atlas.watch.digest(data) != expected:
                    parser.error("changed evidence for " + case["id"])
            case[arm + "_sha256"] = hashes
    atlas.save(args.out, report)

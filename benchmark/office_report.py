"""Summarize paired, executed VideoCUA operations without calling models or UNO."""
import argparse
from collections import defaultdict
import importlib
import json
import math
from pathlib import Path

import atlas
from gui_report import interval
from office_execute import APPS
from screen_study import EFFORT
from settled_replay import family_p

MODELS = tuple(EFFORT)
ARMS = ("uniform", "vts")
CASES = {app: importlib.import_module("office_" + app.lower()).CASES for app in APPS}
FIELDS = ("id", "app", "expected", "predicted", "arm", "model", "passed", "cost", "seconds")


def validated_pairs(rows):
    """Enforce the fixed evaluation set and matching keys before looking at outcomes."""
    if any(len(cases) != 55 for cases in CASES.values()):
        raise ValueError("expected 5 development and 50 evaluation recordings per app")
    tasks = {(app, code): action for app, cases in CASES.items()
             for code, action in list(cases.items())[5:]}
    if not isinstance(rows, list) or len(rows) != len(tasks) * len(MODELS) * len(ARMS):
        raise ValueError("incomplete evaluation")
    index = {}
    for source in rows:
        if not isinstance(source, dict) or not all(k in source for k in FIELDS):
            raise ValueError("missing attempt fields")
        row = {k: source[k] for k in FIELDS}
        app, code, model, arm = (row[k] for k in ("app", "id", "model", "arm"))
        key = (app, code, model, arm)
        if (not isinstance(app, str) or type(code) is not int or model not in MODELS
                or arm not in ARMS or key in index or (app, code) not in tasks
                or tasks[app, code] != row["expected"]):
            raise ValueError("duplicate or unexpected evaluation result")
        if (type(row["passed"]) is not bool
                or (row["predicted"] is None and row["passed"])
                or (row["predicted"] is not None and row["predicted"] not in CASES[app].values())):
            raise ValueError("invalid operation or execution outcome")
        for field in ("seconds", "cost"):
            value = row[field]
            if type(value) not in (int, float) or not math.isfinite(value) or value < 0:
                raise ValueError(f"invalid {field}")
        for field in ("images", "input_tokens", "output_tokens"):
            if type(source.get(field)) is int and source[field] >= 0:
                row[field] = source[field]
        index[key] = row
    if len({row.get("images") for row in index.values()}) != 1:
        raise ValueError("cannot mix image budgets")
    return [(index[app, code, model, "uniform"], index[app, code, model, "vts"])
            for app, code in tasks for model in MODELS]


def totals(rows):
    passes = sum(r["passed"] for r in rows)
    cost = math.fsum(r["cost"] for r in rows)
    return dict(n=len(rows), passes=passes, cost=cost,
                cost_per_pass=cost / passes if passes else None,
                seconds=math.fsum(r["seconds"] for r in rows))


def summarize(pairs, model):
    subset = [(a, b) for a, b in pairs if model == "all" or a["model"] == model]
    groups = defaultdict(list)
    wins = losses = 0
    for a, b in subset:
        delta = b["passed"] - a["passed"]
        wins += delta > 0
        losses += delta < 0
        groups[a["app"], a["expected"]].append(delta)
    observations = [(key, delta) for key, values in groups.items() for delta in values]
    return dict(model=model, uniform=totals([a for a, _ in subset]),
                vts=totals([b for _, b in subset]), wins=wins, losses=losses,
                families=len(groups), delta_pp=100 * (wins - losses) / len(subset),
                ci95_pp=interval(groups), family_sign_flip_p=family_p(observations))


def build(rows):
    pairs = validated_pairs(rows)

    def summaries(subset):
        return [summarize(subset, m) for m in (*MODELS, "all")]

    return dict(summary=summaries(pairs),
                by_app={app: summaries([p for p in pairs if p[0]["app"] == app]) for app in APPS},
                uncertainty=(
                    "95% percentile intervals use 10,000 paired bootstrap samples of app and "
                    "operation groups. Exact two-sided sign flips use the same groups. "
                    "Pooled results keep models together. Creator overlap is unknown. "
                    "Tests are unadjusted for multiple comparisons."),
                rows=[row for pair in pairs for row in pair])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    if args.input.resolve() == args.out.resolve():
        parser.error("choose a separate report path")
    atlas.save(args.out, build(json.loads(args.input.read_bytes())))

"""Replay Atlas with settled screenshots. Offline unless --paid is explicitly set.

Run prepare, run, then report with the same work directory, original Atlas
archive from atlas.py and original videos named atlas-NNN.mp4. The run step
needs --paid --budget USD --calls N for any missing requests. Use only one
process per work directory. The report step needs --results pointing to the
original atlas_report.py output. Pass the same --probe to run and report if
reusing trusted GPT-5.1 pilot responses. Keep all raw checkpoints private.
"""
import argparse
import concurrent.futures as futures
import json
from pathlib import Path
import subprocess
import tempfile
import threading
from types import SimpleNamespace

import atlas
import atlas_cases
import atlas_report
import providers
import watch

MODELS = ("gpt-5.1", "gpt-6-astra", "gpt-6.3-astra", "claude-sonnet-5-6")


def read(path):
    return json.loads(path.read_bytes())


def validate_video(data, expected):
    if watch.digest(data) != expected:
        raise ValueError("video hash mismatch")


def prepare(args, case):
    root = args.work / case["id"]
    root.mkdir(parents=True, exist_ok=True)
    video = args.videos / (case["id"] + ".mp4")
    archived = read(args.archive / case["id"] / "frames.json")
    validate_video(video.read_bytes(), archived["sha256"])
    watch.controls(args.extractor, case)
    with tempfile.TemporaryDirectory() as td:
        folder = Path(td) / "frames"
        frames = json.loads(subprocess.check_output([
            args.extractor, "settled", "--cap", "8", "--out", folder, video]))
        if not 1 <= len(frames) <= 8:
            raise ValueError("unexpected frame count")
        images = [(folder / f["path"]).read_bytes() for f in frames]
        for i, image in enumerate(images):
            (root / f"{i}.jpg").write_bytes(image)
        atlas.save(root / "frames.json", dict(
            sha256=archived["sha256"], hashes=[watch.digest(b) for b in images],
            times=[f["timestamp_secs"] for f in frames]))
    print(case["id"], flush=True)


def key(model, hashes):
    return watch.digest(json.dumps([model, watch.PROMPT, 4096, hashes]).encode())


def probe_matches(row):
    # The original GPT-5.1 probe script fixed the model and cap in code.
    return (row["prompt"] == watch.PROMPT and row.get("model", "gpt-5.1") == "gpt-5.1"
            and row.get("max_tokens", 4096) == 4096)


def cache(args, cases):
    known = {}
    for case in cases:
        root = args.archive / case["id"]
        frames = read(root / "frames.json")
        for arm in ("bare", "vts"):
            hashes = frames[arm]["hashes"]
            for model in MODELS:
                name = key(model, hashes)
                known[name] = (arm, root / f"{model}-{arm}.response")
        # Optional archive of atlas_probe.py (GPT-5.1, 4096, same request format).
        if args.probe:
            path = args.probe / case["id"] / "settled.json"
            if path.exists():
                row = read(path)
                if probe_matches(row):
                    known[key("gpt-5.1", row["hashes"])] = ("probe", path)
    return known


class Budget:
    """Single process, thread-safe. Preserve reservations on ambiguous failures."""
    def __init__(self, root, limit, calls):
        self.root = root
        self.limit = limit
        self.calls = calls
        self.lock = threading.Lock()
        self.costs = {p.stem: read(p)["cost"] for p in root.glob("*.request")}

    def reserve(self, name, amount):
        with self.lock:
            if name in self.costs or len(self.costs) >= self.calls:
                raise ValueError("duplicate or call limit")
            if sum(self.costs.values()) + amount > self.limit:
                raise ValueError("budget exhausted")
            with (self.root / (name + ".request")).open("x") as stream:
                json.dump(dict(cost=amount), stream)
            self.costs[name] = amount

    def complete(self, name, row):
        with self.lock:
            atlas.save(self.root / (name + ".request"), row)
            self.costs[name] = row["cost"]


def response(config, known, budget, images):
    name = key(config.model, [watch.digest(image) for image in images])
    if name in known:
        source, path = known[name]
        return source, read(path)
    request = budget.root / (name + ".request")
    if request.exists():
        data = read(request)
        if "answer" not in data:
            raise ValueError("unresolved prior request, do not repeat")
        return "new", data
    _, price_in, price_out = atlas.MODELS[config.model]
    # Atlas fixture images are small. Reserve twice the observed maximum
    # input plus the entire output cap, including concurrent calls.
    budget.reserve(name, (12000 * price_in + 4096 * price_out) / 1e6)
    try:
        answer, usage = providers.predict(config, images, watch.PROMPT)
    except providers.IncompleteResponse as exc:
        answer, usage = None, exc.usage
    row = dict(answer=answer, usage=usage, cost=atlas.cost(usage, price_in, price_out))
    budget.complete(name, row)
    return "new", row


def evidence(root, frames, prefix=""):
    count = len(frames["times"])
    if not 1 <= count <= 8 or count != len(frames["hashes"]):
        raise ValueError("invalid frame count")
    images = [(root / f"{prefix}{i}.jpg").read_bytes() for i in range(count)]
    if [watch.digest(b) for b in images] != frames["hashes"]:
        raise ValueError("evidence changed")
    return images


def grade(args, case, config, known, budget):
    root = args.work / case["id"]
    frames = read(root / "frames.json")
    original = read(args.archive / case["id"] / "frames.json")
    if frames["sha256"] != original["sha256"]:
        raise ValueError("video changed")
    images = evidence(root, frames)
    source, prediction = response(config, known, budget, images)
    row = dict(source=source, usage=prediction["usage"])
    if prediction["answer"] is None:
        row.update(changed="incomplete")
    else:
        try:
            with tempfile.TemporaryDirectory() as td:
                row["template"], row["step_sha256"] = watch.freeze(
                    args.extractor, prediction["answer"], case, frames["times"], images, Path(td))
        except ValueError:
            row.update(changed="rejected")
        else:
            watch.grade(args.extractor, row, case, "item_" + frames["sha256"][:10])
    atlas.save(root / (config.model + ".json"), row)
    print(case["id"], config.model, row["changed"], source, flush=True)


def options():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("work", "archive", "videos", "extractor"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--probe", type=Path,
                        help="trusted GPT-5.1 Atlas probe archive only (4096 token cap)")
    parser.add_argument("--verified", type=Path, help="offline verify_replay.py results")
    parser.add_argument("--results", type=Path, help="archived atlas_report.py JSON")
    parser.add_argument("--paid", action="store_true")
    parser.add_argument("--budget", type=float, default=0, help="list-price USD limit for new requests")
    parser.add_argument("--calls", type=int, default=0, help="new call limit, including prior attempts in --work")
    parser.add_argument("action", choices=("prepare", "run", "report"))
    args = parser.parse_args()
    atlas_report.validate(args.archive, MODELS)
    args.work.mkdir(exist_ok=True, parents=True)
    cases = atlas_cases.cases()
    if args.action == "report":
        if not args.results:
            parser.error("report requires --results")
        return report(args, cases)
    if args.action == "prepare":
        with futures.ThreadPoolExecutor(4) as pool:
            list(pool.map(lambda c: prepare(args, c), cases))
        return
    if args.paid and not (0 < args.budget <= 100 and 0 < args.calls <= 800):
        parser.error("set --budget and --calls")
    budget = Budget(args.work, args.budget if args.paid else 0, args.calls if args.paid else 0)
    known = cache(args, cases)
    configs = []
    for model in MODELS:
        provider = "anthropic" if model.startswith("claude") else "openai"
        config = SimpleNamespace(model=model, provider=provider, key_env=None,
                                 endpoint=None, max_tokens=4096)
        if args.paid:
            providers.validate_endpoint(parser, config)
        configs.append(config)
    watch.controls(args.extractor, cases[0])
    jobs = []
    with futures.ThreadPoolExecutor(8) as pool:
        def worker(config, batch):
            for case in batch:
                grade(args, case, config, known, budget)
        for config in configs:
            for start in (0, 1):
                jobs.append(pool.submit(worker, config, cases[start::2]))
        for job in jobs:
            job.result()


def family_p(observations):
    """Exact two-sided randomization under exchangeable arm labels within each family."""
    from collections import Counter
    groups = Counter()
    for family, delta in observations:
        groups[family] += delta
    observed = abs(sum(groups.values()))
    if observed == 0:
        return 1.0
    counts = {0: 1}
    for delta in groups.values():
        if delta:
            updated = Counter()
            for total, weight in counts.items():
                updated[total + delta] += weight
                updated[total - delta] += weight
            counts = updated
    return sum(w for t, w in counts.items() if abs(t) >= observed) / sum(counts.values())


def summary(pairs):
    def arm(rows):
        return dict(changed=sum(r["changed"] == "pass" for r in rows),
                    original=sum(r.get("original") == "pass" for r in rows),
                    exact=sum(bool(r.get("exact")) for r in rows),
                    cost=round(sum(r["cost"] for r in rows), 8),
                    images=sum(r["images"] for r in rows))

    observations = [(family, (b["changed"] == "pass") - (a["changed"] == "pass"))
                    for family, a, b in pairs]
    return dict(n=len(pairs), uniform=arm([a for _, a, _ in pairs]),
                settled=arm([b for _, _, b in pairs]),
                wins=sum(d == 1 for _, d in observations),
                losses=sum(d == -1 for _, d in observations),
                families=len({f for f, _ in observations}),
                delta_pp=round(100 * sum(d for _, d in observations) / len(pairs), 3),
                ci95_pp=atlas_report.interval(observations),
                family_sign_flip_p=family_p(observations))


def check_archive(old, frames):
    if old["video_sha256"] != frames["sha256"] or old["bare_sha256"] != frames["bare"]["hashes"]:
        raise ValueError("mismatched archived evidence")


def verify_request(row, prediction):
    if row["usage"] != prediction["usage"]:
        raise ValueError("changed request usage")
    if "template" in row:
        lines = [line.removeprefix("$ ") for line in watch.paired.parse(prediction["answer"])]
        if watch.terminal.script(lines) != "\n".join(row["template"]):
            raise ValueError("changed request template")


def verified_rows(results, templates):
    from verify_replay import digest
    if results["templates_sha256"] != digest(templates):
        raise ValueError("rescore does not match frozen templates")
    scores = {}
    for row, source in zip(results["rows"], templates["rows"], strict=True):
        if row["id"] != source["id"] or row["model"] != source["model"]:
            raise ValueError("wrong rescore order")
        scores[row["id"], row["model"]] = {k: row[k] for k in ("changed", "original", "exact")}
    return scores


def report(args, cases):
    from verify_replay import export
    verified = read(args.verified) if args.verified else None
    scores = verified_rows(verified, export(args.work)) if verified else {}
    known = cache(args, cases)
    archive = read(args.results)
    if archive["config"] != read(args.archive / "config.json"):
        raise ValueError("incompatible results")
    videos = {case["id"]: case for case in archive["cases"]}
    uniform = {(r["id"], r["model"]): r for r in archive["rows"] if r["arm"] == "bare"}
    summaries, rows = {}, []
    for model in MODELS:
        pairs = []
        for case in cases:
            name = case["id"]
            old = args.archive / name
            root = args.work / name
            frames = read(old / "frames.json")
            check_archive(videos[name], frames)
            original = read(old / (model + "-bare.json"))
            comparison = uniform[name, model]
            current = read(root / "frames.json")
            if model == MODELS[0]:
                evidence(root, current)
                evidence(old, frames["bare"], "bare-")
            if (comparison["status"] != original["changed"]
                    or comparison["template"] != original["template"]
                    or current["sha256"] != frames["sha256"]):
                raise ValueError("incompatible archived case " + name)
            original.update(cost=comparison["cost"], images=comparison["images"])
            row = read(root / (model + ".json"))
            request = key(model, current["hashes"])
            source, path = known.get(request, ("new", args.work / (request + ".request")))
            if row["source"] != source:
                raise ValueError("missing source, include the original --probe directory")
            verify_request(row, read(path))
            row.update(cost=atlas.cost(row["usage"], *atlas.MODELS[model][1:]),
                       images=len(current["times"]))
            if verified:
                row.update(scores[name, model])
            if row.get("exact") and (row["changed"] != "pass" or row["original"] != "pass"):
                raise ValueError("exact template failed, verify sandbox before reporting")
            pairs.append((case["family"], original, row))
            rows.append(dict(id=name, model=model, uniform=original["changed"],
                             settled=row["changed"], source=row["source"], cost=row["cost"],
                             images=row["images"], request=request))
        summaries[model] = summary(pairs)
    fresh = {r["request"]: r["cost"] for r in rows if r["source"] == "new"}
    atlas.save(args.work / "results.json", dict(
        verified_templates_sha256=verified["templates_sha256"] if verified else None,
        schema=1, manifest_sha256=atlas_cases.SHA256, frames=8,
        prompt=watch.PROMPT, max_tokens=4096, new_calls=len(fresh),
        new_cost=round(sum(fresh.values()), 8), summaries=summaries, rows=rows))


if __name__ == "__main__":
    options()

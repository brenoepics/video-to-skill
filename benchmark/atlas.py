"""Prepare fixed evidence once. Run paid model comparisons with per-request checkpoints."""
import argparse
import concurrent.futures as futures
import json
from pathlib import Path
import tempfile
import time
from types import SimpleNamespace
import urllib.error

import atlas_cases
import providers
import watch

MODELS = {
    "gpt-5": ("GPT-5", 1.25, 10),
    "gpt-5-2025-08-07": ("GPT-5 (Aug 2025)", 1.25, 10),
    "gpt-5.1": ("GPT-5.1", 1.25, 10),
    "gpt-6-astra": ("GPT-6 Astra", 10, 50),
    "gpt-6.3-astra": ("GPT-6.3 Astra", 8, 40),
    "claude-sonnet-5-6": ("Claude Sonnet 5.6", 2, 10),
}
FRAMES = 8


def order(index):
    return ("bare", "vts") if index % 2 == 0 else ("vts", "bare")


def input_tokens(usage):
    # Claude reports cache tokens separately. OpenAI includes them in input_tokens.
    return sum(usage.get(k, 0) for k in
                 ("input_tokens", "cache_read_input_tokens", "cache_creation_input_tokens"))


def cost(usage, price_in, price_out):
    return (input_tokens(usage) * price_in + usage["output_tokens"] * price_out) / 1e6


def save(path, data):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, separators=(",", ":")) + "\n", encoding="utf8")
    tmp.replace(path)


def prepare(args, case):
    root = args.work / case["id"]
    root.mkdir(parents=True, exist_ok=True)
    path = root / "frames.json"
    if path.exists():
        return
    watch.controls(args.extractor, case)
    with tempfile.TemporaryDirectory() as td:
        video = Path(td) / "tutorial.mp4"
        atlas_cases.render(case, video)
        data = dict(sha256=watch.digest(video.read_bytes()))
        for arm in order(0):
            options = SimpleNamespace(**vars(args), fixture_fps=case["fps"])
            meta, images = watch.prepare(options, video, arm)
            data[arm] = meta
            for i, image in enumerate(images):
                (root / f"{arm}-{i}.jpg").write_bytes(image)
        save(path, data)
    print(case["id"], "ready", flush=True)


def infer(config, images):
    # Two retries only on explicit throttling or service-unavailable responses.
    for delay in (12, 40, None):
        try:
            return providers.predict(config, images, watch.PROMPT)
        except (SystemExit, urllib.error.HTTPError) as exc:
            if delay is None or not ("HTTP 429" in str(exc) or getattr(exc, "code", None) == 503):
                raise
            time.sleep(delay)


def pair(args, index, case):
    root = args.work / case["id"]
    data = json.loads((root / "frames.json").read_bytes())
    config = args.config
    paths = {}
    for arm in order(index):
        name = config.model + "-" + arm
        path = root / (name + ".json")
        paths[arm] = path
        if path.exists():
            continue
        times = data[arm]["times"]
        images = [(root / f"{arm}-{i}.jpg").read_bytes() for i in range(len(times))]
        if [watch.digest(b) for b in images] != data[arm]["hashes"]:
            raise ValueError("evidence has changed")
        prediction = root / (name + ".response")
        if not prediction.exists():
            start = time.monotonic()
            try:
                answer, usage = infer(config, images)
            except providers.IncompleteResponse as exc:
                answer, usage = None, exc.usage
            save(prediction, dict(answer=answer, usage=usage, seconds=time.monotonic() - start))
        row = json.loads(prediction.read_bytes())
        if row["answer"] is None:
            row.update(template=[], error="incomplete", changed="incomplete")
            save(path, row)
            continue
        try:
            with tempfile.TemporaryDirectory() as td:
                row["template"], row["step_sha256"] = watch.freeze(
                    args.extractor, row["answer"], case, times, images, Path(td))
        except ValueError:
            row.update(template=[], error="rejected", changed="rejected")
        save(path, row)
    # Both templates are now fixed. Evaluate on unseen bytes and filenames.
    for arm, path in paths.items():
        row = json.loads(path.read_bytes())
        if "changed" not in row:
            watch.grade(args.extractor, row, case, "item_" + data["sha256"][:10])
            save(path, row)
    print(config.model, case["id"], "graded", flush=True)


def settings(manifest):
    return dict(manifest=watch.digest(json.dumps(manifest, sort_keys=True).encode()),
                frames=FRAMES, prompt=watch.PROMPT, max_tokens=4096)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["prepare", "run"])
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--model", choices=MODELS)
    parser.add_argument("--workers", type=int, choices=range(1, 13), default=2)
    parser.add_argument("--extractor", default="target/debug/vts-extract")
    parser.add_argument("--limit", type=int, choices=range(1, 201), default=200)
    parser.add_argument("--wait", action="store_true", help="wait for a concurrent prepare")
    args = parser.parse_args()
    args.frames = FRAMES
    manifest = atlas_cases.cases()
    cases = manifest[:args.limit]
    args.work.mkdir(parents=True, exist_ok=True)
    spec = dict(**settings(manifest), extractor=watch.digest(Path(args.extractor).read_bytes()))
    config = args.work / "config.json"
    if args.action == "prepare" and not config.exists():
        save(config, spec)
    if not config.exists() or json.loads(config.read_bytes()) != spec:
        parser.error("prepare a fresh directory for this manifest, extractor and prompt")
    if args.action == "run":
        if not args.model:
            parser.error("run requires --model")
        provider = "anthropic" if args.model.startswith("claude") else "openai"
        args.config = SimpleNamespace(provider=provider, model=args.model, key_env=None,
                                      endpoint=None, max_tokens=spec["max_tokens"])
        providers.validate_endpoint(parser, args.config)
    with futures.ThreadPoolExecutor(args.workers) as pool:
        jobs = set()
        for i, case in enumerate(cases):
            if args.action == "prepare":
                jobs.add(pool.submit(prepare, args, case))
            else:
                deadline = time.monotonic() + 600
                while not (args.work / case["id"] / "frames.json").exists():
                    if not args.wait or time.monotonic() >= deadline:
                        raise SystemExit("missing evidence for " + case["id"])
                    time.sleep(1)
                jobs.add(pool.submit(pair, args, i, case))
            if len(jobs) >= args.workers:
                done, jobs = futures.wait(jobs, return_when=futures.FIRST_COMPLETED)
                for job in done:
                    job.result()
        for job in jobs:
            job.result()


if __name__ == "__main__":
    main()

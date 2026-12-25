"""Reproducible screen evidence experiment. Only 'run' sends paid requests."""
import argparse
import json
import math
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import tempfile
import time
from types import SimpleNamespace

import atlas
import gui
import paired
import providers

EFFORT = {
    "gpt-5.1": "low",
    "gpt-6-astra": None,
    "gpt-6.3-astra": None,
    "claude-sonnet-5-6": "high",
}

PROCEDURE = """Use the actual changes between successive views as evidence. Start with what was open before the first action and what is visible at the end. Track the pointer, focus, scroll direction, overlays and newly loaded screens. Fit each numbered action to its earliest matching transition. Distinguish clicking a control from the screen that loads afterward. Keep repeated actions in context. Some descriptions are noisy translations. Silently verify your ordering against all views. Return ONLY the permutation and answer in the requested format."""


def split(cases):
    """Freeze six source directories for development regardless of file order."""
    groups = sorted({c["group"] for c in cases}, key=lambda g: gui.digest(g.encode()))
    cases = sorted(cases, key=lambda c: c["id"])
    return ([c for c in cases if c["group"] in groups[:6]],
            [c for c in cases if c["group"] not in groups[:6]])


def trace(frames):
    parts = []
    for index, frame in enumerate(frames, 1):
        stamp = frame["timestamp_secs"]
        if not math.isfinite(stamp) or stamp < 0:
            raise ValueError("invalid timestamp")
        detail = f"{index}={stamp:.2f}s"
        direction = frame.get("scroll")
        if direction:
            if direction not in ("up", "down"):
                raise ValueError("unknown direction")
            detail += f" (possible scroll {direction})"
        parts.append(detail)
    return "Frame times and estimated motion since the previous view: " + ", ".join(parts)


def question(case, frames):
    return "\n".join([gui.prompt(case), trace(frames), PROCEDURE])


def uniform(video, duration):
    times, images = gui.uniform(video, gui.CAP, duration, width=768)
    return [dict(timestamp_secs=t) for t in times], images


def prepare(args, case, root):
    video = args.videos / (case["id"] + ".mp4")
    if gui.digest_file(video) != case["sha256"]:
        raise ValueError("source changed")
    output = root / "evidence.json"
    if output.exists():
        return
    if args.uniform:
        duration = float(paired.command("ffprobe", "-v", "error", "-show_entries",
                                        "format=duration", "-of", "csv=p=0", video))
        frames, images = uniform(video, duration)
        for i, raw in enumerate(images):
            (root / f"{i}.jpg").write_bytes(raw)
        atlas.save(output, dict(frames=frames, hashes=list(map(gui.digest, images))))
        return
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp) / "images"
        frames = json.loads(paired.command(args.extractor, "coverage", video,
                                           "--out", folder, "--width", "768"))
        trace(frames)
        if not 1 <= len(frames) <= gui.CAP:
            raise ValueError("invalid image count")
        hashes = []
        for i, frame in enumerate(frames):
            path = (folder / frame["path"]).resolve()
            if path.parent != folder.resolve():
                raise ValueError("unexpected frame path")
            raw = path.read_bytes()
            if not raw.startswith(b"\xff\xd8"):
                raise ValueError("invalid JPEG")
            (root / f"{i}.jpg").write_bytes(raw)
            hashes.append(gui.digest(raw))
        atlas.save(output, dict(frames=frames, hashes=hashes))


def load(root):
    meta = json.loads((root / "evidence.json").read_bytes())
    images = [(root / f"{i}.jpg").read_bytes() for i in range(len(meta["frames"]))]
    if list(map(gui.digest, images)) != meta["hashes"]:
        raise ValueError("evidence changed")
    return meta, images


def run(args, case, root):
    deadline = time.monotonic() + args.wait
    while not (root / "evidence.json").exists() and time.monotonic() < deadline:
        time.sleep(1)
    meta, images = load(root)
    output = root / (args.model + ".json")
    text = question(case, meta["frames"])
    inputs = dict(prompt=gui.digest(text.encode()), hashes=meta["hashes"], model=args.model,
                  effort=args.config.effort)
    if output.exists():
        prior = json.loads(output.read_bytes())
        if any(prior[k] != v for k, v in inputs.items()):
            raise ValueError("checkpoint mismatch")
        return
    start = time.monotonic()
    try:
        answer, usage = providers.predict(args.config, images, text)
    except providers.IncompleteResponse as exc:
        answer, usage = "", exc.usage
    atlas.save(output, dict(**inputs, answer=answer, usage=usage, seconds=time.monotonic()-start))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["prepare", "run"])
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--videos", type=Path)
    parser.add_argument("--uniform", action="store_true", help="use equal-width uniform control")
    parser.add_argument("--extractor", default="target/debug/vts-extract")
    parser.add_argument("--split", choices=["dev", "evaluation", "all"], default="dev")
    parser.add_argument("--model", choices=EFFORT)
    parser.add_argument("--workers", type=int, choices=range(1, 9), default=2)
    parser.add_argument("--wait", type=int, default=0)
    args = parser.parse_args()
    if args.action == "run":
        if not args.model:
            parser.error("run requires --model")
        provider = "anthropic" if args.model.startswith("claude") else "openai"
        args.config = SimpleNamespace(provider=provider, model=args.model, key_env=None,
                                      endpoint=None, max_tokens=2048, effort=EFFORT[args.model])
        providers.validate_endpoint(parser, args.config)
    elif not args.videos:
        parser.error("prepare requires --videos")
    args.work.mkdir(parents=True, exist_ok=True)
    config = args.work / "config.json"
    spec = dict(**gui.settings(), extractor=gui.digest_file(args.extractor), width=768)
    if args.uniform:
        spec["uniform"] = True
    if not config.exists() and args.action == "prepare":
        atlas.save(config, spec)
    if not config.exists() or spec != json.loads(config.read_bytes()):
        parser.error("prepare a fresh directory for this binary and manifest")
    development, evaluation = split(json.loads(gui.MANIFEST.read_bytes()))
    cases = {"dev": development, "evaluation": evaluation, "all": development+evaluation}[args.split]

    def process(case):
        root = args.work / case["id"]
        root.mkdir(exist_ok=True)
        (prepare if args.action == "prepare" else run)(args, case, root)
        print(case["id"], args.action, args.model or "", flush=True)

    with ThreadPoolExecutor(args.workers) as pool:
        for start in range(0, len(cases), args.workers):
            list(pool.map(process, cases[start:start+args.workers]))


if __name__ == "__main__":
    main()

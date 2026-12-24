"""Measure command-window coverage from real demo JPEG selections without inference."""
import argparse
import json
from pathlib import Path
import tempfile

import demo
import paired


def measure(args):
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        demo.generate(root)
        results = {}
        for name, shots in demo.CASES.items():
            results[name] = {}
            for arm in ("bare", "vts"):
                case = root / name / arm
                case.mkdir(parents=True)
                times, images = paired.prepare(args, arm, root / f"{name}.mp4", case)
                start = 0
                missed = []
                for command, duration in shots:
                    end = start + duration
                    if command and not any(start <= t < end for t in times):
                        missed.append(command)
                    start = end
                total = sum(bool(command) for command, _ in shots)
                results[name][arm] = dict(times=times, images=len(images),
                                          exposed=total - len(missed), total=total, missed=missed)
        return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--extractor", default="target/debug/vts-extract")
    parser.add_argument("--frames", type=int, default=3)
    args = parser.parse_args()
    if args.frames < 1:
        parser.error("frames must be positive")
    print(json.dumps(measure(args), indent=2))

"""Measure final filesystem state after a model reads short terminal recordings."""

import argparse
import json
import re
import subprocess
import tempfile
from pathlib import Path

import paired

# All start with a single plain file seed.txt containing "start\n".
SPEC = [
    ([3, 3, 3], ["mkdir logs", "cd logs", "touch today"], ["logs/", "logs/today"], []),
    ([2, 1, 7], ["mkdir draft", "cd draft", "touch note"], ["draft/", "draft/note"], []),
    ([6, 2, 2], ["touch red", "touch blue", "touch green"], ["red", "blue", "green"], []),
    ([1, 2, 6], ["mkdir team", "cp seed.txt team/a", "mv team/a team/b"], ["team/"], ["team/b"]),
    ([4, 4], ["cp seed.txt copy", "mv copy final"], [], ["final"]),
    ([3, 3, 3], ["mkdir out", "cp seed.txt out/x", "cp out/x out/y"], ["out/"], ["out/x", "out/y"]),
    ([5, 1, 4], ["touch one", "mv one two", "mv two three"], ["three"], []),
    ([7], ["cp seed.txt backup"], [], ["backup"]),
]


def cases():
    return [
        {
            "video": f"term-{j}.mp4",
            "commands": commands,
            "durations": durations,
            "empty": empty,
            "copies": copies,
        }
        for j, (durations, commands, empty, copies) in enumerate(SPEC)
    ]


def generate(root):
    for j, case in enumerate(cases()):
        commands = case["commands"]
        durations = case["durations"]
        filename = root / case["video"]
        cmd = ["ffmpeg", "-v", "error", "-y"]
        for duration, command in zip(durations, commands, strict=True):
            fg, bg = ("ffffff", "151c26") if j % 2 == 0 else ("222222", "faf8f5")
            source = (
                f"color=c=0x{bg}:s=960x540:r=12:d={duration},"
                f"drawtext=font=monospace:text='$ {command}':fontsize={46 if j % 3 else 38}:"
                f"fontcolor=0x{fg}:x=40:y=126"
            )
            cmd.extend(["-f", "lavfi", "-i", source])
        subprocess.run(
            cmd
            + [
                "-filter_complex",
                f"concat=n={len(commands)}:v=1:a=0",
                "-c:v",
                "libx264",
                "-preset",
                "veryfast",
                filename,
            ],
            check=True,
        )
    (root / "cases.json").write_text(json.dumps(cases(), indent=2), encoding="utf-8")


def script(lines):
    """Construct shell input only from allowlisted words and literal filenames."""
    if not isinstance(lines, list) or len(lines) > 8:
        return None
    for line in lines:
        if not isinstance(line, str) or len(line) > 256:
            return None
        fields = line.split()
        if not fields or {"mkdir": 2, "touch": 2, "cd": 2, "mv": 3, "cp": 3}.get(fields[0]) != len(
            fields
        ):
            return None
        for word in fields[1:]:
            if not re.fullmatch(r"[a-zA-Z0-9_]+(?:[./][a-zA-Z0-9_]+)*", word):
                return None
    return "\n".join(" ".join(line.split()) for line in lines)


def correct(root, case):
    actual = {}
    for path in root.rglob("*"):
        if path.is_symlink() or not (path.is_dir() or path.is_file()):
            return False
        name = str(path.relative_to(root))
        if path.is_dir():
            actual[name + "/"] = b""
        else:
            actual[name] = path.read_bytes()
    expected = {name: b"" for name in case["empty"]}
    expected.update({name: case.get("seed", b"start\n") for name in ["seed.txt", *case["copies"]]})
    return actual == expected


def run(extractor, lines, case):
    commands = script(lines)
    if commands is None:
        return "refused"
    with tempfile.TemporaryDirectory() as d:
        root = Path(d).resolve()
        (root / "seed.txt").write_bytes(case.get("seed", b"start\n"))
        args = [
            extractor,
            "sandbox",
            "--workspace",
            root,
            "--",
            "/usr/bin/bwrap",
            "--unshare-all",
            "--unshare-user",
            "--disable-userns",
            "--clearenv",
            "--setenv",
            "PATH",
            "/usr/bin",
            "--die-with-parent",
            "--new-session",
            "--ro-bind",
            "/usr",
            "/usr",
            "--symlink",
            "usr/lib",
            "/lib",
            "--symlink",
            "usr/lib64",
            "/lib64",
            "--dev",
            "/dev",
            "--bind",
            root,
            "/work",
            "--chdir",
            "/work",
            "--remount-ro",
            "/",
            "--",
            "/usr/bin/sh",
            "-e",
            "-s",
        ]
        try:
            result = subprocess.run(
                args,
                input=commands.encode(),
                check=False,
                timeout=8,
                capture_output=True,
                env={"PATH": "/usr/bin:/bin", "HOME": str(Path.home())},
            )
        except subprocess.TimeoutExpired:
            return "timeout"
        if result.returncode:
            return "runtime_error"
        return "pass" if correct(root, case) else "wrong_state"


def evaluate(args):
    # Check confinement and the verifier before spending any model calls.
    for case in cases():
        if run(args.extractor, case["commands"], case) != "pass" or (
            run(args.extractor, [], case) != "wrong_state"
        ):
            raise RuntimeError("positive or negative control failed")
    with tempfile.TemporaryDirectory() as directory:
        generate(Path(directory))
        args.manifest = Path(directory) / "cases.json"
        report = paired.run(args)
    passes = {"bare": 0, "vts": 0}
    for pair in report["pairs"]:
        for arm in passes:
            row = pair[arm]
            row["state"] = (
                "provider_error"
                if "error" in row
                else run(args.extractor, row["commands"], cases()[pair["case"]])
            )
            passes[arm] += row["state"] == "pass"
    report["state_passes"] = passes
    args.out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf8")
    print(json.dumps({"trials_per_arm": len(report["pairs"]), "state_passes": passes}))
    return int(any(report["summary"][arm]["failures"] for arm in passes))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--model", required=True)
    parser.add_argument("--endpoint", default="http://127.0.0.1:8080/v1/chat/completions")
    parser.add_argument("--key-env")
    parser.add_argument("--extractor", default="vts-extract")
    parser.set_defaults(frames=3, repeat=1, mode="frames")
    options = parser.parse_args()
    paired.validate_endpoint(parser, options)
    raise SystemExit(evaluate(options))

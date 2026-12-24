"""Generate a tiny silent terminal suite. No commands are executed."""
import json
import subprocess
import sys
from pathlib import Path

CASES = {
    "steady": [("git status", 3), ("git diff", 3)],
    "brief": [("mkdir demo", 2), ("cd demo", 1), ("pwd", 6)],
    "late": [("ls", 6), ("ls -a", 2), ("ls -al", 2)],
    "idle": [("", 5)],
}


def generate(root):
    root.mkdir(parents=True, exist_ok=True)
    manifest = []
    for name, shots in CASES.items():
        video = root / (name + ".mp4")
        args = ["ffmpeg", "-loglevel", "error", "-y"]
        for i, (command, seconds) in enumerate(shots):
            color = ["182030", "385847", "59314b"][i]
            source = f"color=c=0x{color}:s=640x360:r=10:d={seconds}"
            if command:
                source += (f",drawtext=font=monospace:text='$ {command}':"
                           "fontsize=52:fontcolor=white:x=36:y=142")
            args.extend(["-f", "lavfi", "-i", source])
        subprocess.run(args + ["-filter_complex", f"concat=n={len(shots)}:v=1:a=0",
                               "-c:v", "libx264", str(video)], check=True)
        manifest.append({"video": video.name, "commands": [s for s, _ in shots if s]})
    (root / "cases.json").write_text(json.dumps(manifest, indent=2), encoding="utf8")


if __name__ == "__main__":
    generate(Path(sys.argv[1]))

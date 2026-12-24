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


def encode(sources, video, *options):
    # Separate lavfi inputs with concurrent drawtext instances occasionally
    # crash FFmpeg on Linux. Build one graph from the trusted fixtures.
    labels = [f"[v{i}]" for i in range(len(sources))]
    graph = "".join(f"{source}{label};" for source, label in zip(sources, labels))
    graph += "".join(labels) + f"concat=n={len(sources)}:v=1:a=0"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", graph,
                    "-c:v", "libx264", *options, video], check=True, timeout=60)


def generate(root):
    root.mkdir(parents=True, exist_ok=True)
    manifest = []
    for name, shots in CASES.items():
        video = root / (name + ".mp4")
        sources = []
        for i, (command, seconds) in enumerate(shots):
            color = ["182030", "385847", "59314b"][i]
            source = f"color=c=0x{color}:s=640x360:r=10:d={seconds}"
            if command:
                source += (f",drawtext=font=monospace:text='$ {command}':"
                           "fontsize=52:fontcolor=white:x=36:y=142")
            sources.append(source)
        encode(sources, video)
        manifest.append({"video": video.name, "commands": [s for s, _ in shots if s]})
    (root / "cases.json").write_text(json.dumps(manifest, indent=2), encoding="utf8")


if __name__ == "__main__":
    generate(Path(sys.argv[1]))

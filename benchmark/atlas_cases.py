"""Frozen 200-clip benchmark. The manifest is the input, never model output.

An independent agent assigned tiers before inference by counting required
commands. Easy uses 2–3, mid 4–5 and hard 6–8. Removing any one command
must invalidate the workflow or change its final tree. Duration, font,
history and colors do not determine the tier. A family is a single workflow
or a matched pair differing in the source of one file. Category names
describe filename themes. They do not represent different applications.
"""
import hashlib
import json
from pathlib import Path
import re
import subprocess

MANIFEST = Path(__file__).with_name("atlas-manifest.json")
SHA256 = "8f847693645c4e3a9810a6337b790bb41026da1a9156dc8d6c21d23ac17e7a40"

# Background, foreground, title bar.
THEMES = [
    ("142639", "fcfdff", "285878"),
    ("1b2222", "efffec", "265548"),
    ("241d30", "fff6fc", "604563"),
    ("f8f6ef", "26211c", "5d5444"),
    ("eef4fc", "192734", "38506b"),
    ("ffffff", "232323", "393939"),
]


def cases():
    """Load in the frozen evaluation order with a fresh copy for each caller."""
    raw = MANIFEST.read_bytes().replace(b"\r\n", b"\n")
    if hashlib.sha256(raw).hexdigest() != SHA256:
        raise ValueError("atlas manifest changed")
    return json.loads(raw)


def render(case, path):
    """Encode one graph per fixture. Long takes use one frame per second."""
    bg, fg, bar = THEMES[case["theme"]]
    duration = int(case["duration_secs"])
    fps = int(case["fps"])
    size = int(case["size"])
    graph = (f"color=c=0x{bg}:s=960x540:r={fps}:d={duration},"
             f"drawbox=x=0:y=0:w=iw:h=42:color=0x{bar}:t=fill,"
             "drawtext=font=monospace:text='Terminal   ~/work':fontsize=18:"
             "fontcolor=white:x=18:y=10")
    start = 0
    for i, (command, seconds) in enumerate(zip(case["commands"], case["durations"], strict=True)):
        if not re.fullmatch(r"[a-zA-Z0-9_./ ]+", command):
            raise ValueError("invalid fixture text")
        stop = start + int(seconds)
        end = duration if case["history"] else stop
        y = 72 + (54 * i if case["history"] else 0)
        graph += (f",drawtext=font=monospace:text='$ {command}':fontsize={size}:"
                  f"fontcolor=0x{fg}:x=22:y={y}:enable='gte(t,{start})*lt(t,{end})'")
        start = stop
    if start != duration:
        raise ValueError("fixture duration mismatch")
    subprocess.run(["ffmpeg", "-v", "error", "-cpucount", "1", "-n", "-f", "lavfi",
                    "-i", graph, "-c:v", "libx264", "-preset", "ultrafast",
                    "-threads", "1", "-pix_fmt", "yuv420p", path], check=True, timeout=60)

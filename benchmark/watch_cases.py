"""Silent terminal tutorials with independent expected file trees."""
import random
import subprocess

# Directories end with /. The last field contains copies of seed.txt.
FAMILIES = [
    (["mkdir demo", "cd demo", "mkdir in"], ["demo/", "demo/in/"], []),
    (["cp seed.txt demo", "mkdir store", "mv demo store/demo"], ["store/"], ["store/demo"]),
    (["mkdir demo", "touch demo/a", "touch demo/ab"], ["demo/", "demo/a", "demo/ab"], []),
    (["mkdir tmp", "cp seed.txt tmp/id", "mv tmp demo"], ["demo/"], ["demo/id"]),
    (["touch demo", "mv demo demo.old", "cp seed.txt demo"], ["demo.old"], ["demo"]),
    (["mkdir demo", "mkdir demo/src", "touch demo/src/log"], ["demo/", "demo/src/", "demo/src/log"], []),
    (["mkdir out", "cd out", "touch demo"], ["out/", "out/demo"], []),
    (["mkdir demo", "cp seed.txt demo/index", "cp demo/index keep"], ["demo/"], ["demo/index", "keep"]),
    (["touch demo.txt", "touch demo.csv", "mkdir data"], ["demo.txt", "demo.csv", "data/"], []),
    (["mkdir demo", "cp seed.txt demo/x", "mv demo/x demo/y"], ["demo/"], ["demo/y"]),
    (["cp seed.txt demo", "cp demo demo.bak", "touch done"], ["done"], ["demo", "demo.bak"]),
    (["mkdir batch", "mkdir demo", "mv demo batch/demo"], ["batch/", "batch/demo/"], []),
]


def cases(seed):
    rng = random.Random(seed)
    rows = []
    for history in (False, True):
        for i, (commands, empty, copies) in enumerate(FAMILIES):
            rows.append(dict(family=i, history=history, commands=commands, empty=empty,
                             copies=copies, durations=[rng.randint(1, 5) for _ in commands],
                             size=rng.choice([26, 30, 34]), dark=rng.choice([True, False])))
    rng.shuffle(rows)
    return rows


def twins(seed):
    """Each pair differs only in whether the middle step copies bytes or creates an empty file."""
    rng = random.Random(seed)
    rows = []
    for i, label in enumerate("slate wire silk bronze oak elm mist navy".split()):
        durations = [rng.randint(1, 5) for _ in range(3)]
        size = rng.choice([26, 30, 34])
        dest = f"demo/{label}"
        for copy in (True, False):
            middle = f"cp seed.txt {dest}" if copy else f"touch {dest}"
            rows.append(dict(family=i, history=False, durations=durations, size=size, dark=i % 2 == 0,
                             commands=["mkdir demo", middle, "touch demo/done"],
                             empty=["demo/", "demo/done"] + ([] if copy else [dest]),
                             copies=[dest] if copy else []))
    rng.shuffle(rows)
    return rows


def render(case, video):
    """Draw only trusted fixture literals. Never pass provider output to FFmpeg."""
    bg, fg = ("172334", "ffffff") if case["dark"] else ("f5f4ef", "141c22")
    args = ["ffmpeg", "-v", "error", "-cpucount", "1", "-n"]
    duration = sum(case["durations"])
    source = (f"color=c=0x{bg}:s=960x540:r=10:d={duration},"
              "drawbox=x=0:y=0:w=iw:h=42:color=0x354455:t=fill,"
              "drawtext=font=monospace:text='Terminal   ~/work':fontsize=18:"
              "fontcolor=white:x=18:y=10")
    start = 0
    for i, (command, seconds) in enumerate(zip(case["commands"], case["durations"], strict=True)):
        end = duration if case["history"] else start + seconds
        y = 80 + 54*i if case["history"] else 80
        source += (f",drawtext=font=monospace:text='$ {command}':fontsize={case['size']}:"
                   f"fontcolor=0x{fg}:x=24:y={y}:enable='gte(t,{start})*lt(t,{end})'")
        start += seconds
    subprocess.run(args + ["-f", "lavfi", "-i", source, "-c:v", "libx264",
                           "-preset", "ultrafast", "-threads", "1", video],
                   check=True, timeout=60)

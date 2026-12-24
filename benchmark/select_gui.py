"""Rebuild the GUI-World subset. Python 3.10+, no dependencies."""

import collections, hashlib, json, re, time, urllib.request, concurrent.futures, sys
from pathlib import Path

PIN = "7901fa3f0b9e36afa87d24ff9ecd48037c7fd6a0"
BASE = "https://huggingface.co/datasets/ONE-Lab/GUI-World/resolve/" + PIN + "/"


def fetch(url):
    for attempt in range(5):
        try:
            with urllib.request.urlopen(url, timeout=90) as response:
                return response.read()
        except OSError:
            if attempt == 4:
                raise
            time.sleep(2**attempt)


def source(name, url):
    p = Path(name)
    if not p.exists():
        p.write_bytes(fetch(url))
    return p.read_bytes()


def norm(t):
    return re.sub(r"[^a-z0-9]", "", t.lower())


def records():
    files = json.loads(
        source(
            "files.json",
            "https://huggingface.co/api/datasets/ONE-Lab/GUI-World/revision/"
            + PIN
            + "?blobs=true",
        )
    )
    assert files["sha"] == PIN
    refs = {f["rfilename"]: f["lfs"] for f in files["siblings"] if "lfs" in f}
    for split in ("software", "website", "multi"):
        data = source(
            split + ".jsonl", BASE + "Annotation/benchmark/" + split + ".jsonl"
        )
        for row in map(json.loads, data.splitlines()):
            path = row["video_path"]
            origin = row["old_video_path"]
            if (
                not origin.startswith(("Software/", "Website/", "Daily/"))
                or "youtube" in origin.lower()
            ):
                continue
            k = row["keyframes"]
            if not 3 <= len(k) <= 8:
                continue
            steps = [
                re.sub(r"(?i)^translate:\s*", "", a["sub_goal"].strip()).strip('" ')
                for a in k
            ]
            frames = [a["frame"] for a in k]
            if sorted(set(frames)) != frames or len(set(map(norm, steps))) != len(k):
                continue
            if any(
                len(re.findall("[a-zA-Z]+", s)) < 2 or re.search("[\u4e00-\u9fff]", s)
                for s in steps
            ):
                continue
            app = ", ".join(row["app"])
            if not app or re.search(
                "telegram|discord|mail|linkedin|twitter|tiktok|x.com|teams|16 personalities|steam|cmd|Zoom|photos",
                app,
                re.I,
            ):
                continue
            qa = row["MCQA"]
            answer = re.match(r"\[\[([A-D])\]\]", qa["Correct Answer"])
            if (
                not answer
                or not isinstance(qa["Options"], list)
                or len(qa["Options"]) != 4
            ):
                continue
            choices = [
                re.sub(rf"^(?:{letter}[.)：:]|\[\[?{letter}\]\]?)\s*", "", opt.strip())
                for letter, opt in zip("ABCD", qa["Options"])
            ]
            if len(set(map(norm, choices))) < 4 or not all(choices):
                continue
            marked = ord(answer[1]) - 65
            text = " ".join(
                steps
                + [row["goal"], qa["Question"], choices[marked], row["Description1"]]
            )
            if re.search(
                r"(?i)password|inbox|profile page|credit card|upload|submit payment|sign[ -]?in|log[ -]?in|e-?mail|credential|private|payment|checkout|purchase|phone number|address book|delete|remove account|credit card|\btoken\b|api key|@|\bchat\b|\bcontact[s]?\b|\baccount\b",
                text,
            ):
                continue
            info = refs[path]
            yield dict(
                app=app,
                group=origin.rsplit("/", 1)[0],
                difficulty="easy" if len(k) == 3 else "mid" if len(k) <= 5 else "hard",
                video_path=path,
                sha256=info["sha256"],
                bytes=info["size"],
                steps=steps,
                frames=frames,
                question=qa["Question"],
                choices=choices,
                answer=marked,
            )


def download(row):
    dest = Path("videos") / (row["id"] + ".mp4")
    if dest.exists() and hashlib.sha256(dest.read_bytes()).hexdigest() == row["sha256"]:
        return
    data = fetch(BASE + row["video_path"])
    if len(data) != row["bytes"] or hashlib.sha256(data).hexdigest() != row["sha256"]:
        raise ValueError(row["video_path"])
    tmp = dest.with_suffix(".part")
    tmp.write_bytes(data)
    tmp.replace(dest)
    print(row["id"], flush=True)


if __name__ == "__main__":
    rows = sorted(records(), key=lambda r: (r["bytes"], r["video_path"]))[:200]
    print(
        len(rows),
        sum(r["bytes"] for r in rows),
        collections.Counter(x["difficulty"] for x in rows),
        flush=True,
    )
    assert (
        len(rows)
        == len(set(r["sha256"] for r in rows))
        == len(set(tuple(r["steps"]) for r in rows))
        == 200
    )
    assert sum(r["bytes"] for r in rows) < 2500000000
    rows = [dict(id=f"gui-{i:03}", **r) for i, r in enumerate(rows, 1)]
    Path("manifest.json").write_text(
        json.dumps(rows, ensure_ascii=False, indent=2) + "\n"
    )
    if "--download" in sys.argv:
        Path("videos").mkdir(exist_ok=True)
        with concurrent.futures.ThreadPoolExecutor(8) as pool:
            list(pool.map(download, rows))

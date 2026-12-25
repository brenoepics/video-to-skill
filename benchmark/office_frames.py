"""Fixed-pixel video evidence for LibreOffice transfer. Uses pixels only."""
import argparse
import hashlib
import importlib
import json
import tempfile
import urllib.request
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import cv2
import numpy as np

import atlas

REV = "6ecc530df848f916bf0d195c66823ef8363abb93"
ARCHIVES = {
    "Calc": "42041a5c8a4b3afca64eb4132f1e0a2f804a9a2fa7c5d2d8732ee4f7334de97d",
    "Writer": "d21c1dde1170a9a5fa83d0fb309ab5baef39a34f60140541338cdd4c043ca409",
    "Draw": "5d02ae9e58d73a6bf0bef59bdf96d3b093e948563a3eb581486bf338029859e8",
    "Impress": "2e1d89c6a96c024e7f9692c4236600c9bbb7ee79ef209238586e0ad3fbfedc01",
}
WIDTH, HEIGHT, COUNT = 768, 432, 8
cv2.setNumThreads(1)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def cases():
    records = []
    for app in ARCHIVES:
        tasks = importlib.import_module("office_" + app.lower()).CASES
        if len(tasks) != 55:
            raise ValueError(app)
        for i, (code, expected) in enumerate(tasks.items()):
            records.append(dict(app=app, id=code, expected=expected, split="dev" if i < 5 else "eval"))
    if len({c["id"] for c in records}) != len(records):
        raise ValueError("duplicate video ID")
    return records


def archive(root, app, download):
    file = root / ("LibreOffice " + app + ".zip")
    if download and not file.exists():
        base = "https://huggingface.co/datasets/ServiceNow/VideoCUA/resolve/"
        urllib.request.urlretrieve(base + REV + "/raw_data/LibreOffice%20" + app + ".zip", file)
    if digest(file.read_bytes()) != ARCHIVES[app]:
        raise ValueError("archive mismatch")
    return file


def scan(path):
    cap = cv2.VideoCapture(str(path), cv2.CAP_FFMPEG, [cv2.CAP_PROP_N_THREADS, 1])
    fps = cap.get(cv2.CAP_PROP_FPS)
    frames, indexes = [], []
    i = 0
    while cap.grab():
        if i % max(1, round(fps / 8)) == 0:
            ok, frame = cap.retrieve()
            if not ok:
                raise ValueError("decode failed")
            frames.append(cv2.cvtColor(cv2.resize(frame, (384, 216)), cv2.COLOR_BGR2GRAY))
            indexes.append(i)
        i += 1
    cap.release()
    if i < COUNT or not fps:
        raise ValueError("short or invalid video")
    return indexes, frames, i, fps


def focus(delta):
    # Square root counts suppress large repaint events. Pool nearby motion
    # so that a pointer, its hover highlight and a menu label stay together.
    mask = (delta > 24).astype(np.float32)
    density = cv2.boxFilter(mask, -1, (17, 11), normalize=False, borderType=cv2.BORDER_CONSTANT)
    y, x = np.unravel_index(density.argmax(), density.shape)
    return float(np.sqrt(mask.sum())), int(x), int(y)


def events(indexes, frames, n):
    changes = [focus(cv2.absdiff(a, b)) for a, b in zip(frames, frames[1:])]
    # The transient state just before a menu closes can be more informative
    # than the static screen after it. Pair the final change with its result.
    picks = [(0, None)]
    for part in np.array_split(np.arange(len(changes)), COUNT - 2):
        if not len(part):
            continue
        def score(i):
            mass = changes[i][0]
            return min(mass, 95) + min(25, changes[max(0, i-1)][0]) * .25
        j = max(part, key=score)
        lo = max(0, j-2)
        # Use local motion just before a large panel disappears.
        _, x, y = changes[j]
        if changes[j][0] > 50 and j > lo:
            prior = max(range(lo, j), key=lambda k: min(changes[k][0], 15))
            if 2 < changes[prior][0] < 48:
                _, x, y = changes[prior]
        picks.append((indexes[j], (x, y) if changes[j][0] > 1 else None))
    while len(picks) < COUNT-1:
        picks.append((int(n * len(picks) / COUNT), None))
    return sorted(picks + [(n-1, None)], key=lambda p: p[0])


def render(frame, point):
    h, w = frame.shape[:2]
    if point is not None:
        x = max(0, min(w-WIDTH, round(point[0]*w/384) - WIDTH//2))
        y = max(0, min(h-HEIGHT, round(point[1]*h/216) - HEIGHT//2))
        frame = frame[y:y+HEIGHT, x:x+WIDTH]
    tile = cv2.resize(frame, (WIDTH, HEIGHT), interpolation=cv2.INTER_AREA)
    return cv2.imencode(".jpg", tile, [cv2.IMWRITE_JPEG_QUALITY, 90])[1].tobytes()


def compose(overview, close):
    """Place a bordered view over the less textured lower corner."""
    thumb = cv2.resize(close, (482, 271), interpolation=cv2.INTER_AREA)
    for color in (20, 255):
        thumb = cv2.copyMakeBorder(thumb, 2, 2, 2, 2, cv2.BORDER_CONSTANT, value=(color,)*3)
    h, w = thumb.shape[:2]
    choices = [(WIDTH-w, HEIGHT-h), (0, HEIGHT-h)]

    def texture(p):
        x, y = p
        return np.mean(cv2.Canny(overview[y:y+h, x:x+w], 40, 120))

    x, y = min(choices, key=texture)
    overview[y:y+h, x:x+w] = thumb
    return overview


def single(path, root):
    """A strict one-view comparison. Only the selected timestamp varies."""
    cap = cv2.VideoCapture(str(path), cv2.CAP_FFMPEG, [cv2.CAP_PROP_N_THREADS, 1])
    fps = cap.get(cv2.CAP_PROP_FPS)
    n = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    if n < 2 or not fps:
        raise ValueError("invalid video")
    # Seek can drift by a frame with variable presentation times. Decode
    # linearly and repeat only if the container misreported its length.
    for attempt in range(2):
        actual = 0
        meta = dict(fps=fps, n=n, duration=n/fps, method="last-v1")
        while cap.grab():
            if actual in (n//2, n-1):
                ok, frame = cap.retrieve()
                if not ok:
                    raise ValueError("missing frame")
                raw = render(frame, None)
                arm = "uniform" if actual == n//2 else "vts"
                (root / f"{arm}-0.jpg").write_bytes(raw)
                meta[arm] = [dict(frame=actual, sha256=digest(raw), center=None)]
            actual += 1
        cap.release()
        if actual == n and len(meta) == 6:
            return meta
        n = actual
        if not attempt:
            cap = cv2.VideoCapture(str(path), cv2.CAP_FFMPEG, [cv2.CAP_PROP_N_THREADS, 1])
    raise ValueError("unstable frame count")


def extract(path, root):
    indexes, frames, n, fps = scan(path)
    methods = {"uniform": [(int(n * (i+.5)/COUNT), None) for i in range(COUNT)],
               "vts": events(indexes, frames, n)}
    wanted = {}
    meta = dict(duration=n/fps, fps=fps, n=n)
    for arm, picks in methods.items():
        meta[arm] = []
        for i, (t, point) in enumerate(picks):
            row = dict(frame=int(t), center=point)
            meta[arm].append(row)
            wanted.setdefault(t, []).append((root / f"{arm}-{i}.jpg", point, row))
    cap = cv2.VideoCapture(str(path), cv2.CAP_FFMPEG, [cv2.CAP_PROP_N_THREADS, 1])
    for t in range(n):
        if not cap.grab():
            raise ValueError("incomplete second decode")
        if t in wanted:
            ok, frame = cap.retrieve()
            if not ok:
                raise ValueError("missing sample")
            for dest, point, row in wanted[t]:
                raw = render(frame, point)
                dest.write_bytes(raw)
                row["sha256"] = digest(raw)
    cap.release()
    for i, row in enumerate(meta["vts"]):
        if row["center"] is None:
            continue
        dest = root / f"vts-{i}.jpg"
        overview = cv2.imread(str(root / f"uniform-{i}.jpg"))
        combined = compose(overview, cv2.imread(str(dest)))
        raw = cv2.imencode(".jpg", combined, [cv2.IMWRITE_JPEG_QUALITY, 90])[1].tobytes()
        dest.write_bytes(raw)
        row["sha256"] = digest(raw)
    meta["method"] = "focus-v1"
    return meta


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--archives", type=Path)
    source.add_argument("--video", type=Path, help="process one local file without downloading data")
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--download", action="store_true")
    parser.add_argument("--workers", type=int, default=2)
    parser.add_argument("--single", action="store_true", help="compare final frame and midpoint")
    args = parser.parse_args()
    build = single if args.single else extract
    if args.video:
        if not args.video.is_file() or args.download:
            parser.error("provide one local video without --download")
        args.work.mkdir(parents=True, exist_ok=False)
        with args.video.open("rb") as stream:
            key = hashlib.file_digest(stream, "sha256").hexdigest()
        atlas.save(args.work / "evidence.json", dict(source=key, **build(args.video, args.work)))
        return
    args.archives.mkdir(exist_ok=True, parents=True)
    files = {app: archive(args.archives, app, args.download) for app in ARCHIVES}
    def prepare(case):
        code = case["id"]
        root = args.work / str(code)
        root.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(files[case["app"]]) as z:
            name = f"{code}/video/video.mp4"
            if name not in z.namelist():
                name = f"{code}/video/video.webm"
            data = z.read(name)
        key = digest(data)
        out = root / "evidence.json"
        if out.exists():
            evidence = json.loads(out.read_bytes())
            if evidence["source"] != key or evidence.get("method") != ("last-v1" if args.single else "focus-v1"):
                raise ValueError("stale recording")
        else:
            with tempfile.TemporaryDirectory() as scratch:
                path = Path(scratch) / ("screen" + Path(name).suffix)
                path.write_bytes(data)
                atlas.save(out, dict(source=key, **build(path, root)))
        print(code, flush=True)
        return key
    records = [c for c in cases() if c["split"] == "eval" or not args.single]
    with ThreadPoolExecutor(args.workers) as pool:
        if len(set(pool.map(prepare, records))) != len(records):
            raise ValueError("duplicate videos")


if __name__ == "__main__":
    main()

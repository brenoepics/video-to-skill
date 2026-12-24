"""Compare bare and skill-assisted Python programs on fresh CSV workspaces."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import tempfile
import time

from execution import execute
from paired import predict
from transfer_cases import build, matches

ARMS = ("bare", "single", "merged", "routed")


def prompt(case, arm):
    reference = ""
    if arm in ("single", "merged"):
        reference = case[arm]
    elif arm == "routed":
        # The task explicitly names the export version. Never inspect the gold rows.
        pattern = rf"Export {case['group']}\. [^\n]+\n+```python\n.*?\n```"
        hit = re.search(pattern, case["merged"], re.DOTALL)
        if not hit:
            raise ValueError("missing version example")
        reference = hit.group()
    elif arm != "bare":
        raise ValueError(arm)
    if reference:
        reference = "Reference only. Adapt to the requested file and status.\n" + reference + "\n\n"
    return (reference + "Task: " + case["task"] +
            "\nReturn only a complete Python 3 standard library script. "
            "Use relative paths in the current directory. No command line arguments.")


def program(text):
    text = text.strip()
    if "```" in text:
        block = re.search(r"^```(?:python|py)?[ \t]*\n(.*?)\n```[ \t]*$", text, re.DOTALL | re.MULTILINE)
        if not block or text.count("```") != 2:
            raise ValueError("expected one program")
        text = block.group(1)
    if not text.strip():
        raise ValueError("empty program")
    return text


def digest(text):
    return hashlib.sha256(text.encode()).hexdigest()


def trials(args, cases):
    cache = {}
    for i, case in enumerate(cases):
        offset = i % len(ARMS)
        for arm in ARMS[offset:] + ARMS[:offset]:
            query = prompt(case, arm)
            key = digest(query)
            row = dict(case=case["id"], group=case["group"], arm=arm,
                       prompt_sha256=key, reused=key in cache)
            if key not in cache:
                start = time.monotonic()
                try:
                    answer, usage = predict(args, [], query)
                    prediction = dict(response=answer, usage=usage)
                except (OSError, ValueError, KeyError, IndexError, TypeError) as exc:
                    prediction = dict(error=type(exc).__name__)
                cache[key] = dict(prediction, inference_s=time.monotonic() - start)
            row.update(cache[key])
            if "error" in row:
                row["status"] = "provider_error"
            else:
                try:
                    code = program(row["response"])
                except (ValueError, AttributeError):
                    row["status"] = "invalid_response"
                else:
                    start = time.monotonic()
                    row["status"] = execute(args.extractor, code, case["files"],
                                            lambda data: matches(data, case["expected"]))
                    row["execution_s"] = time.monotonic() - start
            yield row


def summary(rows):
    groups = sorted({r["group"] for r in rows})
    return {g: {arm: sum(r["status"] == "pass" and r["arm"] == arm
                         for r in rows if g == "all" or r["group"] == g)
                for arm in ARMS} for g in ["all", *groups]}


def run(args):
    probe = execute(args.extractor, "open('result.csv','w').write('ok')", {},
                    lambda data: data == b"ok")
    if probe != "pass":
        raise RuntimeError("sandbox preflight failed, refusing to run")
    with tempfile.TemporaryDirectory() as directory:
        cases = build(args.extractor, Path(directory))
    rows = []
    report = dict(schema=1, model=args.model, rows=rows, expected_trials=len(cases)*len(ARMS),
                  packages={k: digest(cases[0][k]) for k in ("single", "merged")})
    for row in trials(args, cases):
        rows.append(row)
        report["passes"] = summary(rows)
        args.out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf8")
        print(row["case"], row["arm"], row["status"], flush=True)
    print(json.dumps(report["passes"], indent=2))
    return int(any(r["status"] == "provider_error" for r in rows))


if __name__ == "__main__":
    from paired import validate_endpoint

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--model", required=True)
    parser.add_argument("--endpoint", default="http://127.0.0.1:8080/v1/chat/completions")
    parser.add_argument("--key-env")
    parser.add_argument("--extractor", default="vts-extract")
    options = parser.parse_args()
    validate_endpoint(parser, options)
    raise SystemExit(run(options))

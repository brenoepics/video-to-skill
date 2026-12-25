# Frame selection on screen recordings

[Compare models](https://v2s.dev/benchmark/#coverage) · [Per-recording scores](https://v2s.dev/benchmark/coverage-rows.json) · [Original GUI-World study and license](GUI.md)

## What changed

In the original GUI-World comparison, the largest local changes often came from one short burst. In 120 of 200 recordings, the selected views occupied at most half of eight equal intervals. The new `coverage` command reserves a view in each interval with samples. It favors distinct, stable screens and keeps the beginning and end in view. It also estimates vertical scroll direction from matching screen regions.

The [MDP3 paper](https://arxiv.org/abs/2501.02885) motivates considering redundancy across frames. [Whose Gain Is It?](https://arxiv.org/abs/2612.34834) motivates a control that also gets the improved prompt. Our sampler runs locally and uses no learned encoder. We do not reproduce either paper's reported results.

## Read the comparisons separately

- **Original uniform** reuses the [published run](https://v2s.dev/benchmark/gui.json) with eight interval midpoints, a 1024-pixel width cap, a shorter prompt and provider defaults.
- **Matched uniform** uses the first frame at or after each midpoint, a 768-pixel width cap and the requested midpoint times. The new prompt asks the model to check opening and closing states, trace focus and overlays and distinguish actions from outcomes.
- **VTS coverage** uses the new prompt, same width and eight-image budget, observed frame times and optional scroll estimates. This isolates the evidence pipeline more closely. Actual image content, JPEG encoding, timestamps and hints can differ.

Both new arms cap output at 2,048 tokens. GPT-5.1 uses low reasoning effort, GPT-6 Astra and GPT-6.3 Astra use provider defaults, and Claude Sonnet 5.6 uses high effort. The reasoning change materially increases GPT-5.1 costs. We charge uncached list prices in [atlas.py](atlas.py), including failed attempts. Local compute, pilot experiments and discounts are excluded from the comparison.

The 200 recordings and earlier outcomes were already public. We sorted source directory names by SHA-256. The first six directories supplied 20 development examples. We explored resolution, instructions, answer formats and effort settings on these and froze both recipes before evaluating the other 180 recordings from 29 directories. This split only applies to this round of tuning. The 200-clip totals include development scores. Exact step order and one correct detail are both required. Incomplete answers fail. No applications are operated.

We resample source directories 10,000 times for paired 95% percentile intervals. The pooled estimate keeps every model on a clip together. Intervals describe variation across these sources and exclude uncertainty from prompt selection, model updates and repeated inference. The four models are fixed. Avoid extrapolating to long videos or other models.

## Reproduce

Follow [GUI.md](GUI.md#rerun-from-the-repository-root) through the manifest check. Skip the older preparation and inference commands. With FFmpeg, Python 3.10+ and the built extractor, run from the repository root.

```sh
root=.scratch/gui
curl -fsSL https://v2s.dev/benchmark/gui.json -o "$root/original.json"
python3 benchmark/screen_study.py prepare --work "$root/coverage" --videos "$root/videos" --split all
python3 benchmark/screen_study.py prepare --uniform --work "$root/uniform" --videos "$root/videos" --split all
```

Only the next block sends paid requests. Set `OPENAI_API_KEY` and `ANTHROPIC_API_KEY` in the environment and review the screenshots first. A complete run sends up to 1,600 requests. Use `--split dev` on both calls for a 20-clip pilot. Keep one writer per model and arm. Rerunning with identical inputs reuses completed checkpoints. Start in fresh directories if the binary or data change.

```sh
for model in gpt-5.1 gpt-6-astra gpt-6.3-astra claude-sonnet-5-6; do
  python3 benchmark/screen_study.py run --work "$root/coverage" --model "$model" --split all
  python3 benchmark/screen_study.py run --uniform --work "$root/uniform" --model "$model" --split all
done
```

The offline report requires complete arms. It checks the archived baseline digest, image and prompt hashes, model and effort. It regrades responses and omits free text and screenshots. Hosted results can change between runs.

```sh
python3 benchmark/screen_report.py --coverage "$root/coverage" --uniform "$root/uniform" \
  --original "$root/original.json" --out "$root/coverage.json"
```

## Terminal regression

[Inspect the results](https://v2s.dev/benchmark/#settled) · [Download the scores](https://v2s.dev/benchmark/terminal-settled.json) · [Frozen templates](settled-templates.json)

Five of seven failed settled replays retained a literal example stem in a path. On atlas-137 GPT-5.1 skipped a repeated command after a directory change. On atlas-049 GPT-6.3 Astra omitted creation of the parent directory. These cases remain failures. A useful next check is to validate variable substitutions in every path component on **both** arms before executing on new examples.

**Settled** is a separate selector for brief command changes. We retained the original uniform executions. Each new procedure is checked with both the original input and a changed path and seed. All 800 model and clip pairs can be verified offline on a fresh Linux worker with [the sandbox prerequisites](README.md#verify-execution-on-csv-tasks). Only allowlisted command templates enter the fixture. No API key is needed.

```sh
cargo build --locked
mkdir -p .scratch
python3 benchmark/verify_replay.py --templates benchmark/settled-templates.json \
  --extractor target/debug/vts-extract --out .scratch/replay-verified.json
```

To regenerate predictions, first complete the [original terminal run](README.md#how-to-rerun) for all four models. Recreate the exact recordings with the same renderer and fonts. Local video hashes must agree with the archive. Use one writer and a fresh working directory. The example run allows up to 800 paid requests with a $20 estimated budget. Reservations assume the small Atlas screenshots and uncached list prices. Confirm current pricing before use. A request interrupted after reservation requires manual reconciliation.

```sh
mkdir -p .scratch/terminal-videos
PYTHONPATH=benchmark python3 - <<'PY'
from pathlib import Path
import atlas_cases
for case in atlas_cases.cases():
    atlas_cases.render(case, Path(".scratch/terminal-videos") / (case["id"] + ".mp4"))
PY
replay() {
  python3 benchmark/settled_replay.py --archive .scratch/atlas --work .scratch/settled \
    --videos .scratch/terminal-videos --extractor target/debug/vts-extract "$@"
}
replay prepare
replay run --paid --budget 20 --calls 800
python3 benchmark/verify_replay.py --export .scratch/settled --templates .scratch/templates.json
python3 benchmark/verify_replay.py --templates .scratch/templates.json \
  --extractor target/debug/vts-extract --out .scratch/verified.json
replay report --results .scratch/results.json --verified .scratch/verified.json
```

The published replay also reused a trusted pilot archive for GPT-5.1 with identical prompt, image hashes, model and token cap. Use the same `--probe` directory in both run and report when reproducing that setup. A new run without those checkpoints invokes the provider. Prices in the tables count all responses even when a saved prediction avoided fresh spend. Interpret this as a regression check on the synthetic suite that motivated the selector.

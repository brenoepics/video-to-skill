# Executing an edit from a human screen demonstration

This study asks whether a model can identify a demonstrated operation and transfer it to a different LibreOffice document. The model gets pixels and an application-specific vocabulary. The executor opens a fresh document, makes the selected change and inspects the actual application state through UNO.

This is **bounded operation selection**. The executor supplies the target, content and placement. A demo may have several steps and we grade one operation. We never ask the model to navigate menus, generate code or reproduce every detail. Since the verifier distinguishes operations, a healthy execution usually scores the same as exact operation recognition. This study cannot measure autonomous computer use.

## Recordings

We selected 55 distinct recordings per application from [ServiceNow VideoCUA](https://huggingface.co/datasets/ServiceNow/VideoCUA/tree/6ecc530df848f916bf0d195c66823ef8363abb93/raw_data), an MIT-licensed dataset of human desktop demonstrations ([paper](https://arxiv.org/abs/2603.24440)). We used the instructions for manual curation and translating an edit into a supported operation. The inference path reads only video pixels. It receives no reference instruction, file name, event log, action times, transcript or expected answer.

- Each adapter lists five development recordings first, followed by 50 evaluation recordings. We checked video hashes for duplicates and overlap with our original GUI-World sample. None matched. Different encodes and repeated demonstrators may still overlap. Source videos stay out of Git.
- The 200 evaluation videos cover 162 distinct application and operation combinations. They run from 6 to 51 seconds with a median near 16 seconds. They are short demonstrations, often silent, selected for reproducible edits. They favor common office operations. Some instructions use loose terminology, such as calling a hand-drawn ellipse a circle.
- The task list, prompt and settings were fixed before the main evaluation. Development included close-ups alone, a mix of local and global views, and an inset over a full view. We chose the inset variant on development. The separate single-image comparison is exploratory and uses the same evaluation videos.
- Each pair uses the same model, instructions, output cap, effort setting, image count, dimensions and encoder quality. Arm order alternates by video. Concurrent requests can finish in either order. Invalid replies and truncated outputs count as failures. We never retry a wrong answer.

## Why focus on a small part of the screen?

A menu label can be a few pixels high after resizing a desktop. [T2T](https://arxiv.org/abs/2611.18715) and [SeeAction](https://arxiv.org/abs/2503.12873) motivate looking for local changes. [ShowUI-Aloha](https://arxiv.org/abs/2601.07181) uses action-region context. We estimate the location from the video, without logged pointer coordinates. [GUIDE](https://arxiv.org/abs/2603.26266) separates planning from grounding. [Work2Skill](https://arxiv.org/abs/2610.12984) highlights evidence that video alone can miss. [Screen2Bench](https://arxiv.org/abs/2611.39246) motivates testing deliberate wrong operations. These are design influences. Each paper uses its own task and scoring protocol.

**Eight images.** Uniform gives the model a 768 × 432 view at each of eight interval midpoints. VTS preserves opening and closing views. In each of six interior slots, it scores changes on grayscale thumbnails around eight times a second. It caps large repaints and finds the densest local change. A large menu disappearance can trigger a look back at the preceding motion. The selected native-resolution detail from just before a change is reduced to 482 × 271 pixels, bordered and overlaid on the less textured lower corner of the corresponding uniform view. An inset and its background can come from different times. When activity is negligible the slot uses an unmodified event view. This compares evidence pipelines under an equal **delivered pixel** budget. VTS inspects more source frames, spends local compute and can obscure important content.

**One image.** Compare the last decodable frame to the midpoint. Both views have identical resolution with no inset. This tests a simple timing heuristic for a small budget. A closed dialog may hide the very setting we need. Report it separately.

## Reproduce

Use Python 3.11+, OpenCV and NumPy for extraction. The execution step uses Debian's system Python with python3-uno, LibreOffice Calc, Draw, Impress, Writer, Xvfb and xauth. We used LibreOffice 25.2.3.2. The commands below start in the repository root. Use a disposable environment. Keep the media, checkpoints and API credentials private.

To review a local recording without sending data to a provider, use a new output folder.

```sh
python3 -m pip install opencv-python-headless==5.1.0.95 numpy==2.3.5
python3 benchmark/office_frames.py --video tutorial.mp4 --work .scratch/focus
```

The output contains eight VTS JPEGs, eight uniform JPEGs and a JSON index. To prepare the benchmark, download four pinned archives. SHA-256 verification precedes extraction. Use a fresh work directory for any method, binary or prompt change.

```sh
base=.scratch/office
work="$base/eight"
mkdir -p "$work"
python3 benchmark/office_frames.py --archives "$base" --download --work "$work"
```

Only the following loop is billable. Review the selected screenshots before sending. Set OPENAI_API_KEY and ANTHROPIC_API_KEY in the environment. Each model makes 400 calls for evaluation. Use `--split dev` for 40 development requests per model. Run one writer per model and work directory. Completed requests are checked against their prompt and evidence hashes and reused.

```sh
for model in gpt-5.1 gpt-6-astra gpt-6.3-astra claude-sonnet-5-6; do
  python3 benchmark/office_predict.py --work "$work" --split eval --paid "$model" || exit 1
done
```

Export offline and execute with no provider credentials. Use the system Python for UNO. Run `--controls` to check the initial state and every operation against every checker. Unexpected application failures stop scoring. A disconnected session can restart for the same frozen prediction. For unstable desktop environments use `--headless` with the same document engine. For large runs, split the input JSON array into smaller batches and concatenate the output arrays. The report rejects missing or duplicated pairs.

```sh
python3 benchmark/office_predict.py --work "$work" --split eval --export "$work/choices.json"
env -u OPENAI_API_KEY -u ANTHROPIC_API_KEY xvfb-run -a /usr/bin/python3 benchmark/office_execute.py \
  --controls --input "$work/choices.json" --out "$work/attempts.json"
python3 benchmark/office_report.py --input "$work/attempts.json" --out "$work/results.json"
```

For the single-image comparison, set `work="$base/one"` and prepare with `--single` in a separate directory. Repeat the evaluation, export, and execution steps for another 1,600 paid requests. Keep reports separate.

## Scoring

We calculate paired wins and losses and resample application and operation groups 10,000 times. All four models on a recording stay together for the pooled comparison. We also compute a two-sided sign-flip test per group of paired differences. Intervals and tests are descriptive, without adjustments for multiple comparisons. Independent creators are unknown. Prices in [atlas.py](atlas.py) estimate uncached input and output token charges including unsuccessful predictions. They exclude local compute and exploratory runs. Latency measures the API call.

## Results on the 200 held-out recordings

Each number counts successful native edits out of 200. The single-image follow-up used the same recordings after we saw partial eight-image results.

| Model | Uniform × 8 | VTS × 8 | Midpoint | Last frame |
| --- | ---: | ---: | ---: | ---: |
| GPT-5.1 | 175 | 183 | 90 | 97 |
| GPT-6 Astra | 194 | 194 | 127 | 155 |
| GPT-6.3 Astra | 192 | 194 | 141 | 166 |
| Claude Sonnet 5.6 | 194 | 193 | 145 | 162 |
| All model and recording pairs | 755 | 764 | 503 | 580 |

Eight images yielded 17 paired wins and 8 losses (+1.13 percentage points, 95% interval −0.13 to +2.49). Estimated inference costs were $15.04 for uniform and $15.05 for VTS. The data give little reason to change the default.

With one image, the final view beat the midpoint on all four point estimates (190 wins, 113 losses, +9.63 points, interval +2.20 to +17.23). The per-model intervals for GPT-5.1 and Claude include zero. Estimated costs were $5.00 for the midpoint and $4.84 for the last frame. Impress accounted for 48 of the 77 additional passes. Calc lost three. This exploratory result needs confirmation on new recordings. The timing comparison alone cannot establish that local crops help.

We used Xvfb for Calc, Writer and Draw and the headless renderer for Impress. A sequential decode corrected one midpoint seek on recording 56528. Replacing all four affected requests left the scores unchanged. On recording 67424, inconsistent UNO size readbacks prompted a verifier fix and replay of all 16 frozen predictions across both budgets. That restored two midpoint passes.

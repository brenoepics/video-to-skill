# Does video-to-skill help the same model?

This standalone Python 3.10+ runner needs no pip packages. It sends independent Chat Completions requests to one model, alternates arm order by case and repetition, and writes a JSON checkpoint after each pair. It never runs model output or installs a skill.

Use a trusted manifest and a fresh output path. The chosen endpoint receives the task and skill text or JPEGs. Results include model predictions which can reproduce sensitive content. Keep private runs outside version control. The examples assume a local OpenAI-compatible endpoint on port 8080 with a model named `local`. For a hosted service supply `--endpoint https://…/v1/chat/completions --key-env OPENAI_API_KEY` and change the model. Each pair makes two potentially billable calls. The model must accept text content parts, temperature zero and max_tokens 256. Frame mode also requires JPEG data URLs.

## 1. Transfer from a compiled skill

Run from the repo root. The example compiles a checked-in, human-authored evaluation procedure, then changes the requested Docker tag from `app` to `cedar`. Docker is unnecessary.

```sh
cargo build --locked
mkdir -p .scratch
cp benchmark/transfer.json .scratch/
target/debug/vts-extract compile --bundle .scratch \
  --ir crates/extractor/eval/term-docker-build/procedure.json \
  --out .scratch/term-docker-build
python3 benchmark/paired.py .scratch/transfer.json --mode skill \
  --model local --repeat 2 --out .scratch/transfer-results.json
```

Replace [transfer.json](transfer.json) with a list of your own task, skill and commands records. Paths resolve relative to the manifest. Freeze each generated package before choosing unseen values. Both arms see the same task. Only VTS gets SKILL.md followed by sibling steps/*.md in filename order. Gold commands stay in the scorer. This measures forced use and literal plan quality. Automatic skill discovery, generation cost, tools and execution success remain separate questions. See the [research plan](../docs/research.md) for independent outcome checks.

## 2. Isolate frame selection

With FFmpeg and ffprobe on PATH (demo generation needs drawtext, a monospace font and libx264), run

```sh
python3 benchmark/demo.py .scratch/demo
python3 benchmark/paired.py .scratch/demo/cases.json --model local \
  --extractor target/debug/vts-extract --frames 3 --repeat 2 \
  --out .scratch/frame-results.json
python3 -m unittest discover -s benchmark
```

Each case looks like `{"video":"clip.mp4","commands":["git status","git diff"]}`. Use silent terminal recordings. Include idle screens with an empty list. The demo has four small synthetic clips with strong background changes, including a short intermediate command. It is a smoke test.

* Bare uses the midpoint of each equal time bin. VTS runs fresh extraction and selects timestamp-sorted, distinct keyframe instants including interior frames. If over budget it uses the midpoint index of each equal bin in that list. Both use the same maximum image count, 1024px width limit, JPEG quality and prompt. VTS can use fewer images. Inspect actual counts and provider usage.
* This isolates visual selection. Neither arm sees speech, OCR text or native video. Direct video APIs may process audio or adaptively inspect more frames. These scores cannot rank those products.
* Preparation includes subprocess startup and fresh bundle cleanup. Separate FFmpeg seeks in the baseline and optional extractor stages affect timing. Use release builds, a quiet machine and a fixed toolchain for performance claims.

### Check command exposure before inference

Run `python3 benchmark/exposure.py --extractor target/debug/vts-extract --frames 3`.
It regenerates the demo, loads the actual selected JPEGs and prints JSON.
A command is exposed if any selected timestamp falls in its known
half-open display interval. This measures opportunity to see the command.
It cannot tell whether the JPEG is legible or the model read it correctly.

On Linux with FFmpeg 7.1.5 and a three-image cap, the four synthetic clips yielded

| Clip | Uniform | VTS at 1eeb518 | VTS with extra evidence | New VTS seconds |
| --- | ---: | ---: | ---: | --- |
| steady | 2/2 | 2/2 | 2/2 | 0, 3 |
| brief | 2/3 | 2/3 | 3/3 | 0, 2, 3 |
| late | 2/3 | 1/3 | 3/3 | 0, 6, 8 |
| idle (images used) | 3 | 1 | 1 | 0 |

For clips within one subdivision interval (15 seconds by default) with
fewer than three primary frames, VTS checks local contrast changes in
existing thumbnails. A supplemental image may precede the settled frame
in its shot. Sort by timestamp before presenting evidence. Extra images
can increase export and OCR work. Very small edits, events between sample
ticks and edits during scrolling can still be missed. The demo motivated
the heuristic, so rerun on independent recordings before generalizing.

## Read the report

Ordered F1 equals twice the longest common subsequence length divided by the total number of gold and predicted commands. Blank lines and outer whitespace on predictions are ignored. Case, punctuation, extra prose, duplicates and ordering matter. Two empty lists score one. Only an explicit `NONE` means abstention. Exact requires list equality. Equivalent shell spellings may score differently.

Per-arm quality averages count failed attempts as zero. Timing and frame means use successful rows. Paired delta is mean VTS minus bare ordered F1 on complete pairs only. Inspect wins, ties, losses, errors and completion counts together. Any arm failure exits nonzero. Rows carry zero-based case and repetition, input digest, timing in seconds, predictions and provider usage when returned. Save the manifest, git revision, model revision, endpoint settings and hardware with each run. Repetitions of one clip are correlated. For claims across tutorials, average repeats within each tutorial and bootstrap whole tutorials.

See also the [PR review and export measurements](../docs/pr-review.md) and [comparison of alternatives](../docs/competition.md).

## Repeat the eight-task pilot

The [pilot manifest](suite.json) changes arguments in eight public terminal recipes. These are familiar commands and hand-authored reference procedures. Results describe one model's use of those examples. They do not estimate the accuracy of a complete video-to-agent workflow.

```sh
mkdir -p .scratch/study
cp benchmark/suite.json .scratch/study/
for ir in crates/extractor/eval/term-*/procedure.json; do
  name=$(basename "$(dirname "$ir")")
  target/debug/vts-extract compile --bundle .scratch/study --ir "$ir" \
    --out ".scratch/study/$name" || exit 1
done
python3 benchmark/paired.py .scratch/study/suite.json --mode skill \
  --model local --out .scratch/study/results.json
```

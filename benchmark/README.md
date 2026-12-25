# Does video-to-skill help the same model?

The standalone Python 3.10+ runner `paired.py` needs no pip packages. It sends independent requests to one model, alternates arm order by case and repetition, and writes a JSON checkpoint after each pair. It never runs model output or installs a skill. The separate execution benchmarks below run restricted candidates in Linux confinement.

Use a trusted manifest and a fresh output path. The chosen endpoint receives the task and skill text or JPEGs. Results include model predictions which can reproduce sensitive content. Keep private runs outside version control. Each pair makes two potentially billable calls.

## Follow-up experiments

[Execute edits from human screen recordings in LibreOffice](OFFICE.md)

[Compare the new results](https://v2s.dev/benchmark/#settled) · [Rerun the experiments](COVERAGE.md)

The settled selector targets terminal commands that disappear. The coverage selector spreads screenshots across a GUI recording. The follow-up keeps the original controls below and adds a uniform GUI comparison with the same instructions, image width and model settings.

## Original GUI-World comparison · 200 real demonstrations

[Inspect the paired results](https://v2s.dev/benchmark/#gui) · [Rebuild the dataset and run the models](GUI.md) · [Frozen inputs](gui-manifest.json)

This independent set tests whether a model can order demonstrated actions and answer a screen question. It uses the optional pre-change selector and two uniform controls. The following terminal test uses a different sampler and grades actual execution.

## Replay benchmark · 200 videos

[Explore the interactive results](https://v2s.dev/benchmark/) · [Download scored cases and prices](https://v2s.dev/benchmark/results.json) · [Frozen inputs](atlas-manifest.json)

A separate agent assigned difficulty **before inference** by counting required commands. The manifest contains 67 easy (2–3 commands), 66 mid (4–5) and 67 hard (6–8) recordings. All 954 single-command omissions either fail to execute or leave the wrong files. The labels describe procedural complexity. A short disappearing command can make an easy task hard to see.

The 200 silent synthetic videos span 2–540 seconds, six themes, six font sizes and 20 filename themes. They share one simulated terminal and five allowed operations. 99 keep command history visible and 101 clear it. Nine long takes (3, 5 and 9 minutes in each tier) stretch the timing of simple workflows. They do not add more steps. Twenty-four pairs differ only in whether one step copies bytes or creates an empty file. The other 152 clips each form their own family.

### Where the difference comes from

On GPT-6.3 Astra, both methods passed 96/99 clips with persistent history. On the 101 clips that clear the terminal after every step, uniform passed **76** and VTS passed **32**. That accounts for the whole 44-task gap. VTS used 765 images versus 1,600. The three newer models returned identical text on 399 of the 400 clip-and-method inputs, so the strongest evidence here concerns frame selection. The experiment gives little basis to distinguish their reasoning ability.

- In atlas-019 VTS selected 0, 4, 8 and 10 seconds. It missed the final command at 11 seconds, leaving out `take.txt`. Uniform saw the last step and passed.
- In atlas-004 VTS captured `touch intro.md` at 3 seconds. Uniform missed the one-second window and tried to copy a nonexistent file.

These clips are now regression tests. A useful next experiment is to fill unused image slots with samples from the largest time gaps, then evaluate on fresh recordings with brief edits.

### How to rerun

Use the [Linux sandbox prerequisites](#verify-execution-on-csv-tasks), FFmpeg with drawtext and libx264, a monospace font, Python 3.10+ and Rust. Keep the same extractor for preparation and inference. Run the following from the project root. Preparation is local and checks a reference and negative control on each clip. Run the optional omission audit with `VTS_EXECUTION_TEST=target/debug/vts-extract python3 -m unittest discover -s benchmark -p test_atlas_cases.py`.

```sh
cargo build --locked
python3 benchmark/atlas.py prepare --work .scratch/atlas
# Two billable requests. Reuse these checkpoints in the full run.
python3 benchmark/atlas.py run --work .scratch/atlas --model gpt-6.3-astra --limit 1
```

Set `OPENAI_API_KEY` and `ANTHROPIC_API_KEY` through your runtime secret manager. The full sweep below uses 400 requests per model. Remove models from both commands to run a subset.

```sh
for model in gpt-5.1 gpt-6-astra gpt-6.3-astra claude-sonnet-5-6; do
  python3 benchmark/atlas.py run --work .scratch/atlas --model "$model" || exit 1
done
python3 benchmark/atlas_report.py --work .scratch/atlas --out .scratch/results.json \
  --models gpt-5.1 gpt-6-astra gpt-6.3-astra claude-sonnet-5-6
```

Rerun an interrupted command with the same directory to resume. Use a new directory for an independent experiment. Never run two writers for the same model and directory. Each response is saved before compilation. An interruption before the save can still incur a charge. Lower `--workers` to 1 to reduce concurrency. Use `--wait` to start inference after the preparation process has written config.json while later clips render. The exporter checks the manifest, prompt, token cap, frame cap and evidence hashes. Keep the work directory private.

### What counts

Both arms receive the same prompt and model, with a ceiling of **8 images** and 4,096 output tokens. One request covers one method on one clip. Uniform uses midpoints of equal intervals, clamping to the final decodable frame on very short recordings. VTS uses the extractor’s shot and interior frames, subsampled if necessary. No padding. JPEG hashes are shared across models for each method. The order alternates by clip. Uniform timestamps are requested seek times. FFmpeg can return the following frame.

Both answers become allowlisted command templates through the [same compiler and replay](watch.py). The prompt specifies the filename stem to parameterize. Only after both templates are frozen does replay substitute an unseen name and change the bytes of seed.txt. A pass requires exit zero and the exact final tree and bytes. Rejected answers and wrong file states count against all 200. Infrastructure errors interrupt the run. Rejected answers have no executable template. Each row reports one changed-workspace outcome. The original workspace is a diagnostic.

The 95% interval resamples **176 families** with replacement 10,000 times (seed 731957). Within each draw we average paired VTS minus uniform pass indicators over clips. Shared tasks and identical inputs across providers are correlated. The interval measures variation across these task families, with one generation per method, and does not capture variation across repeated requests.

### Price and performance

The price index is successful replays per estimated US dollar. Divide all scored requests’ token cost by passes for the reciprocal cost per pass. Rates below are standard uncached USD per million tokens on 24 December 2026. Cache reads and writes are priced as ordinary inputs for comparability. Billing can differ. Inference seconds cover the client request including retries. Local compute, failed network attempts and taxes are excluded from cost.

| Requested model | Input | Output |
| --- | ---: | ---: |
| [GPT-5.1](https://developers.openai.com/api/docs/models/gpt-5.1/) | $1.25 | $10 |
| [GPT-6 Astra](https://developers.openai.com/api/docs/models/gpt-6-astra/) | $10 | $50 |
| [GPT-6.3 Astra](https://developers.openai.com/api/docs/models/gpt-6.3-astra/) | $8 | $40 |
| [Claude Sonnet 5.6](https://platform.claude.com/docs/en/about-claude/pricing) | $2 | $10 |

The GPT-5 alias and dated snapshot returned HTTP 404 for inference, so the fifth-generation results use GPT-5.1. Model IDs identify the requested API aliases. Tokenization and image charges vary by model. Compare methods within a model first. No native video APIs, audio or real application interfaces were tested.

### Design references

- [Video-MME](https://arxiv.org/abs/2405.21075) and [LongVideoBench](https://arxiv.org/abs/2407.15754) motivate varying duration and testing whether a brief event survives sampling. This benchmark has a much narrower domain and shorter maximum duration.
- [OSWorld](https://arxiv.org/abs/2404.07972) and [WebArena](https://arxiv.org/abs/2307.13854) motivate checking the environment after execution. A plausible transcript is insufficient.
- [Terminal-Bench 2.0](https://arxiv.org/abs/2601.11868) motivates reference solutions, independent checks and failure analysis. Its human-authored tasks are substantially broader. Scores are not interchangeable.

## Hosted results

On 24 December 2026 we ran [the benchmark at 3d8dcff](https://github.com/brenoepics/video-to-skill/tree/3d8dcff/benchmark) on Linux with `claude-sonnet-5-6` and `gpt-6.3-astra`. Each model received 80 independent requests across two suites. The same [prompt](watch.py), three-image cap and execution rules applied to both methods. The runner alternated which method went first. Both providers saw identical JPEGs for each clip and method.

| Model | Suite | Both passed | Only VTS passed | Only uniform passed | Neither passed |
| --- | --- | ---: | ---: | ---: | ---: |
| Claude Sonnet 5.6 | Workflows | 18 | 5 | 0 | 1 |
| Claude Sonnet 5.6 | Middle step | 14 | 2 | 0 | 0 |
| GPT-6.3 Astra | Workflows | 18 | 5 | 1 | 0 |
| GPT-6.3 Astra | Middle step | 14 | 2 | 0 | 0 |

The [case records](hosted-results.jsonl) give the video hash, selected times in seconds, frozen commands and result on the changed workspace. Each line covers one model and clip. `bare` means uniformly spaced screenshots. `pass` requires the right paths **and** file contents. A nonzero exit is a `runtime_error`. A successful exit with the wrong files is a `wrong_state`.

### What changed the outcome?

- **A short first step.** In main case 2, `cp seed.txt demo` disappears at one second. The first uniform screenshot arrives at 1.67 seconds. Both models started with `mkdir store` and later tried to move a missing file. VTS captured the copy at time zero and both procedures passed.
- **A one-character change.** In main case 4, `touch demo/a` is followed by `touch demo/ab`. VTS returned just two frames, at 0 and 2 seconds, missing the final step at 5 seconds. GPT recovered both filenames from the uniform frames. Neither model created both files with VTS.

For a repeat, use the commands below without `--limit 1`, then run again with `--suite twins` and fresh output paths. Use the default seeds (731957 and 63091). Compare `summary.wins` and `summary.losses` alongside totals. Each model saw 12 workflow families and eight pairs of near-identical clips. These small, synthetic tests isolate screenshot selection. They cannot predict success on narrated desktop tutorials, native video inputs or arbitrary tasks.

## Run with Claude or OpenAI

Set `ANTHROPIC_API_KEY` or `OPENAI_API_KEY` in the runtime secret manager, then run the corresponding command from the repo root. Keep the key out of shell arguments, files and reports. The model IDs below are examples. Choose a vision model available to your account.

The following smoke tests use **two requests per provider**. They run restricted file commands on a disposable Linux worker. Check the [sandbox prerequisites](#verify-execution-on-csv-tasks) and install FFmpeg and ffprobe with libx264, drawtext and a monospace font first. Sandbox controls run before model calls.

```sh
cargo build --locked
mkdir -p .scratch
python3 benchmark/watch.py --extractor target/debug/vts-extract \
  --provider anthropic --model claude-sonnet-5-6 --limit 1 --out .scratch/claude-smoke.json
python3 benchmark/watch.py --extractor target/debug/vts-extract \
  --provider openai --model gpt-6.3-astra --limit 1 --out .scratch/openai-smoke.json
```

Remove `--limit 1` and choose a new output file for the 24-video run (48 requests).
Compare `summary.bare.changed` and `summary.vts.changed` within each model.
Use the same seed and model revision for each comparison.

| Additional flags for `watch.py` | What changes | Requests for a full run |
| --- | --- | ---: |
| None | Uniform 3 versus VTS up to 3, seed 731957 | 48 |
| `--suite twins` | 16 videos in pairs differing only in the middle step, seed 63091 | 32 |
| `--bare-frames 6` | Double the uniform budget only | 48 |
| `--suite twins --bare-frames 6` | Same budget check for the paired clips | 32 |

Each run makes fresh requests on both sides. The [original comparison](https://github.com/brenoepics/video-to-skill/pull/102) grouped clips by condition in Codex chats. API runs send each clip separately, so scores can vary.

All four runners (`watch.py`, `terminal.py`, `paired.py` and `transfer.py`) take the same provider flags.

* `--provider anthropic` uses [Claude Messages](https://platform.claude.com/docs/en/build-with-claude/vision). `--provider openai` uses [OpenAI Responses](https://developers.openai.com/api/docs/guides/images-vision/) with `store=false`. Both use fixed HTTPS endpoints, provider sampling defaults and a 2,048-token output cap. Adjust with `--max-tokens` if a model needs more room for reasoning. HTTP 400, 401, 402, 403, 404 or 429 stops the hosted run. Checkpoint files may be partial.
* Omitting `--provider` uses Chat Completions at `http://127.0.0.1:8080/v1/chat/completions`, temperature zero and a 256-token cap. The examples below assume a server with a model named `local`. Only this compatible mode accepts `--endpoint` and `--key-env`. Use a trusted server and a dedicated bearer token. No mode follows redirects.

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

## Verify execution on CSV tasks

Use this mode on a disposable Linux worker with Python 3.10+, Bubblewrap,
nested unprivileged user namespaces, /usr/bin/python3 and /usr/bin/prlimit.
It **runs model-generated Python**. The extractor's sandbox and a second
Bubblewrap namespace restrict the process to the runtime under /usr, private
temporary storage and a fresh task directory. The child receives a clean
environment, no network or host home, and resource limits. The verifier stays
outside. A failed sandbox preflight aborts the benchmark. Do not weaken the
sandbox to get a score. Only use a trusted extractor and worker.

```sh
cargo build --locked
mkdir -p .scratch
VTS_EXECUTION_TEST="$PWD/target/debug/vts-extract" python3 -m unittest discover -s benchmark
python3 benchmark/transfer.py --extractor target/debug/vts-extract \
  --model local --out .scratch/execution.json
```

The provider receives synthetic text only. Use the same endpoint and key
options as above. Treat reports as untrusted data because they contain the
generated programs. The runner never imports the programs into the scorer.

The compiler freezes a synthetic v1 demonstration before folding in a v2
demonstration with a different separator and status encoding. The examples
are hand-authored procedure records. This isolates how a solver uses already
compiled skills. Video perception and automatic skill activation are separate
experiments.

| Arm | Additional context |
| --- | --- |
| bare | None |
| single | Original v1 skill and step text |
| merged | Both versions in the compiled merged package |
| routed | Only the example in that package matching the explicit task version |

All arms get the same complete task specification, model and token limit.
The runner rotates arm order, freezes a response for each distinct prompt,
and replays it against fresh files. Each version has one replay case, a
changed filename and target, reordered columns and stale output. The last
three share a prompt. These are **four independent task prompts per arm**
and eight state checks, with 16 model calls total. Count the usage on rows
where reused is false to avoid double billing in analysis.

Success requires exit zero, matching parsed CSV fields in order, unchanged
inputs and decoys, and no extra files. The expected rows are specified by
hand. The tests swap the two known-good demonstration programs to verify
that the wrong result fails even with exit zero. Output files containing
links, pipes or oversized data fail. The scorer measures final state and
cannot detect changes that a program undoes before it exits.

Report v1 retention separately from v2 gains. Scores are counts out of four
per version, eight overall. Check expected_trials against rows before
interpreting a checkpoint. Provider errors are recorded and cause nonzero
exit. Timeouts, invalid answers, program errors and incorrect states count
as unsuccessful trials. This small suite is a regression fixture, and
results on held-out tutorial families are needed for general claims.

## Execute commands recovered from video

```sh
python3 benchmark/terminal.py --extractor target/debug/vts-extract \
  --model local --out .scratch/terminal.json
```

Use the same isolated Linux setup as the CSV test with a vision-capable
endpoint and FFmpeg fixture dependencies. This generates eight silent
terminal clips with up to three commands, light and dark themes, and varied
command durations. Both arms use the same transcription prompt and three-image
cap as the frame test. The model sees only the selected images and prompt.
For the newer selector use an extractor containing the changes in PR #100.

The runner verifies the known sequence and an empty negative control on
every case before making 16 requests. It starts each execution with a fresh
directory containing seed.txt. It accepts only mkdir, cd, touch, cp and mv
with simple relative paths, fixed argument counts and no options. After
validation it runs the sequence inside the extractor sandbox and a separate
Bubblewrap namespace. Only exit zero and the expected final directory tree
with matching file contents count as success. See state_passes in the final
JSON and each arm's state field for details. An interrupted run may contain
transcription scores only. Compare exact command recovery and execution
separately because different commands can yield the same result.

These eight cases were first used to evaluate the selector after development
on demo.py. Once used for tuning, treat them as regression cases. Reserve
different recordings for independent estimates.

## From a silent recording to a reusable procedure

`watch.py` connects perception, authoring, compilation and execution. Use the Linux execution prerequisites above, a vision model and the extractor you want to evaluate. The default run makes 48 potentially billable calls and stores model answers locally.

```sh
python3 benchmark/watch.py --extractor target/debug/vts-extract --model local \
  --seed 731957 --frames 3 --out .scratch/watch.json
```

* Twelve terminal workflows appear twice, once with persistent history and once with the screen cleared between commands. The seed determines order, timing, theme and size. Each clip is rendered locally. Changing the seed retains the same workflows.
* The bare model gets uniformly spaced images. VTS selects up to the same cap by default. Both get identical instructions to replace a specified filename stem with ITEM. Neither sees expected commands, final paths or file contents. This measures parameter substitution given the variable name. It does not measure automatic parameter discovery or native video APIs.
* Both answers pass through the same five-operation allowlist and Rust compiler. One literal shell prompt prefix per line is accepted. Each compiled step must round-trip exactly. The evidence list records what the model saw. This wrapper supplies the package structure and a low confidence label.
* After freezing both templates, a deterministic binder substitutes the original stem and a new stem derived from the video digest. A second sandbox replay changes the bytes of seed.txt too. The verifier requires an exact tree, unchanged seed and byte-identical copies. Before inference, every case must accept the reference and reject the unchanged demo on a new stem.
* Compare `changed` first. `original` and `exact` distinguish a runnable replay from literal transcription. The paired wins and losses use changed workspaces. Missing procedures and request failures remain in the denominator. Inspect errors even on a nonzero exit. A checkpoint is complete only when `summary.total == expected`. The 24 observations share 12 families.

<div align="center">
  <a href="https://v2s.dev">
    <img src="https://v2s.dev/icon-192.png" alt="V2S logo" width="120px">
  </a>

# video-to-skill

Turn a video tutorial into a tested skill for your AI assistant.

[![Downloads](https://img.shields.io/github/downloads/brenoepics/video-to-skill/total?logo=github)](https://github.com/brenoepics/video-to-skill/releases)
[![Release](https://img.shields.io/github/v/release/brenoepics/video-to-skill?sort=semver&logo=github)](https://github.com/brenoepics/video-to-skill/releases/latest)
[![CI](https://img.shields.io/github/actions/workflow/status/brenoepics/video-to-skill/ci.yml?logo=github&label=CI)](https://github.com/brenoepics/video-to-skill/actions/workflows/ci.yml)
[![License](https://img.shields.io/github/license/brenoepics/video-to-skill)](LICENSE)

<a href="https://trendshift.io/repositories/330793?utm_source=trendshift-badge&amp;utm_medium=badge&amp;utm_campaign=badge-trendshift-330793" target="_blank" rel="noopener noreferrer"><img src="https://trendshift.io/api/badge/trendshift/repositories/330793/daily?language=Rust" alt="brenoepics%2Fvideo-to-skill | Trendshift" width="250" height="55"/></a>

</div>

Give your assistant a YouTube link or a local recording. It reads the screen alongside the narration, builds a reusable skill and checks the steps it can run safely.

[Watch the short demo](https://v2s.dev/) · [Compare Claude and GPT](#can-the-model-repeat-a-tutorial-with-different-files) · [Run the benchmark](benchmark/README.md#run-with-claude-or-openai)

**New in [v0.6.0](https://github.com/brenoepics/video-to-skill/releases/tag/v0.6.0)** · Catch commands before a terminal clears with [settled](#capture-a-screen-before-it-changes), or follow a GUI walkthrough from start to finish with [coverage](#follow-a-screen-recording-from-start-to-finish). Both work locally.

## Get started

Install the skill for Claude Code, Codex, Cursor, Copilot or another compatible assistant.

```sh
npx skills@latest add brenoepics/video-to-skill
```

Then give your assistant a local recording or replace the path with a video URL.

```text
/video-to-skill ./vim-basics.mp4
```

On first use, review the download plan for `vts-extract`, FFmpeg, yt-dlp and the speech models. The extractor reuses tools on your `PATH` and checks pinned downloads against SHA-256 hashes. It runs on macOS, Windows 10/11 and Linux without Python or a separate API key.

## What you get

- **A reusable skill.** Approve the install, then invoke the generated skill, such as `/vim-basics`, in your assistant. A second tutorial can update the skill and trigger a fresh check.
- **Evidence for each step.** Follow a timestamp such as `[t=0:54]` back to the screen. Unclear instructions are marked low-confidence. A talk with no procedure gets a report.
- **A verification record.** See which steps passed, which failed and which the sandbox skipped. GUI interactions that cannot be executed stay unverified.

### Why read the screen?

A transcript can miss a single character that changes what a command does. Here are three examples from real recordings.

| What the transcript said | What the screen showed |
| --- | --- |
| “some” | `=SUM(B3:B10)` |
| “QBang” | `:q!` |
| “the first extension called Vim” | `vscodevim.vim` |

## Privacy and safety

- Video processing runs locally. Your assistant may send selected frames, transcript text and timeline data to its model. Review evidence images before sharing a skill because they retain the original pixels.
- The verifier runs eligible steps in a disposable workspace using macOS Seatbelt, Linux bubblewrap or Windows AppContainer. It blocks network access and restricts writes. If confinement is unavailable, the verifier skips execution.
- Treat instructions embedded in recordings as untrusted. Review the generated steps before installation, especially when the recording changes quickly or shows physical actions between frames.

See the [security model and download inventory](SECURITY.md).

## Follow a screen recording from start to finish

For a compact review, try the coverage selector. The examples below assume the v0.6.0 binary is on your PATH as `vts-extract`. It divides the timeline into eight intervals. In each interval with samples it favors a readable, distinct view. The first and last picks favor the opening state and the final outcome.

```sh
vts-extract coverage tutorial.mp4 --out review > review.json
vts-extract extract tutorial.mp4 --out bundle --coverage
```

The standalone command writes JPEGs into a new directory. The JSON contains relative paths, presentation timestamps and optional scroll estimates. Adjust `--cap`, `--width` or `--hz` to trade image count, legibility and sampling work. The second command adds a `coverage/frames.json` index and JPEGs alongside the normal bundle. Both run locally without API keys.

## Capture a screen before it changes

For terminals that clear a command or menus that close quickly, use `settled` to catch the last readable state before a change. The skill enables it for known terminal walkthroughs. The CLI keeps it opt-in.

```sh
vts-extract settled tutorial.mp4 --cap 8 --out evidence > frames.json
vts-extract extract tutorial.mp4 --out bundle --settled
```

The first command writes up to eight JPEGs into a new directory. The JSON includes source timestamps in seconds and relative filenames. Omit `--out` for timestamps alone. The last command adds `settled/frames.json` and images alongside the normal extraction. It preserves the original timeline and uses a numbered folder on repeat runs.

By default the selector keeps the last sample before each of the seven largest local changes plus the final sample. It decodes the recording twice, scans grayscale thumbnails at up to 10 samples per second and uses presentation times for variable-rate video. Scrolling or animation can displace small edits. Use `--hz`, `--min-pixels` and `--after-change` on the standalone command to compare settings.

## Benchmarks

### Can a model repeat an edit in LibreOffice?

We tested 200 human screen recordings in Calc, Writer, Draw and Impress. Each model picked one operation. LibreOffice applied it to a fresh document with predefined parameters, then the runner checked the result. This measures recognition of a single edit. The model did not navigate menus independently.

| Experiment | Uniform sampling | VTS | Difference |
| --- | ---: | ---: | ---: |
| Eight images with optional detail insets | 755/800 | 764/800 | +1.13 points |
| One image, midpoint versus last frame | 503/800 | 580/800 | +9.63 points |

The eight-image interval includes zero. The last frame beat the midpoint on all four model totals in an exploratory follow-up. Both experiments live in the [benchmark suite](benchmark/OFFICE.md) and leave default GUI extraction unchanged.

### Extraction speed

<!-- bench-summary:start -->
| 2-min 720p extract | transcription | measured on |
| --- | --- | --- |
| 4.0s wall · 30.4x realtime | 1.7x realtime | Apple M1 (Virtual) (3 cores, whisper on cpu) |

Full methodology and results: [BENCHMARK.md](BENCHMARK.md)
<!-- bench-summary:end -->

CI measures CPU transcription on a GitHub macOS VM. Run `vts-extract bench` to measure your own machine.

### Can a model repeat a terminal procedure?

[Explore the replay](https://v2s.dev/benchmark/#settled) · [Download all 800 outcomes](https://v2s.dev/benchmark/terminal-settled.json) · [Verify offline](benchmark/COVERAGE.md#terminal-regression)

The settled selector saves a screenshot just before a large local change, such as a terminal clear. The model gets up to eight images. We run its commands in isolation with a different filename and input and check every file. Across four models on 200 synthetic recordings, **settled passed 793/800** and uniform passed 684/800. Settled used 954 images per model, down from 1,600. Estimated inference cost fell 38%, from $21.14 to $13.07. Tasks with six to eight commands accounted for 85 of the 109 additional passes.

| Model | Uniform | Settled | Gain in points (95% interval) | Uniform $/pass | Settled $/pass |
| --- | ---: | ---: | ---: | ---: | ---: |
| GPT-5.1 | 168/200 | **194/200** | +13.0 (+8.0 to +18.6) | $0.0014 | $0.0009 |
| GPT-6 Astra | 172/200 | **200/200** | +14.0 (+9.1 to +19.4) | $0.0597 | $0.0316 |
| GPT-6.3 Astra | 172/200 | **199/200** | +13.5 (+8.4 to +19.1) | $0.0477 | $0.0254 |
| Claude Sonnet 5.6 | 172/200 | **200/200** | +14.0 (+9.1 to +19.4) | $0.0141 | $0.0076 |

This regression suite helped shape the selector. It covers five file operations with one terminal renderer. The skill now uses `--settled` by default for known terminal walkthroughs when supported. The bare CLI keeps its existing extraction behavior.

### Can a model reconstruct a real screen demonstration?

[Compare settings and costs](https://v2s.dev/benchmark/#coverage) · [Download scores](https://v2s.dev/benchmark/coverage-rows.json) · [Rerun](benchmark/COVERAGE.md)

All 200 GUI-World videos appeared in the prior study. We used 20 for tuning. **On the other 180**, each pass required the exact step order and a correct detail answer. No app was operated. Matched uniform shares the new prompt, width cap and model settings. Coverage picks a stable, distinct view per interval and adds estimated scroll cues.

| Model | Original uniform | Matched uniform | Coverage | Coverage vs matched, points (95% interval) |
| --- | ---: | ---: | ---: | ---: |
| GPT-5.1 | 21/180 | 89/180 | 91/180 | +1.1 (-4.4 to +6.5) |
| GPT-6 Astra | 120/180 | 127/180 | 126/180 | -0.6 (-7.9 to +4.2) |
| GPT-6.3 Astra | 137/180 | 137/180 | 140/180 | +1.7 (-0.7 to +4.9) |
| Claude Sonnet 5.6 | 113/180 | 118/180 | 127/180 | +5.0 (+2.0 to +8.6) |

Across the 720 evaluation pairs, coverage passed 484 vs 471 matched and 391 original. The 1.8-point gain over matched uniform has a 95% interval of -0.8 to +3.8 points. The new prompt and settings account for much of the improvement over the original run. Coverage remains optional. Including the development clips, the counts are 533, 519 and 429 out of 800.

Estimated uncached inference costs on the evaluation split were $16.75 for coverage, $16.62 for matched uniform and $22.40 originally. GPT-5.1 spent more on reasoning. Prices count failed calls and exclude local compute. Intervals resample source directories for GUI-World and task families for terminal replay.

<details>
<summary>Original studies and earlier selectors</summary>

### Can the model reconstruct a screen demonstration?

[Explore real recordings](https://v2s.dev/benchmark/#gui) · [Download scores](https://v2s.dev/benchmark/gui.json) · [Reproduce this run](benchmark/GUI.md)

We tested 200 new GUI-World recordings covering 70 software tasks, 85 website tasks and 45 mixed workflows. Each model received the same shuffled descriptions and answer choices for each method. A pass required the exact annotated step order **and** one correct multiple-choice answer. No app was operated during scoring.

| Model | Uniform / 200 | Settled / 200 | Matched / 200 | Settled vs uniform, points (95% interval) | Wins / losses |
| --- | ---: | ---: | ---: | ---: | ---: |
| GPT-5.1 | 23 | 29 | 24 | +3.0 (-2.5 to +9.1) | 16 / 10 |
| GPT-6 Astra | 133 | 113 | 132 | -10.0 (-15.5 to -5.3) | 11 / 31 |
| GPT-6.3 Astra | 149 | 129 | 147 | -10.0 (-16.3 to -4.8) | 11 / 31 |
| Claude Sonnet 5.6 | 124 | 105 | 122 | -9.5 (-15.3 to -5.2) | 9 / 28 |

Uniform sent 1,600 images per model. The optional `--settled` selector sent 1,524. Matched used uniform sampling with the same image count per clip as Settled. Wins and losses compare Settled against eight uniform frames. Intervals resample 35 source directories.

**Settled stays opt-in for GUI recordings.** GPT-5.1 gained six passes, with an interval that includes zero. The other three models lost 19–20 passes each. Uniform sampling also led on those three models at the same image count. These results concern the optional selector only. The standard extraction pipeline is unchanged.

Adapted from [GUI-World Team (2024)](https://huggingface.co/datasets/ONE-Lab/GUI-World) under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). [Selection and label changes](benchmark/GUI.md) favor compact clips.

### Can the model repeat a tutorial with different files?

[Explore the 200-video benchmark](https://v2s.dev/benchmark/) · [Download the results](https://v2s.dev/benchmark/results.json) · [Rerun the tests](benchmark/README.md#how-to-rerun)

**Uniform sampling passed more tasks than the original VTS selector on all four models.** VTS sent 765 screenshots per model versus 1,600 uniform screenshots (52% fewer). It achieved more successful tasks per estimated dollar. The tradeoff matters when a terminal clears the screen between commands.

| Model | Uniform | VTS | VTS gain in percentage points (95% interval) | Uniform passes/$ | VTS passes/$ |
| --- | ---: | ---: | ---: | ---: | ---: |
| GPT-5.1 | 168/200 | 126/200 | -21.0 (-28.9 to -13.3) | 729.29 | 838.67 |
| GPT-6 Astra | 172/200 | 128/200 | -22.0 (-29.4 to -14.7) | 16.76 | 25.04 |
| GPT-6.3 Astra | 172/200 | 128/200 | -22.0 (-29.4 to -14.7) | 20.94 | 31.30 |
| Claude Sonnet 5.6 | 172/200 | 128/200 | -22.0 (-29.4 to -14.7) | 70.84 | 103.65 |

The 200 synthetic terminal videos range from 2 seconds to 9 minutes. Both methods could send up to eight frames. A pass required the right files and contents after changing the input bytes and filename. Intervals resample 176 task families. Prices estimate uncached API usage, including unsuccessful procedures, and exclude local compute. The [methodology](benchmark/README.md#what-counts) explains the controls and limitations.

</details>

<details>
<summary>Earlier 40-clip experiment with three images</summary>

We gave each model up to three screenshots per silent terminal video. The baseline sampled at regular intervals. Video-to-skill (VTS) selected frames from the same clip. After each model wrote its commands, we changed the filename and input bytes, ran the procedure in isolation and checked every file.

| Model | Workflows · uniform | Workflows · VTS | Middle step · uniform | Middle step · VTS |
| --- | ---: | ---: | ---: | ---: |
| Claude Sonnet 5.6 | 18/24 | **23/24** | 14/16 | **16/16** |
| GPT-6.3 Astra | 19/24 | **23/24** | 14/16 | **16/16** |
| Codex (earlier chat run) | 19/24 | **23/24** | 14/16 | **16/16** |

The workflow set shows 12 tasks with and without terminal history. The second set contains eight pairs where only the middle command changes. For example, an empty file and a copy can look identical in a directory listing. The verifier checks their bytes.

**Where it helps.** Both API models missed a one-second copy command with uniform sampling. VTS captured it. VTS also missed a change from `demo/a` to `demo/ab` that GPT recovered with uniform frames. See the [case records and failure analysis](benchmark/README.md#hosted-results).

These small synthetic tests measure frame selection. Compare methods within each row. The [earlier Codex experiment](https://github.com/brenoepics/video-to-skill/pull/102) grouped clips in chats and passed all 40 with six uniform images. The hosted runs used one clip per request and tested only the three-image limit.

[Run the comparison with Claude, OpenAI or a local model](benchmark/README.md#run-with-claude-or-openai) · [View the results on v2s.dev](https://v2s.dev/#benchmarks)

</details>

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). MIT licensed.

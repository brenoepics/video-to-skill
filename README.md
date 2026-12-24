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

## Benchmarks

### Extraction speed

<!-- bench-summary:start -->
| 2-min 720p extract | transcription | measured on |
| --- | --- | --- |
| 4.1s wall · 29.5x realtime | 1.7x realtime | Apple M1 (Virtual) (3 cores, whisper on cpu) |

Full methodology and results: [BENCHMARK.md](BENCHMARK.md)
<!-- bench-summary:end -->

CI measures CPU transcription on a GitHub macOS VM. Run `vts-extract bench` to measure your own machine.

### Can the model repeat a tutorial with different files?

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

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). MIT licensed.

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

Give it a YouTube link or a video file. It transcribes the narration, reads commands off the screen, writes the steps, runs them in a sandbox, and installs the result as a skill.

## Install

```bash
npx skills@latest add brenoepics/video-to-skill
```

Run it yourself or ask your assistant to (Claude Code, Codex, Cursor, Copilot, …). Works on macOS, Windows 10/11 and Linux.

On first use it downloads `vts-extract`, ffmpeg, yt-dlp and the speech models. You see the list before anything downloads, and every file is version-pinned and sha256-checked. Tools already on your `PATH` are reused. No Python, Homebrew, account or API key needed.

## Use it

```
/video-to-skill https://youtube.com/watch?v=...
```

You approve the install plan, then the new skill (say, `/vim-basics`) works in every AI assistant on your machine.

- Each step cites its moment in the video (`[t=0:54]`) and keeps that frame as evidence.
- Each skill carries a badge saying how it was checked, e.g. `✅ Verified by execution — 7 passed, 2 skipped by safety policy`.
- Anything the video didn't show clearly is marked low-confidence. A video with no procedure (a talk, a vlog) gets a short report, not made-up steps.
- A second video on the same task is merged into the existing skill, then retested.

## Why read the screen

Speech-to-text gets commands wrong. From real runs:

| Narration heard | Screen shows |
|---|---|
| "some" | `=SUM(B3:B10)` |
| "QBang" | `:q!` |
| "the first extension called Vim" | `vscodevim.vim` |

When they disagree, the screen wins.

## Is it safe?

- The video stays on your machine. The assistant may send selected frames, transcript text and timeline data to its model.
- Steps run in an OS sandbox (macOS Seatbelt, Linux bubblewrap, Windows AppContainer): no network, writes only to a throwaway folder, no access to stored credentials. With no sandbox available, nothing runs and the steps are marked unverified.
- Review cited frames for secrets before sharing a skill. The compiler copies evidence images without redacting pixels.
- Text in the video aimed at the agent is flagged as prompt injection, never followed.

Threat model, download inventory and audit responses: [SECURITY.md](SECURITY.md).

## Limits

- Best on screen recordings of apps and terminals. Fast physical demos lose detail between frames.
- Some GUI clicks can't be tested by running them. Those steps are labeled unverified.

## Benchmarks

<!-- bench-summary:start -->
| 2-min 720p extract | transcription | measured on |
| --- | --- | --- |
| 3.3s wall · 36.6x realtime | 2.4x realtime | Apple M1 (Virtual) (3 cores, whisper on cpu) |

Full methodology and results: [BENCHMARK.md](BENCHMARK.md)
<!-- bench-summary:end -->

CI runs on a GitHub macOS VM with whisper on the CPU. Apple Silicon with Metal is much faster. Run your own: `vts-extract bench`.

### Can the model repeat a tutorial with different files?

On 24 synthetic terminal videos, Codex produced **23 working procedures** with frames selected by video-to-skill and **19** with uniformly spaced frames. Both had a three-image limit. The verifier changed the filename and input bytes, ran each procedure in isolation and checked every file.

| Procedures that passed | Uniform, 3 images | VTS, up to 3 | Uniform, 6 images |
| --- | ---: | ---: | ---: |
| 12 workflows shown with and without terminal history | 19/24 | **23/24** | 24/24 |
| 8 pairs differing only in the middle command | 14/16 | **16/16** | 16/16 |
| Total screenshots sent across both sets | 120 | **119** | 240 |

Doubling the uniform budget solved every task. The 24-clip gain was 16.7 percentage points (95% family bootstrap interval −4.2 to +37.5). These [small Codex experiments](https://github.com/brenoepics/video-to-skill/pull/102) used screenshots in separate chats and supplied the name to vary. They test frame selection on silent clips. Results on real desktops and native video APIs remain unknown.

[Run the comparison with Claude, OpenAI or a local model](benchmark/README.md#run-with-claude-or-openai). API keys are only needed for optional hosted benchmarks.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). MIT licensed.

## Star history

<a href="https://www.star-history.com/#brenoepics/video-to-skill&Date">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="https://api.star-history.com/svg?repos=brenoepics/video-to-skill&type=Date&theme=dark" />
    <source media="(prefers-color-scheme: light)" srcset="https://api.star-history.com/svg?repos=brenoepics/video-to-skill&type=Date" />
    <img alt="Star history chart for brenoepics/video-to-skill" src="https://api.star-history.com/svg?repos=brenoepics/video-to-skill&type=Date" />
  </picture>
</a>

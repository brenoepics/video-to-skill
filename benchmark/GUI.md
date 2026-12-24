# GUI-World procedural screen recordings

Adapted from **GUI-World Team (2024), GUI-World**, [dataset card and license](https://huggingface.co/datasets/ONE-Lab/GUI-World/blob/7901fa3f0b9e36afa87d24ff9ecd48037c7fd6a0/README.md),
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
See the [paper, especially §2 and Appendix A](https://arxiv.org/abs/2406.10819)
for student screen recordings, tutorial excerpts and human annotations with
model-assisted editing and question generation. The authors have not endorsed
this subset. Individual applications, brands and screen content may carry
additional rights. Use the selector for local evaluation and keep media local.

Run `python3 select_gui.py --download` from a clean directory with the script
to regenerate the manifest and download media. Omit the flag to index only.
The selection uses the original benchmark splits at
[revision 7901fa3](https://huggingface.co/datasets/ONE-Lab/GUI-World/tree/7901fa3f0b9e36afa87d24ff9ecd48037c7fd6a0/Annotation/benchmark).
The script checks each video's SHA-256 against the Git LFS record.
Expected manifest SHA-256 is
`d8eb8f1f41f0d0b0f1a98c5aeeee2f63806b8bca28466686b3086d30a3ed0bdc`.

## Selection and changes

- 200 unique recordings, 1,533,731,835 bytes, 977 annotated steps, 35 source
  directories. There are 70 software, 85 website and 45 multi clips. These
  are short screen demonstrations. Narration and instructional intent vary.
- Keep original paths under Software, Website or Daily, excluding paths
  labeled YouTube. Directory provenance is a heuristic. Screen out sensitive
  topics by metadata and application, require 3–8 distinct ordered subgoals
  with English words, increasing frame numbers and four distinct answer options.
  This automated screen cannot guarantee all frames are free of private data.
- Take the 200 smallest eligible videos of 208 for a bounded download.
  This favors compact recordings. Do not extrapolate to long tutorials.
  IDs follow ascending file size, with video path as a tiebreaker.
- Retain keyframe numbers and order, trim quotes and translation prefixes,
  remove answer labels, encode answers from zero and derive groups from the
  original parent directory. Groups may cover multiple applications.
  Difficulty measures only procedure length. Easy means 3 steps (33),
  mid means 4–5 (108), hard means 6–8 (59). 190 videos repeat at least
  one mouse and keyboard action pair.
- Answers in source order are skewed (A 2, B 120, C 65, D 13). Shuffle
  consistently across compared arms and remap the correct index. Use an
  independent shuffle for step ordering. Keep the reference order and
  frame numbers hidden. Labels reflect the supplied annotations, which may
  contain ambiguities. Scores do not establish that a generated skill works.

## Rerun from the repository root

Use Python 3.10+, FFmpeg, ffprobe, Rust and a fresh working directory. The download is about 1.53 GB. The commands below rebuild the index and compare it to the committed copy before preparing any screenshots. The screen recordings stay out of git.

```sh
cargo build --locked
mkdir -p .scratch/gui
(cd .scratch/gui && python3 ../../benchmark/select_gui.py --download)
cmp .scratch/gui/manifest.json benchmark/gui-manifest.json
python3 benchmark/gui.py prepare --work .scratch/gui/checkpoints --videos .scratch/gui/videos
```

Only the next block sends screenshots and prompts to providers. Review the inputs first. Set `OPENAI_API_KEY` and `ANTHROPIC_API_KEY` through your environment. Each model makes 400–600 billable requests. Add `--limit 1` to a run for a smoke test. A repeat with identical inputs reuses completed calls. Keep one runner per model per working directory and preserve the original evidence. Model sampling, FFmpeg versions and hosted aliases can change the results.

```sh
models="gpt-5.1 gpt-6-astra gpt-6.3-astra claude-sonnet-5-6"
for model in $models; do
  python3 benchmark/gui.py run --work .scratch/gui/checkpoints --model "$model"
done
python3 benchmark/gui_report.py --work .scratch/gui/checkpoints --models $models --out .scratch/gui/gui.json
```

The export requires complete checkpoints. It validates prompt and image hashes and regrades each response. The public JSON omits the raw provider responses and screenshots. Keep local checkpoints private. The selector and question order were frozen before calling any provider on these recordings. Source groups are used for uncertainty estimates. No training or parameter fitting was performed on this subset.

## What a pass means

Given the same chronological screenshots, a model must put all supplied step descriptions in the annotated order and choose the correct answer to a four-option question. Both must match in one response. A malformed response, repeated step or refusal fails. The model sees the candidate descriptions, which can give away a plausible sequence even without screenshots. This measures recognition of a recorded procedure. It cannot establish whether an agent can reproduce it in a new workspace. The [terminal benchmark](README.md#replay-benchmark--200-videos) tests execution separately.

The runner shuffles step labels and answer options independently by hashing the recording ID with the text. It sends the same prompt, JPEG quality and 1,024-pixel width limit across methods. The output cap is 2,048 tokens. The call order rotates by case. Each model sees the same evidence for each method.

- **Uniform** uses the first frame on or after each of eight evenly spaced interval midpoints. Times are the requested midpoints.
- **Settled** uses up to eight pre-change and final frames from `vts-extract settled` at the default settings. Times are the selected presentation timestamps. This tests that selector alone, without audio, OCR or a transcript.
- **Matched** uses uniform midpoints at the count selected by Settled. When Settled returned eight frames, Matched and Uniform share the same prediction. Their reported costs describe each method in isolation. The total counts reused responses only once.

Intervals use 10,000 paired bootstrap resamples of the 35 original directories with replacement. Each sampled directory contributes all its recordings. These exploratory intervals account for related clips within a directory. They do not account for variation across repeated model calls or all overlap between creators and applications. Costs use the [published comparison rates](README.md) for uncached tokens, including unsuccessful attempts. Local decode time is separate.

## Earlier timing experiments

The selector came from a separate study of terminal demonstrations. The Rust port reproduced the 301 JPEGs and timestamps used in that study on all 48 clips. A diagnostic rerun changed one selector setting at a time. It counted clips with a sampled view of every completed command, excluding early typos. It did not involve a model.

| Selector at an eight-image cap | Complete coverage / 48 | Images |
| --- | ---: | ---: |
| Before a change, 10 Hz, 95 pixels | 47 | 301 |
| After a change | 24 | 301 |
| Before a change, 5 Hz | 47 | 301 |
| Before a change, 30 pixels | 48 | 310 |

The after-change control still reserves the last sample and can omit the initial screen. The comparison measures the whole selection rule. A low threshold can include more incorrect partial commands even if coverage increases. These recordings informed development, so they cannot validate a default for other applications.

The current algorithm streams thumbnail pairs, keeping a bounded set of high-scoring changes. It makes two decode passes. A 540-second, one-frame-per-second terminal clip took 1.14 seconds in one local debug run under load. The largest child process reached about 49 MiB RSS. This is a single low-frame-rate observation, not total process-tree memory or a throughput guarantee. The runner had no hardware energy counter.

## Recorded run · December 24, 2026

The [scored export](https://v2s.dev/benchmark/gui.json) contains 2,400 rows. An additional matched call was needed on 24 recordings per model. The four models made 1,696 successful requests in total, estimated at $51.31 using the rates in the export. The older GPT-5 endpoint returned 404 on a preliminary request and is excluded. A valid decoded prediction uses one-based reference step positions and a zero-based answer index. Invalid replies have no decoded answer.

### Why timing matters

An exploratory check after scoring divided each video into eight equal intervals. Settled selected from 4.13 intervals per video on average. Count-matched uniform sampling covered 7.62. In the 120 recordings where Settled covered four intervals or fewer, GPT-6 Astra passed 57 vs 77 uniform, GPT-6.3 Astra 69 vs 85 and Claude 53 vs 72. In the other 80 recordings the corresponding comparisons were 56 vs 56, 60 vs 64 and 52 vs 52. The groups differ in content, so these associations do not establish cause. A future test could reserve evidence across the entire duration before ranking changes within each interval.

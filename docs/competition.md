# Where video-to-skill can earn its keep

A developer who already has a video model can ask it for the commands in a
tutorial. The harder question is whether another agent can **apply the procedure
to a different input, check the result and explain what changed when a second
tutorial disagrees**. That is the most useful comparison to run first.

This review compares first-party documentation and source as of 2026-12-24
against [video-to-skill at 0343cb4](https://github.com/brenoepics/video-to-skill/tree/0343cb4a07808d534b1d57dd78e0dbc352778938).
The GitHub links pin the revisions inspected. Vendor pages can change. These
are feature comparisons only. No competing tool was timed or scored here.

## Which tool fits which job?

| Job | Alternative and evidence | Where this repo helps | What to add or test |
| --- | --- | --- | --- |
| Ask one question about a public tutorial | [Gemini video understanding](https://ai.google.dev/gemini-api/docs/video-understanding) accepts YouTube URLs and files. Supported models can navigate a timeline dynamically. Static processing also supports clipping and custom frame rates. | Local extraction gives an agent a reusable, inspectable timeline and lets it select which images enter context. Direct video input avoids installing an extractor. | Compare with the provider's default video mode. Record the model, mode, frame settings and all billed usage. A fixed 1 fps baseline alone can misrepresent the provider. |
| Learn an unfamiliar operation mid-task | [Lum1104's MCP server](https://github.com/Lum1104/video-to-skill/blob/ee6042d5f6b0d7aaf7febd07df414b185cd63a3c/src/video_to_skill/fast_mcp.py) supports ranked tutorial search and cached lessons. Its [course planner](https://github.com/Lum1104/video-to-skill/blob/ee6042d5f6b0d7aaf7febd07df414b185cd63a3c/src/video_to_skill/decompose.py) can split a course into several skills. | Our [merge logic](../crates/extractor/src/merge/mod.rs) combines different demonstrations of one task, preserving alternative actions and conflicting orders. | Add local lookup by goal, application and version first. Measure whether a previously verified skill can solve a repeat request without another extraction. |
| Inspect a long course without missing a section | [Gemi-Team's assembly check](https://github.com/Gemi-Team/video-to-skill/blob/f2e2819cab7c30c741a75d5830d289715991dd02/scripts/assemble.py#L85-L119) checks part notes, timestamp citations and a visual log covering every contact sheet. A log alone cannot prove comprehension. | Our [analysis method](../references/analysis-method.md) lets agents triage long videos and revisit short ranges at higher detail. | Account for every segment as inspected, skipped with reason or unresolved. Compare missed critical steps and image tokens against full contact-sheet review. |
| Determine what the user must do | [jalaalrd's prompt](https://github.com/jalaalrd/video-to-skill/blob/34e192f0561efcb2518df79d3f4e9deee31d6b28/skills/video-to-skill/SKILL.md) classifies agent actions, user handoffs and decisions using the destination environment. | Our [verification protocol](../references/verification-protocol.md) separates unsafe, unobservable and failed steps. [Observe](../crates/extractor/src/commands/observe.rs) can check supported GUI state without acting on the host. | Show the expected human steps and missing capabilities before installation. Keep this forecast separate from observed outcomes. |
| Approve an exact package for distribution | [AndersonPaulinoDev's lifecycle code](https://github.com/AndersonPaulinoDev/video-to-skill/blob/ab8a63f2013b5c84f7f4fc3a473eb1a8f1b674b4/video_to_skill/lifecycle.py#L89-L159) records an approved content digest and checks the installed copy. | Our [installer](../crates/extractor/src/commands/install.rs) previews the target agents and supports project scope. It recomputes the plan when called with `--yes`. | Have the preview identify the exact package and destinations. Require a fresh preview when either changes. Test an edited script and a newly detected agent between calls. |
| Establish whether a skill improves an agent | [Paldom's live evaluation harness](https://github.com/Paldom/video-to-skill/blob/29aeba5a0d11ad26f20f58d5bea73a8e74453f01/scripts/live_evals.py#L1-L38) separately measures skill activation and benefit when explicitly loaded, with fresh workspaces and content digests. | Our [procedure format](../references/ir-format.md) exposes parameters, evidence and postconditions for downstream checks. | Measure forced use first. Test automatic activation separately with near-miss prompts and a host that exposes load events. A file read alone is ambiguous. |
| Teach colleagues while they work | [Tango](https://www.tango.ai/) advertises click capture, in-app guidance and PDF export. [Guidde](https://www.guidde.com/) offers editable narrated guides. [Scribe](https://scribe.com/) advertises automatic redaction during capture and workflow context for agents. | Existing recordings can become installable packages without recording the process again. | Start with a local preview showing steps, evidence and verification status. Review image privacy before offering share links. Text checks do not redact [copied screenshots](../crates/extractor/src/compile/emit.rs#L244-L261). |

## Experiment worth building first

**Test transfer across versions.** Record two short, licensed demonstrations of
the same offline task. Version A and B require different flags. Both videos use
the same example filename. Test with fresh filenames, including one with spaces.
Keep the reference output private to the evaluator. Include an ambiguous request where asking for the version is
the correct outcome.

1. Freeze the model and task prompt. In the single-video trial, compare
   direct video input against a procedure generated from that same video.
   In a separate trial, supply both videos to each arm. Compare direct video
   input, two separately generated procedures and a merged procedure.
   The last two arms isolate the effect of merging.
2. Use a fresh executor for each trial. Give it the task, installed version
   when known and its arm's generated instructions. Use the existing sandbox
   and safety policy for all execution. An independent fixture check should
   compare output contents and inspect unexpected writes within the workspace.
   A model-authored success claim cannot establish success.
3. Count correct results, wrong-version choices, clarification requests,
   skipped or unobservable cases and failures. Report cold and repeat latency
   and cost separately, including extraction, generation, verification and
   retries. Allow the direct model to reuse its previous instructions too.
4. If wrong-version choices persist, test a structured condition on each
   variant, backed by timestamped evidence. When evidence cannot select a
   branch, ask the user. Keep it only if it reduces wrong selections without
   lowering completion on unambiguous cases.

This would tell us whether preserving conflicting demonstrations actually helps
a subsequent user. A successful compilation or a replay on the example
filename cannot answer that question.

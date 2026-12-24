//! Preserve changed commands as distinct variants during a fold.
#[allow(clippy::unwrap_used)] // Shared integration fixture asserts successful setup.
#[path = "merge_graph/vim_basics.rs"]
mod vim_basics;

use vim_basics::{step, video};
use vts_extract::merge::{merge, PlanAction};

#[test]
fn near_identical_code_with_different_behavior_is_a_variant() {
    let csv = "Run this filter:\n```python\nrows = csv.reader(src, delimiter=',')\n```";
    for (before, after) in [
        (csv, csv.replace("','", "';'")),
        (
            "Run `git add .` then `git status`",
            "Run `git status` then `git add .`".into(),
        ),
        ("Repeat `pwd` and `pwd`", "Repeat `pwd`".into()),
        (
            "Run ```echo `pwd` > file```",
            "Run ```echo `ls` > file```".into(),
        ),
        ("Type `:q`", "Type `:q!`".into()),
    ] {
        let demo = |url, actions| video(url, vec![step("act", "Perform action", actions)]);
        let result = merge(&demo("a", before), &demo("b", &after), "2026-08-05");
        assert_eq!(result.plan[0].action, PlanAction::Variant, "{before}");
        let merged = &result.merged.steps[0];
        assert_eq!(merged.confidence, "medium");
        assert_eq!(merged.variants[0].actions, after);
    }
}

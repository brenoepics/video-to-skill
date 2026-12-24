//! The timeline: the bundle's centerpiece — transcript and frame track
//! merged into ordered, aligned segments the orchestrating agent reads
//! first. Token-lean by design: speech text inline, everything else
//! (word timings, images) referenced by path for on-demand loading.
//!
//! Degrades honestly: with only one track available it still assembles,
//! recording the gap in `notes`.

mod align;
mod priors;

use std::fs;
use std::path::Path;

use anyhow::{Context, Result};
use serde::{Deserialize, Serialize};

use crate::actions::{load_actions, ActionEvent, ACTIONS_FILE};
use crate::bundle::{
    load_manifest, load_transcript, load_transcript_source, save_manifest, Chapter, SkipRange,
    TranscriptSource,
};
use crate::frames::{load_frame_track, ChangedRegion, CursorEvidence, Keyframe, Shot};

pub const TIMELINE_FILE: &str = "timeline.json";

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct Timeline {
    pub schema_version: u32,
    pub duration_secs: f64,
    pub language: Option<String>,
    /// Where the speech text came from: creator captions are the
    /// author's words; whisper may mishear technical terms.
    #[serde(default)]
    pub transcript_source: Option<TranscriptSource>,
    /// Creator chapters: section hints, often one per step.
    #[serde(default)]
    pub chapters: Vec<Chapter>,
    /// `SponsorBlock` ranges to leave out of the analysis. The media is
    /// uncut, so these and every other timestamp share one timeline.
    #[serde(default)]
    pub skips: Vec<SkipRange>,
    #[serde(default)]
    pub notes: Vec<String>,
    pub segments: Vec<TimelineSegment>,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct TimelineSegment {
    pub index: usize,
    pub start_secs: f64,
    pub end_secs: f64,
    /// `SponsorBlock` category when more than half of the segment lies
    /// inside a skip range: never derive steps from it.
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub skip: Option<String>,
    pub motion_density: Option<f64>,
    pub keyframe: Option<KeyframeRef>,
    /// Periodic keyframes inside long shots, straight from the frame
    /// track so the agent sees them without reading `frames.json`.
    #[serde(default)]
    pub interior_keyframes: Vec<KeyframeRef>,
    /// Native-resolution crop of what changed since the previous
    /// segment, taken at the keyframe's moment — read it before the
    /// native still when the keyframe's text is too small.
    #[serde(default)]
    pub changed_region: Option<ChangedRegion>,
    /// Share (0–1) of the segment's samples with a mouse cursor on
    /// screen: a screen recording when high, slides or a camera when
    /// low. None when the frame track did not measure it.
    #[serde(default)]
    pub cursor_presence: Option<f64>,
    /// Native crops around the cursor just before and after the change
    /// that started the segment, for GUI walkthroughs.
    #[serde(default)]
    pub cursor: Option<CursorEvidence>,
    pub speech: Vec<SpeechSpan>,
    /// Typed GUI events from the opt-in action track that start inside
    /// the segment: evidence of what was done, never a step's
    /// coordinates. Absent unless the bundle has an action track.
    #[serde(default, skip_serializing_if = "Vec::is_empty")]
    pub actions: Vec<ActionEvent>,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct KeyframeRef {
    /// Bundle-relative path of the agent-readable JPEG.
    pub path: String,
    pub native_path: Option<String>,
    pub timestamp_secs: f64,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct SpeechSpan {
    pub start_secs: f64,
    pub end_secs: f64,
    pub text: String,
}

pub fn load_timeline(bundle_dir: &Path) -> Result<Timeline> {
    let raw = fs::read_to_string(bundle_dir.join(TIMELINE_FILE))
        .with_context(|| format!("no timeline at {}", bundle_dir.display()))?;
    serde_json::from_str(&raw).context("timeline artifact is not valid")
}

/// Merge whichever tracks exist into `timeline.json`.
pub fn assemble(bundle_dir: &Path) -> Result<Timeline> {
    let mut manifest = load_manifest(bundle_dir)?;
    let duration = manifest.media.duration_secs;

    let transcript = load_transcript(bundle_dir).ok();
    let frame_shots = load_frame_track(bundle_dir).ok().map(|t| t.shots);

    let mut notes = Vec::new();
    if transcript.is_none() {
        notes.push("timeline: transcript unavailable — segments carry no speech".to_string());
    }
    if frame_shots.is_none() {
        notes.push("timeline: frame track unavailable — single whole-video segment".to_string());
    }

    // Segment skeleton: from shots when available, else one whole-video span.
    let segments_base: Vec<TimelineSegment> = match &frame_shots {
        Some(shots) => shots.iter().map(segment_of).collect(),
        None => vec![TimelineSegment {
            index: 0,
            start_secs: 0.0,
            end_secs: duration,
            skip: None,
            motion_density: None,
            keyframe: None,
            interior_keyframes: Vec::new(),
            changed_region: None,
            cursor_presence: None,
            cursor: None,
            speech: Vec::new(),
            actions: Vec::new(),
        }],
    };

    let mut segments = segments_base;
    for segment in &mut segments {
        segment.skip = priors::skip_category(
            segment.start_secs,
            segment.end_secs,
            &manifest.platform.skips,
        );
    }
    if let Some(transcript) = &transcript {
        let ranges: Vec<(f64, f64)> = segments
            .iter()
            .map(|s| (s.start_secs, s.end_secs))
            .collect();
        let assigned = align::assign_speech(&transcript.segments, &ranges);
        for (segment, indices) in segments.iter_mut().zip(assigned) {
            segment.speech = indices
                .into_iter()
                .map(|i| {
                    let s = &transcript.segments[i];
                    SpeechSpan {
                        start_secs: s.start_secs,
                        end_secs: s.end_secs,
                        text: s.text.clone(),
                    }
                })
                .collect();
        }
    }

    if manifest.tracks.stale_actions.is_some() {
        notes.push("timeline: stale actions.json from a previous extraction excluded".into());
    } else if manifest.tracks.actions.as_deref() == Some(ACTIONS_FILE) {
        match load_actions(bundle_dir) {
            Ok(track) => assign_actions(&mut segments, track.events),
            Err(_) => notes.push("timeline: current action track unreadable".into()),
        }
    }

    let timeline = Timeline {
        schema_version: 1,
        duration_secs: duration,
        language: transcript.as_ref().and_then(|t| t.language.clone()),
        transcript_source: transcript
            .as_ref()
            .and_then(|_| load_transcript_source(bundle_dir).ok()),
        chapters: manifest.platform.chapters.clone(),
        skips: manifest.platform.skips.clone(),
        notes,
        segments,
    };
    let path = bundle_dir.join(TIMELINE_FILE);
    crate::fsx::write_atomic(&path, &serde_json::to_vec_pretty(&timeline)?)?;
    manifest.tracks.timeline = Some(TIMELINE_FILE.to_string());
    save_manifest(bundle_dir, &manifest)?;
    Ok(timeline)
}

/// A screen state's segment, before speech and events are assigned.
fn segment_of(s: &Shot) -> TimelineSegment {
    let keyframe = |kf: &Keyframe| KeyframeRef {
        path: kf.path.clone(),
        native_path: kf.native_path.clone(),
        timestamp_secs: kf.timestamp_secs,
    };
    TimelineSegment {
        index: s.index,
        start_secs: s.start_secs,
        end_secs: s.end_secs,
        skip: None,
        motion_density: Some(s.motion_density),
        keyframe: Some(keyframe(&s.keyframe)),
        interior_keyframes: s.interior_keyframes.iter().map(keyframe).collect(),
        changed_region: s.changed_region.clone(),
        cursor_presence: s.cursor_presence,
        cursor: s.cursor.clone(),
        speech: Vec::new(),
        actions: Vec::new(),
    }
}

/// Each event goes to the segment its start falls in (the last segment
/// keeps one that starts at the very end).
fn assign_actions(segments: &mut [TimelineSegment], events: Vec<ActionEvent>) {
    for event in events {
        let index = segments
            .iter()
            .position(|s| event.start_secs < s.end_secs)
            .or(segments.len().checked_sub(1));
        if let Some(segment) = index.and_then(|i| segments.get_mut(i)) {
            segment.actions.push(event);
        }
    }
}

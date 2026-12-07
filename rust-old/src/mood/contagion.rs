use serde::{Deserialize, Serialize};

use super::types::{Emotion, MoodVector};

// --- Emotional Contagion ---

/// Parameters controlling how strongly an entity broadcasts and receives emotions.
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct ContagionParams {
    /// How strongly this entity broadcasts emotions (0.0–1.0).
    pub expressiveness: f32,
    /// How easily this entity catches emotions (0.0–1.0).
    pub susceptibility: f32,
}

impl Default for ContagionParams {
    fn default() -> Self {
        Self {
            expressiveness: 0.5,
            susceptibility: 0.5,
        }
    }
}

/// Derive contagion parameters from a personality profile.
#[cfg(feature = "traits")]
#[cfg_attr(feature = "tracing", tracing::instrument(skip_all))]
#[must_use]
pub fn contagion_from_personality(profile: &crate::traits::PersonalityProfile) -> ContagionParams {
    use crate::traits::TraitKind;
    let warmth = profile.get_trait(TraitKind::Warmth).normalized();
    let empathy = profile.get_trait(TraitKind::Empathy).normalized();
    let confidence = profile.get_trait(TraitKind::Confidence).normalized();
    let skepticism = profile.get_trait(TraitKind::Skepticism).normalized();

    ContagionParams {
        expressiveness: (warmth * 0.4 + confidence * 0.3 + 0.5).clamp(0.0, 1.0),
        susceptibility: (empathy * 0.5 - skepticism * 0.3 + 0.5).clamp(0.0, 1.0),
    }
}

/// Compute emotional contagion from a sender to a receiver.
///
/// Returns a mood delta to apply to the receiver's emotional state.
/// The delta is modulated by sender expressiveness, receiver susceptibility,
/// and the relationship affinity between them.
///
/// Expressiveness and susceptibility are clamped to `[0, 1]` and `affinity`
/// to `[-1, 1]` at use (NaN → 0), so deserialized or caller-supplied values
/// cannot amplify, invert, or NaN-poison the delta.
#[cfg_attr(feature = "tracing", tracing::instrument(skip_all))]
#[must_use]
pub fn compute_contagion(
    sender_mood: &MoodVector,
    sender_params: &ContagionParams,
    receiver_params: &ContagionParams,
    affinity: f32,
) -> MoodVector {
    let unit = |x: f32| if x.is_nan() { 0.0 } else { x.clamp(0.0, 1.0) };
    let affinity = if affinity.is_nan() {
        0.0
    } else {
        affinity.clamp(-1.0, 1.0)
    };
    let strength =
        unit(sender_params.expressiveness) * unit(receiver_params.susceptibility) * affinity.abs();
    let sign = if affinity >= 0.0 { 1.0 } else { -1.0 }; // rivals invert

    let mut delta = MoodVector::neutral();
    for &e in Emotion::ALL {
        let val = sender_mood.get(e) * strength * sign;
        delta.set(e, val);
    }
    delta
}

/// Compute the group emotional centroid (average mood of a group).
#[cfg_attr(feature = "tracing", tracing::instrument(skip_all))]
#[must_use]
pub fn group_mood(members: &[&MoodVector]) -> MoodVector {
    if members.is_empty() {
        return MoodVector::neutral();
    }
    // Accumulate unclamped: clamping the running sum would saturate at ±1
    // and bias the mean toward zero (e.g. 3 × 0.9 would average to 0.33).
    let mut sum = [0.0f32; 6];
    for &m in members {
        for (slot, (_, v)) in sum.iter_mut().zip(m.iter()) {
            *slot += v;
        }
    }
    let n = members.len() as f32;
    let mut avg = MoodVector::neutral();
    for (&e, total) in Emotion::ALL.iter().zip(sum) {
        avg.set(e, total / n);
    }
    avg
}

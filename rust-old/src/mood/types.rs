use chrono::{DateTime, Utc};
use serde::{Deserialize, Serialize};

use crate::error::{BhavaError, Result};

/// Emotional dimensions — based on the PAD (Pleasure-Arousal-Dominance) model
/// extended with domain-specific dimensions.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Hash, Serialize, Deserialize)]
#[non_exhaustive]
pub enum Emotion {
    /// Positive ↔ negative valence (happy ↔ sad).
    Joy,
    /// High ↔ low activation (excited ↔ calm).
    Arousal,
    /// In-control ↔ overwhelmed.
    Dominance,
    /// Connected ↔ isolated.
    Trust,
    /// Curious ↔ indifferent.
    Interest,
    /// Frustrated ↔ satisfied.
    Frustration,
}

impl Emotion {
    pub const ALL: &'static [Emotion] = &[
        Self::Joy,
        Self::Arousal,
        Self::Dominance,
        Self::Trust,
        Self::Interest,
        Self::Frustration,
    ];
}

impl_display!(Emotion {
    Joy => "joy",
    Arousal => "arousal",
    Dominance => "dominance",
    Trust => "trust",
    Interest => "interest",
    Frustration => "frustration",
});

/// A mood vector — emotional state across all dimensions.
/// Values range from -1.0 (negative extreme) to 1.0 (positive extreme).
///
/// Deserialization sanitizes every dimension: non-finite values become 0.0
/// and finite values are clamped to `[-1.0, 1.0]`, so persisted data cannot
/// smuggle out-of-range or NaN state past [`set`](Self::set).
#[derive(Debug, Clone, Default, Serialize, Deserialize)]
#[serde(from = "MoodVectorRaw")]
pub struct MoodVector {
    pub joy: f32,
    pub arousal: f32,
    pub dominance: f32,
    pub trust: f32,
    pub interest: f32,
    pub frustration: f32,
}

/// Unvalidated wire form of [`MoodVector`], sanitized on conversion.
#[derive(Deserialize)]
struct MoodVectorRaw {
    joy: f32,
    arousal: f32,
    dominance: f32,
    trust: f32,
    interest: f32,
    frustration: f32,
}

/// Map a raw dimension value into `[-1.0, 1.0]`; NaN becomes 0.0.
#[inline]
fn sanitize_dim(v: f32) -> f32 {
    if v.is_nan() { 0.0 } else { v.clamp(-1.0, 1.0) }
}

impl From<MoodVectorRaw> for MoodVector {
    fn from(r: MoodVectorRaw) -> Self {
        Self {
            joy: sanitize_dim(r.joy),
            arousal: sanitize_dim(r.arousal),
            dominance: sanitize_dim(r.dominance),
            trust: sanitize_dim(r.trust),
            interest: sanitize_dim(r.interest),
            frustration: sanitize_dim(r.frustration),
        }
    }
}

impl MoodVector {
    /// Neutral mood — all dimensions at 0.
    #[must_use]
    pub fn neutral() -> Self {
        Self {
            joy: 0.0,
            arousal: 0.0,
            dominance: 0.0,
            trust: 0.0,
            interest: 0.0,
            frustration: 0.0,
        }
    }

    /// Get value for a dimension.
    #[inline]
    #[must_use]
    pub fn get(&self, emotion: Emotion) -> f32 {
        match emotion {
            Emotion::Joy => self.joy,
            Emotion::Arousal => self.arousal,
            Emotion::Dominance => self.dominance,
            Emotion::Trust => self.trust,
            Emotion::Interest => self.interest,
            Emotion::Frustration => self.frustration,
        }
    }

    /// Set value for a dimension (clamped to -1.0..=1.0).
    ///
    /// A NaN `value` is rejected and leaves the dimension unchanged, so a single
    /// bad input cannot permanently poison the mood. Infinities clamp to ±1.0.
    #[inline]
    pub fn set(&mut self, emotion: Emotion, value: f32) {
        if value.is_nan() {
            return;
        }
        let clamped = value.clamp(-1.0, 1.0);
        match emotion {
            Emotion::Joy => self.joy = clamped,
            Emotion::Arousal => self.arousal = clamped,
            Emotion::Dominance => self.dominance = clamped,
            Emotion::Trust => self.trust = clamped,
            Emotion::Interest => self.interest = clamped,
            Emotion::Frustration => self.frustration = clamped,
        }
    }

    /// Apply a delta to a dimension (result clamped).
    #[inline]
    pub fn nudge(&mut self, emotion: Emotion, delta: f32) {
        self.set(emotion, self.get(emotion) + delta);
    }

    /// Iterate over all (emotion, value) pairs.
    ///
    /// Zero-allocation: returns a fixed-size array iterator.
    #[inline]
    pub fn iter(&self) -> impl Iterator<Item = (Emotion, f32)> {
        [
            (Emotion::Joy, self.joy),
            (Emotion::Arousal, self.arousal),
            (Emotion::Dominance, self.dominance),
            (Emotion::Trust, self.trust),
            (Emotion::Interest, self.interest),
            (Emotion::Frustration, self.frustration),
        ]
        .into_iter()
    }

    /// Dot product with another mood vector.
    #[inline]
    #[must_use]
    pub fn dot(&self, other: &MoodVector) -> f32 {
        self.joy * other.joy
            + self.arousal * other.arousal
            + self.dominance * other.dominance
            + self.trust * other.trust
            + self.interest * other.interest
            + self.frustration * other.frustration
    }

    /// Euclidean magnitude (distance from neutral).
    #[cfg_attr(feature = "tracing", tracing::instrument(skip_all))]
    #[inline]
    #[must_use]
    pub fn magnitude(&self) -> f32 {
        self.dot(self).sqrt()
    }

    /// Magnitude of the mood vector (distance from neutral).
    ///
    /// Alias for [`magnitude`](Self::magnitude).
    #[cfg_attr(feature = "tracing", tracing::instrument(skip_all))]
    #[inline]
    #[must_use]
    pub fn intensity(&self) -> f32 {
        self.magnitude()
    }

    /// Dominant emotion (highest absolute value).
    ///
    /// Ties resolve to the first emotion in [`Emotion::ALL`] order, so a
    /// neutral mood reports [`Emotion::Joy`].
    #[cfg_attr(feature = "tracing", tracing::instrument(skip_all))]
    #[must_use]
    pub fn dominant_emotion(&self) -> Emotion {
        let mut best = (Emotion::Joy, self.joy.abs());
        for (e, v) in self.iter().skip(1) {
            if v.abs() > best.1 {
                best = (e, v.abs());
            }
        }
        best.0
    }

    /// Decay toward neutral by a factor (0.0 = no decay, 1.0 = instant reset).
    ///
    /// A NaN factor is treated as 0.0 (no decay).
    #[cfg_attr(feature = "tracing", tracing::instrument(skip_all))]
    pub fn decay(&mut self, factor: f32) {
        let f = if factor.is_nan() {
            0.0
        } else {
            factor.clamp(0.0, 1.0)
        };
        self.joy *= 1.0 - f;
        self.arousal *= 1.0 - f;
        self.dominance *= 1.0 - f;
        self.trust *= 1.0 - f;
        self.interest *= 1.0 - f;
        self.frustration *= 1.0 - f;
    }

    /// Blend with another mood vector (linear interpolation).
    ///
    /// `t` is clamped to `[0.0, 1.0]`; a NaN `t` is treated as 0.0 (returns `self`).
    #[cfg_attr(feature = "tracing", tracing::instrument(skip_all))]
    #[must_use]
    pub fn blend(&self, other: &MoodVector, t: f32) -> MoodVector {
        let t = if t.is_nan() { 0.0 } else { t.clamp(0.0, 1.0) };
        MoodVector {
            joy: self.joy + (other.joy - self.joy) * t,
            arousal: self.arousal + (other.arousal - self.arousal) * t,
            dominance: self.dominance + (other.dominance - self.dominance) * t,
            trust: self.trust + (other.trust - self.trust) * t,
            interest: self.interest + (other.interest - self.interest) * t,
            frustration: self.frustration + (other.frustration - self.frustration) * t,
        }
    }
}

/// An active emotional cause that suppresses decay for specific emotions.
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct ActiveCause {
    /// Identifier for this cause (e.g., "threat_active", "deadline_pressure").
    pub id: String,
    /// Which emotions this cause sustains.
    pub emotions: Vec<Emotion>,
}

/// Maximum number of distinct active causes tracked by an [`EmotionalState`].
///
/// Registering a new cause beyond this evicts the oldest one.
pub const MAX_ACTIVE_CAUSES: usize = 64;

/// Emotional state with timestamp tracking and automatic decay.
///
/// # Clocks
///
/// All time-dependent methods have an `_at` variant taking an explicit `now`.
/// Consumers driving a simulation clock should use those exclusively; the
/// convenience variants ([`stimulate`](Self::stimulate),
/// [`apply_trigger`](Self::apply_trigger)) read the wall clock.
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct EmotionalState {
    /// Current mood.
    pub mood: MoodVector,
    /// Baseline mood (personality's default emotional state).
    pub baseline: MoodVector,
    /// Decay half-life in seconds (how long it takes to decay halfway to baseline).
    pub decay_half_life_secs: f64,
    /// When the mood was last updated.
    pub last_updated: DateTime<Utc>,
    /// Active causes that suppress decay for specific emotions.
    #[serde(default)]
    pub active_causes: Vec<ActiveCause>,
}

impl EmotionalState {
    /// Create with neutral baseline and default decay (5 minutes).
    #[must_use]
    pub fn new() -> Self {
        Self {
            mood: MoodVector::neutral(),
            baseline: MoodVector::neutral(),
            decay_half_life_secs: 300.0,
            last_updated: Utc::now(),
            active_causes: Vec::new(),
        }
    }

    /// Create with a custom baseline.
    #[must_use]
    pub fn with_baseline(baseline: MoodVector) -> Self {
        Self {
            mood: baseline.clone(),
            baseline,
            decay_half_life_secs: 300.0,
            last_updated: Utc::now(),
            active_causes: Vec::new(),
        }
    }

    /// Set decay half-life.
    ///
    /// `f64::INFINITY` is accepted and disables decay.
    ///
    /// # Errors
    /// Returns `BhavaError::InvalidDecayRate` if `secs` is zero, negative, or NaN.
    pub fn set_decay_half_life(&mut self, secs: f64) -> Result<()> {
        if secs.is_nan() || secs <= 0.0 {
            return Err(BhavaError::InvalidDecayRate { rate: secs as f32 });
        }
        self.decay_half_life_secs = secs;
        Ok(())
    }

    /// Apply time-based decay toward baseline.
    /// Call this before reading the mood to get the current state.
    ///
    /// Elapsed time is measured with microsecond precision. A `now` earlier
    /// than `last_updated` is a no-op, as is an invalid (non-positive or NaN)
    /// `decay_half_life_secs` loaded from untrusted data.
    #[cfg_attr(feature = "tracing", tracing::instrument(skip_all))]
    pub fn apply_decay(&mut self, now: DateTime<Utc>) {
        let delta = now - self.last_updated;
        let elapsed = delta.num_microseconds().map_or_else(
            || delta.num_milliseconds() as f64 / 1_000.0,
            |us| us as f64 / 1_000_000.0,
        );
        if elapsed <= 0.0 || self.decay_half_life_secs.is_nan() || self.decay_half_life_secs <= 0.0
        {
            return;
        }
        // Exponential decay: factor = 1 - 2^(-elapsed / half_life)
        let factor = 1.0 - (2.0f64.powf(-elapsed / self.decay_half_life_secs)) as f32;
        // Decay toward baseline, but skip emotions with active causes
        let blended = self.mood.blend(&self.baseline, factor);
        for &e in Emotion::ALL {
            if !self.is_cause_active(e) {
                self.mood.set(e, blended.get(e));
            }
        }
        self.last_updated = now;
    }

    /// Apply an emotional stimulus at the current wall-clock time.
    ///
    /// Equivalent to [`stimulate_at`](Self::stimulate_at) with `Utc::now()`.
    #[cfg_attr(feature = "tracing", tracing::instrument(skip_all))]
    pub fn stimulate(&mut self, emotion: Emotion, intensity: f32) {
        self.stimulate_at(emotion, intensity, Utc::now());
    }

    /// Apply an emotional stimulus at time `now`.
    ///
    /// Decay owed since `last_updated` is applied first, so a stimulus never
    /// silently discards pending decay. A NaN `intensity` is ignored.
    #[cfg_attr(feature = "tracing", tracing::instrument(skip_all))]
    pub fn stimulate_at(&mut self, emotion: Emotion, intensity: f32, now: DateTime<Utc>) {
        self.apply_decay(now);
        self.mood.nudge(emotion, intensity);
    }

    /// Current mood intensity (distance from baseline).
    #[must_use]
    pub fn deviation(&self) -> f32 {
        let dj = self.mood.joy - self.baseline.joy;
        let da = self.mood.arousal - self.baseline.arousal;
        let dd = self.mood.dominance - self.baseline.dominance;
        let dt = self.mood.trust - self.baseline.trust;
        let di = self.mood.interest - self.baseline.interest;
        let df = self.mood.frustration - self.baseline.frustration;
        (dj * dj + da * da + dd * dd + dt * dt + di * di + df * df).sqrt()
    }

    /// Classify the current mood into a named emotional state.
    #[cfg_attr(feature = "tracing", tracing::instrument(skip_all))]
    #[must_use]
    pub fn classify(&self) -> MoodState {
        let intensity = self.mood.intensity();
        let dominant = self.mood.dominant_emotion();
        let dom_val = self.mood.get(dominant);

        if intensity < 0.15 {
            return MoodState::Calm;
        }

        match (dominant, dom_val > 0.0) {
            (Emotion::Joy, true) if dom_val > 0.6 => MoodState::Euphoric,
            (Emotion::Joy, true) => MoodState::Content,
            (Emotion::Joy, false) => MoodState::Melancholy,
            (Emotion::Arousal, true) => MoodState::Agitated,
            (Emotion::Arousal, false) => MoodState::Calm,
            (Emotion::Dominance, true) => MoodState::Assertive,
            (Emotion::Dominance, false) => MoodState::Overwhelmed,
            (Emotion::Trust, true) => MoodState::Trusting,
            (Emotion::Trust, false) => MoodState::Guarded,
            (Emotion::Interest, true) => MoodState::Curious,
            (Emotion::Interest, false) => MoodState::Disengaged,
            (Emotion::Frustration, true) => MoodState::Frustrated,
            (Emotion::Frustration, false) => MoodState::Content,
        }
    }

    // --- Mood Triggers (v0.3) ---

    /// Apply a trigger at the current wall-clock time.
    ///
    /// Equivalent to [`apply_trigger_at`](Self::apply_trigger_at) with `Utc::now()`.
    #[cfg_attr(feature = "tracing", tracing::instrument(skip_all))]
    pub fn apply_trigger(&mut self, trigger: &super::MoodTrigger) {
        self.apply_trigger_at(trigger, Utc::now());
    }

    /// Apply a trigger at time `now`, stimulating all its emotion responses.
    ///
    /// Decay owed since `last_updated` is applied once before the nudges.
    #[cfg_attr(feature = "tracing", tracing::instrument(skip_all))]
    pub fn apply_trigger_at(&mut self, trigger: &super::MoodTrigger, now: DateTime<Utc>) {
        self.apply_decay(now);
        for &(emotion, intensity) in &trigger.responses {
            self.mood.nudge(emotion, intensity);
        }
    }

    // --- Mood History (v0.3) ---

    /// Take a snapshot of the current mood with a timestamp.
    #[cfg_attr(feature = "tracing", tracing::instrument(skip_all))]
    #[must_use]
    pub fn snapshot(&self) -> super::MoodSnapshot {
        super::MoodSnapshot {
            mood: self.mood.clone(),
            state: self.classify(),
            deviation: self.deviation(),
            timestamp: self.last_updated,
        }
    }

    // --- Cause-Tagged Decay ---

    /// Register an active cause that suppresses decay for specific emotions.
    ///
    /// While a cause is active, the specified emotions resist natural decay.
    /// Call `resolve_cause()` when the situation is resolved to allow normal decay.
    ///
    /// Re-registering an existing `cause_id` merges the emotions into that
    /// cause rather than adding a duplicate. At most [`MAX_ACTIVE_CAUSES`]
    /// causes are tracked; beyond that the oldest is evicted.
    pub fn add_active_cause(&mut self, cause_id: impl Into<String>, emotions: Vec<Emotion>) {
        let id = cause_id.into();
        if let Some(existing) = self.active_causes.iter_mut().find(|c| c.id == id) {
            for e in emotions {
                if !existing.emotions.contains(&e) {
                    existing.emotions.push(e);
                }
            }
            return;
        }
        let mut unique = Vec::with_capacity(emotions.len().min(Emotion::ALL.len()));
        for e in emotions {
            if !unique.contains(&e) {
                unique.push(e);
            }
        }
        if self.active_causes.len() >= MAX_ACTIVE_CAUSES {
            self.active_causes.remove(0);
        }
        self.active_causes.push(ActiveCause {
            id,
            emotions: unique,
        });
    }

    /// Resolve a cause, allowing suppressed emotions to decay normally.
    ///
    /// Returns true if the cause was found and removed.
    pub fn resolve_cause(&mut self, cause_id: &str) -> bool {
        let before = self.active_causes.len();
        self.active_causes.retain(|c| c.id != cause_id);
        self.active_causes.len() < before
    }

    /// Check if a specific emotion has an active cause suppressing its decay.
    #[must_use]
    pub fn is_cause_active(&self, emotion: Emotion) -> bool {
        self.active_causes
            .iter()
            .any(|c| c.emotions.contains(&emotion))
    }
}

impl Default for EmotionalState {
    fn default() -> Self {
        Self::new()
    }
}

// --- Named Emotional States (v0.3) ---

/// Named mood states derived from the mood vector.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Hash, Serialize, Deserialize)]
#[non_exhaustive]
pub enum MoodState {
    /// Low intensity — near neutral, or negative arousal.
    Calm,
    /// Positive joy, moderate.
    Content,
    /// Strong positive joy.
    Euphoric,
    /// Negative joy — sadness.
    Melancholy,
    /// High arousal — restless, energized.
    Agitated,
    /// High dominance — in control.
    Assertive,
    /// Low dominance — overwhelmed.
    Overwhelmed,
    /// High trust — open, connected.
    Trusting,
    /// Low trust — defensive, wary.
    Guarded,
    /// High interest — engaged, exploring.
    Curious,
    /// Low interest — bored, withdrawn.
    Disengaged,
    /// High frustration — irritated, blocked.
    Frustrated,
}

impl_display!(MoodState {
    Calm => "calm",
    Content => "content",
    Euphoric => "euphoric",
    Melancholy => "melancholy",
    Agitated => "agitated",
    Assertive => "assertive",
    Overwhelmed => "overwhelmed",
    Trusting => "trusting",
    Guarded => "guarded",
    Curious => "curious",
    Disengaged => "disengaged",
    Frustrated => "frustrated",
});

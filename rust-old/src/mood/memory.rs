use serde::{Deserialize, Serialize};

use super::types::{Emotion, MoodVector};

// --- Emotional Memory ---

/// A somatic marker — an emotional memory associated with a tag.
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct EmotionalMemory {
    /// What this memory is associated with (entity_id, location, event_type).
    pub tag: String,
    /// The emotional state recorded.
    pub mood: MoodVector,
    /// Strength of the memory (decays over time, 0.0–1.0).
    pub intensity: f32,
}

/// Default capacity for [`EmotionalMemoryBank::default`].
pub const DEFAULT_MEMORY_CAPACITY: usize = 64;

/// Bank of emotional memories — agents remember how things made them feel.
///
/// Deserialization enforces the same invariants as [`new`](Self::new):
/// capacity is at least 1, excess memories are truncated, and non-finite
/// intensities are reset to 0.0.
#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(from = "EmotionalMemoryBankRaw")]
pub struct EmotionalMemoryBank {
    memories: Vec<EmotionalMemory>,
    capacity: usize,
}

/// Unvalidated wire form of [`EmotionalMemoryBank`].
#[derive(Deserialize)]
struct EmotionalMemoryBankRaw {
    memories: Vec<EmotionalMemory>,
    capacity: usize,
}

impl From<EmotionalMemoryBankRaw> for EmotionalMemoryBank {
    fn from(raw: EmotionalMemoryBankRaw) -> Self {
        let capacity = raw.capacity.max(1);
        let mut memories = raw.memories;
        memories.truncate(capacity);
        for m in &mut memories {
            m.intensity = sanitize_intensity(m.intensity);
        }
        Self { memories, capacity }
    }
}

impl Default for EmotionalMemoryBank {
    fn default() -> Self {
        Self::new(DEFAULT_MEMORY_CAPACITY)
    }
}

/// Clamp an intensity to `[0, 1]`, mapping NaN to 0.0.
#[inline]
fn sanitize_intensity(x: f32) -> f32 {
    if x.is_nan() { 0.0 } else { x.clamp(0.0, 1.0) }
}

impl EmotionalMemoryBank {
    /// Create a memory bank with the given capacity.
    #[must_use]
    pub fn new(capacity: usize) -> Self {
        Self {
            memories: Vec::new(),
            capacity: capacity.max(1),
        }
    }

    /// Record an emotional memory. Overwrites if tag already exists.
    ///
    /// `intensity` is clamped to `[0, 1]`; NaN is stored as 0.0.
    #[cfg_attr(feature = "tracing", tracing::instrument(skip_all))]
    pub fn record(&mut self, tag: impl Into<String>, mood: &MoodVector, intensity: f32) {
        let tag = tag.into();
        let intensity = sanitize_intensity(intensity);
        if let Some(existing) = self.memories.iter_mut().find(|m| m.tag == tag) {
            existing.mood = mood.clone();
            existing.intensity = intensity;
        } else {
            let capacity = self.capacity.max(1);
            while self.memories.len() >= capacity {
                // Evict weakest memory
                let Some(weakest) = self
                    .memories
                    .iter()
                    .enumerate()
                    .min_by(|a, b| a.1.intensity.total_cmp(&b.1.intensity))
                    .map(|(i, _)| i)
                else {
                    break;
                };
                self.memories.swap_remove(weakest);
            }
            self.memories.push(EmotionalMemory {
                tag,
                mood: mood.clone(),
                intensity,
            });
        }
    }

    /// Recall the emotional memory for a tag, attenuated by intensity.
    #[cfg_attr(feature = "tracing", tracing::instrument(skip_all))]
    #[must_use]
    pub fn recall(&self, tag: &str) -> Option<MoodVector> {
        self.memories.iter().find(|m| m.tag == tag).map(|m| {
            let mut recalled = m.mood.clone();
            for &e in Emotion::ALL {
                recalled.set(e, recalled.get(e) * m.intensity);
            }
            recalled
        })
    }

    /// Decay all memory intensities.
    ///
    /// A NaN `rate` is ignored (no decay) rather than wiping the bank.
    #[cfg_attr(feature = "tracing", tracing::instrument(skip_all))]
    pub fn decay(&mut self, rate: f32) {
        if rate.is_nan() {
            return;
        }
        let r = rate.clamp(0.0, 1.0);
        self.memories.retain_mut(|m| {
            m.intensity *= 1.0 - r;
            m.intensity > 0.01
        });
    }

    /// Number of stored memories.
    #[must_use]
    pub fn len(&self) -> usize {
        self.memories.len()
    }

    /// Whether the bank is empty.
    #[must_use]
    pub fn is_empty(&self) -> bool {
        self.memories.is_empty()
    }

    /// Recall memories biased by current mood (mood-congruent memory).
    ///
    /// Scores each memory by similarity to current mood × intensity,
    /// returns the top N most congruent memories. Sad agents recall sad
    /// memories; happy agents recall happy ones (Bower 1981).
    #[cfg_attr(feature = "tracing", tracing::instrument(skip_all))]
    #[must_use]
    pub fn recall_congruent(
        &self,
        current_mood: &MoodVector,
        top_n: usize,
    ) -> Vec<&EmotionalMemory> {
        if top_n == 0 {
            return Vec::new();
        }
        let mut scored: Vec<(&EmotionalMemory, f32)> = self
            .memories
            .iter()
            .map(|m| {
                let similarity = mood_cosine(current_mood, &m.mood);
                let score = similarity * m.intensity;
                (m, score)
            })
            .collect();
        // total_cmp gives a total order even if a score is NaN (sort_by may
        // panic on an inconsistent comparator since Rust 1.81).
        scored.sort_by(|a, b| b.1.total_cmp(&a.1));
        scored.into_iter().take(top_n).map(|(m, _)| m).collect()
    }

    /// Recall a specific memory with intensity biased by mood congruence.
    ///
    /// If the current mood matches the stored memory's mood, intensity is amplified.
    /// If moods are incongruent, intensity is dampened.
    #[cfg_attr(feature = "tracing", tracing::instrument(skip_all))]
    #[must_use]
    pub fn recall_biased(&self, tag: &str, current_mood: &MoodVector) -> Option<MoodVector> {
        self.memories.iter().find(|m| m.tag == tag).map(|m| {
            let congruence = mood_cosine(current_mood, &m.mood);
            // Map congruence (-1..1) to amplification (0.5..1.5)
            let amplifier = 1.0 + congruence.clamp(-1.0, 1.0) * 0.5;
            let effective_intensity = (m.intensity * amplifier).clamp(0.0, 1.0);
            let mut recalled = m.mood.clone();
            for &e in Emotion::ALL {
                recalled.set(e, recalled.get(e) * effective_intensity);
            }
            recalled
        })
    }
}

/// Cosine similarity between two mood vectors (-1.0 to 1.0).
fn mood_cosine(a: &MoodVector, b: &MoodVector) -> f32 {
    let mut dot = 0.0f32;
    let mut mag_a = 0.0f32;
    let mut mag_b = 0.0f32;
    for &e in Emotion::ALL {
        let va = a.get(e);
        let vb = b.get(e);
        dot += va * vb;
        mag_a += va * va;
        mag_b += vb * vb;
    }
    let denom = mag_a.sqrt() * mag_b.sqrt();
    if denom < f32::EPSILON {
        return 0.0;
    }
    dot / denom
}

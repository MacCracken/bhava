use serde::{Deserialize, Serialize};

// --- Second-Order Damping ---

/// Upper bound on integration sub-steps per [`DampedResponse::step`] call.
const MAX_SUBSTEPS: u32 = 1024;

/// Damped emotional response — models oscillatory or smooth return to baseline.
///
/// - `zeta < 1.0` → underdamped (oscillatory, neurotic agents)
/// - `zeta = 1.0` → critically damped (fastest smooth return)
/// - `zeta > 1.0` → overdamped (sluggish, stoic agents)
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct DampedResponse {
    /// Current position (deviation from baseline).
    pub position: f32,
    /// Current velocity (rate of change).
    pub velocity: f32,
    /// Damping ratio (0.3 = oscillatory, 1.0 = smooth, 2.0 = sluggish).
    pub zeta: f32,
    /// Natural frequency (related to decay half-life).
    pub omega: f32,
}

impl DampedResponse {
    /// Create a new damped response.
    #[must_use]
    pub fn new(zeta: f32, omega: f32) -> Self {
        Self {
            position: 0.0,
            velocity: 0.0,
            zeta: zeta.max(0.01),
            omega: omega.max(0.01),
        }
    }

    /// Apply an impulse (e.g., emotional stimulus).
    #[cfg_attr(feature = "tracing", tracing::instrument(skip_all))]
    pub fn impulse(&mut self, force: f32) {
        self.velocity += force;
    }

    /// Step the simulation forward by `dt` seconds.
    ///
    /// Integrates with semi-implicit Euler, sub-stepping so each step stays
    /// inside the integrator's stability region (a single large `dt`, e.g. a
    /// frame hitch, would otherwise diverge to infinity). Non-positive or
    /// non-finite `dt` is a no-op. `zeta` and `omega` are clamped at use to
    /// `[0.01, 100]` and `[0.01, 1000]`. At most 1024 stable sub-steps run per
    /// call; for very large `dt` only that much simulated time elapses.
    #[cfg_attr(feature = "tracing", tracing::instrument(skip_all))]
    pub fn step(&mut self, dt: f32) {
        if !dt.is_finite() || dt <= 0.0 {
            return;
        }
        let zeta = crate::types::clamp_or(self.zeta, 0.01, 100.0, 1.0);
        let omega = crate::types::clamp_or(self.omega, 0.01, 1000.0, 1.0);
        let h_max = 0.5 / (omega * zeta.max(1.0));
        if dt <= h_max {
            // Common per-frame case: one step is already stable.
            let accel = -2.0 * zeta * omega * self.velocity - omega * omega * self.position;
            self.velocity += accel * dt;
            self.position += self.velocity * dt;
            return;
        }
        let steps = (dt / h_max).ceil().clamp(1.0, MAX_SUBSTEPS as f32) as u32;
        let h = (dt / steps as f32).min(h_max);
        for _ in 0..steps {
            let accel = -2.0 * zeta * omega * self.velocity - omega * omega * self.position;
            self.velocity += accel * h;
            self.position += self.velocity * h;
        }
    }

    /// Whether the response has settled (position and velocity near zero).
    #[must_use]
    pub fn is_settled(&self, threshold: f32) -> bool {
        self.position.abs() < threshold && self.velocity.abs() < threshold
    }
}

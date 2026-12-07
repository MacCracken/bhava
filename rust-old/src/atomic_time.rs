//! Tanmatra atomic time integration — physical time grounding for bhava.
//!
//! Provides bridge functions between tanmatra's atomic time system and
//! bhava's time-dependent modules (circadian, rhythm, growth, actr, aesthetic).
//! The key distinction: wall-clock time vs simulation time. A game running
//! at 10× speed should produce 10× circadian phase advance, not 10× tick
//! calls at wrong dt.
//!
//! Requires the `atomic_time` feature.
//!
//! # Layer Model
//!
//! ```text
//! ┌──────────────────────────────────┐
//! │  Bhava (Personality Engine)      │
//! │  circadian, rhythm, growth, actr │
//! ├──────────────────────────────────┤
//! │  This module (bridge)            │
//! │  TimeContext → module parameters │
//! ├──────────────────────────────────┤
//! │  Tanmatra (Atomic Physics)      │
//! │  SimulationClock, TimeContext    │
//! └──────────────────────────────────┘
//! ```
//!
//! # Bridge Functions
//!
//! ## Time Extraction
//! - [`simulation_hours`] — elapsed simulation time in hours (circadian phase)
//! - [`simulation_seconds`] — elapsed simulation seconds (general)
//! - [`time_multiplier`] — current speed multiplier (growth rate scaling)
//! - [`is_paused`] — whether time is frozen (freeze all decay/growth)
//!
//! ## Growth / Decay Scaling
//! - [`growth_rate_scale`] — multiplier for trait pressure accumulation
//! - [`decay_rate_scale`] — multiplier for memory/mood/belief decay
//!
//! ## Circadian
//! - [`circadian_hour_of_day`] — simulation-time hour of day in `[0.0, 24.0)`
//!
//! # Example
//!
//! ```
//! use bhava::atomic_time::{simulation_hours, circadian_hour_of_day, is_paused};
//! use tanmatra::bridge::TimeContext;
//!
//! // Real-time: 3600 TAI seconds = 1 hour
//! let ctx = TimeContext::real_time(3600.0);
//! assert!((simulation_hours(&ctx) - 1.0).abs() < 0.001);
//! assert!(!is_paused(&ctx));
//!
//! // Circadian hour wraps to 0–24
//! let hour = circadian_hour_of_day(&ctx);
//! assert!(hour >= 0.0 && hour < 24.0);
//! ```

use tanmatra::bridge::TimeContext;

/// Elapsed simulation time in seconds.
///
/// For `RealTime`, equals TAI seconds. For `Simulated`, equals the
/// simulation-adjusted elapsed time. For `Paused`, returns the frozen value.
#[must_use]
#[inline]
pub fn simulation_seconds(ctx: &TimeContext) -> f64 {
    ctx.effective_elapsed_s()
}

/// Elapsed simulation time in hours.
///
/// Convenience for circadian/rhythm modules that think in hours.
#[must_use]
#[inline]
pub fn simulation_hours(ctx: &TimeContext) -> f64 {
    ctx.effective_elapsed_s() / 3600.0
}

/// Current simulation speed multiplier.
///
/// Returns 1.0 for real-time, 0.0 for paused, >1.0 for fast-forward.
/// Use this to scale per-tick growth/decay rates so that a 10× simulation
/// produces 10× the trait pressure per wall-clock tick.
#[must_use]
#[inline]
pub fn time_multiplier(ctx: &TimeContext) -> f64 {
    ctx.multiplier()
}

/// Whether time is frozen.
///
/// When paused, circadian phase should not advance, growth should not
/// accumulate, decay should not progress, and no time-dependent state
/// should change.
#[must_use]
#[inline]
pub fn is_paused(ctx: &TimeContext) -> bool {
    ctx.is_paused()
}

/// Growth rate scale factor.
///
/// Multiplier for trait pressure, belief reinforcement, preference drift,
/// and any process that accumulates over time. Returns 0.0 when paused
/// (no growth), multiplier value otherwise. A non-finite or negative
/// multiplier (e.g. a rewinding or corrupt clock) also yields 0.0 — growth
/// never runs backwards or explodes.
///
/// # Example
///
/// ```
/// use bhava::atomic_time::growth_rate_scale;
/// use tanmatra::bridge::{TimeContext, SimulationClock};
///
/// // 5× speed simulation
/// let clock = SimulationClock::new(0.0).set_multiplier(0.0, 5.0);
/// let ctx = TimeContext::from_simulation_clock(&clock, 10.0);
/// assert!((growth_rate_scale(&ctx) - 5.0).abs() < 0.001);
///
/// // Paused — no growth
/// let paused = SimulationClock::new(0.0).pause(0.0);
/// let ctx = TimeContext::from_simulation_clock(&paused, 10.0);
/// assert!((growth_rate_scale(&ctx) - 0.0).abs() < 0.001);
/// ```
#[must_use]
#[inline]
pub fn growth_rate_scale(ctx: &TimeContext) -> f64 {
    sanitized_rate(ctx.multiplier())
}

/// Decay rate scale factor.
///
/// Multiplier for mood decay, memory activation decay, belief erosion,
/// and aesthetic preference fading. Same as [`growth_rate_scale`] — both
/// growth and decay scale linearly with simulation speed, and a non-finite or
/// negative multiplier yields 0.0.
#[must_use]
#[inline]
pub fn decay_rate_scale(ctx: &TimeContext) -> f64 {
    sanitized_rate(ctx.multiplier())
}

/// Map a raw clock multiplier to a usable rate scale: finite and positive, else 0.0.
#[must_use]
#[inline]
fn sanitized_rate(m: f64) -> f64 {
    if m.is_finite() && m > 0.0 { m } else { 0.0 }
}

/// Simulation-time hour of day, in the half-open range `[0.0, 24.0)`.
///
/// Wraps elapsed simulation seconds into a 24-hour cycle for circadian
/// phase computation. The "day" starts at simulation second 0. Never returns
/// exactly 24.0 (tiny negative elapsed times that round up to 24 wrap to 0.0),
/// and a non-finite elapsed time yields 0.0.
///
/// For `RealTime`, this wraps TAI seconds into 24h. For `Simulated`,
/// the accelerated/decelerated time determines the phase.
///
/// # Example
///
/// ```
/// use bhava::atomic_time::circadian_hour_of_day;
/// use tanmatra::bridge::TimeContext;
///
/// // 13 hours into simulation
/// let ctx = TimeContext::real_time(13.0 * 3600.0);
/// let hour = circadian_hour_of_day(&ctx);
/// assert!((hour - 13.0).abs() < 0.01);
///
/// // Wraps past 24h
/// let ctx = TimeContext::real_time(25.0 * 3600.0);
/// let hour = circadian_hour_of_day(&ctx);
/// assert!((hour - 1.0).abs() < 0.01);
/// ```
#[must_use]
#[inline]
pub fn circadian_hour_of_day(ctx: &TimeContext) -> f64 {
    let elapsed_s = ctx.effective_elapsed_s();
    let hours = elapsed_s / 3600.0;
    let h = hours.rem_euclid(24.0);
    // rem_euclid can round up to exactly 24.0 for tiny negatives, and
    // propagates NaN/inf → NaN.
    if h.is_finite() && (0.0..24.0).contains(&h) {
        h
    } else {
        0.0
    }
}

/// Simulation-time day fraction, in `[0.0, 1.0)`.
///
/// Normalized circadian phase for modules that work in fractions rather
/// than hours. 0.0 = midnight, 0.5 = noon.
#[must_use]
#[inline]
pub fn circadian_day_fraction(ctx: &TimeContext) -> f64 {
    circadian_hour_of_day(ctx) / 24.0
}

/// Elapsed simulation days.
///
/// For seasonal rhythm cycles that operate on day-scale periods.
#[must_use]
#[inline]
pub fn simulation_days(ctx: &TimeContext) -> f64 {
    ctx.effective_elapsed_s() / 86400.0
}

/// Elapsed delta-time in simulation seconds between two contexts.
///
/// Useful for modules that need the time step between two consecutive ticks
/// in simulation time. Returns:
///
/// - `0.0` when **both** contexts are paused (no simulation time passed).
///   If only one side is paused, the real simulated delta is returned — a
///   `Paused` context carries the frozen simulation time, so the time that
///   elapsed before the pause (or after a resume) is not lost.
/// - `0.0` when exactly one side is `RealTime` and the other is not: a
///   `RealTime` context's elapsed time is absolute TAI seconds, whereas
///   `Simulated`/`Paused` carry seconds since simulation start, so the two are
///   not comparable.
/// - `0.0` for out-of-order contexts (negative delta) or a non-finite delta.
///
/// # Example
///
/// ```
/// use bhava::atomic_time::delta_seconds;
/// use tanmatra::bridge::{SimulationClock, TimeContext};
///
/// let prev = TimeContext::real_time(1000.0);
/// let now = TimeContext::real_time(1001.0);
/// assert!((delta_seconds(&prev, &now) - 1.0).abs() < 0.001);
///
/// // Pausing mid-interval keeps the time simulated before the pause.
/// let clock = SimulationClock::new(0.0);
/// let prev = TimeContext::from_simulation_clock(&clock, 100.0);
/// let paused = clock.pause(150.0);
/// let now = TimeContext::from_simulation_clock(&paused, 200.0);
/// assert!((delta_seconds(&prev, &now) - 50.0).abs() < 0.001);
/// ```
#[must_use]
#[inline]
pub fn delta_seconds(prev: &TimeContext, now: &TimeContext) -> f64 {
    if prev.is_paused() && now.is_paused() {
        return 0.0;
    }
    if prev.is_real_time() != now.is_real_time() {
        // Absolute TAI seconds vs. simulation-relative seconds: incomparable.
        return 0.0;
    }
    let dt = now.effective_elapsed_s() - prev.effective_elapsed_s();
    if dt.is_finite() && dt > 0.0 { dt } else { 0.0 }
}

/// Elapsed delta-time in simulation hours between two contexts.
#[must_use]
#[inline]
pub fn delta_hours(prev: &TimeContext, now: &TimeContext) -> f64 {
    delta_seconds(prev, now) / 3600.0
}

#[cfg(test)]
mod tests {
    use super::*;
    use tanmatra::bridge::SimulationClock;

    #[test]
    fn real_time_basics() {
        let ctx = TimeContext::real_time(7200.0); // 2 hours
        assert!((simulation_seconds(&ctx) - 7200.0).abs() < 0.001);
        assert!((simulation_hours(&ctx) - 2.0).abs() < 0.001);
        assert!((time_multiplier(&ctx) - 1.0).abs() < 0.001);
        assert!(!is_paused(&ctx));
    }

    #[test]
    fn simulated_time_scaling() {
        let clock = SimulationClock::new(0.0).set_multiplier(0.0, 10.0);
        let ctx = TimeContext::from_simulation_clock(&clock, 100.0);
        // 100 real seconds at 10× = 1000 sim seconds
        assert!((simulation_seconds(&ctx) - 1000.0).abs() < 0.001);
        assert!((time_multiplier(&ctx) - 10.0).abs() < 0.001);
    }

    #[test]
    fn paused_freezes() {
        let clock = SimulationClock::new(0.0).pause(50.0);
        let ctx = TimeContext::from_simulation_clock(&clock, 200.0);
        assert!(is_paused(&ctx));
        assert!((growth_rate_scale(&ctx)).abs() < 0.001);
        assert!((decay_rate_scale(&ctx)).abs() < 0.001);
    }

    #[test]
    fn circadian_wraps_24h() {
        let ctx = TimeContext::real_time(25.0 * 3600.0);
        let hour = circadian_hour_of_day(&ctx);
        assert!((hour - 1.0).abs() < 0.01);
    }

    #[test]
    fn circadian_noon() {
        let ctx = TimeContext::real_time(12.0 * 3600.0);
        assert!((circadian_hour_of_day(&ctx) - 12.0).abs() < 0.01);
        assert!((circadian_day_fraction(&ctx) - 0.5).abs() < 0.01);
    }

    #[test]
    fn circadian_accelerated() {
        // 10× speed, 1 real hour = 10 sim hours
        let clock = SimulationClock::new(0.0).set_multiplier(0.0, 10.0);
        let ctx = TimeContext::from_simulation_clock(&clock, 3600.0);
        assert!((circadian_hour_of_day(&ctx) - 10.0).abs() < 0.01);
    }

    #[test]
    fn simulation_days_count() {
        let ctx = TimeContext::real_time(3.5 * 86400.0);
        assert!((simulation_days(&ctx) - 3.5).abs() < 0.001);
    }

    #[test]
    fn delta_seconds_basic() {
        let prev = TimeContext::real_time(1000.0);
        let now = TimeContext::real_time(1005.0);
        assert!((delta_seconds(&prev, &now) - 5.0).abs() < 0.001);
    }

    #[test]
    fn delta_seconds_paused_is_zero() {
        let prev = TimeContext::real_time(1000.0);
        let clock = SimulationClock::new(0.0).pause(0.0);
        let now = TimeContext::from_simulation_clock(&clock, 2000.0);
        assert!((delta_seconds(&prev, &now)).abs() < 0.001);
    }

    #[test]
    fn delta_seconds_accelerated() {
        // 5× speed: 10 real seconds = 50 sim seconds
        let clock = SimulationClock::new(0.0).set_multiplier(0.0, 5.0);
        let prev = TimeContext::from_simulation_clock(&clock, 100.0);
        let now = TimeContext::from_simulation_clock(&clock, 110.0);
        assert!((delta_seconds(&prev, &now) - 50.0).abs() < 0.001);
    }

    #[test]
    fn delta_hours_basic() {
        let prev = TimeContext::real_time(0.0);
        let now = TimeContext::real_time(7200.0);
        assert!((delta_hours(&prev, &now) - 2.0).abs() < 0.001);
    }

    #[test]
    fn growth_and_decay_match_multiplier() {
        let clock = SimulationClock::new(0.0).set_multiplier(0.0, 3.0);
        let ctx = TimeContext::from_simulation_clock(&clock, 10.0);
        assert!((growth_rate_scale(&ctx) - 3.0).abs() < 0.001);
        assert!((decay_rate_scale(&ctx) - 3.0).abs() < 0.001);
    }

    #[test]
    fn serde_roundtrip_time_context() {
        let ctx = TimeContext::real_time(12345.0);
        let json = serde_json::to_string(&ctx).unwrap();
        let deser: TimeContext = serde_json::from_str(&json).unwrap();
        assert!((ctx.tai_seconds() - deser.tai_seconds()).abs() < f64::EPSILON);
    }

    #[test]
    fn serde_roundtrip_simulation_clock() {
        let clock = SimulationClock::new(100.0).set_multiplier(100.0, 5.0);
        let json = serde_json::to_string(&clock).unwrap();
        let deser: SimulationClock = serde_json::from_str(&json).unwrap();
        assert!((clock.simulation_time(200.0) - deser.simulation_time(200.0)).abs() < f64::EPSILON);
    }

    #[test]
    fn negative_elapsed_clamped() {
        // If contexts are out of order, delta should be 0
        let prev = TimeContext::real_time(2000.0);
        let now = TimeContext::real_time(1000.0);
        assert!((delta_seconds(&prev, &now)).abs() < 0.001);
    }

    #[test]
    fn delta_seconds_across_pause_boundary() {
        // Regression: a pause between ticks used to drop the whole interval.
        let clock = SimulationClock::new(0.0);
        let prev = TimeContext::from_simulation_clock(&clock, 100.0);
        let paused = clock.pause(150.0);
        let now = TimeContext::from_simulation_clock(&paused, 200.0);
        assert!((delta_seconds(&prev, &now) - 50.0).abs() < 0.001);

        // Resume: time after the resume counts.
        let resumed = paused.resume(200.0);
        let later = TimeContext::from_simulation_clock(&resumed, 210.0);
        assert!((delta_seconds(&now, &later) - 10.0).abs() < 0.001);
    }

    #[test]
    fn delta_seconds_both_paused_zero() {
        let paused = SimulationClock::new(0.0).pause(50.0);
        let a = TimeContext::from_simulation_clock(&paused, 60.0);
        let b = TimeContext::from_simulation_clock(&paused, 500.0);
        assert!(delta_seconds(&a, &b).abs() < f64::EPSILON);
    }

    #[test]
    fn delta_seconds_mixed_realtime_simulated_zero() {
        // Regression: absolute TAI seconds minus sim-elapsed seconds is meaningless.
        let clock = SimulationClock::new(0.0).set_multiplier(0.0, 2.0);
        let sim = TimeContext::from_simulation_clock(&clock, 5000.0); // 10_000 sim s
        let real = TimeContext::real_time(1000.0);
        assert!(delta_seconds(&real, &sim).abs() < f64::EPSILON);
        assert!(delta_seconds(&sim, &real).abs() < f64::EPSILON);
    }

    #[test]
    fn delta_seconds_non_finite_zero() {
        let prev = TimeContext::real_time(0.0);
        let now = TimeContext::real_time(f64::NAN);
        assert!(delta_seconds(&prev, &now).abs() < f64::EPSILON);
        let now = TimeContext::real_time(f64::INFINITY);
        assert!(delta_seconds(&prev, &now).abs() < f64::EPSILON);
    }

    #[test]
    fn circadian_hour_half_open_and_nan_safe() {
        // Regression: rem_euclid rounds tiny negatives up to exactly 24.0.
        let ctx = TimeContext::real_time(-1e-13);
        let hour = circadian_hour_of_day(&ctx);
        assert!((0.0..24.0).contains(&hour), "hour = {hour}");
        assert!(circadian_day_fraction(&ctx) < 1.0);

        for bad in [f64::NAN, f64::INFINITY, f64::NEG_INFINITY] {
            let ctx = TimeContext::real_time(bad);
            assert!(circadian_hour_of_day(&ctx).abs() < f64::EPSILON);
        }

        // Negative elapsed wraps backwards correctly.
        let ctx = TimeContext::real_time(-3600.0);
        assert!((circadian_hour_of_day(&ctx) - 23.0).abs() < 0.001);
    }

    #[test]
    fn rate_scales_reject_negative_and_non_finite() {
        for m in [-2.0, f64::NAN, f64::INFINITY, f64::NEG_INFINITY] {
            let clock = SimulationClock::new(0.0).set_multiplier(0.0, m);
            let ctx = TimeContext::from_simulation_clock(&clock, 10.0);
            assert!(growth_rate_scale(&ctx).abs() < f64::EPSILON, "m = {m}");
            assert!(decay_rate_scale(&ctx).abs() < f64::EPSILON, "m = {m}");
        }
    }
}

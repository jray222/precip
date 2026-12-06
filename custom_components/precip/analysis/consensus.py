"""Multi-provider radar & numeric consensus engine."""

from __future__ import annotations

import math
from dataclasses import dataclass, field

from ..const import (
    PROVIDER_INFO,
    PROVIDER_OPENMETEO,
    PROVIDER_WEIGHTS,
    RADAR_IMAGERY_PROVIDERS,
)
from .motion import ProviderMotionResult, TimelineSlot


@dataclass
class ProviderVote:
    """Normalized per-provider input into the consensus engine."""

    key: str
    name: str
    weight: float
    online: bool
    is_radar: bool
    precip_in_watch: bool = False
    present: bool = False
    at_home: bool = False
    eta_minutes: int | None = None
    duration_minutes: int | None = None
    end_minutes: int | None = None
    peak_dbz: float = 0.0
    mean_dbz: float = 0.0
    echo_coverage_fraction: float = 0.0
    bearing_deg: float | None = None
    speed_kmh: float = 0.0
    trend: str = "steady"
    last_frame_iso: str | None = None
    agrees: bool | None = None


@dataclass
class ConsensusResult:
    """Aggregated multi-provider consensus output."""

    precip_in_watch: bool
    present: bool
    at_home: bool
    eta_minutes: int | None
    duration_minutes: int | None
    end_minutes: int | None
    end_uncertainty_min: int
    peak_dbz: float
    mean_dbz: float
    echo_coverage_fraction: float
    bearing_deg: float | None
    speed_kmh: float
    trend: str
    confidence: float
    disagreement: bool
    independent_agree_count: int
    radar_agree_count: int
    can_notify_approaching: bool
    best_radar_provider: str | None
    votes: list[ProviderVote] = field(default_factory=list)
    timeline: list[TimelineSlot] = field(default_factory=list)


def angular_diff_deg(a: float, b: float) -> float:
    """Shortest angular difference between two compass bearings in [0, 180]."""
    return abs((a - b + 180.0) % 360.0 - 180.0)


def weighted_circular_mean_deg(angles_weights: list[tuple[float, float]]) -> float | None:
    """Compute weighted circular mean of compass angles in degrees."""
    if not angles_weights:
        return None
    sin_sum = sum(w * math.sin(math.radians(a)) for a, w in angles_weights)
    cos_sum = sum(w * math.cos(math.radians(a)) for a, w in angles_weights)
    if abs(sin_sum) < 1e-6 and abs(cos_sum) < 1e-6:
        return None
    return round((math.degrees(math.atan2(sin_sum, cos_sum)) + 360.0) % 360.0, 1)


def vote_from_motion(result: ProviderMotionResult) -> ProviderVote:
    """Convert a ProviderMotionResult into a ProviderVote."""
    info = PROVIDER_INFO.get(result.provider_key, {})
    return ProviderVote(
        key=result.provider_key,
        name=info.get("name", result.provider_key),
        weight=PROVIDER_WEIGHTS.get(result.provider_key, 0.5),
        online=result.online,
        is_radar=result.provider_key in RADAR_IMAGERY_PROVIDERS,
        precip_in_watch=result.precip_in_watch,
        present=result.present_in_alert or result.at_home,
        at_home=result.at_home,
        eta_minutes=result.eta_minutes,
        duration_minutes=result.duration_minutes,
        end_minutes=result.end_minutes,
        peak_dbz=result.peak_dbz,
        mean_dbz=result.mean_path_dbz,
        echo_coverage_fraction=result.echo_coverage_fraction,
        bearing_deg=result.bearing_deg,
        speed_kmh=result.speed_kmh,
        trend=result.trend,
        last_frame_iso=result.last_frame_utc.isoformat() if result.last_frame_utc else None,
    )


def compute_consensus(
    votes: list[ProviderVote],
    motion_by_provider: dict[str, ProviderMotionResult] | None = None,
    has_nws_warning: bool = False,
) -> ConsensusResult:
    """Aggregate provider votes into weighted consensus with §5 agreement rules."""
    online_votes = [v for v in votes if v.online]
    if not online_votes:
        for v in votes:
            v.agrees = None
        return ConsensusResult(
            precip_in_watch=False,
            present=False,
            at_home=False,
            eta_minutes=None,
            duration_minutes=None,
            end_minutes=None,
            end_uncertainty_min=20,
            peak_dbz=0.0,
            mean_dbz=0.0,
            echo_coverage_fraction=0.0,
            bearing_deg=None,
            speed_kmh=0.0,
            trend="steady",
            confidence=0.0,
            disagreement=False,
            independent_agree_count=0,
            radar_agree_count=0,
            can_notify_approaching=bool(has_nws_warning),
            best_radar_provider=None,
            votes=votes,
            timeline=[],
        )

    total_weight = sum(v.weight for v in online_votes)
    present_votes = [v for v in online_votes if v.present]
    radar_present_votes = [v for v in present_votes if v.is_radar]
    present_weight = sum(v.weight for v in present_votes)

    precip_in_watch = any(v.precip_in_watch for v in online_votes)

    # Select best online radar provider (highest weight, tie-break by frame count)
    online_radars = [v for v in online_votes if v.is_radar]
    best_radar_key: str | None = None
    if online_radars:
        online_radars.sort(key=lambda v: (v.weight, v.peak_dbz), reverse=True)
        best_radar_key = online_radars[0].key

    # Consensus presence: weighted majority OR at least 2 independent sources (with >=1 radar)
    consensus_present = (
        (present_weight >= 0.45 * total_weight and len(radar_present_votes) >= 1)
        or (len(present_votes) >= 2 and len(radar_present_votes) >= 1)
    )
    # Single-radar fallback when user only enabled 1 radar provider and nothing else
    if len(online_votes) == 1 and online_votes[0].is_radar and online_votes[0].present:
        consensus_present = True

    if not consensus_present:
        # Consensus = CLEAR
        agree_weight = 0.0
        for v in online_votes:
            v.agrees = not v.present
            if v.agrees:
                agree_weight += v.weight
        for v in votes:
            if not v.online:
                v.agrees = None

        confidence = round(agree_weight / total_weight, 2) if total_weight > 0 else 0.0
        # Disagreement if at least one source thinks precip is coming while consensus is clear
        disagreement = len(present_votes) > 0 and len(present_votes) < len(online_votes)

        timeline: list[TimelineSlot] = []
        if best_radar_key and motion_by_provider and best_radar_key in motion_by_provider:
            timeline = motion_by_provider[best_radar_key].timeline

        return ConsensusResult(
            precip_in_watch=precip_in_watch,
            present=False,
            at_home=False,
            eta_minutes=None,
            duration_minutes=None,
            end_minutes=None,
            end_uncertainty_min=15,
            peak_dbz=round(max((v.peak_dbz for v in online_votes), default=0.0), 1),
            mean_dbz=0.0,
            echo_coverage_fraction=round(
                max((v.echo_coverage_fraction for v in online_votes), default=0.0), 4
            ),
            bearing_deg=weighted_circular_mean_deg(
                [(v.bearing_deg, v.weight) for v in online_votes if v.bearing_deg is not None]
            ),
            speed_kmh=round(
                sum(v.speed_kmh * v.weight for v in online_votes if v.speed_kmh > 0)
                / max(1e-6, sum(v.weight for v in online_votes if v.speed_kmh > 0)),
                1,
            )
            if any(v.speed_kmh > 0 for v in online_votes)
            else 0.0,
            trend="steady",
            confidence=confidence,
            disagreement=disagreement,
            independent_agree_count=0,
            radar_agree_count=0,
            can_notify_approaching=bool(has_nws_warning),
            best_radar_provider=best_radar_key,
            votes=votes,
            timeline=timeline,
        )

    # Consensus = PRECIP PRESENT (either approaching or at home)
    at_home_weight = sum(v.weight for v in present_votes if v.at_home)
    consensus_at_home = at_home_weight >= 0.5 * present_weight or (
        len([v for v in radar_present_votes if v.at_home]) >= 2
    )

    eta_pairs = [(float(v.eta_minutes), v.weight) for v in present_votes if v.eta_minutes is not None]
    if consensus_at_home:
        consensus_eta = 0
    elif eta_pairs:
        w_sum = sum(w for _, w in eta_pairs)
        consensus_eta = int(round(sum(val * w for val, w in eta_pairs) / w_sum))
    else:
        consensus_eta = 0

    dur_pairs = [
        (float(v.duration_minutes), v.weight)
        for v in present_votes
        if v.duration_minutes is not None
    ]
    if dur_pairs:
        w_sum = sum(w for _, w in dur_pairs)
        consensus_duration: int | None = int(round(sum(val * w for val, w in dur_pairs) / w_sum))
    else:
        consensus_duration = 45

    consensus_end = (consensus_eta or 0) + (consensus_duration or 45)

    bearing_pairs = [
        (v.bearing_deg, v.weight) for v in present_votes if v.bearing_deg is not None
    ]
    consensus_bearing = weighted_circular_mean_deg(bearing_pairs)

    speed_pairs = [(v.speed_kmh, v.weight) for v in present_votes if v.speed_kmh >= 2.0]
    if speed_pairs:
        consensus_speed = round(
            sum(s * w for s, w in speed_pairs) / sum(w for _, w in speed_pairs), 1
        )
    else:
        consensus_speed = 0.0

    # Peak & mean dBZ weighted across radar sources (prefer radar over numeric)
    dbz_sources = radar_present_votes if radar_present_votes else present_votes
    dbz_w = sum(v.weight for v in dbz_sources)
    peak_dbz = round(sum(v.peak_dbz * v.weight for v in dbz_sources) / dbz_w, 1)
    mean_dbz = round(sum(v.mean_dbz * v.weight for v in dbz_sources) / dbz_w, 1)
    coverage = round(
        sum(v.echo_coverage_fraction * v.weight for v in dbz_sources) / dbz_w, 4
    )

    # Trend majority by weight
    trend_weights = {"intensifying": 0.0, "steady": 0.0, "weakening": 0.0}
    for v in present_votes:
        trend_weights[v.trend] = trend_weights.get(v.trend, 0.0) + v.weight
    consensus_trend = max(trend_weights.items(), key=lambda item: item[1])[0]

    # Per-provider agreement check (§5: ETA within ±15 min and bearing within ±45°)
    agree_weight = 0.0
    independent_agree_count = 0
    radar_agree_count = 0

    for v in online_votes:
        if not v.present:
            v.agrees = False
            continue

        eta_ok = (
            v.eta_minutes is not None
            and abs(v.eta_minutes - consensus_eta) <= 15
        )
        if v.key == PROVIDER_OPENMETEO or consensus_bearing is None or v.bearing_deg is None:
            # Open-Meteo is numeric-only (no bearing), or storm is stationary
            bearing_ok = True
        else:
            bearing_ok = angular_diff_deg(v.bearing_deg, consensus_bearing) <= 45.0

        v.agrees = bool(eta_ok and bearing_ok)
        if v.agrees:
            agree_weight += v.weight
            independent_agree_count += 1
            if v.is_radar:
                radar_agree_count += 1

    for v in votes:
        if not v.online:
            v.agrees = None

    confidence = round(min(1.0, agree_weight / total_weight), 2) if total_weight > 0 else 0.0
    disagreement = confidence < 0.7 or any(v.online and not v.agrees for v in online_votes)

    # Uncertainty in minutes scales with duration & inverse confidence
    eta_spread = (
        int(round(max(abs(e - consensus_eta) for e, _ in eta_pairs)))
        if len(eta_pairs) >= 2
        else 15
    )
    end_uncertainty_min = max(10, min(45, max(eta_spread, int(round((1.2 - confidence) * 25)))))

    # Spec §5: Notifications that say rain is coming need >= 2 independent sources to agree
    # (Open-Meteo alone is never enough). Exception: an NWS alert.
    can_notify_approaching = bool(
        has_nws_warning
        or (independent_agree_count >= 2 and radar_agree_count >= 1)
    )

    timeline = []
    if motion_by_provider:
        # Prefer best agreeing radar provider's timeline
        chosen_key = best_radar_key
        for v in online_radars:
            if v.agrees and v.key in motion_by_provider:
                chosen_key = v.key
                break
        if chosen_key and chosen_key in motion_by_provider:
            timeline = motion_by_provider[chosen_key].timeline

    return ConsensusResult(
        precip_in_watch=True,
        present=True,
        at_home=consensus_at_home,
        eta_minutes=consensus_eta,
        duration_minutes=consensus_duration,
        end_minutes=consensus_end,
        end_uncertainty_min=end_uncertainty_min,
        peak_dbz=peak_dbz,
        mean_dbz=mean_dbz,
        echo_coverage_fraction=coverage,
        bearing_deg=consensus_bearing,
        speed_kmh=consensus_speed,
        trend=consensus_trend,
        confidence=confidence,
        disagreement=disagreement,
        independent_agree_count=independent_agree_count,
        radar_agree_count=radar_agree_count,
        can_notify_approaching=can_notify_approaching,
        best_radar_provider=best_radar_key,
        votes=votes,
        timeline=timeline,
    )

"""Tests for multi-provider consensus, severity scoring (incl. winter freezing rain), and AI merge rules."""

from __future__ import annotations

from datetime import UTC, datetime

from custom_components.precip.ai.base import AIVerdict, merge_ai_with_deterministic
from custom_components.precip.analysis.consensus import ProviderVote, compute_consensus
from custom_components.precip.analysis.severity import (
    AlertSummary,
    NumericEnvironment,
    estimate_severity,
)
from custom_components.precip.const import (
    PROVIDER_IEM_NEXRAD,
    PROVIDER_NOAA_MRMS,
    PROVIDER_OPENMETEO,
    PROVIDER_RAINVIEWER,
)


def test_consensus_agreement_and_two_source_rule() -> None:
    """Three radar sources agreeing within ±15 min and ±45° yield high confidence and allow notify."""
    votes = [
        ProviderVote(
            key=PROVIDER_IEM_NEXRAD,
            name="IEM",
            weight=1.0,
            online=True,
            is_radar=True,
            precip_in_watch=True,
            present=True,
            eta_minutes=30,
            duration_minutes=60,
            peak_dbz=46.0,
            bearing_deg=45.0,
            speed_kmh=42.0,
        ),
        ProviderVote(
            key=PROVIDER_NOAA_MRMS,
            name="MRMS",
            weight=1.0,
            online=True,
            is_radar=True,
            precip_in_watch=True,
            present=True,
            eta_minutes=35,
            duration_minutes=55,
            peak_dbz=48.0,
            bearing_deg=52.0,
            speed_kmh=44.0,
        ),
        ProviderVote(
            key=PROVIDER_RAINVIEWER,
            name="RainViewer",
            weight=0.8,
            online=True,
            is_radar=True,
            precip_in_watch=True,
            present=True,
            eta_minutes=25,
            duration_minutes=60,
            peak_dbz=44.0,
            bearing_deg=40.0,
            speed_kmh=40.0,
        ),
    ]

    res = compute_consensus(votes)
    assert res.present is True
    assert res.confidence >= 0.95
    assert res.disagreement is False
    assert res.independent_agree_count == 3
    assert res.can_notify_approaching is True
    assert 28 <= (res.eta_minutes or 0) <= 33


def test_openmeteo_alone_never_notifies() -> None:
    """Open-Meteo numeric model alone must NEVER trigger approaching rain notifications (§5)."""
    votes = [
        ProviderVote(
            key=PROVIDER_RAINVIEWER,
            name="RainViewer",
            weight=0.8,
            online=True,
            is_radar=True,
            precip_in_watch=False,
            present=False,
        ),
        ProviderVote(
            key=PROVIDER_OPENMETEO,
            name="Open-Meteo",
            weight=0.5,
            online=True,
            is_radar=False,
            precip_in_watch=True,
            present=True,
            eta_minutes=30,
            duration_minutes=45,
            peak_dbz=30.0,
        ),
    ]

    res = compute_consensus(votes, has_nws_warning=False)
    assert res.can_notify_approaching is False
    assert res.disagreement is True  # Triggers AI cross-check when model vs radar disagree


def test_severity_scoring_table_and_winter_freezing_rain() -> None:
    """Verify full 0-5 severity table and synthetic winter test (freezing rain at 30 dBZ >= 3) (§8b, §12)."""
    # 0: Drizzle / trace (<20 dBZ)
    s0 = estimate_severity(
        peak_dbz=14.0,
        mean_dbz=10.0,
        echo_coverage_fraction=0.01,
        speed_kmh=15.0,
        present=False,
    )
    assert s0.severity == 0

    # 1: Light rain (25 dBZ)
    s1 = estimate_severity(
        peak_dbz=25.0,
        mean_dbz=22.0,
        echo_coverage_fraction=0.05,
        speed_kmh=25.0,
        present=True,
    )
    assert s1.severity == 1

    # 2: Moderate rain (40 dBZ)
    s2 = estimate_severity(
        peak_dbz=40.0,
        mean_dbz=35.0,
        echo_coverage_fraction=0.1,
        speed_kmh=30.0,
        present=True,
    )
    assert s2.severity == 2

    # §12 MUST: Synthetic winter test — freezing rain at 30 dBZ scores severity >= 3!
    winter_env = NumericEnvironment(
        online=True,
        temperature_c=-1.5,
        dewpoint_c=-2.0,
        freezing_rain_mm=0.8,
        precip_type="freezing_rain",
        weather_code=66,
    )
    s_winter = estimate_severity(
        peak_dbz=30.0,
        mean_dbz=26.0,
        echo_coverage_fraction=0.12,
        speed_kmh=28.0,
        present=True,
        env=winter_env,
    )
    assert s_winter.severity >= 3
    assert "ice" in s_winter.hazards

    # 4: Severe hail core (56 dBZ)
    s4 = estimate_severity(
        peak_dbz=56.0,
        mean_dbz=45.0,
        echo_coverage_fraction=0.15,
        speed_kmh=45.0,
        present=True,
    )
    assert s4.severity == 4
    assert "hail" in s4.hazards

    # 5: Tornado Warning sets un-lowerable floor of 5
    tor_alert = AlertSummary(
        alert_id="urn:oid:2.49.0.1.840.0.tor1",
        event="Tornado Warning",
        severity="Extreme",
        headline="Tornado Warning issued",
        is_warning=True,
    )
    s5 = estimate_severity(
        peak_dbz=42.0,
        mean_dbz=35.0,
        echo_coverage_fraction=0.1,
        speed_kmh=55.0,
        present=True,
        nws_alerts=[tor_alert],
    )
    assert s5.severity == 5
    assert s5.nws_floor == 5
    assert "tornado" in s5.hazards


def test_ai_merge_high_confidence_and_nws_floor_protection() -> None:
    """High-confidence deterministic numbers are kept on AI disagreement, and NWS floor cannot be lowered (§6.4)."""
    votes = [
        ProviderVote(
            key=PROVIDER_IEM_NEXRAD,
            name="IEM",
            weight=1.0,
            online=True,
            is_radar=True,
            precip_in_watch=True,
            present=True,
            eta_minutes=30,
            duration_minutes=45,
            peak_dbz=48.0,
            bearing_deg=45.0,
            speed_kmh=40.0,
        ),
        ProviderVote(
            key=PROVIDER_NOAA_MRMS,
            name="MRMS",
            weight=1.0,
            online=True,
            is_radar=True,
            precip_in_watch=True,
            present=True,
            eta_minutes=30,
            duration_minutes=45,
            peak_dbz=48.0,
            bearing_deg=45.0,
            speed_kmh=40.0,
        ),
    ]
    consensus = compute_consensus(votes)
    assert consensus.confidence >= 0.75

    svr_warn = AlertSummary(
        alert_id="svr-1",
        event="Severe Thunderstorm Warning",
        severity="Severe",
        headline="60 mph wind and quarter size hail",
        is_warning=True,
    )
    sev = estimate_severity(
        peak_dbz=48.0,
        mean_dbz=40.0,
        echo_coverage_fraction=0.15,
        speed_kmh=40.0,
        present=True,
        nws_alerts=[svr_warn],
    )
    assert sev.nws_floor == 4

    # AI mistakenly claims no rain and severity 0
    bad_ai = AIVerdict(
        agrees_with_analysis=False,
        precip_expected=False,
        eta_minutes=None,
        duration_minutes=None,
        intensity="none",
        severity=0,
        severity_reason="Looks clear to me",
        hazards=[],
        end_time_estimate=None,
        precip_type="rain",
        trend="weakening",
        confidence=0.9,
        headline="AI says clear",
        details="AI missed echo",
        model="test-vlm",
    )

    now = datetime(2026, 12, 6, 12, 0, tzinfo=UTC)
    merged = merge_ai_with_deterministic(
        consensus=consensus,
        severity_assessment=sev,
        alerts=[svr_warn],
        ai_verdict=bad_ai,
        now_utc=now,
    )

    # Deterministic numbers preserved, confidence lowered by 0.2, NWS floor 4 respected!
    assert merged.precip_expected is True
    assert merged.eta_minutes == 30
    assert merged.confidence == 0.8
    assert merged.severity >= 4

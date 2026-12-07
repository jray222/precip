"""Base types, response parsing, template fallback, and deterministic merge rules (§6)."""

from __future__ import annotations

import json
import logging
import math
import re
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Any

from ..analysis.consensus import ConsensusResult
from ..analysis.motion import format_motion_text
from ..analysis.palette import dbz_to_intensity_class
from ..analysis.severity import AlertSummary, SeverityAssessment
from ..const import INTENSITIES, SEVERITY_LABELS, VALID_HAZARDS

_LOGGER = logging.getLogger(__name__)


@dataclass
class AIVerdict:
    """Structured output returned by an AI vision backend (§6.3)."""

    agrees_with_analysis: bool
    precip_expected: bool
    eta_minutes: int | None
    duration_minutes: int | None
    intensity: str
    severity: int
    severity_reason: str
    hazards: list[str]
    end_time_estimate: str | None
    precip_type: str
    trend: str
    confidence: float
    headline: str
    details: str
    model: str = "unknown"
    input_tokens: int = 0
    output_tokens: int = 0
    latency_ms: int = 0
    analyzed_at_iso: str = ""


@dataclass
class MergedForecast:
    """Final merged deterministic + AI forecast consumed by entities & notify_engine."""

    precip_expected: bool
    at_home: bool
    eta_minutes: int | None
    duration_minutes: int | None
    end_time_utc: datetime | None
    end_uncertainty_min: int
    intensity: str
    severity: int
    severity_label: str
    severity_reasons: list[str] = field(default_factory=list)
    hazards: list[str] = field(default_factory=list)
    precip_type: str = "rain"
    trend: str = "steady"
    confidence: float = 0.0
    headline: str = "All clear"
    details: str = ""
    ai_used: bool = False
    ai_model: str | None = None
    ai_analyzed_at: str | None = None


class AIBackend(ABC):
    """Abstract interface for AI vision backends."""

    name: str
    model_label: str

    @abstractmethod
    async def async_analyze(
        self,
        composite_png: bytes,
        facts: dict[str, Any],
    ) -> AIVerdict:
        """Analyze annotated radar composite + JSON facts and return structured verdict."""


def _extract_json_dict(raw: dict[str, Any] | str) -> dict[str, Any]:
    """Extract JSON dictionary from a dict or string (handling optional markdown fences)."""
    if isinstance(raw, dict):
        return raw
    text = str(raw)[:16_384].strip()
    fence_match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, flags=re.DOTALL)
    if fence_match:
        text = fence_match.group(1)
    else:
        brace_start = text.find("{")
        brace_end = text.rfind("}")
        if brace_start != -1 and brace_end > brace_start:
            text = text[brace_start : brace_end + 1]
    parsed = json.loads(text)
    if not isinstance(parsed, dict):
        raise ValueError("AI response is not a JSON object")
    return parsed


def _parse_bool(val: Any, default: bool) -> bool:
    if isinstance(val, bool):
        return val
    if isinstance(val, (int, float)):
        return bool(val) if math.isfinite(val) else default
    if isinstance(val, str):
        lowered = val.strip().lower()
        if lowered in ("true", "1", "yes"):
            return True
        if lowered in ("false", "0", "no", "null", "none", ""):
            return False
    return default


def _opt_int(val: Any, low: int = 0, high: int = 360) -> int | None:
    if val is None or val == "" or isinstance(val, bool):
        return None
    try:
        fval = float(val)
        if not math.isfinite(fval):
            return None
        num = int(round(fval))
    except (TypeError, ValueError, OverflowError):
        return None
    return max(low, min(high, num))


def parse_ai_verdict(
    raw: dict[str, Any] | str,
    *,
    model: str,
    input_tokens: int = 0,
    output_tokens: int = 0,
    latency_ms: int = 0,
    now_utc: datetime | None = None,
) -> AIVerdict:
    """Validate and sanitize raw AI structured output into an AIVerdict."""
    data = _extract_json_dict(raw)
    ref = now_utc or datetime.now(tz=UTC)

    intensity_raw = str(data.get("intensity") or "none").lower().strip()
    intensity = intensity_raw if intensity_raw in INTENSITIES else "light"

    sev = _opt_int(data.get("severity", 0), 0, 5)
    if sev is None:
        sev = 0

    raw_hazards = data.get("hazards")
    if isinstance(raw_hazards, str):
        hazard_items: list[Any] = [h.strip() for h in raw_hazards.split(",") if h.strip()]
    elif isinstance(raw_hazards, list):
        hazard_items = raw_hazards
    else:
        hazard_items = []
    hazards = [
        str(h).lower().strip()
        for h in hazard_items
        if str(h).lower().strip() in VALID_HAZARDS
    ]

    p_type_raw = str(data.get("type") or "rain").lower().strip()
    if p_type_raw not in ("rain", "snow", "freezing_rain", "mix", "hail"):
        p_type_raw = "rain"

    trend_raw = str(data.get("trend") or "steady").lower().strip()
    if trend_raw not in ("intensifying", "steady", "weakening"):
        trend_raw = "steady"

    try:
        raw_conf = float(data.get("confidence", 0.7))
        conf = max(0.0, min(1.0, raw_conf)) if math.isfinite(raw_conf) else 0.7
    except (TypeError, ValueError, OverflowError):
        conf = 0.7

    headline = re.sub(r"\s+", " ", str(data.get("headline") or "").strip())[:240]
    details = re.sub(r"\s+", " ", str(data.get("details") or "").strip())[:500]
    sev_reason = re.sub(r"\s+", " ", str(data.get("severity_reason") or "").strip())[:160]
    end_est = str(data.get("end_time_estimate") or "").strip()[:32] or None

    return AIVerdict(
        agrees_with_analysis=_parse_bool(data.get("agrees_with_analysis"), True),
        precip_expected=_parse_bool(data.get("precip_expected"), False),
        eta_minutes=_opt_int(data.get("eta_minutes"), 0, 240),
        duration_minutes=_opt_int(data.get("duration_minutes"), 5, 360),
        intensity=intensity,
        severity=sev,
        severity_reason=sev_reason,
        hazards=hazards,
        end_time_estimate=end_est,
        precip_type=p_type_raw,
        trend=trend_raw,
        confidence=round(conf, 2),
        headline=headline or "Radar analysis complete.",
        details=details,
        model=model,
        input_tokens=max(0, int(input_tokens)),
        output_tokens=max(0, int(output_tokens)),
        latency_ms=max(0, int(latency_ms)),
        analyzed_at_iso=ref.isoformat(),
    )


def build_template_headline(
    consensus: ConsensusResult,
    severity: SeverityAssessment,
    alerts: list[AlertSummary],
    local_now: datetime,
    unit_system: str = "metric",
) -> tuple[str, str]:
    """Generate crisp deterministic plain-English headline & details when AI is skipped or fails."""
    p_noun = {
        "snow": "Snow",
        "freezing_rain": "Freezing rain",
        "mix": "Wintry mix",
    }.get(severity.precip_type, "Rain")

    intensity_word = dbz_to_intensity_class(consensus.peak_dbz).capitalize()
    if intensity_word == "None":
        intensity_word = "Light"

    motion_txt = format_motion_text(
        consensus.bearing_deg, consensus.speed_kmh, unit_system=unit_system
    )

    if not consensus.present:
        if alerts:
            top = alerts[0]
            return (
                f"{top.event} active; no direct precip core on immediate path.",
                top.headline,
            )
        if consensus.precip_in_watch:
            return (
                f"All clear at home; echoes within watch radius ({motion_txt}).",
                "Precipitation detected nearby on radar but current track stays clear of home.",
            )
        return ("All clear — no precipitation nearby.", "All enabled radar sources are clear.")

    dur = consensus.duration_minutes or 45
    eta = consensus.eta_minutes or 0
    end_local = local_now + timedelta(minutes=eta + dur)
    end_str = end_local.strftime("%-I:%M %p") if hasattr(end_local, "strftime") else ""

    if consensus.at_home or eta == 0:
        headline = f"{intensity_word} {p_noun.lower()} overhead, ending ~{end_str}."
    else:
        arr_local = local_now + timedelta(minutes=eta)
        arr_str = arr_local.strftime("%-I:%M %p")
        headline = (
            f"{intensity_word} {p_noun.lower()} arriving in ~{eta} min (~{arr_str}), "
            f"lasting ~{dur} min."
        )

    reasons_str = "; ".join(severity.severity_reasons[:3])
    details = f"Motion: {motion_txt} ({consensus.trend}). {reasons_str}."
    return headline[:240], details[:480]


def merge_ai_with_deterministic(
    *,
    consensus: ConsensusResult,
    severity_assessment: SeverityAssessment,
    alerts: list[AlertSummary],
    ai_verdict: AIVerdict | None,
    now_utc: datetime,
    local_now: datetime | None = None,
    unit_system: str = "metric",
) -> MergedForecast:
    """Merge deterministic radar consensus with optional AI verdict per §6.4 rules."""
    loc_now = local_now or now_utc
    det_headline, det_details = build_template_headline(
        consensus, severity_assessment, alerts, loc_now, unit_system=unit_system
    )
    det_intensity = (
        dbz_to_intensity_class(consensus.peak_dbz) if consensus.present else "none"
    )

    if ai_verdict is None:
        end_utc = (
            now_utc + timedelta(minutes=consensus.end_minutes)
            if consensus.present and consensus.end_minutes is not None
            else None
        )
        return MergedForecast(
            precip_expected=consensus.present,
            at_home=consensus.at_home,
            eta_minutes=consensus.eta_minutes,
            duration_minutes=consensus.duration_minutes,
            end_time_utc=end_utc,
            end_uncertainty_min=consensus.end_uncertainty_min,
            intensity=det_intensity,
            severity=severity_assessment.severity,
            severity_label=severity_assessment.severity_label,
            severity_reasons=list(severity_assessment.severity_reasons),
            hazards=list(severity_assessment.hazards),
            precip_type=severity_assessment.precip_type,
            trend=consensus.trend,
            confidence=consensus.confidence,
            headline=det_headline,
            details=det_details,
            ai_used=False,
        )

    # Check disagreement between AI and deterministic analysis (§6.4)
    eta_mismatch = (
        consensus.eta_minutes is not None
        and ai_verdict.eta_minutes is not None
        and abs(consensus.eta_minutes - ai_verdict.eta_minutes) > 25
    )
    ai_disagrees = (
        not ai_verdict.agrees_with_analysis
        or (ai_verdict.precip_expected != consensus.present)
        or eta_mismatch
    )

    reasons = list(severity_assessment.severity_reasons)
    if ai_verdict.severity_reason and ai_verdict.severity_reason not in reasons:
        reasons.append(ai_verdict.severity_reason)

    merged_hazards = list(severity_assessment.hazards)
    for h in ai_verdict.hazards:
        if h not in merged_hazards:
            merged_hazards.append(h)

    # Severity rule (§6.4): AI may move deterministic score by ±1 at most; NWS floor NEVER lowered
    det_sev = severity_assessment.severity
    clamped_sev = max(det_sev - 1, min(det_sev + 1, ai_verdict.severity))
    final_sev = max(severity_assessment.nws_floor, min(5, max(0, clamped_sev)))

    if ai_disagrees and consensus.confidence >= 0.75:
        # §6.4 MUST rule: keep deterministic numbers, lower confidence by 0.2, and log it
        _LOGGER.warning(
            "AI (%s) disagreed with high-confidence (%.2f) deterministic radar analysis "
            "(det present=%s eta=%s vs AI present=%s eta=%s); keeping deterministic numbers.",
            ai_verdict.model,
            consensus.confidence,
            consensus.present,
            consensus.eta_minutes,
            ai_verdict.precip_expected,
            ai_verdict.eta_minutes,
        )
        final_present = consensus.present
        final_at_home = consensus.at_home
        final_eta = consensus.eta_minutes
        final_dur = consensus.duration_minutes
        final_conf = round(max(0.0, consensus.confidence - 0.2), 2)
        final_intensity = det_intensity
        final_headline = det_headline
        final_details = ai_verdict.details or det_details
    else:
        # Low/moderate deterministic confidence or AI agrees: blend smoothly
        final_present = (
            consensus.at_home
            or (ai_verdict.precip_expected if consensus.confidence < 0.6 else consensus.present)
        )
        final_at_home = consensus.at_home
        if not final_present:
            final_eta = None
            final_dur = None
            final_intensity = "none"
        else:
            if final_at_home:
                final_eta = 0
            elif consensus.eta_minutes is not None and ai_verdict.eta_minutes is not None:
                final_eta = int(round(0.65 * consensus.eta_minutes + 0.35 * ai_verdict.eta_minutes))
            else:
                final_eta = (
                    consensus.eta_minutes
                    if consensus.eta_minutes is not None
                    else ai_verdict.eta_minutes
                )

            if consensus.duration_minutes is not None and ai_verdict.duration_minutes is not None:
                final_dur = int(
                    round(0.65 * consensus.duration_minutes + 0.35 * ai_verdict.duration_minutes)
                )
            else:
                final_dur = consensus.duration_minutes or ai_verdict.duration_minutes or 45

            final_intensity = (
                ai_verdict.intensity
                if ai_verdict.intensity != "none"
                else (det_intensity if det_intensity != "none" else "light")
            )

        final_conf = round(
            min(1.0, max(0.0, 0.6 * consensus.confidence + 0.4 * ai_verdict.confidence)),
            2,
        )
        final_headline = ai_verdict.headline or det_headline
        final_details = ai_verdict.details or det_details

    end_utc = None
    if final_present and final_dur is not None:
        end_utc = now_utc + timedelta(minutes=(final_eta or 0) + final_dur)

    # Preserve winter freezing rain floor >= 3 even after AI merge
    if severity_assessment.precip_type == "freezing_rain" and final_present:
        final_sev = max(3, final_sev)

    return MergedForecast(
        precip_expected=final_present,
        at_home=final_at_home,
        eta_minutes=final_eta,
        duration_minutes=final_dur,
        end_time_utc=end_utc,
        end_uncertainty_min=consensus.end_uncertainty_min,
        intensity=final_intensity,
        severity=final_sev,
        severity_label=SEVERITY_LABELS[final_sev],
        severity_reasons=reasons[:5],
        hazards=merged_hazards,
        precip_type=severity_assessment.precip_type
        if severity_assessment.precip_type != "rain"
        else ai_verdict.precip_type,
        trend=ai_verdict.trend if ai_verdict else consensus.trend,
        confidence=final_conf,
        headline=final_headline[:240],
        details=final_details[:480],
        ai_used=True,
        ai_model=ai_verdict.model,
        ai_analyzed_at=ai_verdict.analyzed_at_iso,
    )

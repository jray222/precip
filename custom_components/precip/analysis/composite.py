"""Annotated radar composite PNG (for AI vision) and animated GIF loop (for camera.precip)."""

from __future__ import annotations

import io
import math
from datetime import datetime, timedelta

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from ..const import CAMERA_IMAGE_SIZE, COMPOSITE_IMAGE_SIZE
from .motion import format_motion_text
from .palette import dbz_to_display_rgba
from .units import convert_distance, distance_unit_label


def _draw_dashed_circle(
    draw: ImageDraw.ImageDraw,
    cx: float,
    cy: float,
    radius: float,
    color: tuple[int, int, int, int],
    width: int = 2,
    segments: int = 36,
) -> None:
    """Draw a clean dashed circle around (cx, cy)."""
    if radius <= 2:
        return
    bbox = [cx - radius, cy - radius, cx + radius, cy + radius]
    step_deg = 360.0 / float(segments)
    for i in range(segments):
        if i % 2 == 0:
            start = i * step_deg
            end = start + step_deg * 0.65
            draw.arc(bbox, start=start, end=end, fill=color, width=width)


def _draw_motion_arrow(
    draw: ImageDraw.ImageDraw,
    cx: float,
    cy: float,
    bearing_deg: float | None,
    speed_kmh: float,
    scale_px: float = 75.0,
) -> None:
    """Draw a storm motion vector arrow indicating direction of travel."""
    if bearing_deg is None or speed_kmh < 2.0:
        return
    rad = math.radians(bearing_deg)
    # Compass 0=N (up -> -y), 90=E (right -> +x)
    ux = math.sin(rad)
    uy = -math.cos(rad)

    length = min(scale_px, max(28.0, speed_kmh * 1.1))
    # Place arrow slightly offset into upper-left quadrant so it doesn't obscure home marker
    ax0 = cx - ux * (length * 0.5)
    ay0 = cy - uy * (length * 0.5)
    ax1 = cx + ux * (length * 0.5)
    ay1 = cy + uy * (length * 0.5)

    arrow_color = (56, 189, 248, 235)
    draw.line([(ax0, ay0), (ax1, ay1)], fill=arrow_color, width=3)

    head_len = 11.0
    angle = math.atan2(ay1 - ay0, ax1 - ax0)
    left_x = ax1 - head_len * math.cos(angle - math.pi / 6.0)
    left_y = ay1 - head_len * math.sin(angle - math.pi / 6.0)
    right_x = ax1 - head_len * math.cos(angle + math.pi / 6.0)
    right_y = ay1 - head_len * math.sin(angle + math.pi / 6.0)
    draw.polygon([(ax1, ay1), (left_x, left_y), (right_x, right_y)], fill=arrow_color)


def _draw_lightning_markers(
    draw: ImageDraw.ImageDraw,
    size: int,
    lightning_points: list[tuple[float, float, float]] | None,
) -> None:
    """Draw bright lightning strike markers at normalized (x_frac, y_frac, intensity) coords."""
    if not lightning_points or size < 160:
        return
    r = max(3, size // 128)
    for x_frac, y_frac, intensity in lightning_points[:30]:
        px = max(r + 2, min(size - r - 2, x_frac * size))
        py = max(r + 2, min(size - r - 2, y_frac * size))
        # High-contrast dark halo + bright yellow/orange lightning diamond
        fill = (254, 240, 138, 255) if intensity < 0.7 else (250, 204, 21, 255)
        outline = (220, 38, 38, 255) if intensity >= 0.8 else (15, 23, 42, 240)
        pts = [
            (px, py - r - 1),
            (px + r, py),
            (px, py + r + 1),
            (px - r, py),
        ]
        draw.polygon(pts, fill=fill, outline=outline)


def _render_radar_square(
    dbz_grid: np.ndarray | None,
    size: int,
    watch_radius_km: float,
    alert_radius_km: float,
    bearing_deg: float | None = None,
    speed_kmh: float = 0.0,
    label_top: str = "",
    label_bottom: str = "",
    is_forecast: bool = False,
    unit_system: str = "metric",
    lightning_points: list[tuple[float, float, float]] | None = None,
) -> Image.Image:
    """Render a single square radar frame with dark basemap, range rings, home pin, and labels."""
    base = Image.new("RGBA", (size, size), (15, 23, 42, 255))
    draw = ImageDraw.Draw(base)
    cx = size / 2.0
    cy = size / 2.0

    # Subtle range crosshair lines
    grid_col = (51, 65, 85, 140)
    draw.line([(cx, 0), (cx, size)], fill=grid_col, width=1)
    draw.line([(0, cy), (size, cy)], fill=grid_col, width=1)

    # Overlay dBZ pixels
    if dbz_grid is not None and dbz_grid.size > 0:
        overlay_np = dbz_to_display_rgba(dbz_grid, alpha=190 if is_forecast else 220)
        overlay_img = Image.fromarray(overlay_np, mode="RGBA").resize(
            (size, size), Image.Resampling.NEAREST
        )
        base = Image.alpha_composite(base, overlay_img)
        draw = ImageDraw.Draw(base)

    # Watch ring (outer) and Alert ring (inner)
    watch_r_px = size * 0.48
    alert_r_px = watch_r_px * min(1.0, max(0.08, alert_radius_km / max(1.0, watch_radius_km)))

    draw.ellipse(
        [cx - watch_r_px, cy - watch_r_px, cx + watch_r_px, cy + watch_r_px],
        outline=(100, 116, 139, 190),
        width=2,
    )
    _draw_dashed_circle(
        draw,
        cx,
        cy,
        alert_r_px,
        color=(251, 191, 36, 220),
        width=2,
    )

    # Lightning strike markers on observed frames
    if not is_forecast and lightning_points:
        _draw_lightning_markers(draw, size, lightning_points)

    # Motion vector arrow
    if size >= 240:
        _draw_motion_arrow(
            draw, cx, cy, bearing_deg, speed_kmh, scale_px=size * 0.16
        )

    # Home marker at center
    pin_r = max(4, size // 85)
    draw.ellipse(
        [cx - pin_r - 2, cy - pin_r - 2, cx + pin_r + 2, cy + pin_r + 2],
        fill=(15, 23, 42, 255),
        outline=(255, 255, 255, 255),
        width=2,
    )
    draw.ellipse(
        [cx - pin_r + 1, cy - pin_r + 1, cx + pin_r - 1, cy + pin_r - 1],
        fill=(56, 189, 248, 255),
    )

    font = ImageFont.load_default()
    if size >= 240:
        # Cardinal labels
        draw.text((cx - 4, 6), "N", fill=(148, 163, 184, 220), font=font)
        draw.text((cx - 4, size - 18), "S", fill=(148, 163, 184, 220), font=font)
        draw.text((8, cy - 6), "W", fill=(148, 163, 184, 220), font=font)
        draw.text((size - 14, cy - 6), "E", fill=(148, 163, 184, 220), font=font)

        # Ring distance labels
        dist_unit = distance_unit_label(unit_system)
        alert_disp = round(convert_distance(alert_radius_km, unit_system))
        watch_disp = round(convert_distance(watch_radius_km, unit_system))
        draw.text(
            (cx + 6, max(18, int(cy - alert_r_px + 4))),
            f"{alert_disp}{dist_unit}",
            fill=(251, 191, 36, 220),
            font=font,
        )
        draw.text(
            (cx + 6, max(4, int(cy - watch_r_px + 4))),
            f"{watch_disp}{dist_unit}",
            fill=(148, 163, 184, 210),
            font=font,
        )

    if label_top:
        draw.rectangle([6, 6, min(size - 6, 16 + len(label_top) * 6), 24], fill=(15, 23, 42, 210))
        draw.text((10, 9), label_top, fill=(241, 245, 249, 255), font=font)

    if is_forecast:
        badge_w = 106
        draw.rectangle(
            [size - badge_w - 8, 6, size - 8, 26],
            fill=(217, 119, 6, 230),
        )
        draw.text((size - badge_w - 2, 10), "FORECAST", fill=(255, 255, 255, 255), font=font)

    if label_bottom:
        draw.rectangle(
            [6, size - 24, min(size - 6, 16 + len(label_bottom) * 6), size - 6],
            fill=(15, 23, 42, 210),
        )
        draw.text((10, size - 20), label_bottom, fill=(203, 213, 225, 255), font=font)

    return base


def build_ai_composite_png(
    *,
    frames: list[tuple[datetime, np.ndarray]],
    provider_name: str,
    watch_radius_km: float,
    alert_radius_km: float,
    bearing_deg: float | None,
    speed_kmh: float,
    size: int = COMPOSITE_IMAGE_SIZE,
    unit_system: str = "metric",
    lightning_points: list[tuple[float, float, float]] | None = None,
) -> bytes:
    """Build 768x768 single annotated composite PNG (main map + 3-frame strip + legend) for AI."""
    canvas = Image.new("RGBA", (size, size), (9, 14, 26, 255))
    draw = ImageDraw.Draw(canvas)
    font = ImageFont.load_default()

    ordered = sorted(frames, key=lambda x: x[0]) if frames else []
    newest_ts = ordered[-1][0] if ordered else None
    newest_grid = ordered[-1][1] if ordered else None

    # Layout inside 768x768:
    # - Top header: y=0..36
    # - Main radar square: 536x536 centered horizontally at y=40..576
    # - Legend bar: right of or below main square
    # - Bottom 3-frame history strip: 3 x 168x168 tiles at y=588..756
    ts_str = newest_ts.strftime("%H:%M UTC") if newest_ts else "No radar frames"
    motion_str = format_motion_text(bearing_deg, speed_kmh, unit_system=unit_system)
    header_txt = f"PRECIP RADAR COMPOSITE | {provider_name} | {ts_str} | Motion: {motion_str}"
    draw.text((14, 12), header_txt, fill=(248, 250, 252, 255), font=font)

    main_size = 532
    main_x = 16
    main_y = 38
    main_img = _render_radar_square(
        newest_grid,
        size=main_size,
        watch_radius_km=watch_radius_km,
        alert_radius_km=alert_radius_km,
        bearing_deg=bearing_deg,
        speed_kmh=speed_kmh,
        label_top=f"NOW ({ts_str})",
        unit_system=unit_system,
        lightning_points=lightning_points,
    )
    canvas.paste(main_img, (main_x, main_y))

    # Right-side dBZ legend & key (x=564..754, y=40..570)
    lx = 564
    ly = 44
    draw.text((lx, ly), "dBZ Scale", fill=(226, 232, 240, 255), font=font)
    legend_stops = [
        ("60+ Extreme", (217, 70, 239, 255)),
        ("55  Hail/Sev", (185, 28, 28, 255)),
        ("50  V.Heavy", (239, 68, 68, 255)),
        ("45  Heavy", (249, 115, 22, 255)),
        ("40  Mod-Hvy", (245, 158, 11, 255)),
        ("35  Moderate", (250, 204, 21, 255)),
        ("28  Light+", (22, 163, 74, 255)),
        ("20  Light", (74, 222, 128, 255)),
        ("15  Drizzle", (56, 189, 248, 255)),
    ]
    for idx, (lbl, col) in enumerate(legend_stops):
        by = ly + 22 + idx * 24
        draw.rectangle([lx, by, lx + 18, by + 16], fill=col, outline=(148, 163, 184, 180))
        draw.text((lx + 24, by + 2), lbl, fill=(203, 213, 225, 255), font=font)

    dist_unit = distance_unit_label(unit_system)
    alert_disp = round(convert_distance(alert_radius_km, unit_system))
    watch_disp = round(convert_distance(watch_radius_km, unit_system))
    key_y = ly + 260
    draw.text((lx, key_y), "Map Key:", fill=(226, 232, 240, 255), font=font)
    draw.text((lx, key_y + 20), "o Center = Home", fill=(56, 189, 248, 255), font=font)
    draw.text(
        (lx, key_y + 38),
        f"-- {alert_disp} {dist_unit} Alert",
        fill=(251, 191, 36, 255),
        font=font,
    )
    draw.text(
        (lx, key_y + 56),
        f"__ {watch_disp} {dist_unit} Watch",
        fill=(148, 163, 184, 255),
        font=font,
    )
    draw.text((lx, key_y + 74), "-> Motion Vec", fill=(56, 189, 248, 255), font=font)
    if lightning_points:
        draw.text((lx, key_y + 92), "<> Lightning", fill=(250, 204, 21, 255), font=font)

    # Bottom 3-frame history strip
    strip_y = 584
    strip_size = 168
    if len(ordered) >= 3:
        idxs = [0, len(ordered) // 2, len(ordered) - 1]
    elif len(ordered) == 2:
        idxs = [0, 0, 1]
    elif len(ordered) == 1:
        idxs = [0, 0, 0]
    else:
        idxs = []

    for slot_i in range(3):
        sx = 16 + slot_i * (strip_size + 16)
        if idxs:
            f_ts, f_grid = ordered[idxs[slot_i]]
            tag = f_ts.strftime("%H:%M")
            sub_img = _render_radar_square(
                f_grid,
                size=strip_size,
                watch_radius_km=watch_radius_km,
                alert_radius_km=alert_radius_km,
                label_top=f"T{slot_i - 2 if slot_i < 2 else ''} {tag}".strip(),
            )
        else:
            sub_img = _render_radar_square(
                None,
                size=strip_size,
                watch_radius_km=watch_radius_km,
                alert_radius_km=alert_radius_km,
                label_top="No Data",
            )
        canvas.paste(sub_img, (sx, strip_y))

    buf = io.BytesIO()
    canvas.convert("RGB").save(buf, format="PNG", optimize=True)
    return buf.getvalue()


def build_camera_gif(
    *,
    real_frames: list[tuple[datetime, np.ndarray]],
    extrapolated_grids: list[tuple[int, np.ndarray]],
    provider_name: str,
    watch_radius_km: float,
    alert_radius_km: float,
    bearing_deg: float | None,
    speed_kmh: float,
    size: int = CAMERA_IMAGE_SIZE,
    unit_system: str = "metric",
    lightning_points: list[tuple[float, float, float]] | None = None,
) -> bytes:
    """Build 512x512 animated GIF loop (~6 real frames + ~4 FORECAST extrapolated frames)."""
    ordered = sorted(real_frames, key=lambda x: x[0])[-6:]
    pil_frames: list[Image.Image] = []
    durations_ms: list[int] = []
    motion_txt = format_motion_text(bearing_deg, speed_kmh, unit_system=unit_system)

    if not ordered:
        empty = _render_radar_square(
            None,
            size=size,
            watch_radius_km=watch_radius_km,
            alert_radius_km=alert_radius_km,
            label_top="Precip · All Clear",
            label_bottom="Waiting for radar frames",
            unit_system=unit_system,
            lightning_points=lightning_points,
        ).convert("RGB")
        buf = io.BytesIO()
        empty.save(buf, format="GIF")
        return buf.getvalue()

    last_ts = ordered[-1][0]
    for idx, (ts, grid) in enumerate(ordered):
        is_last_real = idx == len(ordered) - 1
        img = _render_radar_square(
            grid,
            size=size,
            watch_radius_km=watch_radius_km,
            alert_radius_km=alert_radius_km,
            bearing_deg=bearing_deg,
            speed_kmh=speed_kmh,
            label_top=f"{provider_name} · {ts.strftime('%H:%M UTC')}",
            label_bottom=f"Motion: {motion_txt}",
            is_forecast=False,
            unit_system=unit_system,
            lightning_points=lightning_points if is_last_real else None,
        ).convert("P", palette=Image.Palette.ADAPTIVE, colors=128)
        pil_frames.append(img)
        durations_ms.append(750 if is_last_real else 450)

    for offset_min, grid in extrapolated_grids[:4]:
        fc_ts = last_ts + timedelta(minutes=offset_min)
        img = _render_radar_square(
            grid,
            size=size,
            watch_radius_km=watch_radius_km,
            alert_radius_km=alert_radius_km,
            bearing_deg=bearing_deg,
            speed_kmh=speed_kmh,
            label_top=f"+{offset_min}m ({fc_ts.strftime('%H:%M UTC')})",
            label_bottom=f"Extrapolated · {motion_txt}",
            is_forecast=True,
            unit_system=unit_system,
        ).convert("P", palette=Image.Palette.ADAPTIVE, colors=128)
        pil_frames.append(img)
        durations_ms.append(550)

    # Pause slightly longer on final frame before looping
    if durations_ms:
        durations_ms[-1] = 1100

    buf = io.BytesIO()
    pil_frames[0].save(
        buf,
        format="GIF",
        save_all=True,
        append_images=pil_frames[1:],
        duration=durations_ms,
        loop=0,
        optimize=True,
    )
    return buf.getvalue()

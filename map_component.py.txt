"""Interactive OpenStreetMap/Folium location picker and static map renderer for PDF reports."""
from __future__ import annotations

import io
import math

import folium
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import requests
from PIL import Image, ImageDraw

DEFAULT_LAT = 40.8027
DEFAULT_LON = 29.4307
DEFAULT_ZOOM = 14


def build_location_map(
    lat: float,
    lon: float,
    building_label: str = "",
    zoom: int = DEFAULT_ZOOM,
) -> folium.Map:
    """Create a Folium OpenStreetMap centered on (lat, lon) with a pin marker."""
    fmap = folium.Map(
        location=[lat, lon],
        zoom_start=zoom,
        tiles="OpenStreetMap",
        control_scale=True,
    )
    popup_text = f"{building_label} ({lat:.6f}, {lon:.6f})" if building_label else f"{lat:.6f}, {lon:.6f}"
    folium.Marker(
        location=[lat, lon],
        popup=folium.Popup(popup_text, max_width=260),
        tooltip="Seçilen Bina Konumu",
        icon=folium.Icon(color="red", icon="building", prefix="fa"),
    ).add_to(fmap)
    folium.Circle(
        location=[lat, lon],
        radius=35,
        color="#2463a0",
        fill=True,
        fill_opacity=0.14,
        weight=1.5,
    ).add_to(fmap)
    return fmap


def _latlon_to_tile_xy(lat: float, lon: float, zoom: int) -> tuple[float, float]:
    lat_rad = math.radians(max(-85.0511, min(85.0511, lat)))
    n = 2.0 ** zoom
    xtile = (lon + 180.0) / 360.0 * n
    ytile = (1.0 - math.asinh(math.tan(lat_rad)) / math.pi) / 2.0 * n
    return xtile, ytile


def _draw_fallback_map(lat: float, lon: float, building_label: str = "") -> bytes:
    """Offline-safe schematic coordinate map fallback when OSM tiles cannot be fetched."""
    fig, ax = plt.subplots(figsize=(6.2, 3.8), dpi=180)
    fig.patch.set_facecolor("#f7fafe")
    ax.set_facecolor("#eef4fa")

    span = 0.008
    ax.set_xlim(lon - span, lon + span)
    ax.set_ylim(lat - span * 0.62, lat + span * 0.62)
    ax.grid(True, linestyle="--", linewidth=0.6, color="#b6c7d9")

    ax.scatter([lon], [lat], s=140, color="#c62828", edgecolor="white", linewidth=2.0, zorder=5)
    label = building_label.strip() or "Bina Konumu"
    ax.annotate(
        f"{label}\n({lat:.6f}, {lon:.6f})",
        xy=(lon, lat),
        xytext=(12, 14),
        textcoords="offset points",
        fontsize=8.5,
        fontweight="bold",
        color="#17283f",
        bbox=dict(boxstyle="round,pad=0.35", facecolor="white", edgecolor="#9cb5ce", alpha=0.95),
        arrowprops=dict(arrowstyle="->", color="#c62828", lw=1.2),
    )
    ax.set_xlabel("Boylam (°)", fontsize=8.5, color="#334a62")
    ax.set_ylabel("Enlem (°)", fontsize=8.5, color="#334a62")
    ax.set_title("Bina Konumu (Koordinat Şeması)", fontsize=9.5, fontweight="bold", color="#16293f")
    ax.tick_params(labelsize=7.5, colors="#4d647b")

    plt.tight_layout()
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=180, facecolor=fig.get_facecolor())
    plt.close(fig)
    return buf.getvalue()


def render_static_map_png(
    lat: float,
    lon: float,
    building_label: str = "",
    zoom: int = 16,
    width: int = 640,
    height: int = 380,
    timeout: float = 4.0,
) -> bytes:
    """Render a static OpenStreetMap tile image centered on (lat, lon) with a pin marker."""
    tile_size = 256
    cx, cy = _latlon_to_tile_xy(lat, lon, zoom)
    tx_center, ty_center = int(math.floor(cx)), int(math.floor(cy))
    n = 1 << zoom

    cols = range(tx_center - 1, tx_center + 2)
    rows = range(ty_center - 1, ty_center + 2)
    mosaic = Image.new("RGB", (tile_size * 3, tile_size * 3), (235, 241, 248))

    headers = {"User-Agent": "CE491-BuildingDamageAssessment/7.0 (academic project)"}
    fetched = 0
    for row_idx, ty in enumerate(rows):
        if ty < 0 or ty >= n:
            continue
        for col_idx, tx in enumerate(cols):
            tx_wrap = tx % n
            url = f"https://tile.openstreetmap.org/{zoom}/{tx_wrap}/{ty}.png"
            try:
                resp = requests.get(url, headers=headers, timeout=timeout)
                if resp.ok:
                    tile = Image.open(io.BytesIO(resp.content)).convert("RGB")
                    mosaic.paste(tile, (col_idx * tile_size, row_idx * tile_size))
                    fetched += 1
            except Exception:
                continue

    if fetched == 0:
        return _draw_fallback_map(lat, lon, building_label)

    px = int(round((cx - (tx_center - 1)) * tile_size))
    py = int(round((cy - (ty_center - 1)) * tile_size))

    left = max(0, min(mosaic.width - width, px - width // 2))
    top = max(0, min(mosaic.height - height, py - height // 2))
    cropped = mosaic.crop((left, top, left + width, top + height))

    pin_x = px - left
    pin_y = py - top
    draw = ImageDraw.Draw(cropped, "RGBA")

    # Outer translucent halo
    draw.ellipse((pin_x - 22, pin_y - 22, pin_x + 22, pin_y + 22), fill=(36, 99, 160, 55), outline=(36, 99, 160, 180), width=2)
    # Teardrop pin
    draw.polygon([(pin_x, pin_y), (pin_x - 10, pin_y - 20), (pin_x + 10, pin_y - 20)], fill=(198, 40, 40, 245))
    draw.ellipse((pin_x - 11, pin_y - 31, pin_x + 11, pin_y - 9), fill=(198, 40, 40, 250), outline=(255, 255, 255, 255), width=2)
    draw.ellipse((pin_x - 4, pin_y - 24, pin_x + 4, pin_y - 16), fill=(255, 255, 255, 255))

    # Bottom attribution & coordinate bar
    draw.rectangle((0, height - 24, width, height), fill=(22, 41, 63, 210))
    coord_text = f"Koordinat: {lat:.6f}, {lon:.6f}  |  OpenStreetMap"
    draw.text((10, height - 18), coord_text, fill=(255, 255, 255, 245))

    buf = io.BytesIO()
    cropped.save(buf, format="PNG")
    return buf.getvalue()

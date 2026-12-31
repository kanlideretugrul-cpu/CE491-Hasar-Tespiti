"""Dynamic 3D representative building visualization (interactive HTML5 + PDF PNG)."""
from __future__ import annotations

import html
import io
import json
import math

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d.art3d import Poly3DCollection


GRADE_ACCENTS = {
    "Hasarsız": "#087f72",
    "Az hasarlı": "#2673aa",
    "Orta hasarlı": "#ad6b12",
    "Ağır hasarlı": "#c34b18",
    "Acil yıktırılacak": "#b42336",
    "Yıkık": "#762437",
}

STORY_HEIGHT_M = 3.0


def building_dimensions(floors: int | float, base_area: float, aspect_ratio: float = 1.25) -> dict:
    """Compute representative rectangular building dimensions from floor count and base area."""
    safe_floors = max(1, min(40, int(round(floors or 1))))
    safe_area = max(16.0, float(base_area or 100.0))
    ratio = max(1.0, min(2.0, float(aspect_ratio)))
    width = math.sqrt(safe_area * ratio)
    depth = safe_area / width
    height = safe_floors * STORY_HEIGHT_M
    return {
        "floors": safe_floors,
        "base_area": safe_area,
        "width_m": round(width, 2),
        "depth_m": round(depth, 2),
        "story_height_m": STORY_HEIGHT_M,
        "total_height_m": round(height, 2),
    }


def building_3d_html(
    floors: int,
    base_area: float,
    building_name: str = "",
    building_code: str = "",
    damage_grade: str | None = None,
    height_px: int = 440,
) -> str:
    """Return a self-contained interactive 3D HTML5 Canvas widget (zero external CDNs)."""
    dims = building_dimensions(floors, base_area)
    accent = GRADE_ACCENTS.get(damage_grade or "", "#2463a0")
    title = building_name.strip() or "Temsili 3B Bina Modeli"
    code = building_code.strip()
    label_text = f"{code} · {title}" if code else title
    grade_badge = damage_grade or "Ön Model"

    payload = json.dumps(
        {
            "floors": dims["floors"],
            "baseArea": dims["base_area"],
            "widthM": dims["width_m"],
            "depthM": dims["depth_m"],
            "storyHeightM": dims["story_height_m"],
            "totalHeightM": dims["total_height_m"],
            "accent": accent,
            "grade": damage_grade or "",
        }
    )

    return f"""<!DOCTYPE html>
<html lang="tr">
<head>
<meta charset="utf-8" />
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
    background: transparent;
    overflow: hidden;
    user-select: none;
  }}
  canvas {{touch-action:none}}
  .wrap {{
    position: relative;
    width: 100%;
    height: {height_px}px;
    border-radius: 4px;
    overflow: hidden;
    border: 1px solid #d5e1ee;
    background: radial-gradient(circle at 50% 25%, #f9fbfe 0%, #eaf1f8 58%, #dce7f3 100%);
  }}
  canvas {{
    display: block;
    width: 100%;
    height: 100%;
    cursor: grab;
  }}
  canvas:active {{ cursor: grabbing; }}
  .hud-top {{
    position: absolute;
    top: 10px;
    left: 12px;
    right: 12px;
    display: flex;
    justify-content: space-between;
    align-items: flex-start;
    gap: 8px;
    pointer-events: none;
  }}
  .hud-card {{
    background: rgba(255, 255, 255, 0.9);
    backdrop-filter: blur(6px);
    border: 1px solid rgba(203, 217, 232, 0.9);
    border-radius: 4px;
    padding: 7px 11px;
    box-shadow: 0 3px 12px rgba(23, 40, 63, 0.08);
  }}
  .hud-title {{
    font-size: 12.5px;
    font-weight: 700;
    color: #16293f;
    line-height: 1.25;
  }}
  .hud-sub {{
    font-size: 11px;
    color: #4f647a;
    margin-top: 2px;
  }}
  .badge {{
    background: {html.escape(accent)};
    color: #fff;
    font-size: 11px;
    font-weight: 700;
    padding: 5px 10px;
    border-radius: 4px;
    white-space: nowrap;
    box-shadow: 0 3px 10px rgba(23, 40, 63, 0.16);
  }}
  .hud-bottom {{
    position: absolute;
    bottom: 10px;
    left: 12px;
    right: 12px;
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 8px;
    pointer-events: none;
  }}
  .hint {{
    background: rgba(255, 255, 255, 0.85);
    border: 1px solid rgba(203, 217, 232, 0.85);
    border-radius: 4px;
    padding: 4px 8px;
    font-size: 10.5px;
    color: #52677d;
  }}
  .controls {{
    display: flex;
    gap: 5px;
    pointer-events: auto;
  }}
  .controls button {{
    border: 1px solid #c6d6e6;
    background: rgba(255, 255, 255, 0.94);
    color: #18304a;
    border-radius: 4px;
    padding: 5px 9px;
    font-size: 11.5px;
    font-weight: 600;
    cursor: pointer;
    transition: background 0.15s, border-color 0.15s;
  }}
  .controls button:hover {{
    background: #eef5fc;
    border-color: #2463a0;
  }}
  @media(max-width:440px) {{
    .hint {{display:none}}
    .hud-bottom {{justify-content:center}}
    .hud-title {{overflow-wrap:anywhere}}
    .hud-top {{flex-wrap:wrap}}
  }}
</style>
</head>
<body>
<div class="wrap">
  <canvas id="scene"></canvas>
  <div class="hud-top">
    <div class="hud-card">
      <div class="hud-title">{html.escape(label_text)}</div>
      <div class="hud-sub">{dims["floors"]} Kat · {dims["width_m"]:.1f} × {dims["depth_m"]:.1f} m ({dims["base_area"]:.0f} m²) · H ≈ {dims["total_height_m"]:.1f} m</div>
    </div>
    <div class="badge">{html.escape(grade_badge)}</div>
  </div>
  <div class="hud-bottom">
    <div class="hint">Sürükle: Döndür · Tekerlek: Yakınlaştır / Uzaklaştır</div>
    <div class="controls">
      <button id="toggleRot" title="Otomatik dönüşü aç/kapat">⏸ Durdur</button>
      <button id="zoomIn" title="Yakınlaştır">+</button>
      <button id="zoomOut" title="Uzaklaştır">−</button>
      <button id="resetView" title="Görünümü sıfırla">↺ Sıfırla</button>
    </div>
  </div>
</div>

<script>
(() => {{
  const CFG = {payload};
  const canvas = document.getElementById("scene");
  const ctx = canvas.getContext("2d");

  let dpr = Math.min(window.devicePixelRatio || 1, 2);
  let W = 600, H = 420;
  function resize() {{
    const rect = canvas.getBoundingClientRect();
    W = Math.max(200, rect.width);
    H = Math.max(200, rect.height);
    canvas.width = Math.round(W * dpr);
    canvas.height = Math.round(H * dpr);
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  }}
  resize();
  window.addEventListener("resize", resize);

  // Camera state
  let yaw = 0.65;
  let pitch = 0.42;
  let zoom = 1.0;
  let autoRotate = !window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  let dragging = false;
  let lastX = 0, lastY = 0;

  // Normalize building scale to fit viewport nicely while preserving real W:D:H proportions
  const bw = CFG.widthM;
  const bd = CFG.depthM;
  const bh = CFG.totalHeightM;
  const maxDim = Math.max(bw, bd, bh, 12);
  const scaleNorm = 10.0 / maxDim;
  const sx = bw * scaleNorm;
  const sz = bd * scaleNorm;
  const sy = bh * scaleNorm;
  const floorH = sy / CFG.floors;

  const lightDir = norm3([0.55, 0.82, 0.48]);

  function norm3(v) {{
    const l = Math.hypot(v[0], v[1], v[2]) || 1;
    return [v[0]/l, v[1]/l, v[2]/l];
  }}
  function sub3(a, b) {{ return [a[0]-b[0], a[1]-b[1], a[2]-b[2]]; }}
  function cross3(a, b) {{
    return [a[1]*b[2]-a[2]*b[1], a[2]*b[0]-a[0]*b[2], a[0]*b[1]-a[1]*b[0]];
  }}
  function dot3(a, b) {{ return a[0]*b[0] + a[1]*b[1] + a[2]*b[2]; }}

  function shadeColor(rgb, factor, alpha=1) {{
    const r = Math.max(0, Math.min(255, Math.round(rgb[0] * factor)));
    const g = Math.max(0, Math.min(255, Math.round(rgb[1] * factor)));
    const b = Math.max(0, Math.min(255, Math.round(rgb[2] * factor)));
    return alpha < 1 ? `rgba(${{r}},${{g}},${{b}},${{alpha}})` : `rgb(${{r}},${{g}},${{b}})`;
  }}

  function addBox(polys, x0, y0, z0, x1, y1, z1, rgb, stroke="rgba(30,52,76,0.22)", alpha=1) {{
    const v = [
      [x0,y0,z0], [x1,y0,z0], [x1,y1,z0], [x0,y1,z0],
      [x0,y0,z1], [x1,y0,z1], [x1,y1,z1], [x0,y1,z1],
    ];
    const faces = [
      [4,5,6,7], // +Z front
      [1,0,3,2], // -Z back
      [5,1,2,6], // +X right
      [0,4,7,3], // -X left
      [3,7,6,2], // +Y top
      [0,1,5,4], // -Y bottom
    ];
    for (const f of faces) {{
      polys.push({{ pts: f.map(i => v[i]), rgb, stroke, alpha }});
    }}
  }}

  function buildGeometry() {{
    const polys = [];
    const hx = sx / 2;
    const hz = sz / 2;

    // Foundation plinth
    addBox(polys, -hx*1.08, -0.22, -hz*1.08, hx*1.08, 0, hz*1.08, [162, 176, 192], "rgba(30,52,76,0.28)");

    // Illustrative 4 x 3 grid, independent of element findings.
    const xs = [-hx, -hx/3, hx/3, hx], zs = [-hz, 0, hz];
    const t = Math.min(.09, floorH*.08, sx*.025, sz*.03);
    const beam = Math.min(.21, floorH*.15);
    for (const x of xs) for (const z of zs) {{
      addBox(polys,x-t,0,z-t,x+t,sy,z+t,[143,163,184]);
    }}
    for (let i=1; i<=CFG.floors; ++i) {{
      const y=i*floorH, bottom=y-beam;
      for (const x of xs) {{
        addBox(polys,x-t,bottom,-hz,x+t,y-t,hz,[30,73,118]);
      }}
      for (const z of zs) {{
        addBox(polys,-hx,bottom,z-t,hx,y-t,z+t,[30,73,118]);
      }}
      addBox(polys,-hx-t,y-t,-hz-t,hx+t,y,hz+t,[230,236,242],"rgba(70,97,124,.22)",.52);
    }}
    return polys;
  }}

  const geometry = buildGeometry();

  function project(p) {{
    // Center vertically around building midpoint
    const x = p[0];
    const y = p[1] - sy * 0.45;
    const z = p[2];

    const cy = Math.cos(yaw), syaw = Math.sin(yaw);
    const rx = x * cy - z * syaw;
    const rz = x * syaw + z * cy;

    const cp = Math.cos(pitch), sp = -Math.sin(pitch);
    const ry = y * cp - rz * sp;
    const rz2 = y * sp + rz * cp;

    const camDist = 21.5 / zoom;
    const depth = camDist + rz2;
    const fov = Math.min(W, H) * 1.13;
    const k = fov / Math.max(2.0, depth);
    return [W * 0.5 + rx * k, H * 0.54 - ry * k, depth];
  }}

  function drawGrid() {{
    const gridR = Math.max(sx, sz) * 0.95 + 1.8;
    const steps = 8;
    ctx.strokeStyle = "rgba(74, 105, 138, 0.18)";
    ctx.lineWidth = 1;
    for (let i = -steps; i <= steps; i++) {{
      const t = (i / steps) * gridR;
      const a1 = project([t, -0.22, -gridR]);
      const a2 = project([t, -0.22, gridR]);
      ctx.beginPath(); ctx.moveTo(a1[0], a1[1]); ctx.lineTo(a2[0], a2[1]); ctx.stroke();

      const b1 = project([-gridR, -0.22, t]);
      const b2 = project([gridR, -0.22, t]);
      ctx.beginPath(); ctx.moveTo(b1[0], b1[1]); ctx.lineTo(b2[0], b2[1]); ctx.stroke();
    }}

    // North marker
    const n0 = project([0, -0.22, -gridR - 0.5]);
    ctx.fillStyle = "#245a8c";
    ctx.font = "700 11px sans-serif";
    ctx.textAlign = "center";
    ctx.fillText("K (N)", n0[0], n0[1]);
  }}

  function render() {{
    ctx.clearRect(0, 0, W, H);
    drawGrid();

    const drawList = [];
    for (const poly of geometry) {{
      const proj = poly.pts.map(project);
      // Backface culling in screen space
      const ax = proj[1][0] - proj[0][0], ay = proj[1][1] - proj[0][1];
      const bx = proj[2][0] - proj[0][0], by = proj[2][1] - proj[0][1];
      if (ax * by - ay * bx < 0) continue;

      const avgDepth = proj.reduce((s, p) => s + p[2], 0) / proj.length;
      const n = norm3(cross3(sub3(poly.pts[1], poly.pts[0]), sub3(poly.pts[2], poly.pts[0])));
      const diffuse = Math.max(0, dot3(n, lightDir));
      const factor = 0.62 + 0.42 * diffuse;
      drawList.push({{ proj, avgDepth, fill: shadeColor(poly.rgb, factor, poly.alpha), stroke: poly.stroke }});
    }}

    drawList.sort((a, b) => b.avgDepth - a.avgDepth);

    for (const item of drawList) {{
      ctx.beginPath();
      ctx.moveTo(item.proj[0][0], item.proj[0][1]);
      for (let i = 1; i < item.proj.length; i++) {{
        ctx.lineTo(item.proj[i][0], item.proj[i][1]);
      }}
      ctx.closePath();
      ctx.fillStyle = item.fill;
      ctx.fill();
      if (item.stroke) {{
        ctx.strokeStyle = item.stroke;
        ctx.lineWidth = 0.8;
        ctx.stroke();
      }}
    }}
  }}

  function tick() {{
    if (autoRotate && !dragging) {{
      yaw += 0.0055;
    }}
    render();
    requestAnimationFrame(tick);
  }}
  requestAnimationFrame(tick);

  // Mouse & touch interaction
  canvas.addEventListener("pointerdown", (e) => {{
    dragging = true;
    lastX = e.clientX;
    lastY = e.clientY;
    canvas.setPointerCapture(e.pointerId);
  }});
  canvas.addEventListener("pointermove", (e) => {{
    if (!dragging) return;
    const dx = e.clientX - lastX;
    const dy = e.clientY - lastY;
    lastX = e.clientX;
    lastY = e.clientY;
    yaw += dx * 0.01;
    pitch = Math.max(0.08, Math.min(1.28, pitch + dy * 0.008));
  }});
  canvas.addEventListener("pointerup", () => {{ dragging = false; }});
  canvas.addEventListener("pointercancel", () => {{ dragging = false; }});
  canvas.addEventListener("wheel", (e) => {{
    e.preventDefault();
    const factor = e.deltaY < 0 ? 1.1 : 0.91;
    zoom = Math.max(0.45, Math.min(2.6, zoom * factor));
  }}, {{ passive: false }});

  const btnToggle = document.getElementById("toggleRot");
  if (!autoRotate) btnToggle.textContent = "▶ Döndür";
  btnToggle.addEventListener("click", () => {{
    autoRotate = !autoRotate;
    btnToggle.textContent = autoRotate ? "⏸ Durdur" : "▶ Döndür";
  }});
  document.getElementById("zoomIn").addEventListener("click", () => {{
    zoom = Math.min(2.6, zoom * 1.18);
  }});
  document.getElementById("zoomOut").addEventListener("click", () => {{
    zoom = Math.max(0.45, zoom / 1.18);
  }});
  document.getElementById("resetView").addEventListener("click", () => {{
    yaw = 0.65; pitch = 0.42; zoom = 1.0;
    autoRotate = true;
    btnToggle.textContent = "⏸ Durdur";
  }});
}})();
</script>
</body>
</html>"""


def _box_faces(x0: float, y0: float, z0: float, x1: float, y1: float, z1: float):
    v = [
        (x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0),
        (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1),
    ]
    return [
        [v[0], v[1], v[2], v[3]],
        [v[4], v[5], v[6], v[7]],
        [v[0], v[1], v[5], v[4]],
        [v[2], v[3], v[7], v[6]],
        [v[1], v[2], v[6], v[5]],
        [v[4], v[7], v[3], v[0]],
    ]


def render_building_3d_png(
    floors: int,
    base_area: float,
    building_name: str = "",
    damage_grade: str | None = None,
) -> bytes:
    """Render a crisp 3D isometric building PNG image for the PDF report."""
    dims = building_dimensions(floors, base_area)
    w = dims["width_m"]
    d = dims["depth_m"]
    h = dims["total_height_m"]
    n_floors = dims["floors"]
    accent = GRADE_ACCENTS.get(damage_grade or "", "#2463a0")

    fig = plt.figure(figsize=(6.2, 4.4), dpi=200)
    fig.patch.set_facecolor("#f7fafe")
    ax = fig.add_subplot(111, projection="3d")
    ax.set_facecolor("#f7fafe")

    # Plinth
    plinth = Poly3DCollection(
        _box_faces(-w * 0.56, -d * 0.56, -0.5, w * 0.56, d * 0.56, 0.0),
        facecolors="#b0c0d2",
        edgecolors="#5a728a",
        linewidths=0.6,
        alpha=0.95,
    )
    ax.add_collection3d(plinth)

    # Stories
    story_h = h / n_floors
    for f in range(n_floors):
        z0 = f * story_h
        z1 = (f + 1) * story_h
        slab_z = z1 - min(0.32, story_h * 0.14)
        body = Poly3DCollection(
            _box_faces(-w / 2, -d / 2, z0, w / 2, d / 2, slab_z),
            facecolors="#dce6f1",
            edgecolors="#6a8198",
            linewidths=0.45,
            alpha=0.96,
        )
        ax.add_collection3d(body)
        slab = Poly3DCollection(
            _box_faces(-w / 2 - 0.12, -d / 2 - 0.12, slab_z, w / 2 + 0.12, d / 2 + 0.12, z1),
            facecolors="#9bb0c6",
            edgecolors="#4d657d",
            linewidths=0.5,
            alpha=0.98,
        )
        ax.add_collection3d(slab)

    # Rooftop accent parapet
    parapet = Poly3DCollection(
        _box_faces(-w / 2 - 0.12, -d / 2 - 0.12, h, w / 2 + 0.12, d / 2 + 0.12, h + 0.7),
        facecolors=accent,
        edgecolors="#21384f",
        linewidths=0.6,
        alpha=0.95,
    )
    ax.add_collection3d(parapet)

    # Window lines on visible facades (+X and -Y)
    cols_x = max(2, min(6, int(round(w / 4.2))))
    cols_y = max(2, min(5, int(round(d / 4.2))))
    for f in range(n_floors):
        z0 = f * story_h + story_h * 0.25
        z1 = (f + 1) * story_h - story_h * 0.25
        if z1 <= z0:
            continue
        for i in range(cols_x):
            x0 = -w / 2 + (i + 0.18) * (w / cols_x)
            x1 = -w / 2 + (i + 0.82) * (w / cols_x)
            win = Poly3DCollection(
                [[(x0, -d / 2 - 0.04, z0), (x1, -d / 2 - 0.04, z0), (x1, -d / 2 - 0.04, z1), (x0, -d / 2 - 0.04, z1)]],
                facecolors="#487ba8",
                edgecolors="#294c6c",
                linewidths=0.35,
                alpha=0.88,
            )
            ax.add_collection3d(win)
        for j in range(cols_y):
            y0 = -d / 2 + (j + 0.18) * (d / cols_y)
            y1 = -d / 2 + (j + 0.82) * (d / cols_y)
            win = Poly3DCollection(
                [[(w / 2 + 0.04, y0, z0), (w / 2 + 0.04, y1, z0), (w / 2 + 0.04, y1, z1), (w / 2 + 0.04, y0, z1)]],
                facecolors="#3b6992",
                edgecolors="#22415d",
                linewidths=0.35,
                alpha=0.88,
            )
            ax.add_collection3d(win)

    span = max(w, d) * 0.8
    ax.set_xlim(-span, span)
    ax.set_ylim(-span, span)
    ax.set_zlim(-0.5, max(h + 2.5, span * 1.15))
    ax.set_box_aspect((1.0, 1.0, max(0.75, min(1.5, h / max(w, d, 1.0)))))
    ax.view_init(elev=23, azim=-40)

    ax.set_xlabel("En (m)", fontsize=8, color="#334a62", labelpad=4)
    ax.set_ylabel("Derinlik (m)", fontsize=8, color="#334a62", labelpad=4)
    ax.set_zlabel("Yükseklik (m)", fontsize=8, color="#334a62", labelpad=4)
    ax.tick_params(labelsize=7, colors="#4d647b")

    subtitle = f"{n_floors} Kat | Taban: {w:.1f} x {d:.1f} m ({dims['base_area']:.0f} m²) | Yükseklik: {h:.1f} m"
    title_main = building_name.strip() or "Temsili 3B Bina Modeli"
    if damage_grade:
        subtitle += f" | Durum: {damage_grade}"
    ax.set_title(f"{title_main}\n{subtitle}", fontsize=9.5, fontweight="bold", color="#16293f", pad=8)

    plt.tight_layout()
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=200, facecolor=fig.get_facecolor())
    plt.close(fig)
    return buf.getvalue()

"""Tệp tạo sẵn bộ hình ảnh PNG 2D từ các khối hình học cơ bản cho AlgoSurvivor.

Các hình nhân vật, kẻ địch, đạn, vật phẩm và biểu tượng vũ khí được vẽ ở độ phân giải
gấp 4 lần rồi thu nhỏ mượt bằng bộ lọc LANCZOS để nét vẽ rõ ràng trên cả nền Tối và
nền Sáng mà không phụ thuộc nguồn ảnh bên ngoài.
"""

from __future__ import annotations

import math
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT_DIR = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT_DIR / "assets" / "sprites"

SS = 4  # Vẽ ở kích thước 4x rồi thu nhỏ LANCZOS để đường viền hình học mịn rõ

# Bảng màu phân biệt rõ nhân vật, đạn, vật phẩm và kẻ địch
C_CYAN = (0, 229, 255)
C_MINT = (0, 255, 157)
C_SKY = (56, 189, 248)
C_GOLD = (255, 215, 0)
C_RED = (255, 42, 95)
C_ORANGE = (255, 138, 0)
C_PURPLE = (184, 41, 255)
C_ROSE = (255, 77, 148)
C_DARK_RIM = (10, 14, 28, 248)
C_GLASS_DARK = (16, 24, 46)
C_WHITE = (252, 254, 255, 255)


def _rgba(rgb: tuple[int, int, int], alpha: int = 255) -> tuple[int, int, int, int]:
    return (rgb[0], rgb[1], rgb[2], alpha)


def _mix(
    c1: tuple[int, int, int], c2: tuple[int, int, int], t: float
) -> tuple[int, int, int]:
    t = max(0.0, min(1.0, t))
    return (
        int(c1[0] + (c2[0] - c1[0]) * t),
        int(c1[1] + (c2[1] - c1[1]) * t),
        int(c1[2] + (c2[2] - c1[2]) * t),
    )


def _poly(
    cx: float, cy: float, r: float, sides: int, rot: float = 0.0
) -> list[tuple[float, float]]:
    step = 2.0 * math.pi / sides
    return [
        (cx + math.cos(rot + i * step) * r, cy + math.sin(rot + i * step) * r)
        for i in range(sides)
    ]


def _star(
    cx: float, cy: float, r_out: float, r_in: float, points: int, rot: float = 0.0
) -> list[tuple[float, float]]:
    step = math.pi / points
    pts: list[tuple[float, float]] = []
    for i in range(points * 2):
        r = r_out if i % 2 == 0 else r_in
        ang = rot + i * step
        pts.append((cx + math.cos(ang) * r, cy + math.sin(ang) * r))
    return pts


def _new_canvas(w: int, h: int) -> tuple[Image.Image, ImageDraw.ImageDraw]:
    img = Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0))
    return img, ImageDraw.Draw(img)


def _with_glow(
    base: Image.Image,
    glow_color: tuple[int, int, int],
    blur_radius: float = 5.0,
    glow_alpha: float = 0.65,
) -> Image.Image:
    """Tạo quầng sáng mềm có khoảng đệm rộng tuyệt đối không cắt viền hình vuông."""
    alpha_mask = base.split()[3]
    colored = Image.new("RGBA", base.size, _rgba(glow_color, 0))
    scaled_a = alpha_mask.point(lambda p: int(min(255, p * glow_alpha)))
    colored.putalpha(scaled_a)
    blurred = colored.filter(ImageFilter.GaussianBlur(radius=blur_radius * SS))
    return Image.alpha_composite(blurred, base)


def _draw_faceted_chassis(
    draw: ImageDraw.ImageDraw,
    cx: float,
    cy: float,
    pts: list[tuple[float, float]],
    accent: tuple[int, int, int],
    dark_core: tuple[int, int, int] = C_GLASS_DARK,
    rim_w: float = 2.2,
    bevel_scale: float = 0.72,
    metallic_tint: float = 0.42,
) -> None:
    """Vẽ thân đa giác kính tối/kim loại vát cạnh có phản sáng góc trên-trái."""
    # Lớp nền tối sắc nét bên ngoài tạo tương phản trên cả nền Sáng & Tối
    draw.polygon(pts, fill=_rgba(_mix(dark_core, accent, 0.25), 252))

    # Vẽ từng mặt vát tam giác theo nguồn sáng hướng trên-trái (-0.707, -0.707)
    n = len(pts)
    inner_pts = [
        (cx + (px - cx) * bevel_scale, cy + (py - cy) * bevel_scale) for px, py in pts
    ]
    for i in range(n):
        p0 = pts[i]
        p1 = pts[(i + 1) % n]
        i0 = inner_pts[i]
        i1 = inner_pts[(i + 1) % n]
        mx = (p0[0] + p1[0]) * 0.5 - cx
        my = (p0[1] + p1[1]) * 0.5 - cy
        mlen = math.hypot(mx, my) or 1.0
        # Tích vô hướng với vector ánh sáng góc trên-trái
        ndotl = (mx / mlen) * (-0.707) + (my / mlen) * (-0.707)
        if ndotl > 0.0:
            facet_col = _mix(accent, (255, 255, 255), 0.16 + ndotl * 0.52)
        else:
            facet_col = _mix(accent, dark_core, 0.28 + (-ndotl) * 0.58)
        draw.polygon([p0, p1, i1, i0], fill=_rgba(facet_col, 250))

    # Khoang kính kim loại tối recessed ở giữa để lõi phát sáng bật nổi
    recess_col = _mix(dark_core, accent, metallic_tint * 0.35)
    draw.polygon(inner_pts, fill=_rgba(recess_col, 252))

    # Viền trong ánh kim + viền ngoài đậm chống nhòe trên nền Sáng
    draw.line(
        inner_pts + [inner_pts[0]],
        fill=_rgba(_mix(accent, (255, 255, 255), 0.48), 230),
        width=int(1.25 * SS),
    )
    draw.line(pts + [pts[0]], fill=C_DARK_RIM, width=int(rim_w * SS))


def _draw_energy_core(
    draw: ImageDraw.ImageDraw,
    cx: float,
    cy: float,
    r: float,
    color: tuple[int, int, int],
    white_ratio: float = 0.56,
) -> None:
    """Vẽ lõi năng lượng đa vòng: vòng ngoài bão hòa -> vòng trung gian -> tâm trắng."""
    r1 = r * 1.18
    draw.ellipse([cx - r1, cy - r1, cx + r1, cy + r1], fill=_rgba(color, 130))
    draw.ellipse(
        [cx - r, cy - r, cx + r, cy + r],
        fill=_rgba(_mix(color, (255, 255, 255), 0.35), 255),
        outline=_rgba((255, 255, 255), 235),
        width=max(1, int(0.9 * SS)),
    )
    rw = r * white_ratio
    draw.ellipse([cx - rw, cy - rw, cx + rw, cy + rw], fill=C_WHITE)
    # Điểm lóe specular lệch trên-trái
    sr = max(1.2 * SS, r * 0.24)
    sx = cx - r * 0.28
    sy = cy - r * 0.28
    draw.ellipse([sx - sr, sy - sr, sx + sr, sy + sr], fill=(255, 255, 255, 255))


def _save_ss(img: Image.Image, path: Path, target_w: int, target_h: int) -> None:
    final = img.resize((target_w, target_h), Image.Resampling.LANCZOS)
    final.save(path, format="PNG", optimize=True)


def _load_mono_font(px: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    for name in ("consolab.ttf", "arialbd.ttf", "DejaVuSansMono-Bold.ttf"):
        try:
            return ImageFont.truetype(name, px)
        except OSError:
            continue
    return ImageFont.load_default()


# ---------------------------------------------------------------------------
# P0: NHÂN VẬT & 5 SKIN (72x72 - bán kính hình học vẫn chuẩn 18px, dư đệm glow)
# ---------------------------------------------------------------------------
def _gen_player_skins() -> list[tuple[str, str]]:
    items: list[tuple[str, str]] = []
    specs = [
        ("player_kernel_core.png", "Kernel Core", C_CYAN, C_SKY, "hex"),
        ("player_cyber_hex.png", "Cyber Hex", C_MINT, (45, 212, 191), "double_hex"),
        ("player_quantum_star.png", "Quantum Star", C_PURPLE, C_CYAN, "star8"),
        ("player_matrix_prism.png", "Matrix Prism", (45, 212, 191), C_GOLD, "prism"),
        ("player_golden_architect.png", "Golden Arch", C_GOLD, C_ORANGE, "architect"),
    ]
    size = 72
    c = size * SS / 2.0
    r = 17.8 * SS

    for fname, label, primary, secondary, style in specs:
        img, draw = _new_canvas(size, size)

        # Vòng năng lượng tinh tế đứt đoạn kiểu HUD cơ khí
        aura_r = 22.0 * SS
        for seg in range(4):
            a0 = seg * 90 + 12
            a1 = seg * 90 + 78
            draw.arc(
                [c - aura_r, c - aura_r, c + aura_r, c + aura_r],
                start=a0,
                end=a1,
                fill=_rgba(secondary, 185),
                width=int(1.6 * SS),
            )

        if style == "double_hex":
            outer = _poly(c, c, r + 1.6 * SS, 6, rot=0.0)
            _draw_faceted_chassis(draw, c, c, outer, primary, rim_w=2.1)
            inner = _poly(c, c, r * 0.64, 6, rot=math.pi / 6)
            draw.polygon(inner, fill=_rgba(secondary, 225))
            draw.line(inner + [inner[0]], fill=C_WHITE, width=int(1.3 * SS))
        elif style == "star8":
            pts = _star(c, c, r + 2.6 * SS, r * 0.58, 8, rot=0.0)
            _draw_faceted_chassis(draw, c, c, pts, primary, rim_w=1.9, bevel_scale=0.66)
            mid_r = r * 0.48
            draw.ellipse(
                [c - mid_r, c - mid_r, c + mid_r, c + mid_r],
                fill=_rgba(_mix(C_GLASS_DARK, secondary, 0.45), 250),
                outline=_rgba(secondary, 255),
                width=int(1.6 * SS),
            )
        elif style == "prism":
            outer = _poly(c, c, r + 2.8 * SS, 4, rot=0.0)
            _draw_faceted_chassis(
                draw, c, c, outer, primary, rim_w=2.1, bevel_scale=0.68
            )
            inner = _poly(c, c, r * 0.58, 4, rot=math.pi / 4)
            draw.polygon(inner, fill=_rgba(secondary, 240))
            draw.line(inner + [inner[0]], fill=C_WHITE, width=int(1.4 * SS))
        elif style == "architect":
            ring12 = _poly(c, c, r + 2.2 * SS, 12, rot=0.0)
            _draw_faceted_chassis(
                draw, c, c, ring12, primary, rim_w=2.1, bevel_scale=0.76
            )
            tri1 = _poly(c, c, r * 0.72, 3, rot=-math.pi / 2)
            tri2 = _poly(c, c, r * 0.72, 3, rot=math.pi / 2)
            draw.line(tri1 + [tri1[0]], fill=_rgba(secondary, 255), width=int(1.9 * SS))
            draw.line(tri2 + [tri2[0]], fill=C_WHITE, width=int(1.4 * SS))
        else:  # hex kernel_core
            outer = _poly(c, c, r + 1.2 * SS, 6, rot=0.0)
            _draw_faceted_chassis(
                draw, c, c, outer, primary, rim_w=2.2, bevel_scale=0.68
            )
            # 3 khe truyền năng lượng vi xử lý
            for k in range(3):
                ang = k * (2.0 * math.pi / 3.0) + math.pi / 6.0
                draw.line(
                    [
                        (c + math.cos(ang) * r * 0.36, c + math.sin(ang) * r * 0.36),
                        (c + math.cos(ang) * r * 0.86, c + math.sin(ang) * r * 0.86),
                    ],
                    fill=_rgba(_mix(primary, (255, 255, 255), 0.75), 240),
                    width=int(1.6 * SS),
                )

        _draw_energy_core(draw, c, c, 5.6 * SS, primary, white_ratio=0.62)
        out = _with_glow(img, primary, blur_radius=3.8, glow_alpha=0.68)
        _save_ss(out, OUT_DIR / fname, size, size)
        items.append((fname, label))
    return items


# ---------------------------------------------------------------------------
# P0: 6 DÒNG BUG THƯỜNG (Tông Nóng / Cảnh báo, vật liệu đa lớp & dư đệm glow)
# ---------------------------------------------------------------------------
def _gen_normal_bugs() -> list[tuple[str, str]]:
    items: list[tuple[str, str]] = []

    # 1. SyntaxError (56x56, r=13.5) - Phi tiêu chiến đấu đỏ Glitch có vát 3D
    s = 56
    c = s * SS / 2.0
    img, draw = _new_canvas(s, s)
    r = 13.8 * SS
    pts = [
        (c + r * 1.16, c),
        (c - r * 0.86, c - r * 0.92),
        (c - r * 0.34, c),
        (c - r * 0.86, c + r * 0.92),
    ]
    _draw_faceted_chassis(
        draw, c, c, pts, C_RED, dark_core=(34, 10, 22), rim_w=2.0, bevel_scale=0.58
    )
    _draw_energy_core(draw, c + r * 0.14, c, 3.3 * SS, C_RED, white_ratio=0.58)
    _save_ss(_with_glow(img, C_RED, 3.2, 0.62), OUT_DIR / "bug_syntax_error.png", s, s)
    items.append(("bug_syntax_error.png", "SyntaxError"))

    # 2. DDoS Swarm (48x48, r=10.5) - Gói tin thoi nhọn tốc độ cao
    s = 48
    c = s * SS / 2.0
    img, draw = _new_canvas(s, s)
    r = 10.6 * SS
    pts = [
        (c + r * 1.14, c),
        (c, c - r * 0.86),
        (c - r * 1.14, c),
        (c, c + r * 0.86),
    ]
    _draw_faceted_chassis(
        draw, c, c, pts, C_ROSE, dark_core=(36, 12, 28), rim_w=1.8, bevel_scale=0.56
    )
    _draw_energy_core(draw, c, c, 2.8 * SS, C_ROSE, white_ratio=0.60)
    _save_ss(_with_glow(img, C_ROSE, 2.8, 0.58), OUT_DIR / "bug_ddos_swarm.png", s, s)
    items.append(("bug_ddos_swarm.png", "DDoS Swarm"))

    # 3. MemoryLeak (76x76, r=20.5) - Khối lục giác bọc giáp tím nứt lõi phát sáng
    s = 76
    c = s * SS / 2.0
    img, draw = _new_canvas(s, s)
    r = 20.5 * SS
    outer = _poly(c, c, r, 6, rot=0.0)
    _draw_faceted_chassis(
        draw, c, c, outer, C_PURPLE, dark_core=(28, 12, 48), rim_w=2.3, bevel_scale=0.70
    )
    # 3 vết nứt plasma rò rỉ bộ nhớ
    for k in range(3):
        ang = k * (2.0 * math.pi / 3.0) + 0.35
        mid = (c + math.cos(ang + 0.22) * r * 0.44, c + math.sin(ang + 0.22) * r * 0.44)
        end = (c + math.cos(ang) * r * 0.86, c + math.sin(ang) * r * 0.86)
        draw.line([(c, c), mid, end], fill=(242, 204, 255, 255), width=int(1.8 * SS))
    _draw_energy_core(draw, c, c, 4.8 * SS, C_PURPLE, white_ratio=0.55)
    _save_ss(
        _with_glow(img, C_PURPLE, 3.8, 0.65), OUT_DIR / "bug_memory_leak.png", s, s
    )
    items.append(("bug_memory_leak.png", "MemoryLeak"))

    # 4. LeakShard (50x50, r=11.2) - Mảnh vỡ bộ nhớ tinh thể
    s = 50
    c = s * SS / 2.0
    img, draw = _new_canvas(s, s)
    r = 11.4 * SS
    pts = _poly(c, c, r, 6, rot=0.25)
    _draw_faceted_chassis(
        draw,
        c,
        c,
        pts,
        (198, 120, 255),
        dark_core=(30, 14, 48),
        rim_w=1.8,
        bevel_scale=0.60,
    )
    _draw_energy_core(draw, c, c, 3.2 * SS, (216, 180, 254), white_ratio=0.58)
    _save_ss(
        _with_glow(img, (198, 120, 255), 2.8, 0.60),
        OUT_DIR / "bug_leak_shard.png",
        s,
        s,
    )
    items.append(("bug_leak_shard.png", "LeakShard"))

    # 5. InfiniteLoop (62x62, r=15.2) - Bánh răng vòng lặp cam năng lượng
    s = 62
    c = s * SS / 2.0
    img, draw = _new_canvas(s, s)
    r = 15.2 * SS
    # Vòng ngoài tối + vòng kim loại cam phát sáng
    draw.ellipse(
        [c - r, c - r, c + r, c + r],
        fill=(34, 18, 8, 225),
        outline=C_DARK_RIM,
        width=int(5.6 * SS),
    )
    draw.ellipse(
        [c - r, c - r, c + r, c + r],
        outline=C_ORANGE,
        width=int(3.2 * SS),
    )
    # Vệt specular trên-trái của vòng lặp
    draw.arc(
        [c - r, c - r, c + r, c + r],
        start=190,
        end=285,
        fill=(255, 234, 170, 235),
        width=int(1.4 * SS),
    )
    for k in range(4):
        ang = k * (math.pi / 2.0)
        tx = c + math.cos(ang) * (r + 1.8 * SS)
        ty = c + math.sin(ang) * (r + 1.8 * SS)
        tooth = _poly(tx, ty, 3.6 * SS, 3, rot=ang + math.pi / 2)
        draw.polygon(tooth, fill=(255, 212, 92, 255), outline=C_DARK_RIM)
    core_pts = _poly(c, c, r * 0.50, 4, rot=0.0)
    _draw_faceted_chassis(
        draw,
        c,
        c,
        core_pts,
        C_ORANGE,
        dark_core=(38, 18, 8),
        rim_w=1.6,
        bevel_scale=0.55,
    )
    _draw_energy_core(draw, c, c, 3.0 * SS, C_GOLD, white_ratio=0.60)
    _save_ss(
        _with_glow(img, C_ORANGE, 3.4, 0.62), OUT_DIR / "bug_infinite_loop.png", s, s
    )
    items.append(("bug_infinite_loop.png", "InfiniteLoop"))

    # 6. NullPointer Sniper (62x62, r=14.8) - Tháp pháo ngũ giác bọc giáp + mắt laser
    s = 62
    c = s * SS / 2.0
    img, draw = _new_canvas(s, s)
    r = 14.8 * SS
    pts = _poly(c, c, r, 5, rot=0.0)
    _draw_faceted_chassis(
        draw, c, c, pts, C_ORANGE, dark_core=(36, 14, 14), rim_w=2.1, bevel_scale=0.68
    )
    # Nòng laser hướng phải (angle=0) có khe sáng
    draw.rounded_rectangle(
        [c + r * 0.28, c - 3.0 * SS, c + r * 1.24, c + 3.0 * SS],
        radius=int(1.4 * SS),
        fill=(32, 16, 22, 250),
        outline=C_DARK_RIM,
        width=int(1.4 * SS),
    )
    draw.line(
        [(c + r * 0.38, c), (c + r * 1.18, c)],
        fill=_rgba(C_RED, 255),
        width=int(2.2 * SS),
    )
    _draw_energy_core(draw, c, c, 5.2 * SS, C_RED, white_ratio=0.50)
    _save_ss(
        _with_glow(img, C_ORANGE, 3.4, 0.64), OUT_DIR / "bug_null_sniper.png", s, s
    )
    items.append(("bug_null_sniper.png", "NullSniper"))

    return items


# ---------------------------------------------------------------------------
# P0/P2: MINI-BOSS & FINAL BOSS (Dư vùng đệm lớn tránh cắt viền glow 100%)
# ---------------------------------------------------------------------------
def _gen_bosses() -> list[tuple[str, str]]:
    items: list[tuple[str, str]] = []

    # 1. StackOverflow Titan (116x116, r=31.5)
    s = 116
    c = s * SS / 2.0
    img, draw = _new_canvas(s, s)
    r = 31.5 * SS
    outer = _poly(c, c, r, 8, rot=math.pi / 8)
    _draw_faceted_chassis(
        draw, c, c, outer, C_ORANGE, dark_core=(36, 16, 12), rim_w=2.8, bevel_scale=0.76
    )
    mid = _poly(c, c, r * 0.72, 8, rot=math.pi / 8)
    draw.polygon(mid, fill=(44, 22, 16, 250))
    draw.line(mid + [mid[0]], fill=_rgba(C_GOLD, 245), width=int(1.8 * SS))
    # 3 tầng Stack bị tràn đỏ rực trên đỉnh
    for idx in range(3):
        bw = (14.5 - idx * 2.0) * SS
        bh = 3.2 * SS
        by = c + (7.0 - idx * 7.2) * SS
        fill_c = _rgba(C_RED, 255) if idx == 2 else _rgba(C_GOLD, 240)
        draw.rounded_rectangle(
            [c - bw, by - bh, c + bw, by + bh],
            radius=int(1.5 * SS),
            fill=fill_c,
            outline=C_DARK_RIM,
            width=int(1.3 * SS),
        )
        draw.line(
            [
                (c - bw + 2 * SS, by - bh + 1.0 * SS),
                (c + bw - 2 * SS, by - bh + 1.0 * SS),
            ],
            fill=(255, 250, 225, 210),
            width=int(0.9 * SS),
        )
    _save_ss(_with_glow(img, C_ORANGE, 5.2, 0.72), OUT_DIR / "boss_titan.png", s, s)
    items.append(("boss_titan.png", "Titan Boss"))

    # 2. Deadlock Twin (104x104, r=26.5) - Giáp tím-đỏ magenta đa tầng
    s = 104
    c = s * SS / 2.0
    img, draw = _new_canvas(s, s)
    r = 26.5 * SS
    outer = _poly(c, c, r, 6, rot=0.0)
    _draw_faceted_chassis(
        draw,
        c,
        c,
        outer,
        (217, 46, 224),
        dark_core=(34, 10, 38),
        rim_w=2.5,
        bevel_scale=0.72,
    )
    inner = _poly(c, c, r * 0.64, 6, rot=math.pi / 6)
    _draw_faceted_chassis(
        draw, c, c, inner, C_RED, dark_core=(38, 10, 24), rim_w=1.8, bevel_scale=0.62
    )
    _draw_energy_core(draw, c, c, 8.2 * SS, C_RED, white_ratio=0.58)
    _save_ss(
        _with_glow(img, (217, 46, 224), 4.8, 0.70), OUT_DIR / "boss_deadlock.png", s, s
    )
    items.append(("boss_deadlock.png", "Deadlock Twin"))

    # 3. KernelPanic Phase 1 (148x148, r=42.5)
    s = 148
    c = s * SS / 2.0
    img, draw = _new_canvas(s, s)
    r = 42.5 * SS
    outer = _poly(c, c, r, 8, rot=0.0)
    _draw_faceted_chassis(
        draw, c, c, outer, C_RED, dark_core=(34, 8, 18), rim_w=3.2, bevel_scale=0.78
    )
    armor = _poly(c, c, r * 0.72, 8, rot=math.pi / 8)
    _draw_faceted_chassis(
        draw,
        c,
        c,
        armor,
        (255, 72, 108),
        dark_core=(44, 10, 22),
        rim_w=2.0,
        bevel_scale=0.68,
    )
    core_poly = _poly(c, c, r * 0.44, 4, rot=0.0)
    _draw_faceted_chassis(
        draw,
        c,
        c,
        core_poly,
        C_GOLD,
        dark_core=(48, 22, 10),
        rim_w=1.8,
        bevel_scale=0.62,
    )
    _draw_energy_core(draw, c, c, 9.2 * SS, C_GOLD, white_ratio=0.64)
    _save_ss(_with_glow(img, C_RED, 6.2, 0.74), OUT_DIR / "boss_kernel_panic.png", s, s)
    items.append(("boss_kernel_panic.png", "KernelPanic"))

    # 4. KernelPanic Enraged Phase 2 (156x156, r=44) - Dư đệm rộng KHÔNG cắt viền glow!
    s = 156
    c = s * SS / 2.0
    img, draw = _new_canvas(s, s)
    r = 43.0 * SS
    spikes = _star(c, c, r * 1.12, r * 0.74, 8, rot=math.pi / 8)
    _draw_faceted_chassis(
        draw, c, c, spikes, C_RED, dark_core=(42, 8, 14), rim_w=2.6, bevel_scale=0.72
    )
    inner = _poly(c, c, r * 0.64, 8, rot=0.0)
    draw.polygon(inner, fill=(46, 10, 16, 255))
    draw.line(inner + [inner[0]], fill=_rgba(C_GOLD, 250), width=int(2.0 * SS))
    for k in range(4):
        ang = k * (math.pi / 2.0) + math.pi / 4
        draw.line(
            [
                (c - math.cos(ang) * r * 0.62, c - math.sin(ang) * r * 0.62),
                (c + math.cos(ang) * r * 0.62, c + math.sin(ang) * r * 0.62),
            ],
            fill=(255, 232, 128, 255),
            width=int(2.4 * SS),
        )
    _draw_energy_core(draw, c, c, 13.0 * SS, C_GOLD, white_ratio=0.68)
    _save_ss(
        _with_glow(img, (255, 52, 42), 6.2, 0.80),
        OUT_DIR / "boss_kernel_enraged.png",
        s,
        s,
    )
    items.append(("boss_kernel_enraged.png", "Boss Enraged"))

    return items


# ---------------------------------------------------------------------------
# P0: ĐẠN ĐỊCH, TELEGRAPH, ĐẠN NGƯỜI CHƠI & KHIÊN (Đệm rộng, tương phản 2 nền)
# ---------------------------------------------------------------------------
def _gen_projectiles_and_telegraphs() -> list[tuple[str, str]]:
    items: list[tuple[str, str]] = []

    # 1. Enemy Bullet Orb (36x36) - Viền tối + vành đỏ Glitch + lõi trắng rực (Tầng 4)
    s = 36
    c = s * SS / 2.0
    img, draw = _new_canvas(s, s)
    r_out = 8.4 * SS
    draw.ellipse(
        [c - r_out, c - r_out, c + r_out, c + r_out],
        fill=_rgba(C_RED, 255),
        outline=C_DARK_RIM,
        width=int(1.8 * SS),
    )
    _draw_energy_core(draw, c, c, 5.2 * SS, (255, 120, 145), white_ratio=0.72)
    _save_ss(_with_glow(img, C_RED, 3.0, 0.78), OUT_DIR / "enemy_bullet_orb.png", s, s)
    items.append(("enemy_bullet_orb.png", "Enemy Orb"))

    # 2. Telegraph Spawn Ring (76x76)
    s = 76
    c = s * SS / 2.0
    img, draw = _new_canvas(s, s)
    r = 25.0 * SS
    for seg in range(8):
        a0 = seg * 45 + 6
        a1 = seg * 45 + 34
        draw.arc(
            [c - r, c - r, c + r, c + r],
            start=a0,
            end=a1,
            fill=_rgba(C_RED, 240),
            width=int(2.6 * SS),
        )
    xr = 9.0 * SS
    draw.line(
        [(c - xr, c - xr), (c + xr, c + xr)],
        fill=(255, 118, 140, 240),
        width=int(2.4 * SS),
    )
    draw.line(
        [(c - xr, c + xr), (c + xr, c - xr)],
        fill=(255, 118, 140, 240),
        width=int(2.4 * SS),
    )
    _save_ss(
        _with_glow(img, C_RED, 2.8, 0.52), OUT_DIR / "telegraph_spawn_ring.png", s, s
    )
    items.append(("telegraph_spawn_ring.png", "Spawn Ring"))

    # 3. Telegraph Reticle (56x56)
    s = 56
    c = s * SS / 2.0
    img, draw = _new_canvas(s, s)
    r = 17.5 * SS
    tri = _poly(c, c, r, 3, rot=-math.pi / 2)
    draw.line(tri + [tri[0]], fill=_rgba(C_RED, 245), width=int(2.2 * SS))
    _draw_energy_core(draw, c, c, 3.8 * SS, C_RED, white_ratio=0.65)
    _save_ss(_with_glow(img, C_RED, 2.5, 0.52), OUT_DIR / "telegraph_reticle.png", s, s)
    items.append(("telegraph_reticle.png", "Lock Reticle"))

    # 4. Telegraph AoE Zone (144x144)
    s = 144
    c = s * SS / 2.0
    img, draw = _new_canvas(s, s)
    r = 58.0 * SS
    draw.ellipse([c - r, c - r, c + r, c + r], fill=(255, 42, 95, 38))
    draw.ellipse(
        [c - r, c - r, c + r, c + r],
        outline=_rgba(C_RED, 235),
        width=int(2.8 * SS),
    )
    ir = 42.0 * SS
    for seg in range(12):
        draw.arc(
            [c - ir, c - ir, c + ir, c + ir],
            start=seg * 30 + 4,
            end=seg * 30 + 20,
            fill=(255, 132, 154, 195),
            width=int(1.9 * SS),
        )
    # 4 vạch định vị cảnh báo 90 độ
    for k in range(4):
        ang = k * math.pi / 2.0
        draw.line(
            [
                (c + math.cos(ang) * (r - 10 * SS), c + math.sin(ang) * (r - 10 * SS)),
                (c + math.cos(ang) * (r + 3 * SS), c + math.sin(ang) * (r + 3 * SS)),
            ],
            fill=(255, 220, 228, 245),
            width=int(2.0 * SS),
        )
    _save_ss(img, OUT_DIR / "telegraph_aoe_zone.png", s, s)
    items.append(("telegraph_aoe_zone.png", "AoE Hazard"))

    # 5. Binary Pulse 0 & 1 (38x38) - Vỏ kính tối + viền Cyan + chữ số sắc
    f_bin = _load_mono_font(int(11.5 * SS))
    for digit in ("0", "1"):
        s = 38
        c = s * SS / 2.0
        img, draw = _new_canvas(s, s)
        r = 9.4 * SS
        draw.ellipse(
            [c - r - 1.2 * SS, c - r - 1.2 * SS, c + r + 1.2 * SS, c + r + 1.2 * SS],
            fill=C_DARK_RIM,
        )
        draw.ellipse(
            [c - r, c - r, c + r, c + r],
            fill=(10, 30, 56, 250),
            outline=_rgba(C_CYAN, 255),
            width=int(2.1 * SS),
        )
        draw.arc(
            [c - r + 1.4 * SS, c - r + 1.4 * SS, c + r - 1.4 * SS, c + r - 1.4 * SS],
            start=200,
            end=295,
            fill=(220, 252, 255, 220),
            width=int(1.0 * SS),
        )
        bb = draw.textbbox((0, 0), digit, font=f_bin)
        tw, th = bb[2] - bb[0], bb[3] - bb[1]
        draw.text(
            (c - tw / 2 - bb[0], c - th / 2 - bb[1]),
            digit,
            font=f_bin,
            fill=(238, 254, 255, 255),
        )
        _save_ss(
            _with_glow(img, C_CYAN, 2.8, 0.68),
            OUT_DIR / f"proj_binary_{digit}.png",
            s,
            s,
        )
        items.append((f"proj_binary_{digit}.png", f"Binary {digit}"))

    # 6. Quantum Compiler Orb (46x46) - Sao vàng có viền tối sắc rõ trên nền Sáng!
    s = 46
    c = s * SS / 2.0
    img, draw = _new_canvas(s, s)
    star = _star(c, c, 13.5 * SS, 5.8 * SS, 4, rot=0.0)
    _draw_faceted_chassis(
        draw, c, c, star, C_GOLD, dark_core=(46, 30, 6), rim_w=1.8, bevel_scale=0.58
    )
    _draw_energy_core(draw, c, c, 4.8 * SS, C_GOLD, white_ratio=0.68)
    _save_ss(_with_glow(img, C_GOLD, 3.2, 0.72), OUT_DIR / "proj_quantum.png", s, s)
    items.append(("proj_quantum.png", "Quantum Orb"))

    # 7. Queue Bolt (42x26) & Parallel Pipeline Bolt (46x28)
    for fname, label, w, h, col, glow_col in (
        ("proj_queue_bolt.png", "Queue Bolt", 42, 26, C_SKY, C_CYAN),
        ("proj_pipeline_bolt.png", "Pipeline Bolt", 46, 28, C_MINT, C_MINT),
    ):
        img, draw = _new_canvas(w, h)
        cx, cy = w * SS / 2.0, h * SS / 2.0
        pts = [
            (cx + 12.6 * SS, cy),
            (cx - 2.6 * SS, cy - 5.4 * SS),
            (cx - 11.6 * SS, cy),
            (cx - 2.6 * SS, cy + 5.4 * SS),
        ]
        _draw_faceted_chassis(
            draw, cx, cy, pts, col, dark_core=(10, 26, 44), rim_w=1.6, bevel_scale=0.52
        )
        core = [
            (cx + 8.0 * SS, cy),
            (cx - 4.4 * SS, cy - 2.1 * SS),
            (cx - 4.4 * SS, cy + 2.1 * SS),
        ]
        draw.polygon(core, fill=C_WHITE)
        _save_ss(_with_glow(img, glow_col, 2.6, 0.68), OUT_DIR / fname, w, h)
        items.append((fname, label))

    # 8. Recursion Blade (50x50) & Evo (56x56)
    for fname, label, s, col, core_col in (
        ("proj_recursion_blade.png", "Recur Blade", 50, C_MINT, (224, 255, 248)),
        ("proj_recursion_evo.png", "Recur Evo", 56, C_CYAN, C_GOLD),
    ):
        c = s * SS / 2.0
        img, draw = _new_canvas(s, s)
        r = (s * 0.29) * SS
        draw.ellipse(
            [c - r * 1.02, c - r * 1.02, c + r * 1.02, c + r * 1.02],
            outline=_rgba(col, 155),
            width=int(1.6 * SS),
        )
        pts = _star(c, c, r, r * 0.34, 4, rot=math.pi / 4)
        _draw_faceted_chassis(
            draw, c, c, pts, col, dark_core=(10, 32, 34), rim_w=1.7, bevel_scale=0.58
        )
        _draw_energy_core(draw, c, c, 4.0 * SS, core_col, white_ratio=0.62)
        _save_ss(_with_glow(img, col, 3.0, 0.68), OUT_DIR / fname, s, s)
        items.append((fname, label))

    # 9. Stack Shield Plate (48x48) & Firewall Singularity Plate (50x50)
    for fname, label, s, col, inner_col in (
        ("shield_stack_plate.png", "Stack Shield", 48, C_MINT, (12, 38, 32)),
        ("shield_firewall_plate.png", "Firewall Plate", 50, C_GOLD, (52, 30, 8)),
    ):
        c = s * SS / 2.0
        img, draw = _new_canvas(s, s)
        r = 13.4 * SS
        oct_pts = _poly(c, c, r, 8, rot=math.pi / 8)
        _draw_faceted_chassis(
            draw, c, c, oct_pts, col, dark_core=inner_col, rim_w=2.0, bevel_scale=0.74
        )
        for idx in range(3):
            bw = (6.6 - idx * 1.0) * SS
            by = c + (4.2 - idx * 4.2) * SS
            draw.rounded_rectangle(
                [c - bw, by - 1.2 * SS, c + bw, by + 1.2 * SS],
                radius=int(0.8 * SS),
                fill=C_WHITE if idx == 2 else _rgba(col, 245),
            )
        _save_ss(_with_glow(img, col, 3.0, 0.66), OUT_DIR / fname, s, s)
        items.append((fname, label))

    return items


# ---------------------------------------------------------------------------
# P1: VFX (Shadow, Glow, Shockwave, Vignette, Spark), 3-Tier XP & Pickups
# ---------------------------------------------------------------------------
def _gen_vfx_and_pickups() -> list[tuple[str, str]]:
    items: list[tuple[str, str]] = []

    # 0. Contact Shadow mềm (96x64) để thực thể "đứng" nổi trong không gian 2.5D
    sw, sh = 96, 64
    sh_img = Image.new("RGBA", (sw, sh), (0, 0, 0, 0))
    px_sh = sh_img.load()
    rx, ry = (sw - 1) / 2.0, (sh - 1) / 2.0
    for y in range(sh):
        for x in range(sw):
            d = math.hypot((x - rx) / rx, (y - ry) / ry)
            if d < 1.0:
                a = int(((1.0 - d * d) ** 1.85) * 168)
                px_sh[x, y] = (4, 8, 20, a)
    sh_img.save(OUT_DIR / "vfx_shadow_soft.png", format="PNG", optimize=True)

    # 0b. 4-Corner Radial Vignette (320x180 smoothscale lên 1280x720 không banding)
    vw, vh = 320, 180
    for fname, base_rgb, max_alpha in (
        ("vfx_vignette_dark.png", (3, 6, 16), 132),
        ("vfx_vignette_light.png", (15, 28, 56), 34),
    ):
        vig = Image.new("RGBA", (vw, vh), (0, 0, 0, 0))
        px_v = vig.load()
        cx_v, cy_v = (vw - 1) / 2.0, (vh - 1) / 2.0
        for y in range(vh):
            ny = (y - cy_v) / cy_v
            for x in range(vw):
                nx = (x - cx_v) / cx_v
                d = math.hypot(nx * 0.92, ny * 1.04)
                if d > 0.56:
                    t = min(1.0, (d - 0.56) / 0.72)
                    a = int((t**2.1) * max_alpha)
                    px_v[x, y] = (base_rgb[0], base_rgb[1], base_rgb[2], a)
        vig.save(OUT_DIR / fname, format="PNG", optimize=True)

    # 1. Soft Glow Mask (64x64): alpha (Light) & premultiplied (Dark BLEND_ADD)
    s = 64
    glow = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    glow_add = Image.new("RGB", (s, s), (0, 0, 0))
    px = glow.load()
    px_add = glow_add.load()
    half = (s - 1) / 2.0
    for y in range(s):
        for x in range(s):
            d = math.hypot(x - half, y - half) / half
            if d < 1.0:
                val = int(((1.0 - d) ** 2.4) * 255)
                px[x, y] = (255, 255, 255, val)
                px_add[x, y] = (val, val, val)
    glow.save(OUT_DIR / "vfx_glow_soft.png", format="PNG", optimize=True)
    glow_add.save(OUT_DIR / "vfx_glow_add.png", format="PNG", optimize=True)
    items.append(("vfx_glow_soft.png", "Soft Glow"))

    # 2. Smooth Shockwave Ring (256x256): vành mảnh sắc hơn tránh che chiến trường
    s = 256
    ring = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    ring_add = Image.new("RGB", (s, s), (0, 0, 0))
    px = ring.load()
    px_add = ring_add.load()
    half = (s - 1) / 2.0
    for y in range(s):
        for x in range(s):
            d = math.hypot(x - half, y - half) / half
            if 0.80 <= d <= 0.99:
                if d <= 0.94:
                    t = (d - 0.80) / 0.14
                    alpha = int((t**3.0) * 235)
                else:
                    t = (0.99 - d) / 0.05
                    alpha = int(t * 235)
                val = max(0, min(255, alpha))
                px[x, y] = (255, 255, 255, val)
                px_add[x, y] = (val, val, val)
    ring.save(OUT_DIR / "vfx_shockwave_ring.png", format="PNG", optimize=True)
    ring_add.save(OUT_DIR / "vfx_shockwave_add.png", format="PNG", optimize=True)
    items.append(("vfx_shockwave_ring.png", "Shockwave"))

    # 3. Spark Streak (32x12) - Mảnh vỡ năng lượng định hướng sắc nét
    w, h = 32, 12
    img, draw = _new_canvas(w, h)
    cx, cy = w * SS / 2.0, h * SS / 2.0
    pts = [
        (cx + 11.0 * SS, cy),
        (cx + 1.5 * SS, cy - 2.6 * SS),
        (cx - 11.0 * SS, cy),
        (cx + 1.5 * SS, cy + 2.6 * SS),
    ]
    draw.polygon(pts, fill=(255, 255, 255, 255))
    _save_ss(
        _with_glow(img, (255, 255, 255), 1.4, 0.65),
        OUT_DIR / "vfx_spark_streak.png",
        w,
        h,
    )
    items.append(("vfx_spark_streak.png", "Spark Streak"))

    # 4. 3-Tier XP Gems: Bit (28px), Byte (34px), KiloByte (40px) - Viên tinh thể vát 3D
    xp_specs = [
        ("xp_gem_bit.png", "XP Bit", 28, 5.8, 4, C_MINT, (215, 255, 238)),
        ("xp_gem_byte.png", "XP Byte", 34, 8.0, 6, (16, 210, 145), (190, 255, 228)),
        ("xp_gem_kb.png", "XP KiloByte", 40, 10.6, 6, C_GOLD, (255, 250, 200)),
    ]
    for fname, label, s, rad, sides, col, hi in xp_specs:
        c = s * SS / 2.0
        img, draw = _new_canvas(s, s)
        pts = _poly(c, c, rad * SS, sides, rot=math.pi / 4 if sides == 4 else 0.0)
        _draw_faceted_chassis(
            draw, c, c, pts, col, dark_core=(8, 28, 22), rim_w=1.6, bevel_scale=0.52
        )
        _draw_energy_core(draw, c, c, rad * 0.34 * SS, hi, white_ratio=0.65)
        _save_ss(_with_glow(img, col, 2.4, 0.60), OUT_DIR / fname, s, s)
        items.append((fname, label))

    # 5. Pickup Magnet (48x48)
    s = 48
    c = s * SS / 2.0
    img, draw = _new_canvas(s, s)
    r = 12.6 * SS
    draw.ellipse(
        [c - r - 1.4 * SS, c - r - 1.4 * SS, c + r + 1.4 * SS, c + r + 1.4 * SS],
        fill=C_DARK_RIM,
    )
    draw.ellipse(
        [c - r, c - r, c + r, c + r],
        fill=(14, 28, 56, 248),
        outline=_rgba(C_CYAN, 255),
        width=int(2.2 * SS),
    )
    ur = 6.2 * SS
    draw.arc(
        [c - ur, c - ur, c + ur, c + ur + 2 * SS],
        start=0,
        end=180,
        fill=_rgba(C_CYAN, 255),
        width=int(3.0 * SS),
    )
    draw.line(
        [(c - ur, c - 4.2 * SS), (c - ur, c + 1 * SS)],
        fill=C_WHITE,
        width=int(3.0 * SS),
    )
    draw.line(
        [(c + ur, c - 4.2 * SS), (c + ur, c + 1 * SS)],
        fill=C_WHITE,
        width=int(3.0 * SS),
    )
    _save_ss(_with_glow(img, C_CYAN, 3.0, 0.65), OUT_DIR / "pickup_magnet.png", s, s)
    items.append(("pickup_magnet.png", "Magnet"))

    # 6. Pickup Medkit (48x48)
    s = 48
    c = s * SS / 2.0
    img, draw = _new_canvas(s, s)
    outer_b = [c - 12.6 * SS, c - 12.6 * SS, c + 12.6 * SS, c + 12.6 * SS]
    draw.rounded_rectangle(outer_b, radius=int(5.2 * SS), fill=C_DARK_RIM)
    box = [c - 11.4 * SS, c - 11.4 * SS, c + 11.4 * SS, c + 11.4 * SS]
    draw.rounded_rectangle(
        box,
        radius=int(4.4 * SS),
        fill=(12, 34, 28, 250),
        outline=_rgba(C_MINT, 255),
        width=int(2.2 * SS),
    )
    draw.rounded_rectangle(
        [c - 6.6 * SS, c - 2.3 * SS, c + 6.6 * SS, c + 2.3 * SS],
        radius=int(1.0 * SS),
        fill=_rgba(C_MINT, 255),
    )
    draw.rounded_rectangle(
        [c - 2.3 * SS, c - 6.6 * SS, c + 2.3 * SS, c + 6.6 * SS],
        radius=int(1.0 * SS),
        fill=_rgba(C_MINT, 255),
    )
    draw.ellipse([c - 2.0 * SS, c - 2.0 * SS, c + 2.0 * SS, c + 2.0 * SS], fill=C_WHITE)
    _save_ss(_with_glow(img, C_MINT, 3.0, 0.65), OUT_DIR / "pickup_medkit.png", s, s)
    items.append(("pickup_medkit.png", "Medkit"))

    # 7. Pickup DataBit Coin (42x42) - Đồng xu lục giác kim loại vàng vát 3D
    s = 42
    c = s * SS / 2.0
    img, draw = _new_canvas(s, s)
    pts = _poly(c, c, 10.6 * SS, 6, rot=math.pi / 6)
    _draw_faceted_chassis(
        draw, c, c, pts, C_GOLD, dark_core=(54, 34, 6), rim_w=1.8, bevel_scale=0.62
    )
    _draw_energy_core(draw, c, c, 4.2 * SS, (255, 240, 145), white_ratio=0.62)
    _save_ss(_with_glow(img, C_GOLD, 2.8, 0.66), OUT_DIR / "pickup_databit.png", s, s)
    items.append(("pickup_databit.png", "DataBit"))

    # 8. Pickup Evo Chest (68x60)
    w, h = 68, 60
    cx, cy = w * SS / 2.0, h * SS / 2.0
    img, draw = _new_canvas(w, h)
    body = [cx - 17 * SS, cy - 12 * SS, cx + 17 * SS, cy + 14 * SS]
    draw.rounded_rectangle(
        body,
        radius=int(4.5 * SS),
        fill=(188, 102, 8, 255),
        outline=C_DARK_RIM,
        width=int(2.6 * SS),
    )
    lid = [cx - 17 * SS, cy - 12 * SS, cx + 17 * SS, cy - 1 * SS]
    draw.rounded_rectangle(
        lid,
        radius=int(4.0 * SS),
        fill=_rgba(C_GOLD, 255),
        outline=C_DARK_RIM,
        width=int(2.0 * SS),
    )
    # Thanh phản sáng trên nắp rương
    draw.line(
        [(cx - 13 * SS, cy - 9.5 * SS), (cx + 13 * SS, cy - 9.5 * SS)],
        fill=(255, 252, 224, 240),
        width=int(1.6 * SS),
    )
    lock = _star(cx, cy - 1 * SS, 6.6 * SS, 2.9 * SS, 4, rot=0.0)
    draw.polygon(lock, fill=C_WHITE, outline=(120, 53, 15, 255))
    _save_ss(_with_glow(img, C_GOLD, 4.2, 0.76), OUT_DIR / "pickup_evo_chest.png", w, h)
    items.append(("pickup_evo_chest.png", "Evo Chest"))

    return items


# ---------------------------------------------------------------------------
# P2: SÀN ĐẤU PCB PARALLAX (512x512) & 9 ICON VŨ KHÍ CÓ ĐẾ KÍNH TỐI ĐỌC RÕ 2 NỀN
# ---------------------------------------------------------------------------
def _gen_environment_and_icons() -> list[tuple[str, str]]:
    items: list[tuple[str, str]] = []

    # 1. Nền ô lưới bản đồ cho chế độ Tối và chế độ Sáng (512x512 liền mạch)
    tile_specs = [
        (
            "bg_circuit_tile_dark.png",
            "PCB Dark",
            (8, 12, 24),
            (17, 27, 48),
            (27, 44, 78),
            (16, 30, 56),
            (32, 62, 104),
            (12, 20, 38),
        ),
        (
            "bg_circuit_tile_light.png",
            "PCB Light",
            (242, 246, 252),
            (224, 233, 246),
            (194, 210, 232),
            (214, 226, 242),
            (182, 202, 228),
            (234, 240, 249),
        ),
    ]
    for fname, label, bg, grid, major, trace, pad, sub in tile_specs:
        t = Image.new("RGB", (512, 512), bg)
        draw = ImageDraw.Draw(t)
        # Lưới phụ cực mảnh 32px tạo chiều sâu kỹ thuật mà không rối
        for step in range(32, 512, 64):
            draw.line([(step, 0), (step, 512)], fill=sub, width=1)
            draw.line([(0, step), (512, step)], fill=sub, width=1)
        # Lưới cơ sở 64px và lưới chính 256px
        for step in range(64, 512, 64):
            col = major if step % 256 == 0 else grid
            draw.line([(step, 0), (step, 512)], fill=col, width=1)
            draw.line([(0, step), (512, step)], fill=col, width=1)
        draw.line([(0, 0), (0, 512)], fill=major, width=1)
        draw.line([(0, 0), (512, 0)], fill=major, width=1)

        # Bus mạch in 45 độ tinh tế nối liền biên tile
        traces = [
            [(32, 32), (96, 32), (128, 64), (128, 144)],
            [(40, 42), (92, 42), (118, 68), (118, 136)],
            [(288, 96), (352, 96), (384, 128), (448, 128)],
            [(160, 320), (224, 320), (256, 352), (256, 432)],
            [(368, 304), (416, 352), (416, 448), (464, 448)],
            [(48, 224), (96, 272), (96, 368)],
        ]
        for pts in traces:
            draw.line(pts, fill=trace, width=2)
            for px_pt in (pts[0], pts[-1]):
                x0, y0 = px_pt
                draw.ellipse(
                    [x0 - 3, y0 - 3, x0 + 3, y0 + 3], fill=bg, outline=pad, width=1
                )

        # Giao điểm chữ thập định vị góc ô 256px
        for mx in (0, 256):
            for my in (0, 256):
                draw.line([(mx, my), (mx + 9, my)], fill=pad, width=1)
                draw.line([(mx, my), (mx, my + 9)], fill=pad, width=1)
                draw.ellipse([mx + 12, my + 12, mx + 15, my + 15], fill=trace)

        t.save(OUT_DIR / fname, format="PNG", optimize=True)
        items.append((fname, label))

    # 2. 6 Icon Vũ khí + 3 Icon Tiến hóa (56x56) trên đế kính tối sắc nét 2 nền
    icon_specs = [
        ("icon_binary_pulse.png", "Binary Icon", C_CYAN, "binary"),
        ("icon_stack_shield.png", "Stack Icon", C_MINT, "stack"),
        ("icon_queue_turret.png", "Queue Icon", C_SKY, "queue"),
        ("icon_bfs_shockwave.png", "BFS Icon", C_PURPLE, "bfs"),
        ("icon_recursion_boomerang.png", "Recur Icon", (45, 212, 191), "recur"),
        ("icon_hash_lightning.png", "Hash Icon", C_GOLD, "hash"),
        ("icon_quantum_compiler.png", "Quantum Evo", C_GOLD, "evo_quantum"),
        ("icon_firewall_singularity.png", "Firewall Evo", C_ORANGE, "evo_firewall"),
        ("icon_parallel_pipeline.png", "Pipeline Evo", C_MINT, "evo_pipeline"),
    ]
    s = 56
    c = s * SS / 2.0
    for fname, label, col, kind in icon_specs:
        img, draw = _new_canvas(s, s)
        rgba_col = _rgba(col, 255)
        is_evo = kind.startswith("evo_")
        # Đế huy hiệu kính tối bát giác có viền phát sáng rõ nét cả trên nền trắng
        badge_r = 21.0 * SS
        badge_pts = _poly(c, c, badge_r, 8, rot=math.pi / 8)
        draw.polygon(badge_pts, fill=(14, 22, 42, 245))
        draw.line(badge_pts + [badge_pts[0]], fill=C_DARK_RIM, width=int(2.4 * SS))
        inner_b = _poly(c, c, badge_r * 0.88, 8, rot=math.pi / 8)
        draw.line(
            inner_b + [inner_b[0]],
            fill=_rgba(col, 235 if is_evo else 195),
            width=int(1.6 * SS),
        )
        # Vệt phản sáng kính nhẹ phía trên huy hiệu
        draw.line(
            [(c - 9 * SS, c - 16 * SS), (c + 9 * SS, c - 16 * SS)],
            fill=(255, 255, 255, 110),
            width=int(1.2 * SS),
        )

        if kind == "binary":
            r = 12.0 * SS
            draw.ellipse(
                [c - r, c - r, c + r, c + r], outline=rgba_col, width=int(2.4 * SS)
            )
            draw.line(
                [(c - 6.8 * SS, c), (c + 6.8 * SS, c)],
                fill=C_WHITE,
                width=int(2.2 * SS),
            )
            for ox in (-6.2 * SS, 6.2 * SS):
                draw.ellipse(
                    [c + ox - 2.8 * SS, c - 2.8 * SS, c + ox + 2.8 * SS, c + 2.8 * SS],
                    fill=rgba_col,
                )
        elif kind == "stack":
            for i in range(3):
                bw = (11.6 - i * 2.0) * SS
                by = c + (7.0 - i * 7.0) * SS
                draw.rounded_rectangle(
                    [c - bw, by - 2.3 * SS, c + bw, by + 2.3 * SS],
                    radius=int(1.4 * SS),
                    fill=C_WHITE if i == 2 else rgba_col,
                )
        elif kind == "queue":
            for idx, ox in enumerate((-9.5 * SS, -1.8 * SS, 5.2 * SS)):
                rad = (2.4 + idx * 0.9) * SS
                draw.ellipse(
                    [c + ox - rad, c - rad, c + ox + rad, c + rad],
                    fill=C_WHITE if idx == 2 else None,
                    outline=rgba_col,
                    width=int(2.1 * SS),
                )
            draw.line(
                [
                    (c + 8.5 * SS, c - 6.0 * SS),
                    (c + 13.8 * SS, c),
                    (c + 8.5 * SS, c + 6.0 * SS),
                ],
                fill=rgba_col,
                width=int(2.4 * SS),
            )
        elif kind == "bfs":
            draw.ellipse(
                [c - 3.6 * SS, c - 3.6 * SS, c + 3.6 * SS, c + 3.6 * SS], fill=C_WHITE
            )
            draw.ellipse(
                [c - 8.6 * SS, c - 8.6 * SS, c + 8.6 * SS, c + 8.6 * SS],
                outline=rgba_col,
                width=int(2.2 * SS),
            )
            draw.ellipse(
                [c - 13.5 * SS, c - 13.5 * SS, c + 13.5 * SS, c + 13.5 * SS],
                outline=_rgba(col, 190),
                width=int(1.8 * SS),
            )
        elif kind == "recur":
            pts = _star(c, c, 13.0 * SS, 4.6 * SS, 4, rot=math.pi / 4)
            draw.polygon(pts, fill=_rgba(col, 110))
            draw.line(pts + [pts[0]], fill=rgba_col, width=int(2.1 * SS))
            draw.ellipse(
                [c - 3.6 * SS, c - 3.6 * SS, c + 3.6 * SS, c + 3.6 * SS], fill=C_WHITE
            )
        elif kind == "hash":
            bolt = [
                (c + 2.8 * SS, c - 13.2 * SS),
                (c - 7.0 * SS, c + 0.8 * SS),
                (c + 0.8 * SS, c + 0.8 * SS),
                (c - 3.4 * SS, c + 13.2 * SS),
                (c + 7.6 * SS, c - 1.6 * SS),
                (c - 0.2 * SS, c - 1.6 * SS),
            ]
            draw.polygon(bolt, fill=rgba_col)
            draw.line(bolt + [bolt[0]], fill=C_WHITE, width=int(1.1 * SS))
        elif kind == "evo_quantum":
            pts = _star(c, c, 13.6 * SS, 5.4 * SS, 6, rot=0.0)
            draw.polygon(pts, fill=_rgba(col, 235))
            draw.line(pts + [pts[0]], fill=C_WHITE, width=int(1.4 * SS))
            draw.ellipse(
                [c - 4.2 * SS, c - 4.2 * SS, c + 4.2 * SS, c + 4.2 * SS], fill=C_WHITE
            )
        elif kind == "evo_firewall":
            oct_p = _poly(c, c, 13.2 * SS, 8, rot=math.pi / 8)
            draw.polygon(oct_p, fill=_rgba(col, 115))
            draw.line(oct_p + [oct_p[0]], fill=rgba_col, width=int(2.4 * SS))
            inner = _poly(c, c, 7.6 * SS, 8, rot=math.pi / 8)
            draw.line(inner + [inner[0]], fill=C_WHITE, width=int(1.8 * SS))
        else:  # evo_pipeline
            for dy in (-5.2 * SS, 0, 5.2 * SS):
                draw.line(
                    [(c - 11.5 * SS, c + dy), (c + 8.0 * SS, c + dy)],
                    fill=rgba_col,
                    width=int(2.4 * SS),
                )
                draw.polygon(
                    [
                        (c + 12.6 * SS, c + dy),
                        (c + 6.5 * SS, c + dy - 2.8 * SS),
                        (c + 6.5 * SS, c + dy + 2.8 * SS),
                    ],
                    fill=C_WHITE,
                )

        _save_ss(_with_glow(img, col, 2.2, 0.55), OUT_DIR / fname, s, s)
        items.append((fname, label))

    return items


def main() -> None:
    """Tạo trọn bộ hình ảnh PNG 2D vào thư mục assets/sprites/."""
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    _gen_player_skins()
    _gen_normal_bugs()
    _gen_bosses()
    _gen_projectiles_and_telegraphs()
    _gen_vfx_and_pickups()
    _gen_environment_and_icons()

    total_files = len(list(OUT_DIR.glob("*.png")))
    total_kb = sum(p.stat().st_size for p in OUT_DIR.glob("*.png")) / 1024.0
    print(f"Đã tạo {total_files} tệp ảnh PNG tại {OUT_DIR} ({total_kb:.1f} KB).")


if __name__ == "__main__":
    main()

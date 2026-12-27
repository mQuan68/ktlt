"""Tiện ích đồ họa Vector 2D Sáng/Tối, phông tiếng Việt, nút bấm và vẽ Skin."""

from __future__ import annotations

import math
import weakref

import pygame

from algosurvivor.config import MONO_FONT_CANDIDATES, UI_FONT_CANDIDATES
from algosurvivor.systems.profile import get_skin_spec
from algosurvivor.ui.sprite_bank import SPRITE_BANK
from algosurvivor.ui.theme import ThemePalette, adapt_color, get_theme

_PANEL_CACHE: dict[
    tuple[
        int,
        int,
        tuple[int, int, int],
        tuple[int, int, int],
        int,
        int,
        int,
        bool,
    ],
    tuple[pygame.Surface, int],
] = {}
_SPRITE_CACHE: dict[tuple[object, ...], pygame.Surface] = {}
# Dùng WeakKeyDictionary theo chính đối tượng Surface để tự hủy mục đệm khi Surface
# bị thu hồi bộ nhớ, triệt tiêu hoàn toàn lỗi tái sử dụng địa chỉ id() làm chữ nhảy.
_BBOX_CACHE: weakref.WeakKeyDictionary[pygame.Surface, pygame.Rect] = (
    weakref.WeakKeyDictionary()
)


def blit_centered(
    surface: pygame.Surface,
    text_surf: pygame.Surface,
    rect: pygame.Rect,
    offset_x: int = 0,
    offset_y: int = 0,
) -> None:
    """Căn giữa quang học theo vùng mực thực tế (get_bounding_rect) trong hình."""
    bbox = _BBOX_CACHE.get(text_surf)
    if bbox is None:
        bbox = text_surf.get_bounding_rect()
        _BBOX_CACHE[text_surf] = bbox
    if bbox.width == 0 or bbox.height == 0:
        x = rect.centerx - text_surf.get_width() // 2 + offset_x
        y = rect.centery - text_surf.get_height() // 2 + offset_y
    else:
        x = rect.centerx - (bbox.left + bbox.width // 2) + offset_x
        y = rect.centery - (bbox.top + bbox.height // 2) + offset_y
    surface.blit(text_surf, (x, y))


def _maybe_convert_alpha(surf: pygame.Surface) -> pygame.Surface:
    """Chuyển định dạng Surface sang native alpha nếu màn hình đã khởi tạo."""
    if pygame.display.get_surface() is not None:
        return surf.convert_alpha()
    return surf


class FontCache:
    """Bộ đệm phông chữ và bề mặt chữ tiếng Việt tránh render lại mỗi khung hình."""

    def __init__(self) -> None:
        self._cache: dict[tuple[bool, int, bool], pygame.font.Font] = {}
        self._text_cache: dict[
            tuple[str, int, tuple[int, int, int], bool, bool], pygame.Surface
        ] = {}
        self._outline_cache: dict[
            tuple[
                str,
                int,
                tuple[int, int, int],
                tuple[int, int, int],
                bool,
                bool,
            ],
            pygame.Surface,
        ] = {}

    def get(
        self, size: int, bold: bool = False, mono: bool = False
    ) -> pygame.font.Font:
        """Lấy phông chữ theo kích thước, kiểu đậm và kiểu đơn cách."""
        key = (mono, size, bold)
        font = self._cache.get(key)
        if font is None:
            candidates = MONO_FONT_CANDIDATES if mono else UI_FONT_CANDIDATES
            font = pygame.font.SysFont(candidates, size, bold=bold)
            self._cache[key] = font
        return font

    def render_text(
        self,
        text: str,
        size: int,
        color: tuple[int, int, int],
        bold: bool = False,
        mono: bool = False,
    ) -> pygame.Surface:
        """Lấy hoặc kết xuất kèm bộ nhớ đệm Surface văn bản giúp tối ưu 120 FPS."""
        key = (text, size, color, bold, mono)
        surf = self._text_cache.get(key)
        if surf is None:
            if len(self._text_cache) >= 640:
                self._text_cache.clear()
            raw = self.get(size, bold=bold, mono=mono).render(text, True, color)
            surf = _maybe_convert_alpha(raw)
            self._text_cache[key] = surf
        return surf

    def render_outlined_text(
        self,
        text: str,
        size: int,
        color: tuple[int, int, int],
        outline_color: tuple[int, int, int],
        bold: bool = True,
        mono: bool = False,
    ) -> pygame.Surface:
        """Kết xuất chữ có viền tương phản 1px lưu đệm giúp số sát thương sắc 2 nền."""
        key = (text, size, color, outline_color, bold, mono)
        surf = self._outline_cache.get(key)
        if surf is not None:
            return surf
        if len(self._outline_cache) >= 512:
            self._outline_cache.clear()
        font = self.get(size, bold=bold, mono=mono)
        fg = font.render(text, True, color)
        bg = font.render(text, True, outline_color)
        w, h = fg.get_size()
        out = pygame.Surface((w + 2, h + 2), pygame.SRCALPHA)
        for ox, oy in ((-1, 0), (1, 0), (0, -1), (0, 1), (1, 1)):
            out.blit(bg, (1 + ox, 1 + oy))
        out.blit(fg, (1, 1))
        surf = _maybe_convert_alpha(out)
        self._outline_cache[key] = surf
        return surf


def regular_polygon(
    cx: float, cy: float, radius: float, sides: int, rotation: float = 0.0
) -> list[tuple[float, float]]:
    """Tạo danh sách đỉnh đa giác đều bằng phép quay cộng dồn tiết kiệm sin/cos."""
    step = 2.0 * math.pi / sides
    c_step = math.cos(step)
    s_step = math.sin(step)
    vx = math.cos(rotation) * radius
    vy = math.sin(rotation) * radius
    pts: list[tuple[float, float]] = []
    for _ in range(sides):
        pts.append((cx + vx, cy + vy))
        vx, vy = vx * c_step - vy * s_step, vx * s_step + vy * c_step
    return pts


def get_bug_sprite(
    bug_type: str,
    radius: float,
    color: tuple[int, int, int],
    outline: tuple[int, int, int],
    red: tuple[int, int, int],
    angle_bin: int,
    angle_steps: int = 24,
) -> pygame.Surface:
    """Lấy hoặc tạo sprite Vector đã cache cho Bug giúp blit mượt ở 120+ FPS."""
    r_int = int(round(radius))
    key = (bug_type, r_int, color, outline, red, angle_bin)
    cached = _SPRITE_CACHE.get(key)
    if cached is not None:
        return cached

    if len(_SPRITE_CACHE) >= 768:
        _SPRITE_CACHE.clear()

    pad = 5
    half = r_int + pad
    size = half * 2
    surf = pygame.Surface((size, size), pygame.SRCALPHA)
    rot = angle_bin * (2.0 * math.pi / angle_steps)
    cx = float(half)
    cy = float(half)

    if bug_type == "syntax_error":
        pts = regular_polygon(cx, cy, radius + 2, 3, rotation=rot)
        pygame.draw.polygon(surf, color, pts)
        pygame.draw.polygon(surf, outline, pts, width=1)
    elif bug_type in {"memory_leak", "memory_leak_mini"}:
        pts = regular_polygon(cx, cy, radius, 6, rotation=rot)
        pygame.draw.polygon(surf, color, pts)
        pygame.draw.polygon(surf, outline, pts, width=2)
    elif bug_type == "infinite_loop":
        pygame.draw.circle(surf, color, (half, half), r_int, width=3)
        pts = regular_polygon(cx, cy, radius * 0.62, 4, rotation=-rot)
        pygame.draw.polygon(surf, color, pts)
    elif bug_type == "null_sniper":
        pts = regular_polygon(cx, cy, radius + 2, 5, rotation=rot)
        pygame.draw.polygon(surf, color, pts)
        pygame.draw.polygon(surf, outline, pts, width=2)
        pygame.draw.circle(surf, red, (half, half), 4)
    else:  # ddos_swarm
        pts = regular_polygon(cx, cy, radius + 1, 4, rotation=rot)
        pygame.draw.polygon(surf, color, pts)

    surf = _maybe_convert_alpha(surf)
    _SPRITE_CACHE[key] = surf
    return surf


def get_gem_sprite(
    radius: float,
    color: tuple[int, int, int],
    outline: tuple[int, int, int],
    angle_bin: int,
    angle_steps: int = 12,
) -> pygame.Surface:
    """Lấy hoặc tạo sprite Vector đã cache cho ngọc Bit kinh nghiệm XP."""
    r_int = int(round(radius))
    key = ("xp_gem", r_int, color, outline, angle_bin)
    cached = _SPRITE_CACHE.get(key)
    if cached is not None:
        return cached
    if len(_SPRITE_CACHE) >= 768:
        _SPRITE_CACHE.clear()

    half = r_int + 3
    size = half * 2
    surf = pygame.Surface((size, size), pygame.SRCALPHA)
    rot = angle_bin * (2.0 * math.pi / angle_steps)
    pts = regular_polygon(float(half), float(half), radius, 4, rotation=rot)
    pygame.draw.polygon(surf, color, pts)
    pygame.draw.polygon(surf, outline, pts, width=1)
    surf = _maybe_convert_alpha(surf)
    _SPRITE_CACHE[key] = surf
    return surf


def star_polygon(
    cx: float,
    cy: float,
    outer_r: float,
    inner_r: float,
    points: int = 8,
    rotation: float = 0.0,
) -> list[tuple[float, float]]:
    """Tạo danh sách đỉnh ngôi sao nhiều cánh cho Skin Quantum Star."""
    verts: list[tuple[float, float]] = []
    step = math.pi / points
    for i in range(points * 2):
        r = outer_r if i % 2 == 0 else inner_r
        ang = rotation + i * step
        verts.append((cx + math.cos(ang) * r, cy + math.sin(ang) * r))
    return verts


def draw_player_skin(
    surface: pygame.Surface,
    cx: float,
    cy: float,
    radius: float,
    skin_id: str,
    phase: float,
    theme: ThemePalette | None = None,
    flash_white: bool = False,
) -> None:
    """Vẽ Nhân Kernel bằng sprite PNG 4x supersampling (tự fallback vector)."""
    th = theme or get_theme()
    spec = get_skin_spec(skin_id)
    primary = th.outline if flash_white else adapt_color(spec.primary_color)
    secondary = adapt_color(spec.secondary_color)

    sprite_name = f"player_{spec.skin_id}"
    scale_pct = max(40, int(round((radius / 18.0) * 100.0)))
    # Xoay nhẹ mượt theo 36 góc rời rạc để bảo toàn 120 FPS không tính polygon mỗi frame
    rot = phase * 0.28
    sp = (
        SPRITE_BANK.get_flash(sprite_name, rot, steps=36, scale_pct=scale_pct)
        if flash_white
        else SPRITE_BANK.get_rotated(sprite_name, rot, steps=36, scale_pct=scale_pct)
    )
    if sp is not None:
        glow_d = int(radius * (3.7 + 0.25 * math.sin(phase)))
        SPRITE_BANK.blit_glow(surface, cx, cy, glow_d, spec.primary_color, alpha=110)
        surface.blit(
            sp, (int(cx) - sp.get_width() // 2, int(cy) - sp.get_height() // 2)
        )
        return

    aura_r = int(radius + 7 + 2.5 * math.sin(phase))
    pygame.draw.circle(surface, secondary, (int(cx), int(cy)), aura_r, width=2)

    if spec.shape_style == "double_hex":
        outer = regular_polygon(cx, cy, radius + 1.5, 6, rotation=phase * 0.35)
        inner = regular_polygon(cx, cy, radius * 0.65, 6, rotation=-phase * 0.55)
        pygame.draw.polygon(surface, primary, outer)
        pygame.draw.polygon(surface, th.outline, outer, width=2)
        pygame.draw.polygon(surface, secondary, inner)
        pygame.draw.polygon(surface, th.core_center, inner, width=2)
    elif spec.shape_style == "star8":
        pts = star_polygon(
            cx, cy, radius + 3.0, radius * 0.56, points=8, rotation=phase * 0.4
        )
        pygame.draw.polygon(surface, primary, pts)
        pygame.draw.polygon(surface, th.outline, pts, width=2)
        pygame.draw.circle(surface, secondary, (int(cx), int(cy)), int(radius * 0.36))
    elif spec.shape_style == "prism":
        diamond = regular_polygon(cx, cy, radius + 3.0, 4, rotation=phase * 0.3)
        inner = regular_polygon(
            cx, cy, radius * 0.62, 4, rotation=phase * 0.3 + math.pi / 4
        )
        pygame.draw.polygon(surface, primary, diamond)
        pygame.draw.polygon(surface, th.outline, diamond, width=2)
        pygame.draw.polygon(surface, secondary, inner)
        pygame.draw.polygon(surface, th.core_center, inner, width=1)
    elif spec.shape_style == "architect":
        outer_ring = regular_polygon(cx, cy, radius + 3.0, 12, rotation=phase * 0.25)
        mid_tri = regular_polygon(cx, cy, radius * 0.78, 3, rotation=-phase * 0.6)
        inv_tri = regular_polygon(
            cx, cy, radius * 0.78, 3, rotation=-phase * 0.6 + math.pi
        )
        pygame.draw.polygon(surface, primary, outer_ring)
        pygame.draw.polygon(surface, th.outline, outer_ring, width=2)
        pygame.draw.polygon(surface, secondary, mid_tri, width=2)
        pygame.draw.polygon(surface, th.outline, inv_tri, width=2)
    else:  # kernel_core
        core_pts = regular_polygon(cx, cy, radius, 6, rotation=phase * 0.25)
        pygame.draw.polygon(surface, primary, core_pts)
        pygame.draw.polygon(surface, th.outline, core_pts, width=2)

    pygame.draw.circle(
        surface, th.core_center, (int(cx), int(cy)), max(4, int(radius * 0.3))
    )


def draw_weapon_icon(
    surface: pygame.Surface,
    weapon_key: str,
    cx: float,
    cy: float,
    size: int,
    color: tuple[int, int, int],
    dimmed: bool = False,
) -> None:
    """Vẽ biểu tượng vũ khí/tiến hóa bằng PNG 4x supersampling (tự fallback vector)."""
    icon_surf = SPRITE_BANK.get_icon(f"icon_{weapon_key}", max(20, size + 8), dimmed)
    if icon_surf is not None:
        surface.blit(
            icon_surf,
            (
                int(cx) - icon_surf.get_width() // 2,
                int(cy) - icon_surf.get_height() // 2,
            ),
        )
        return

    th = get_theme()
    col = th.muted if dimmed else adapt_color(color)
    r = size * 0.44
    ix, iy = int(cx), int(cy)

    if weapon_key == "binary_pulse":
        # Hai tia xung năng lượng nhị phân đối xứng
        pygame.draw.circle(surface, col, (ix, iy), max(4, int(r * 0.86)), width=2)
        pygame.draw.line(
            surface, col, (ix - int(r * 0.45), iy), (ix + int(r * 0.45), iy), 2
        )
        pygame.draw.circle(surface, col, (ix - int(r * 0.35), iy), 2)
        pygame.draw.circle(surface, col, (ix + int(r * 0.35), iy), 2)
    elif weapon_key == "stack_shield":
        # Ba tầng ngăn xếp LIFO xếp chồng rõ nét ở mọi kích thước
        w = max(10, int(r * 1.45))
        h = 2 if size <= 26 else 3
        step = h + (3 if size <= 26 else 4)
        top_y = iy - step
        for i in range(3):
            bar_w = w if i == 0 else max(6, w - i * 3)
            pygame.draw.rect(
                surface,
                col,
                pygame.Rect(ix - bar_w // 2, top_y + i * step, bar_w, h),
                border_radius=1,
            )
    elif weapon_key == "queue_turret":
        # Dãy hàng đợi 3 nút FIFO nối mũi tên bắn
        for idx, ox in enumerate((-int(r * 0.62), 0, int(r * 0.62))):
            rad = 2 + idx
            w_circle = 0 if idx == 2 else 2
            pygame.draw.circle(surface, col, (ix + ox, iy), rad, width=w_circle)
        tip = (ix + int(r * 1.0), iy)
        top = (ix + int(r * 0.42), iy - int(r * 0.45))
        bot = (ix + int(r * 0.42), iy + int(r * 0.45))
        pygame.draw.lines(surface, col, False, [top, tip, bot], 2)
    elif weapon_key == "bfs_shockwave":
        # Ba vòng sóng xung kích đồng tâm BFS
        pygame.draw.circle(surface, col, (ix, iy), max(3, int(r * 0.30)))
        pygame.draw.circle(surface, col, (ix, iy), max(6, int(r * 0.64)), width=2)
        pygame.draw.circle(surface, col, (ix, iy), max(9, int(r * 0.98)), width=1)
    elif weapon_key == "recursion_boomerang":
        # Lưỡi cắt đệ quy 4 cánh xoay
        pts = star_polygon(cx, cy, r, r * 0.36, points=4, rotation=math.pi / 4)
        pygame.draw.polygon(surface, col, pts, width=2)
        pygame.draw.circle(surface, col, (ix, iy), 3)
    else:  # hash_lightning
        # Tia sét bảng băm O(1)
        bolt = [
            (ix + int(r * 0.18), iy - int(r * 0.95)),
            (ix - int(r * 0.42), iy + int(r * 0.05)),
            (ix + int(r * 0.06), iy + int(r * 0.05)),
            (ix - int(r * 0.22), iy + int(r * 0.95)),
            (ix + int(r * 0.46), iy - int(r * 0.12)),
            (ix - int(r * 0.02), iy - int(r * 0.12)),
        ]
        pygame.draw.polygon(surface, col, bolt, width=0 if not dimmed else 2)


def draw_rounded_panel(
    surface: pygame.Surface,
    rect: pygame.Rect,
    bg_color: tuple[int, int, int] | None = None,
    border_color: tuple[int, int, int] | None = None,
    border_width: int = 2,
    radius: int = 14,
    alpha: int = 236,
) -> None:
    """Vẽ khung kính mờ Glassmorphism có đổ bóng mềm và dải phản sáng mịn."""
    th = get_theme()
    is_light = th.mode == "light"
    bg = bg_color if bg_color is not None else th.panel_bg
    border = border_color if border_color is not None else th.panel_border
    key = (
        rect.width,
        rect.height,
        bg,
        border,
        border_width,
        radius,
        alpha,
        is_light,
    )
    cached = _PANEL_CACHE.get(key)
    if cached is None:
        if len(_PANEL_CACHE) >= 240:
            _PANEL_CACHE.clear()
        pad = 6
        rw, rh = rect.width, rect.height
        raw = pygame.Surface((rw + pad * 2, rh + pad * 2), pygame.SRCALPHA)

        # 1. Bóng đổ mềm tạo chiều sâu nổi cho bảng trên cả nền Tối và nền Sáng
        sh_col = (15, 23, 42, 24) if is_light else (2, 4, 12, 84)
        sh_col_in = (15, 23, 42, 40) if is_light else (2, 4, 12, 122)
        pygame.draw.rect(
            raw,
            sh_col,
            pygame.Rect(pad - 1, pad + 3, rw + 2, rh + 2),
            border_radius=radius + 2,
        )
        pygame.draw.rect(
            raw,
            sh_col_in,
            pygame.Rect(pad, pad + 2, rw, rh),
            border_radius=radius,
        )

        # 2. Hào quang viền mảnh bên ngoài cho các khối nổi bật trên nền Tối
        if (not is_light) and border_width >= 2:
            pygame.draw.rect(
                raw,
                (*border, 42),
                pygame.Rect(pad - 2, pad - 2, rw + 4, rh + 4),
                width=2,
                border_radius=radius + 2,
            )

        # 3. Thân kính mờ Glassmorphism + dải phản sáng trộn RGB (GIỮ NGUYÊN alpha gốc)
        body_rect = pygame.Rect(pad, pad, rw, rh)
        pygame.draw.rect(raw, (*bg, alpha), body_rect, border_radius=radius)

        sheen_h = max(8, min(32, rh // 3))
        if rw > radius * 2 + 6 and rh >= 26:
            # Trộn thẳng vào RGB của nền và giữ nguyên `alpha` (tránh pygame.draw.line
            # ghi đè alpha thấp lên SRCALPHA tạo dải xám thủng nền trên modal Sáng)
            r0, g0, b0 = bg
            max_mix = 0.24 if is_light else 0.085
            bw_in = max(1, border_width)
            for row in range(sheen_h):
                t = 1.0 - (row / sheen_h)
                mix = max_mix * (t * t)
                nr = min(255, int(r0 + (255 - r0) * mix))
                ng = min(255, int(g0 + (255 - g0) * mix))
                nb = min(255, int(b0 + (255 - b0) * mix))
                if nr == r0 and ng == g0 and nb == b0:
                    continue
                y_in = bw_in + row
                if y_in < radius:
                    dy = radius - y_in
                    rad_sq = radius * radius
                    corner_x = int(
                        math.ceil(radius - math.sqrt(max(0.0, rad_sq - dy * dy)))
                    )
                else:
                    corner_x = 0
                lx0 = pad + max(bw_in, corner_x + 1)
                lx1 = pad + rw - 1 - max(bw_in, corner_x + 1)
                if lx1 > lx0:
                    pygame.draw.line(
                        raw,
                        (nr, ng, nb, alpha),
                        (lx0, pad + y_in),
                        (lx1, pad + y_in),
                        1,
                    )
            # Chỉ phản sáng kính 1px sát mép trên (trộn RGB, giữ nguyên alpha)
            hi_mix = 0.55 if is_light else 0.18
            hr = min(255, int(r0 + (255 - r0) * hi_mix))
            hg = min(255, int(g0 + (255 - g0) * hi_mix))
            hb = min(255, int(b0 + (255 - b0) * hi_mix))
            if (hr, hg, hb) != (r0, g0, b0):
                pygame.draw.line(
                    raw,
                    (hr, hg, hb, alpha),
                    (pad + radius, pad + bw_in),
                    (pad + rw - 1 - radius, pad + bw_in),
                    1,
                )

        # 4. Viền chính sắc nét
        if border_width > 0:
            pygame.draw.rect(
                raw,
                (*border, min(255, alpha + 24)),
                body_rect,
                width=border_width,
                border_radius=radius,
            )

        panel = _maybe_convert_alpha(raw)
        cached = (panel, pad)
        _PANEL_CACHE[key] = cached
    panel, pad = cached
    surface.blit(panel, (rect.left - pad, rect.top - pad))


def draw_wrapped_text(
    surface: pygame.Surface,
    text: str,
    font: pygame.font.Font,
    color: tuple[int, int, int],
    rect: pygame.Rect,
    line_spacing: int = 5,
    align: str = "left",
    valign: str = "top",
) -> int:
    """Tự động ngắt dòng văn bản tiếng Việt trong `rect`, trả về tọa độ y cuối."""
    words = text.split()
    lines: list[str] = []
    current = ""

    for word in words:
        candidate = f"{current} {word}".strip()
        if font.size(candidate)[0] <= rect.width or not current:
            current = candidate
        else:
            lines.append(current)
            current = word
    if current:
        lines.append(current)

    line_h = font.get_linesize()
    total_h = len(lines) * line_h + max(0, len(lines) - 1) * line_spacing
    if valign == "center" and total_h < rect.height:
        y = rect.top + (rect.height - total_h) // 2
    else:
        y = rect.top

    for line in lines:
        if y + line_h > rect.bottom + 6:
            break
        rendered = font.render(line, True, color)
        if align == "center":
            x = rect.centerx - rendered.get_width() // 2
        elif align == "right":
            x = rect.right - rendered.get_width()
        else:
            x = rect.left
        surface.blit(rendered, (x, y))
        y += line_h + line_spacing
    return y


class NeonButton:
    """Nút bấm bo góc thích ứng chủ đề Sáng/Tối hỗ trợ chuột và phím tắt."""

    def __init__(
        self,
        rect: pygame.Rect,
        title: str,
        accent_color: tuple[int, int, int],
        subtitle: str = "",
        hotkey_label: str = "",
        title_size: int = 21,
        primary: bool = False,
    ) -> None:
        self.rect = rect
        self.title = title
        self.accent_color = accent_color
        self.subtitle = subtitle
        self.hotkey_label = hotkey_label
        self.title_size = title_size
        self.primary = primary

    def is_hovered(self, mouse_pos: tuple[int, int]) -> bool:
        """Kiểm tra con trỏ chuột có đang nằm trên nút hay không."""
        return self.rect.collidepoint(mouse_pos)

    def render(
        self,
        surface: pygame.Surface,
        fonts: FontCache,
        mouse_pos: tuple[int, int],
        selected: bool = False,
    ) -> None:
        """Vẽ nút bấm tuân thủ phân cấp 60-30-10 giữa nút chính và nút phụ."""
        th = get_theme()
        accent = adapt_color(self.accent_color)
        hovered = self.is_hovered(mouse_pos) or selected
        bg = th.card_hover if hovered else th.card_bg
        active = hovered or self.primary
        border_col = accent if active else th.panel_border_soft
        border_w = 2 if active else 1
        draw_rounded_panel(
            surface,
            self.rect,
            bg_color=bg,
            border_color=border_col,
            border_width=border_w,
            radius=12,
            alpha=244,
        )

        if active:
            bar_rect = pygame.Rect(
                self.rect.left + 7, self.rect.top + 10, 4, self.rect.height - 20
            )
            pygame.draw.rect(surface, accent, bar_rect, border_radius=2)

        title_font = fonts.get(self.title_size, bold=True)
        sub_font = fonts.get(14, bold=False)

        text_left = self.rect.left + 22
        text_width = self.rect.width - 34

        if self.hotkey_label:
            badge_surf = fonts.render_text(
                self.hotkey_label,
                13,
                accent if active else th.muted,
                bold=True,
                mono=True,
            )
            badge_rect = pygame.Rect(
                self.rect.right - badge_surf.get_width() - 22,
                self.rect.top + 12,
                badge_surf.get_width() + 14,
                23,
            )
            pygame.draw.rect(surface, th.badge_bg, badge_rect, border_radius=6)
            pygame.draw.rect(
                surface,
                accent if active else th.panel_border_soft,
                badge_rect,
                width=1,
                border_radius=6,
            )
            blit_centered(surface, badge_surf, badge_rect)
            text_width -= badge_rect.width + 12

        if self.subtitle:
            title_rect = pygame.Rect(text_left, self.rect.top + 16, text_width, 30)
            draw_wrapped_text(surface, self.title, title_font, th.text, title_rect)
            sub_rect = pygame.Rect(
                text_left,
                self.rect.top + 52,
                self.rect.width - 36,
                self.rect.height - 58,
            )
            draw_wrapped_text(
                surface, self.subtitle, sub_font, th.muted, sub_rect, line_spacing=3
            )
        else:
            rendered = fonts.render_text(
                self.title, self.title_size, th.text, bold=True
            )
            blit_centered(surface, rendered, self.rect)

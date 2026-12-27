"""Quản lý hai bảng màu Giao diện Tối và Giao diện Sáng (chuyển bằng phím F4)."""

from __future__ import annotations

from dataclasses import dataclass

from algosurvivor.config import (
    AMBER_NEON,
    BLUE_NEON,
    CYAN_NEON,
    GOLD_NEON,
    GREEN_NEON,
    PINK_NEON,
    PURPLE_NEON,
    RED_NEON,
    TEAL_NEON,
)

RGB = tuple[int, int, int]


@dataclass(frozen=True, slots=True)
class ThemePalette:
    """Bảng màu đồng bộ chuẩn tương phản cao cho toàn bộ giao diện và đồ họa 2D."""

    mode: str
    display_name: str
    bg: RGB
    grid: RGB
    grid_major: RGB
    addr_text: RGB
    world_border: RGB

    panel_bg: RGB
    panel_alt: RGB
    panel_border: RGB
    panel_border_soft: RGB
    card_bg: RGB
    card_hover: RGB
    badge_bg: RGB
    bar_bg: RGB
    overlay_dim: tuple[int, int, int, int]

    text: RGB
    muted: RGB
    outline: RGB
    core_center: RGB

    cyan: RGB
    blue: RGB
    green: RGB
    amber: RGB
    purple: RGB
    red: RGB
    pink: RGB
    teal: RGB
    gold: RGB

    xray_cell_fill: tuple[int, int, int, int]
    xray_cell_border: tuple[int, int, int, int]
    xray_hitbox: RGB


DARK_THEME = ThemePalette(
    mode="dark",
    display_name="TỐI",
    bg=(8, 12, 24),
    grid=(17, 27, 48),
    grid_major=(30, 48, 86),
    addr_text=(34, 54, 92),
    world_border=(0, 229, 255),
    panel_bg=(12, 19, 36),
    panel_alt=(18, 28, 52),
    panel_border=(0, 229, 255),
    panel_border_soft=(40, 58, 92),
    card_bg=(16, 26, 48),
    card_hover=(26, 44, 78),
    badge_bg=(10, 16, 32),
    bar_bg=(26, 37, 58),
    overlay_dim=(4, 7, 16, 212),
    text=(241, 245, 249),
    muted=(148, 163, 184),
    outline=(241, 245, 249),
    core_center=(8, 12, 24),
    cyan=CYAN_NEON,
    blue=BLUE_NEON,
    green=GREEN_NEON,
    amber=AMBER_NEON,
    purple=PURPLE_NEON,
    red=RED_NEON,
    pink=PINK_NEON,
    teal=TEAL_NEON,
    gold=GOLD_NEON,
    xray_cell_fill=(0, 255, 157, 24),
    xray_cell_border=(0, 255, 157, 102),
    xray_hitbox=(255, 215, 0),
)

LIGHT_THEME = ThemePalette(
    mode="light",
    display_name="SÁNG",
    bg=(242, 246, 252),
    grid=(222, 232, 246),
    grid_major=(184, 202, 228),
    addr_text=(136, 156, 186),
    world_border=(2, 132, 199),
    panel_bg=(255, 255, 255),
    panel_alt=(236, 243, 252),
    panel_border=(2, 132, 199),
    panel_border_soft=(186, 202, 226),
    card_bg=(249, 251, 255),
    card_hover=(226, 239, 254),
    badge_bg=(232, 241, 252),
    bar_bg=(203, 213, 225),
    overlay_dim=(15, 23, 42, 166),
    text=(15, 23, 42),
    muted=(71, 85, 105),
    outline=(15, 23, 42),
    core_center=(255, 255, 255),
    cyan=(2, 132, 199),
    blue=(29, 78, 216),
    green=(5, 150, 105),
    amber=(194, 65, 12),
    purple=(126, 34, 206),
    red=(220, 38, 38),
    pink=(190, 24, 93),
    teal=(15, 118, 110),
    gold=(161, 98, 7),
    xray_cell_fill=(5, 150, 105, 26),
    xray_cell_border=(5, 150, 105, 128),
    xray_hitbox=(180, 83, 9),
)

_LIGHT_COLOR_MAP: dict[RGB, RGB] = {
    CYAN_NEON: LIGHT_THEME.cyan,
    BLUE_NEON: LIGHT_THEME.blue,
    GREEN_NEON: LIGHT_THEME.green,
    AMBER_NEON: LIGHT_THEME.amber,
    PURPLE_NEON: LIGHT_THEME.purple,
    RED_NEON: LIGHT_THEME.red,
    PINK_NEON: LIGHT_THEME.pink,
    TEAL_NEON: LIGHT_THEME.teal,
    GOLD_NEON: LIGHT_THEME.gold,
    (244, 63, 94): (190, 18, 60),
    (216, 180, 254): (126, 34, 206),
    (255, 110, 130): (220, 38, 38),
    (241, 245, 249): (15, 23, 42),
    (255, 255, 255): (15, 23, 42),
}


class ThemeManager:
    """Điều phối chuyển đổi giao diện Sáng/Tối tức thì cho toàn ứng dụng."""

    def __init__(self, initial_mode: str = "dark") -> None:
        self._palette: ThemePalette = (
            LIGHT_THEME if initial_mode == "light" else DARK_THEME
        )

    @property
    def palette(self) -> ThemePalette:
        """Trả về bảng màu đang kích hoạt."""
        return self._palette

    @property
    def is_light(self) -> bool:
        """Trả True nếu đang ở chế độ giao diện Sáng."""
        return self._palette.mode == "light"

    def set_mode(self, mode: str) -> ThemePalette:
        """Thiết lập chế độ 'dark' hoặc 'light'."""
        self._palette = LIGHT_THEME if mode == "light" else DARK_THEME
        return self._palette

    def toggle(self) -> ThemePalette:
        """Chuyển đổi luân phiên giữa giao diện Tối và giao diện Sáng."""
        next_mode = "light" if self._palette.mode == "dark" else "dark"
        return self.set_mode(next_mode)

    def adapt_color(self, color: RGB) -> RGB:
        """Ánh xạ màu Neon gốc sang màu tương phản chuẩn theo chế độ hiện tại."""
        if self._palette.mode == "dark":
            return color
        mapped = _LIGHT_COLOR_MAP.get(color)
        if mapped is not None:
            return mapped
        # Hạ nhẹ độ sáng cho màu tùy chỉnh quá chói trên nền trắng
        r, g, b = color
        lum = 0.299 * r + 0.587 * g + 0.114 * b
        if lum > 175:
            return (int(r * 0.62), int(g * 0.62), int(b * 0.62))
        return color


THEME_MANAGER = ThemeManager("dark")


def get_theme() -> ThemePalette:
    """Truy cập nhanh bảng màu đang kích hoạt."""
    return THEME_MANAGER.palette


def adapt_color(color: RGB) -> RGB:
    """Ánh xạ màu nhấn sao cho nổi bật ở cả chế độ Tối và Sáng."""
    return THEME_MANAGER.adapt_color(color)

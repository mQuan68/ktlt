"""Kho nạp và đệm Sprite PNG 120+ FPS (xoay rời rạc, bóng tiếp xúc, hit-flash, glow)."""

from __future__ import annotations

import math
from pathlib import Path

import pygame

from algosurvivor.config import ROOT_DIR
from algosurvivor.ui.theme import adapt_color, get_theme

SPRITES_DIR: Path = ROOT_DIR / "assets" / "sprites"
TWO_PI = 2.0 * math.pi


def _convert_surface(surf: pygame.Surface, *, alpha: bool = True) -> pygame.Surface:
    """Chuyển định dạng ảnh sang định dạng màn hình gốc nếu đã khởi tạo display."""
    if pygame.display.get_surface() is not None:
        return surf.convert_alpha() if alpha else surf.convert()
    return surf


class SpriteBank:
    """Quản lý nạp lười và đệm biến thể sprite bảo toàn 120-144 FPS không giật cache."""

    def __init__(self, sprites_dir: Path | None = None) -> None:
        self.sprites_dir: Path = sprites_dir or SPRITES_DIR
        self._raw: dict[str, pygame.Surface | None] = {}
        self._rotated: dict[tuple[str, int, int, int], pygame.Surface] = {}
        self._flash: dict[tuple[str, int, int, int, bool], pygame.Surface] = {}
        self._tinted: dict[
            tuple[str, tuple[int, int, int], int, int, int, int], pygame.Surface
        ] = {}
        self._faded: dict[tuple[str, int, int], pygame.Surface] = {}
        self._scaled_full: dict[tuple[str, int, int], pygame.Surface] = {}
        self._display_converted: bool = False

    def _ensure_display_sync(self) -> None:
        """Tự làm mới cache nếu display vừa được khởi tạo sau lần tải headless."""
        has_disp = pygame.display.get_surface() is not None
        if has_disp and not self._display_converted:
            self._display_converted = True
            self._raw.clear()
            self._rotated.clear()
            self._flash.clear()
            self._tinted.clear()
            self._faded.clear()
            self._scaled_full.clear()

    def get(self, name: str, *, alpha: bool = True) -> pygame.Surface | None:
        """Lấy sprite PNG gốc theo tên tệp (không kèm đuôi .png)."""
        self._ensure_display_sync()
        if name in self._raw:
            return self._raw[name]
        path = self.sprites_dir / f"{name}.png"
        if not path.exists():
            self._raw[name] = None
            return None
        try:
            loaded = pygame.image.load(str(path))
            surf = _convert_surface(loaded, alpha=alpha)
        except pygame.error:
            surf = None
        self._raw[name] = surf
        return surf

    def get_scaled(self, name: str, width: int, height: int) -> pygame.Surface | None:
        """Lấy ảnh phóng/thu mịn có đệm (dùng cho Vignette toàn màn hình & Shadow)."""
        key = (name, width, height)
        cached = self._scaled_full.get(key)
        if cached is not None:
            return cached
        base = self.get(name)
        if base is None:
            return None
        if len(self._scaled_full) >= 64:
            self._scaled_full.clear()
        out = pygame.transform.smoothscale(base, (width, height))
        out = _convert_surface(out, alpha=True)
        self._scaled_full[key] = out
        return out

    def get_rotated(
        self,
        name: str,
        angle_rad: float = 0.0,
        steps: int = 24,
        scale_pct: int = 100,
    ) -> pygame.Surface | None:
        """Lấy sprite xoay góc rời rạc tránh gọi transform.rotate mỗi frame."""
        base = self.get(name)
        if base is None:
            return None
        if steps <= 1 and scale_pct == 100:
            return base
        ang_bin = int((angle_rad % TWO_PI) * steps / TWO_PI) % max(1, steps)
        key = (name, ang_bin, steps, scale_pct)
        cached = self._rotated.get(key)
        if cached is not None:
            return cached
        if len(self._rotated) >= 2048:
            self._rotated.clear()

        src = base
        if scale_pct != 100:
            nw = max(4, int(round(base.get_width() * scale_pct / 100.0)))
            nh = max(4, int(round(base.get_height() * scale_pct / 100.0)))
            src = pygame.transform.smoothscale(base, (nw, nh))

        if steps > 1 and ang_bin != 0:
            deg = -ang_bin * (360.0 / steps)
            out = pygame.transform.rotate(src, deg)
        else:
            out = src
        out = _convert_surface(out, alpha=True)
        self._rotated[key] = out
        return out

    def get_flash(
        self,
        name: str,
        angle_rad: float = 0.0,
        steps: int = 24,
        scale_pct: int = 100,
    ) -> pygame.Surface | None:
        """Lấy bóng chớp trúng đòn sắc nét (trắng rực ở nền Tối, lam đậm ở nền Sáng)."""
        is_light = get_theme().mode == "light"
        ang_bin = int((angle_rad % TWO_PI) * steps / TWO_PI) % max(1, steps)
        key = (name, ang_bin, steps, scale_pct, is_light)
        cached = self._flash.get(key)
        if cached is not None:
            return cached
        if len(self._flash) >= 1024:
            self._flash.clear()

        sp = self.get_rotated(name, angle_rad, steps=steps, scale_pct=scale_pct)
        if sp is None:
            return None
        # Dùng pygame.mask thuần C (<0.05ms) chỉ chớp trắng phần thân đặc alpha>=165
        mask = pygame.mask.from_surface(sp, 165)
        set_col = (18, 28, 56, 245) if is_light else (255, 255, 255, 248)
        flash = mask.to_surface(setcolor=set_col, unsetcolor=(0, 0, 0, 0))
        flash = _convert_surface(flash, alpha=True)
        self._flash[key] = flash
        return flash

    def get_faded(
        self,
        name: str,
        scale_pct: int = 100,
        alpha: int = 180,
    ) -> pygame.Surface | None:
        """Lấy bản giảm alpha/thu nhỏ (bóng mờ Dash & giảm nhiễu đạn cuối trận)."""
        a_bin = max(16, min(255, (alpha // 16) * 16))
        s_bin = max(30, min(140, (scale_pct // 10) * 10))
        key = (name, s_bin, a_bin)
        cached = self._faded.get(key)
        if cached is not None:
            return cached
        if len(self._faded) >= 768:
            self._faded.clear()

        sp = self.get_rotated(name, 0.0, steps=1, scale_pct=s_bin)
        if sp is None:
            return None
        out = sp.copy()
        out.fill((255, 255, 255, a_bin), special_flags=pygame.BLEND_RGBA_MULT)
        self._faded[key] = out
        return out

    def get_tinted(
        self,
        name: str,
        color: tuple[int, int, int],
        width: int,
        height: int,
        alpha: int = 255,
        angle_bin: int = 0,
        steps: int = 1,
    ) -> pygame.Surface | None:
        """Nhuộm màu và đổi cỡ sprite mặt nạ (glow, shockwave, spark, shadow)."""
        base = self.get(name)
        if base is None:
            return None
        a_bin = max(24, min(255, (alpha // 24) * 24))
        w_bin = max(4, ((width + 7) // 8) * 8)
        h_bin = max(4, ((height + 7) // 8) * 8)
        key = (name, color, w_bin, h_bin, a_bin, angle_bin if steps > 1 else 0)
        cached = self._tinted.get(key)
        if cached is not None:
            return cached
        if len(self._tinted) >= 2048:
            self._tinted.clear()

        scaled = pygame.transform.smoothscale(base, (w_bin, h_bin))
        if steps > 1 and angle_bin != 0:
            scaled = pygame.transform.rotate(scaled, -angle_bin * (360.0 / steps))
        tinted = scaled.copy()
        tinted.fill((*color, a_bin), special_flags=pygame.BLEND_RGBA_MULT)
        tinted = _convert_surface(tinted, alpha=True)
        self._tinted[key] = tinted
        return tinted

    def get_additive(
        self,
        name: str,
        color: tuple[int, int, int],
        width: int,
        height: int,
        strength: float = 0.65,
    ) -> pygame.Surface | None:
        """Nhuộm mặt nạ premultiplied (viền đen 0) để vẽ BLEND_ADD mượt không gờ."""
        base = self.get(name, alpha=False)
        if base is None:
            return None
        s_bin = max(1, min(12, int(round(strength * 12))))
        w_bin = max(8, ((width + 7) // 8) * 8)
        h_bin = max(8, ((height + 7) // 8) * 8)
        scaled_col = (
            int(color[0] * s_bin / 12.0),
            int(color[1] * s_bin / 12.0),
            int(color[2] * s_bin / 12.0),
        )
        key = (name, scaled_col, w_bin, h_bin, 255, 0)
        cached = self._tinted.get(key)
        if cached is not None:
            return cached
        if len(self._tinted) >= 2048:
            self._tinted.clear()

        scaled = pygame.transform.smoothscale(base, (w_bin, h_bin))
        out = scaled.copy()
        out.fill(scaled_col, special_flags=pygame.BLEND_RGB_MULT)
        out = _convert_surface(out, alpha=False)
        self._tinted[key] = out
        return out

    def get_contact_shadow(
        self, radius: float, *, alpha_scale: float = 1.0
    ) -> tuple[pygame.Surface, int, int] | None:
        """Lấy sprite bóng đổ tiếp xúc (đệm sẵn để gọi surface.blits hàng loạt)."""
        is_light = get_theme().mode == "light"
        w = max(16, int(round(radius * 2.35)))
        h = max(8, int(round(radius * 1.05)))
        alpha = int((128 if is_light else 184) * alpha_scale)
        sp = self.get_tinted("vfx_shadow_soft", (255, 255, 255), w, h, alpha)
        if sp is None:
            return None
        return sp, sp.get_width() // 2, sp.get_height() // 2

    def blit_contact_shadow(
        self,
        surface: pygame.Surface,
        cx: float,
        cy: float,
        radius: float,
        *,
        alpha_scale: float = 1.0,
    ) -> None:
        """Vẽ bóng đổ tiếp xúc mềm dưới chân thực thể giúp vật thể nổi khối 2.5D."""
        res = self.get_contact_shadow(radius, alpha_scale=alpha_scale)
        if res is None:
            return
        sp, hw, hh = res
        y_off = radius * 0.46
        surface.blit(sp, (int(cx) - hw, int(cy + y_off) - hh))

    def blit_glow(
        self,
        surface: pygame.Surface,
        cx: float,
        cy: float,
        diameter: int,
        color: tuple[int, int, int],
        alpha: int = 128,
    ) -> None:
        """Vẽ quầng sáng mịn: premultiplied BLEND_ADD nền Tối, alpha dịu nền Sáng."""
        is_light = get_theme().mode == "light"
        col = adapt_color(color)
        if alpha < 16 or diameter < 8:
            return
        if is_light:
            eff_alpha = int(alpha * 0.34)
            if eff_alpha < 18:
                return
            sp = self.get_tinted("vfx_glow_soft", col, diameter, diameter, eff_alpha)
            if sp is None:
                return
            pos = (int(cx) - sp.get_width() // 2, int(cy) - sp.get_height() // 2)
            surface.blit(sp, pos)
        else:
            sp = self.get_additive(
                "vfx_glow_add", col, diameter, diameter, strength=alpha / 255.0
            )
            if sp is None:
                return
            pos = (int(cx) - sp.get_width() // 2, int(cy) - sp.get_height() // 2)
            surface.blit(sp, pos, special_flags=pygame.BLEND_ADD)

    def get_icon(
        self, name: str, size: int, dimmed: bool = False
    ) -> pygame.Surface | None:
        """Lấy icon huy hiệu vũ khí sắc nét đồng đều trên cả nền Tối và Sáng."""
        base = self.get(name)
        if base is None:
            return None
        is_light = get_theme().mode == "light"
        if dimmed:
            tint = (170, 180, 198) if is_light else (160, 176, 204)
            alpha = 204 if is_light else 196
        else:
            tint = (255, 255, 255)
            alpha = 255
        return self.get_tinted(name, tint, size, size, alpha)


SPRITE_BANK = SpriteBank()

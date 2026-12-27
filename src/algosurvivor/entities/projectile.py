"""Đạn năng lượng Pooled, tia sét Hash, hạt hiệu ứng, ngọc XP, vật phẩm và chữ nổi."""

from __future__ import annotations

import math

from algosurvivor.config import AMBER_NEON, CYAN_NEON, GOLD_NEON, GREEN_NEON, RED_NEON
from algosurvivor.entities.base import Entity, next_entity_id


class Projectile(Entity):
    """Đạn năng lượng tái sử dụng qua Object Pool, hỗ trợ Boomerang và đạn đuổi."""

    def __init__(self) -> None:
        super().__init__(x=0.0, y=0.0, radius=6.0, color=CYAN_NEON, kind="projectile")
        self.damage: float = 15.0
        self.lifetime: float = 1.6
        self.pierce: int = 1
        self.label: str = "1"
        self.hit_ids: set[int] = set()
        self.is_boomerang: bool = False
        self.age: float = 0.0
        self.return_time: float = 0.52
        self.returning: bool = False
        self.return_speed: float = 520.0
        self.spin_angle: float = 0.0
        self.alive = False

    def spawn(
        self,
        x: float,
        y: float,
        vx: float,
        vy: float,
        damage: float,
        color: tuple[int, int, int],
        radius: float = 6.0,
        lifetime: float = 1.5,
        pierce: int = 1,
        label: str = "1",
        is_boomerang: bool = False,
        return_time: float = 0.52,
    ) -> None:
        """Khởi tạo lại trạng thái đạn lấy từ Object Pool."""
        self.entity_id = next_entity_id()
        self.x = x
        self.y = y
        self.vx = vx
        self.vy = vy
        self.damage = damage
        self.color = color
        self.radius = radius
        self.lifetime = lifetime
        self.pierce = pierce
        self.label = label
        self.is_boomerang = is_boomerang
        self.age = 0.0
        self.return_time = return_time
        self.returning = False
        self.return_speed = max(460.0, math.hypot(vx, vy) * 1.15)
        self.spin_angle = 0.0
        self.hit_ids.clear()
        self.alive = True

    def reset(self) -> None:
        """Xóa trạng thái trước khi trả đạn về Object Pool."""
        self.alive = False
        self.hit_ids.clear()
        self.vx = 0.0
        self.vy = 0.0
        self.is_boomerang = False
        self.returning = False
        self.age = 0.0

    def update(self, dt: float, owner_x: float = 0.0, owner_y: float = 0.0) -> None:
        """Cập nhật chuyển động đạn thường hoặc pha quay về của Recursion Boomerang."""
        self.age += dt
        if self.is_boomerang:
            self.spin_angle += dt * 14.0
            if not self.returning and self.age >= self.return_time:
                self.returning = True
                # Cho phép đạn đệ quy gây sát thương thêm một lần trên đường quay về
                self.hit_ids.clear()
            if self.returning:
                dx = owner_x - self.x
                dy = owner_y - self.y
                dist = math.hypot(dx, dy)
                if dist <= 26.0:
                    self.alive = False
                    return
                self.vx = (dx / dist) * self.return_speed
                self.vy = (dy / dist) * self.return_speed
            else:
                # Giảm dần vận tốc ở cuối pha đi ra trước khi đảo chiều
                self.vx *= max(0.0, 1.0 - 1.4 * dt)
                self.vy *= max(0.0, 1.0 - 1.4 * dt)

        self.move(dt)
        self.lifetime -= dt
        if self.lifetime <= 0.0:
            self.alive = False


class Particle:
    """Hạt hiệu ứng Neon tái sử dụng thông qua Object Pool."""

    __slots__ = (
        "x",
        "y",
        "vx",
        "vy",
        "radius",
        "color",
        "lifetime",
        "max_life",
        "is_streak",
        "alive",
    )

    def __init__(self) -> None:
        self.x: float = 0.0
        self.y: float = 0.0
        self.vx: float = 0.0
        self.vy: float = 0.0
        self.radius: float = 3.0
        self.color: tuple[int, int, int] = CYAN_NEON
        self.lifetime: float = 0.0
        self.max_life: float = 0.4
        self.is_streak: bool = False
        self.alive: bool = False

    def spawn(
        self,
        x: float,
        y: float,
        vx: float,
        vy: float,
        color: tuple[int, int, int],
        radius: float = 3.5,
        lifetime: float = 0.35,
        is_streak: bool = False,
    ) -> None:
        """Kích hoạt hạt hiệu ứng lấy từ Object Pool."""
        self.x = x
        self.y = y
        self.vx = vx
        self.vy = vy
        self.color = color
        self.radius = radius
        self.lifetime = lifetime
        self.max_life = lifetime
        self.is_streak = is_streak
        self.alive = True

    def reset(self) -> None:
        """Đặt lại hạt trước khi trả về Object Pool."""
        self.alive = False
        self.lifetime = 0.0
        self.is_streak = False

    def update(self, dt: float) -> None:
        """Cập nhật vị trí hạt với ma sát nhẹ."""
        self.x += self.vx * dt
        self.y += self.vy * dt
        drag = max(0.0, 1.0 - 3.2 * dt)
        self.vx *= drag
        self.vy *= drag
        self.lifetime -= dt
        if self.lifetime <= 0.0:
            self.alive = False


class LightningArc:
    """Tia sét giáng tức thời minh họa Hash Lightning O(1) và Quantum Compiler."""

    __slots__ = ("points", "color", "lifetime", "max_life", "width", "alive")

    def __init__(
        self,
        x1: float,
        y1: float,
        x2: float,
        y2: float,
        color: tuple[int, int, int],
        width: int = 3,
        lifetime: float = 0.22,
    ) -> None:
        dx = x2 - x1
        dy = y2 - y1
        dist = math.hypot(dx, dy) or 1.0
        perp_x = -dy / dist
        perp_y = dx / dist
        # Tạo đường gấp khúc 5 điểm sắc nét giống tia điện
        self.points: list[tuple[float, float]] = [
            (x1, y1),
            (x1 + dx * 0.28 + perp_x * 14.0, y1 + dy * 0.28 + perp_y * 14.0),
            (x1 + dx * 0.54 - perp_x * 16.0, y1 + dy * 0.54 - perp_y * 16.0),
            (x1 + dx * 0.78 + perp_x * 10.0, y1 + dy * 0.78 + perp_y * 10.0),
            (x2, y2),
        ]
        self.color = color
        self.width = width
        self.lifetime = lifetime
        self.max_life = lifetime
        self.alive = True

    def update(self, dt: float) -> None:
        """Giảm thời gian tồn tại của tia sét."""
        self.lifetime -= dt
        if self.lifetime <= 0.0:
            self.alive = False


class XpGem(Entity):
    """Viên Bit kinh nghiệm 3 bậc (Bit/Byte/KiloByte), nảy ngược rồi gia tốc hút."""

    def __init__(self, x: float, y: float, value: int) -> None:
        tier = 2 if value >= 40 else (1 if value >= 14 else 0)
        rad = 9.0 if tier == 2 else (7.5 if tier == 1 else 6.0)
        super().__init__(x=x, y=y, radius=rad, color=GREEN_NEON, kind="xp_gem")
        self.value: int = value
        self.tier: int = tier
        self.age: float = 0.0
        self.forced_magnet: bool = False
        self.magnet_active: bool = False
        self.magnet_timer: float = 0.0
        self._pop_vx: float = 0.0
        self._pop_vy: float = 0.0
        self._curve_sign: float = 1.0 if ((int(x) + int(y)) % 2 == 0) else -1.0

    def update_magnet(
        self, player_x: float, player_y: float, magnet_radius: float, dt: float
    ) -> None:
        """Hút ngọc XP theo đường cong nảy ngược 0.095s rồi lượn vòng tăng tốc."""
        self.age += dt
        dx = player_x - self.x
        dy = player_y - self.y
        dist_sq = dx * dx + dy * dy
        if not self.magnet_active and (
            self.forced_magnet or dist_sq <= magnet_radius * magnet_radius
        ):
            self.magnet_active = True
            self.magnet_timer = 0.0
            dist = math.sqrt(dist_sq) if dist_sq > 1.0 else 1.0
            # Pha nảy ngược nhẹ lệch góc tạo đường cong dopamine mượt
            nx = dx / dist
            ny = dy / dist
            self._pop_vx = (-nx + (-ny) * 0.35 * self._curve_sign) * 165.0
            self._pop_vy = (-ny + nx * 0.35 * self._curve_sign) * 165.0

        if self.magnet_active and dist_sq > 1.0:
            self.magnet_timer += dt
            if self.magnet_timer < 0.095:
                fade = 1.0 - self.magnet_timer / 0.095
                self.x += self._pop_vx * fade * dt
                self.y += self._pop_vy * fade * dt
            else:
                dist = math.sqrt(dist_sq)
                accel_t = min(1.0, (self.magnet_timer - 0.095) / 0.32)
                base_spd = 780.0 if self.forced_magnet else 390.0
                max_spd = 1120.0 if self.forced_magnet else 880.0
                pull_speed = base_spd + (max_spd - base_spd) * (accel_t * accel_t)
                nx = dx / dist
                ny = dy / dist
                # Độ cong xoáy nhỏ dần khi tiến sát Nhân Kernel để không quay quỹ đạo
                swirl = (1.0 - accel_t) * 0.28 * self._curve_sign
                self.x += (nx - ny * swirl) * pull_speed * dt
                self.y += (ny + nx * swirl) * pull_speed * dt


class PickupItem(Entity):
    """Vật phẩm chiến thuật: Nam châm, Hộp hồi máu, Xu DataBit, Rương Tiến hóa."""

    def __init__(self, x: float, y: float, item_type: str, value: int = 20) -> None:
        color_map = {
            "magnet": CYAN_NEON,
            "medkit": RED_NEON,
            "databit": GOLD_NEON,
            "chest": AMBER_NEON,
        }
        radius_map = {
            "magnet": 12.0,
            "medkit": 12.0,
            "databit": 9.5,
            "chest": 18.0,
        }
        super().__init__(
            x=x,
            y=y,
            radius=radius_map.get(item_type, 11.0),
            color=color_map.get(item_type, GOLD_NEON),
            kind="pickup",
        )
        self.item_type: str = item_type
        self.value: int = value
        self.age: float = 0.0
        self._magnet_timer: float = 0.0
        self._curve_sign: float = 1.0 if ((int(x) + int(y)) % 2 == 0) else -1.0

    def update(
        self, dt: float, player_x: float, player_y: float, magnet_radius: float
    ) -> None:
        """Cập nhật hiệu ứng nhịp và hút cong tăng tốc cho vật phẩm nhỏ."""
        self.age += dt
        if self.item_type == "chest":
            return
        dx = player_x - self.x
        dy = player_y - self.y
        dist_sq = dx * dx + dy * dy
        if dist_sq <= magnet_radius * magnet_radius and dist_sq > 1.0:
            self._magnet_timer += dt
            dist = math.sqrt(dist_sq)
            nx = dx / dist
            ny = dy / dist
            accel = min(1.0, self._magnet_timer / 0.28)
            spd = 320.0 + 420.0 * accel * accel
            swirl = (1.0 - accel) * 0.24 * self._curve_sign
            self.x += (nx - ny * swirl) * spd * dt
            self.y += (ny + nx * swirl) * spd * dt


class ShockwaveRing:
    """Vòng sóng đồng tâm trực quan hóa thuật toán BFS Shockwave và Firewall."""

    __slots__ = (
        "x",
        "y",
        "radius",
        "max_radius",
        "color",
        "lifetime",
        "max_life",
        "alive",
    )

    def __init__(
        self, x: float, y: float, max_radius: float, color: tuple[int, int, int]
    ) -> None:
        self.x = x
        self.y = y
        self.radius = 24.0
        self.max_radius = max_radius
        self.color = color
        self.max_life = 0.42
        self.lifetime = self.max_life
        self.alive = True

    def update(self, dt: float) -> None:
        """Mở rộng bán kính vòng sóng theo tiến trình thời gian."""
        self.lifetime -= dt
        if self.lifetime <= 0.0:
            self.alive = False
            return
        progress = 1.0 - (self.lifetime / self.max_life)
        self.radius = 24.0 + (self.max_radius - 24.0) * progress


class AoEHazardZone:
    """Vùng cảnh báo mặt đất 0.9s của Boss KernelPanic Pha 2 trước khi phát nổ."""

    __slots__ = (
        "x",
        "y",
        "radius",
        "timer",
        "max_timer",
        "damage",
        "detonated",
        "alive",
    )

    def __init__(
        self,
        x: float,
        y: float,
        radius: float = 92.0,
        duration: float = 0.90,
        damage: float = 22.0,
    ) -> None:
        self.x = x
        self.y = y
        self.radius = radius
        self.timer = duration
        self.max_timer = duration
        self.damage = damage
        self.detonated = False
        self.alive = True

    def update(self, dt: float) -> bool:
        """Đếm ngược vùng cảnh báo; trả True đúng khung hình phát nổ."""
        self.timer -= dt
        if self.timer <= 0.0 and not self.detonated:
            self.detonated = True
            self.alive = False
            return True
        return False


class FloatingText:
    """Chữ số sát thương nảy mượt có đà bật (pop-arc) và mờ dần cuối vòng đời."""

    __slots__ = (
        "x",
        "y",
        "vx",
        "vy",
        "text",
        "color",
        "lifetime",
        "max_life",
        "alive",
        "big",
    )

    def __init__(
        self,
        x: float,
        y: float,
        text: str,
        color: tuple[int, int, int],
        lifetime: float = 0.75,
        big: bool = False,
        vx: float = 0.0,
    ) -> None:
        self.x = x
        self.y = y
        self.vx = vx
        self.vy = -62.0 if big else -92.0
        self.text = text
        self.color = color
        self.lifetime = lifetime
        self.max_life = lifetime
        self.big = big
        self.alive = True

    def update(self, dt: float) -> None:
        """Nảy lên nhanh ban đầu rồi chậm dần mượt cho số sát thương sống động."""
        self.x += self.vx * dt
        self.y += self.vy * dt
        # Giảm tốc đứng tạo cung nảy mượt thay vì trôi đều khô cứng
        gravity = 95.0 if self.big else 185.0
        self.vy = min(-10.0, self.vy + gravity * dt)
        self.vx *= max(0.0, 1.0 - 4.5 * dt)
        self.lifetime -= dt
        if self.lifetime <= 0.0:
            self.alive = False

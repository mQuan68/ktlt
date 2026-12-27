"""Định nghĩa 5 loại Bug (gồm Sniper tầm xa), 2 Mini-Boss, Boss cuối và đạn kẻ địch."""

from __future__ import annotations

import math
from dataclasses import dataclass

from algosurvivor.config import (
    AMBER_NEON,
    PINK_NEON,
    PURPLE_NEON,
    RED_NEON,
    WORLD_HEIGHT,
    WORLD_WIDTH,
)
from algosurvivor.entities.base import Entity


@dataclass(frozen=True, slots=True)
class BugSpec:
    """Thông số cấu hình cho từng chủng loại Bug, Mini-Boss và Boss cuối."""

    bug_type: str
    display_name: str
    radius: float
    max_hp: float
    speed: float
    damage: float
    xp_value: int
    color: tuple[int, int, int]
    databit_reward: int = 0
    is_miniboss: bool = False
    is_boss: bool = False


BUG_SPECS: dict[str, BugSpec] = {
    "syntax_error": BugSpec(
        bug_type="syntax_error",
        display_name="SyntaxError",
        radius=13.0,
        max_hp=28.0,
        speed=138.0,
        damage=11.0,
        xp_value=8,
        color=RED_NEON,
        databit_reward=0,
    ),
    "memory_leak": BugSpec(
        bug_type="memory_leak",
        display_name="MemoryLeak",
        radius=20.0,
        max_hp=82.0,
        speed=82.0,
        damage=17.0,
        xp_value=18,
        color=PURPLE_NEON,
        databit_reward=0,
    ),
    "memory_leak_mini": BugSpec(
        bug_type="memory_leak_mini",
        display_name="LeakShard",
        radius=11.0,
        max_hp=26.0,
        speed=124.0,
        damage=9.0,
        xp_value=6,
        color=(216, 180, 254),
        databit_reward=0,
    ),
    "infinite_loop": BugSpec(
        bug_type="infinite_loop",
        display_name="InfiniteLoop",
        radius=15.0,
        max_hp=52.0,
        speed=122.0,
        damage=13.0,
        xp_value=14,
        color=AMBER_NEON,
        databit_reward=0,
    ),
    "ddos_swarm": BugSpec(
        bug_type="ddos_swarm",
        display_name="DDoS Swarm",
        radius=10.0,
        max_hp=20.0,
        speed=156.0,
        damage=8.0,
        xp_value=5,
        color=PINK_NEON,
        databit_reward=0,
    ),
    "null_sniper": BugSpec(
        bug_type="null_sniper",
        display_name="NullPointer Sniper",
        radius=14.0,
        max_hp=44.0,
        speed=106.0,
        damage=13.0,
        xp_value=16,
        color=(249, 115, 22),
        databit_reward=0,
    ),
    "stackoverflow_titan": BugSpec(
        bug_type="stackoverflow_titan",
        display_name="MINI-BOSS: StackOverflow Titan",
        radius=31.0,
        max_hp=1550.0,
        speed=98.0,
        damage=20.0,
        xp_value=110,
        color=(249, 115, 22),
        databit_reward=35,
        is_miniboss=True,
    ),
    "deadlock_twin": BugSpec(
        bug_type="deadlock_twin",
        display_name="MINI-BOSS: Deadlock Twin",
        radius=26.0,
        max_hp=1320.0,
        speed=114.0,
        damage=18.0,
        xp_value=85,
        color=(217, 70, 239),
        databit_reward=25,
        is_miniboss=True,
    ),
    "kernel_panic": BugSpec(
        bug_type="kernel_panic",
        display_name="BOSS: KernelPanic",
        radius=42.0,
        max_hp=4800.0,
        speed=104.0,
        damage=26.0,
        xp_value=240,
        color=(244, 63, 94),
        databit_reward=75,
        is_boss=True,
    ),
}


class BugEnemy(Entity):
    """Kẻ địch Bug cận chiến, Sniper tầm xa, Mini-Boss và Boss cuối hai pha."""

    def __init__(
        self,
        bug_type: str,
        x: float,
        y: float,
        scale: float = 1.0,
        dmg_scale: float = 1.0,
        partner_id: int | None = None,
        is_elite: bool = False,
        spawn_telegraph: float = 0.0,
    ) -> None:
        spec = BUG_SPECS[bug_type]
        eff_radius = spec.radius * 1.45 if is_elite else spec.radius
        super().__init__(x=x, y=y, radius=eff_radius, color=spec.color, kind="enemy")
        self.bug_type: str = spec.bug_type
        self.is_elite: bool = is_elite
        self.display_name: str = (
            f"ELITE {spec.display_name}" if is_elite else spec.display_name
        )
        elite_hp = 4.6 if is_elite else 1.0
        elite_dmg = 1.25 if is_elite else 1.0
        elite_spd = 1.08 if is_elite else 1.0
        self.max_hp: float = spec.max_hp * scale * elite_hp
        self.hp: float = self.max_hp
        self.ghost_hp: float = self.max_hp
        self._ghost_hp_delay: float = 0.0
        self.speed: float = (
            spec.speed * elite_spd * (1.0 + min(0.65, (scale - 1.0) * 0.14))
        )
        self.damage: float = spec.damage * dmg_scale * elite_dmg
        self.xp_value: int = spec.xp_value * 6 if is_elite else spec.xp_value
        self.databit_reward: int = (
            max(12, spec.databit_reward + 12) if is_elite else spec.databit_reward
        )
        self.is_miniboss: bool = spec.is_miniboss
        self.is_boss: bool = spec.is_boss
        self.partner_id: int | None = partner_id

        self.angle: float = 0.0
        self.age: float = 0.0
        self.hit_flash: float = 0.0
        self.knockback_vx: float = 0.0
        self.knockback_vy: float = 0.0
        self.boss_fire_timer: float = 2.0
        self.boss_aoe_timer: float = 3.8

        # Pha cảnh báo mặt đất trước khi Ring Siege / Elite / Boss xuất hiện
        self.spawn_telegraph_max: float = max(0.0, spawn_telegraph)
        self.spawn_telegraph_timer: float = max(0.0, spawn_telegraph)

        # Cơ chế ngắm bắn của NullPointer Sniper và lao húc của StackOverflow Titan
        self.charge_cd: float = 3.0
        self.telegraph_timer: float = 0.0
        self.charge_active_timer: float = 0.0
        self.charge_dir_x: float = 1.0
        self.charge_dir_y: float = 0.0
        self.sniper_cd: float = 2.2

    @property
    def is_spawning(self) -> bool:
        """Trả True khi kẻ địch đang trong pha cảnh báo mặt đất chưa gây sát thương."""
        return self.spawn_telegraph_timer > 0.0

    @property
    def is_major_boss(self) -> bool:
        """Trả True nếu thực thể là Mini-Boss hoặc Boss cuối."""
        return self.is_boss or self.is_miniboss

    @property
    def is_enraged(self) -> bool:
        """Trả True khi Boss cuối KernelPanic bước vào pha 2 dưới 50% máu."""
        return self.is_boss and self.hp <= self.max_hp * 0.5

    def update_ai(self, target_x: float, target_y: float, dt: float) -> str:
        """Cập nhật hành vi truy đuổi; trả loại đạn cần bắn ('', boss, twin, sniper)."""
        self.age += dt
        if self.spawn_telegraph_timer > 0.0:
            self.spawn_telegraph_timer = max(0.0, self.spawn_telegraph_timer - dt)
            self.vx = 0.0
            self.vy = 0.0
            return ""
        if self.hit_flash > 0.0:
            self.hit_flash = max(0.0, self.hit_flash - dt)
        if self._ghost_hp_delay > 0.0:
            self._ghost_hp_delay = max(0.0, self._ghost_hp_delay - dt)
        elif self.ghost_hp > self.hp:
            drain = max(self.max_hp * 0.36, (self.ghost_hp - self.hp) * 3.5)
            self.ghost_hp = max(self.hp, self.ghost_hp - drain * dt)

        dx = target_x - self.x
        dy = target_y - self.y
        dist = math.hypot(dx, dy) or 1.0
        nx = dx / dist
        ny = dy / dist
        fire_kind = ""

        if self.bug_type == "null_sniper":
            if self.telegraph_timer > 0.0:
                self.telegraph_timer = max(0.0, self.telegraph_timer - dt)
                self.vx = 0.0
                self.vy = 0.0
                if self.telegraph_timer == 0.0:
                    fire_kind = "sniper"
            else:
                if dist > 330.0:
                    self.vx = nx * self.speed
                    self.vy = ny * self.speed
                elif dist < 210.0:
                    self.vx = -nx * self.speed * 0.85
                    self.vy = -ny * self.speed * 0.85
                else:
                    # Lượn ngang giữ khoảng cách an toàn
                    self.vx = -ny * self.speed * 0.55
                    self.vy = nx * self.speed * 0.55
                self.sniper_cd -= dt
                if self.sniper_cd <= 0.0 and dist <= 460.0:
                    self.sniper_cd = 2.7
                    self.telegraph_timer = 0.65
                    self.charge_dir_x = nx
                    self.charge_dir_y = ny
        elif self.bug_type == "stackoverflow_titan":
            if self.telegraph_timer > 0.0:
                self.telegraph_timer = max(0.0, self.telegraph_timer - dt)
                self.vx = 0.0
                self.vy = 0.0
                if self.telegraph_timer == 0.0:
                    self.charge_active_timer = 0.65
            elif self.charge_active_timer > 0.0:
                self.charge_active_timer = max(0.0, self.charge_active_timer - dt)
                self.vx = self.charge_dir_x * self.speed * 4.5
                self.vy = self.charge_dir_y * self.speed * 4.5
            else:
                self.vx = nx * self.speed
                self.vy = ny * self.speed
                self.charge_cd -= dt
                if self.charge_cd <= 0.0 and dist < 560.0:
                    self.charge_cd = 3.6
                    self.telegraph_timer = 0.72
                    self.charge_dir_x = nx
                    self.charge_dir_y = ny
        elif self.bug_type == "deadlock_twin":
            side = 0.58 if (self.entity_id % 2 == 0) else -0.58
            dir_x = nx - ny * side
            dir_y = ny + nx * side
            norm = math.hypot(dir_x, dir_y) or 1.0
            self.vx = (dir_x / norm) * self.speed
            self.vy = (dir_y / norm) * self.speed
        elif self.bug_type == "infinite_loop":
            swirl = 0.65 * math.sin(self.age * 3.2)
            dir_x = nx - ny * swirl
            dir_y = ny + nx * swirl
            norm = math.hypot(dir_x, dir_y) or 1.0
            self.vx = (dir_x / norm) * self.speed
            self.vy = (dir_y / norm) * self.speed
        else:
            spd_boost = 1.25 if self.is_enraged else 1.0
            self.vx = nx * self.speed * spd_boost
            self.vy = ny * self.speed * spd_boost

        self.x += (self.vx + self.knockback_vx) * dt
        self.y += (self.vy + self.knockback_vy) * dt
        if self.knockback_vx != 0.0 or self.knockback_vy != 0.0:
            decay = 1.0 - 7.5 * dt
            if decay <= 0.0:
                self.knockback_vx = 0.0
                self.knockback_vy = 0.0
            else:
                self.knockback_vx *= decay
                self.knockback_vy *= decay

        margin = self.radius + 8.0
        max_x = WORLD_WIDTH - margin
        max_y = WORLD_HEIGHT - margin
        if self.x < margin:
            self.x = margin
        elif self.x > max_x:
            self.x = max_x
        if self.y < margin:
            self.y = margin
        elif self.y > max_y:
            self.y = max_y

        if self.bug_type in {"syntax_error", "ddos_swarm", "null_sniper"}:
            self.angle = math.atan2(self.vy, self.vx)

        if self.is_boss:
            if self.is_enraged:
                self.boss_aoe_timer -= dt
                if self.boss_aoe_timer <= 0.0:
                    self.boss_aoe_timer = 4.4
                    return "boss_aoe"
            self.boss_fire_timer -= dt
            if self.boss_fire_timer <= 0.0:
                self.boss_fire_timer = 1.45 if self.is_enraged else 2.15
                return "boss"
        elif self.bug_type == "deadlock_twin":
            self.boss_fire_timer -= dt
            if self.boss_fire_timer <= 0.0:
                self.boss_fire_timer = 2.8
                return "twin"
        return fire_kind

    def apply_knockback(self, from_x: float, from_y: float, force: float) -> None:
        """Đẩy lùi Bug ra xa tâm sóng xung kích."""
        dx = self.x - from_x
        dy = self.y - from_y
        dist = math.hypot(dx, dy) or 1.0
        factor = 0.22 if self.is_major_boss else (0.48 if self.is_elite else 1.0)
        self.knockback_vx += (dx / dist) * force * factor
        self.knockback_vy += (dy / dist) * force * factor

    def take_damage(self, amount: float) -> bool:
        """Trừ máu Bug; trả True nếu Bug bị tiêu diệt."""
        self.ghost_hp = max(self.ghost_hp, self.hp)
        self._ghost_hp_delay = 0.16
        self.hp = max(0.0, self.hp - amount)
        self.hit_flash = 0.085
        if self.hp <= 0.0:
            self.alive = False
            return True
        return False


class EnemyBullet(Entity):
    """Đạn năng lượng do NullPointer Sniper, Deadlock Twins và Boss bắn ra."""

    def __init__(
        self, x: float, y: float, vx: float, vy: float, damage: float = 14.0
    ) -> None:
        super().__init__(
            x=x, y=y, radius=7.0, color=(255, 110, 130), kind="enemy_bullet"
        )
        self.vx = vx
        self.vy = vy
        self.damage: float = damage
        self.lifetime: float = 3.2
        self.grazed: bool = False

    def update(self, dt: float) -> None:
        """Cập nhật quỹ đạo và vòng đời đạn kẻ địch."""
        self.move(dt)
        self.lifetime -= dt
        if self.lifetime <= 0.0:
            self.alive = False

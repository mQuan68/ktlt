"""Thực thể Nhân Kernel hỗ trợ 8 hướng, Dash, Meta-Upgrades, Skin và thống kê chủ đề."""

from __future__ import annotations

import math

from algosurvivor.config import CYAN_NEON, WORLD_HEIGHT, WORLD_WIDTH
from algosurvivor.entities.base import Entity
from algosurvivor.systems.profile import PROFILE_STORE


class KernelPlayer(Entity):
    """Nhân Kernel do người chơi điều khiển với WASD, Dash, Skin và Meta-Upgrades."""

    def __init__(
        self,
        x: float = WORLD_WIDTH / 2,
        y: float = WORLD_HEIGHT / 2,
        skin_id: str | None = None,
        apply_meta: bool = True,
    ) -> None:
        super().__init__(x=x, y=y, radius=18.0, color=CYAN_NEON, kind="player")
        self.skin_id: str = skin_id or PROFILE_STORE.equipped_skin

        hp_lvl = PROFILE_STORE.get_meta_level("max_hp") if apply_meta else 0
        spd_lvl = PROFILE_STORE.get_meta_level("move_speed") if apply_meta else 0
        pick_lvl = PROFILE_STORE.get_meta_level("pickup_range") if apply_meta else 0
        cdr_lvl = PROFILE_STORE.get_meta_level("dash_cdr") if apply_meta else 0

        self.max_hp: float = 100.0 + hp_lvl * 12.0
        self.hp: float = self.max_hp
        self.ghost_hp: float = self.max_hp
        self._ghost_hp_delay: float = 0.0
        self.speed: float = 285.0 * (1.0 + spd_lvl * 0.05)
        self.pickup_radius: float = 125.0 * (1.0 + pick_lvl * 0.16)
        self.damage_multiplier: float = 1.0
        # Hurtbox thân thiện nhỏ hơn sprite (12.5px so với 18px) cho cảm giác né sát nút
        self.hurtbox_radius: float = 12.5
        self.crit_chance: float = 0.12
        self.crit_multiplier: float = 1.75
        self.graze_cooldown: float = 0.0
        self.graze_count: int = 0

        self.level: int = 1
        self.xp: int = 0
        self.xp_to_next: int = 28
        self.score: int = 0
        self.kills: int = 0
        self.databits_earned: int = 0
        self.correct_answers: int = 0
        self.total_answers: int = 0
        self.topic_stats: dict[str, list[int]] = {}

        self.invuln_timer: float = 0.0
        self.pulse_phase: float = 0.0
        self.facing_x: float = 1.0
        self.facing_y: float = 0.0

        # Cơ chế Lướt né Dash có hồi chiêu và bóng mờ chuyển động
        self.dash_cooldown: float = max(1.1, 2.4 * (1.0 - cdr_lvl * 0.10))
        self.dash_cd_timer: float = 0.0
        self.dash_active_timer: float = 0.0
        self.dash_dir_x: float = 1.0
        self.dash_dir_y: float = 0.0
        self.afterimages: list[tuple[float, float, float]] = []
        self._afterimage_accum: float = 0.0

    def record_topic_answer(self, topic: str, correct: bool) -> None:
        """Ghi nhận kết quả trả lời câu hỏi theo từng chủ đề Tin học."""
        bucket = self.topic_stats.setdefault(topic, [0, 0])
        if correct:
            bucket[0] += 1
        bucket[1] += 1

    @property
    def is_dashing(self) -> bool:
        """Trả True nếu nhân vật đang trong pha Lướt né Dash."""
        return self.dash_active_timer > 0.0

    @property
    def dash_ready_ratio(self) -> float:
        """Tỷ lệ hồi chiêu Dash từ 0.0 đến 1.0 để hiển thị trên HUD."""
        if self.dash_cd_timer <= 0.0:
            return 1.0
        return max(0.0, 1.0 - self.dash_cd_timer / self.dash_cooldown)

    def trigger_dash(self, move_x: float = 0.0, move_y: float = 0.0) -> bool:
        """Kích hoạt kỹ năng Lướt né Dash nếu hết thời gian hồi chiêu."""
        if self.dash_cd_timer > 0.0 or not self.alive:
            return False
        length = math.hypot(move_x, move_y)
        if length > 0.0:
            self.dash_dir_x = move_x / length
            self.dash_dir_y = move_y / length
        else:
            self.dash_dir_x = self.facing_x
            self.dash_dir_y = self.facing_y
        self.dash_active_timer = 0.18
        self.dash_cd_timer = self.dash_cooldown
        self.invuln_timer = max(self.invuln_timer, 0.28)
        self.afterimages.append((self.x, self.y, 0.26))
        return True

    def apply_input(self, move_x: float, move_y: float, dt: float) -> None:
        """Chuẩn hóa vector hướng 8 chiều, xử lý Dash và giữ trong biên thế giới."""
        if self.dash_active_timer > 0.0:
            dash_speed = self.speed * 2.95
            self.vx = self.dash_dir_x * dash_speed
            self.vy = self.dash_dir_y * dash_speed
        else:
            length = math.hypot(move_x, move_y)
            if length > 0.0:
                nx = move_x / length
                ny = move_y / length
                self.vx = nx * self.speed
                self.vy = ny * self.speed
                self.facing_x = nx
                self.facing_y = ny
            else:
                self.vx = 0.0
                self.vy = 0.0

        self.move(dt)
        margin = self.radius + 16.0
        self.x = max(margin, min(WORLD_WIDTH - margin, self.x))
        self.y = max(margin, min(WORLD_HEIGHT - margin, self.y))

    def update(self, dt: float) -> None:
        """Cập nhật nhịp phát sáng, hồi chiêu Dash, miễn nhiễm và bóng mờ."""
        self.pulse_phase += dt * 4.2
        if self.invuln_timer > 0.0:
            self.invuln_timer = max(0.0, self.invuln_timer - dt)
        if self.graze_cooldown > 0.0:
            self.graze_cooldown = max(0.0, self.graze_cooldown - dt)
        if self.dash_cd_timer > 0.0:
            self.dash_cd_timer = max(0.0, self.dash_cd_timer - dt)
        if self.dash_active_timer > 0.0:
            self.dash_active_timer = max(0.0, self.dash_active_timer - dt)
            self._afterimage_accum += dt
            if self._afterimage_accum >= 0.032:
                self._afterimage_accum = 0.0
                self.afterimages.append((self.x, self.y, 0.24))

        updated_ghosts: list[tuple[float, float, float]] = []
        for gx, gy, life in self.afterimages:
            rem = life - dt
            if rem > 0.0:
                updated_ghosts.append((gx, gy, rem))
        self.afterimages = updated_ghosts

        if self._ghost_hp_delay > 0.0:
            self._ghost_hp_delay = max(0.0, self._ghost_hp_delay - dt)
        elif self.ghost_hp > self.hp:
            drain = max(self.max_hp * 0.42, (self.ghost_hp - self.hp) * 3.8)
            self.ghost_hp = max(self.hp, self.ghost_hp - drain * dt)
        elif self.ghost_hp < self.hp:
            self.ghost_hp = self.hp

    def take_damage(self, amount: float) -> bool:
        """Giảm máu nếu hết miễn nhiễm; trả True nếu thực sự chịu sát thương."""
        if self.invuln_timer > 0.0 or not self.alive:
            return False
        self.ghost_hp = max(self.ghost_hp, self.hp)
        self._ghost_hp_delay = 0.22
        self.hp = max(0.0, self.hp - amount)
        self.invuln_timer = 0.45
        if self.hp <= 0.0:
            self.alive = False
        return True

    def heal(self, amount: float) -> None:
        """Hồi phục máu không vượt quá máu tối đa."""
        self.hp = min(self.max_hp, self.hp + amount)
        if self.ghost_hp < self.hp:
            self.ghost_hp = self.hp

    def add_xp(self, amount: int) -> bool:
        """Cộng điểm kinh nghiệm; trả True nếu đủ điều kiện lên cấp."""
        self.xp += amount
        self.score += amount * 5
        if self.xp >= self.xp_to_next:
            self.xp -= self.xp_to_next
            self.level += 1
            self.xp_to_next = int(self.xp_to_next * 1.32 + 16)
            return True
        return False

"""Hệ 6 Vũ khí Thuật toán giới hạn Max Level 5 và 3 Công thức Tiến hóa Đột biến."""

from __future__ import annotations

import math
import random
from collections import deque
from collections.abc import Sequence
from dataclasses import dataclass

from algosurvivor.config import (
    CYAN_NEON,
    GOLD_NEON,
    GREEN_NEON,
    MAX_WEAPON_LEVEL,
    PURPLE_NEON,
    RED_NEON,
    TEAL_NEON,
)
from algosurvivor.core.object_pool import ObjectPool
from algosurvivor.entities.enemy import BugEnemy
from algosurvivor.entities.projectile import LightningArc, Projectile, ShockwaveRing


@dataclass(slots=True)
class ShieldPlate:
    """Một tấm khiên trong ngăn xếp Stack Shield (LIFO)."""

    plate_index: int
    angle_offset: float
    x: float = 0.0
    y: float = 0.0
    radius: float = 13.0


@dataclass(frozen=True, slots=True)
class EvolutionRecipe:
    """Công thức hướng dữ liệu ghép 2 vũ khí Max Level 5 thành dạng siêu cấp."""

    evo_id: str
    title: str
    subtitle: str
    description: str
    weapon_a: str
    weapon_b: str
    color: tuple[int, int, int]


EVOLUTION_RECIPES: tuple[EvolutionRecipe, ...] = (
    EvolutionRecipe(
        evo_id="quantum_compiler",
        title="Quantum Compiler",
        subtitle="Kết hợp: Binary + Hash",
        description=(
            "Bắn tia nhị phân ra 6 hướng kết hợp tia sét bảng băm O(1) "
            "lan sang mục tiêu gần."
        ),
        weapon_a="binary_pulse",
        weapon_b="hash_lightning",
        color=GOLD_NEON,
    ),
    EvolutionRecipe(
        evo_id="firewall_singularity",
        title="Firewall Singularity",
        subtitle="Kết hợp: Stack + BFS",
        description=(
            "Duy trì 8 tấm khiên xoay bảo vệ liên tục kết hợp vòng sóng đẩy lùi kép."
        ),
        weapon_a="stack_shield",
        weapon_b="bfs_shockwave",
        color=GOLD_NEON,
    ),
    EvolutionRecipe(
        evo_id="parallel_pipeline",
        title="Parallel Pipeline",
        subtitle="Kết hợp: Queue + Recursion",
        description=(
            "Ụ pháo hàng đợi bắn liên tiếp nhiều mục tiêu kèm cặp lưỡi cắt quay lui."
        ),
        weapon_a="queue_turret",
        weapon_b="recursion_boomerang",
        color=(94, 234, 212),
    ),
)

EVOLUTION_MAP: dict[str, EvolutionRecipe] = {r.evo_id: r for r in EVOLUTION_RECIPES}


@dataclass(frozen=True, slots=True)
class UpgradeOption:
    """Một thẻ nâng cấp, mở khóa, tiến hóa hoặc phần thưởng trong LevelUpState."""

    key: str
    title: str
    subtitle: str
    description: str
    color: tuple[int, int, int]
    kind: str = "weapon"  # "weapon" | "evolution" | "bonus"
    badge_text: str = ""


class BinaryPulseWeapon:
    """Vũ khí 1: Xung nhị phân 0/1 (Max Lv.5), tiến hóa thành Quantum Compiler."""

    def __init__(self, initial_level: int = 1) -> None:
        self.level: int = initial_level
        self.evolved: bool = False
        self.cooldown: float = 0.54
        self._timer: float = 0.15
        self._bit_toggle: int = 0

    @property
    def is_maxed(self) -> bool:
        return self.level >= MAX_WEAPON_LEVEL

    def upgrade(self, boosted: bool = False) -> None:
        """Tăng cấp xung nhị phân giới hạn tại MAX_WEAPON_LEVEL = 5."""
        delta = 2 if boosted else 1
        self.level = min(MAX_WEAPON_LEVEL, self.level + delta)
        self.cooldown = max(0.24, 0.54 - (self.level - 1) * 0.065)

    def evolve(self) -> None:
        """Kích hoạt dạng Tiến hóa Quantum Compiler."""
        self.level = MAX_WEAPON_LEVEL
        self.evolved = True
        self.cooldown = 0.30

    def update(
        self,
        dt: float,
        origin_x: float,
        origin_y: float,
        enemies: Sequence[BugEnemy],
        pool: ObjectPool[Projectile],
        dmg_mult: float = 1.0,
    ) -> list[Projectile]:
        """Bắn chuỗi tia 0/1 hoặc chùm tia lượng tử 6 hướng khi đã Tiến hóa."""
        if self.level <= 0:
            return []
        self._timer -= dt
        if self._timer > 0.0 or not enemies:
            return []
        self._timer = self.cooldown

        spawned: list[Projectile] = []
        if self.evolved:
            nearest = min(
                enemies, key=lambda e: (e.x - origin_x) ** 2 + (e.y - origin_y) ** 2
            )
            base_ang = math.atan2(nearest.y - origin_y, nearest.x - origin_x)
            for idx in range(6):
                ang = base_ang + idx * (math.pi / 3.0)
                proj = pool.acquire()
                proj.spawn(
                    x=origin_x,
                    y=origin_y,
                    vx=math.cos(ang) * 690.0,
                    vy=math.sin(ang) * 690.0,
                    damage=34.0 * dmg_mult,
                    color=GOLD_NEON,
                    radius=10.5,
                    lifetime=1.45,
                    pierce=4,
                    label="Q1" if idx % 2 == 0 else "Q0",
                )
                spawned.append(proj)
            return spawned

        shot_count = min(1 + (self.level - 1) // 1, 4, len(enemies))
        sorted_targets = sorted(
            enemies, key=lambda e: (e.x - origin_x) ** 2 + (e.y - origin_y) ** 2
        )[:shot_count]

        damage = (15.0 + (self.level - 1) * 5.0) * dmg_mult
        pierce = 1 + (self.level - 1) // 2
        speed = 570.0

        for target in sorted_targets:
            dx = target.x - origin_x
            dy = target.y - origin_y
            dist = math.hypot(dx, dy) or 1.0
            proj = pool.acquire()
            label = str(self._bit_toggle)
            self._bit_toggle ^= 1
            proj.spawn(
                x=origin_x,
                y=origin_y,
                vx=(dx / dist) * speed,
                vy=(dy / dist) * speed,
                damage=damage,
                color=CYAN_NEON,
                radius=9.0,
                lifetime=1.35,
                pierce=pierce,
                label=label,
            )
            spawned.append(proj)
        return spawned


class StackShieldWeapon:
    """Vũ khí 2: Khiên Ngăn xếp LIFO (Max Lv.5), tiến hóa thành Firewall Singularity."""

    def __init__(self, initial_level: int = 1) -> None:
        self.level: int = initial_level
        self.evolved: bool = False
        self.max_plates: int = 2 if initial_level > 0 else 0
        self.orbit_radius: float = 58.0
        self.orbit_speed: float = 2.6
        self.damage: float = 20.0
        self.regen_time: float = 3.2
        self._regen_timer: float = 0.0
        self._base_angle: float = 0.0
        self._stack: list[ShieldPlate] = []
        if initial_level > 0:
            self._refill_all()

    @property
    def is_maxed(self) -> bool:
        return self.level >= MAX_WEAPON_LEVEL

    def _refill_all(self) -> None:
        self._stack.clear()
        for idx in range(self.max_plates):
            self._push_plate(idx + 1)

    def _push_plate(self, number: int) -> None:
        self._stack.append(ShieldPlate(plate_index=number, angle_offset=0.0))
        self._rebalance_angles()

    def _rebalance_angles(self) -> None:
        count = len(self._stack)
        if count == 0:
            return
        step = (2.0 * math.pi) / count
        for idx, plate in enumerate(self._stack):
            plate.angle_offset = idx * step

    def upgrade(self, boosted: bool = False) -> None:
        """Mở rộng sức chứa ngăn xếp khiên giới hạn tại MAX_WEAPON_LEVEL = 5."""
        delta = 2 if boosted else 1
        self.level = min(MAX_WEAPON_LEVEL, self.level + delta)
        self.max_plates = min(6, 2 + (self.level - 1))
        self.damage = 22.0 + (self.level - 1) * 7.0
        self.regen_time = max(1.4, 3.2 - (self.level - 1) * 0.40)
        while len(self._stack) < self.max_plates:
            self._push_plate(len(self._stack) + 1)

    def evolve(self) -> None:
        """Kích hoạt Firewall Singularity: 8 khiên plasma bất tử xoay tốc độ cao."""
        self.level = MAX_WEAPON_LEVEL
        self.evolved = True
        self.max_plates = 8
        self.orbit_radius = 74.0
        self.orbit_speed = 4.2
        self.damage = 40.0
        self.regen_time = 0.5
        self._refill_all()

    @property
    def plates(self) -> list[ShieldPlate]:
        return self._stack

    def update(self, dt: float, center_x: float, center_y: float) -> None:
        """Quay các tấm khiên quanh Nhân Kernel và tự nạp lại tấm bị vỡ."""
        self._base_angle += self.orbit_speed * dt
        if len(self._stack) < self.max_plates:
            self._regen_timer += dt
            if self._regen_timer >= self.regen_time:
                self._regen_timer = 0.0
                self._push_plate(len(self._stack) + 1)

        for plate in self._stack:
            ang = self._base_angle + plate.angle_offset
            plate.x = center_x + math.cos(ang) * self.orbit_radius
            plate.y = center_y + math.sin(ang) * self.orbit_radius

    def pop_top_shield(self) -> ShieldPlate | None:
        """Lấy tấm khiên đỉnh LIFO; ở dạng Firewall Singularity khiên không vỡ."""
        if not self._stack:
            return None
        if self.evolved:
            return self._stack[-1]
        popped = self._stack.pop()
        self._rebalance_angles()
        return popped


class QueueTurretWeapon:
    """Vũ khí 3: Ụ pháo Hàng đợi FIFO dùng deque, tiến hóa thành Parallel Pipeline."""

    def __init__(self, initial_level: int = 1) -> None:
        self.level: int = initial_level
        self.evolved: bool = False
        self.range_radius: float = 345.0
        self.cooldown: float = 0.44
        self._timer: float = 0.2
        self.target_queue: deque[int] = deque()
        self._queued_set: set[int] = set()
        self.active_target: BugEnemy | None = None

    @property
    def is_maxed(self) -> bool:
        return self.level >= MAX_WEAPON_LEVEL

    def upgrade(self, boosted: bool = False) -> None:
        """Tăng tầm quét và tốc độ bắn hàng đợi FIFO giới hạn tại cấp 5."""
        delta = 2 if boosted else 1
        self.level = min(MAX_WEAPON_LEVEL, self.level + delta)
        self.range_radius = min(520.0, 345.0 + (self.level - 1) * 40.0)
        self.cooldown = max(0.18, 0.44 - (self.level - 1) * 0.06)

    def evolve(self) -> None:
        """Kích hoạt Parallel Pipeline: ụ pháo đa luồng bắn 3 mục tiêu đầu hàng đợi."""
        self.level = MAX_WEAPON_LEVEL
        self.evolved = True
        self.range_radius = 600.0
        self.cooldown = 0.16

    def update(
        self,
        dt: float,
        origin_x: float,
        origin_y: float,
        enemies: Sequence[BugEnemy],
        pool: ObjectPool[Projectile],
        dmg_mult: float = 1.0,
    ) -> list[Projectile]:
        """Cập nhật hàng đợi FIFO và bắn mục tiêu đứng đầu hàng đợi."""
        if self.level <= 0:
            self.active_target = None
            return []
        enemy_map = {e.entity_id: e for e in enemies if e.alive}
        r_sq = self.range_radius * self.range_radius

        for enemy in enemies:
            if not enemy.alive or enemy.entity_id in self._queued_set:
                continue
            dx = enemy.x - origin_x
            dy = enemy.y - origin_y
            if dx * dx + dy * dy <= r_sq:
                self.target_queue.append(enemy.entity_id)
                self._queued_set.add(enemy.entity_id)

        self.active_target = None
        while self.target_queue:
            front_id = self.target_queue[0]
            candidate = enemy_map.get(front_id)
            if candidate is None:
                self.target_queue.popleft()
                self._queued_set.discard(front_id)
                continue
            dx = candidate.x - origin_x
            dy = candidate.y - origin_y
            if dx * dx + dy * dy > (self.range_radius * 1.15) ** 2:
                self.target_queue.popleft()
                self._queued_set.discard(front_id)
                continue
            self.active_target = candidate
            break

        self._timer -= dt
        if self._timer > 0.0 or self.active_target is None:
            return []
        self._timer = self.cooldown

        targets: list[BugEnemy] = [self.active_target]
        if self.evolved:
            for eid in list(self.target_queue)[1:4]:
                extra = enemy_map.get(eid)
                if extra is not None and extra.alive and extra not in targets:
                    targets.append(extra)
                if len(targets) >= 3:
                    break

        spawned: list[Projectile] = []
        speed = 760.0 if self.evolved else 640.0
        damage = (30.0 if self.evolved else (16.0 + (self.level - 1) * 5.5)) * dmg_mult
        color = (94, 234, 212) if self.evolved else (56, 189, 248)
        label = "P" if self.evolved else "Q"

        for tgt in targets:
            dx = tgt.x - origin_x
            dy = tgt.y - origin_y
            dist = math.hypot(dx, dy) or 1.0
            proj = pool.acquire()
            proj.spawn(
                x=origin_x,
                y=origin_y,
                vx=(dx / dist) * speed,
                vy=(dy / dist) * speed,
                damage=damage,
                color=color,
                radius=9.5 if self.evolved else 8.5,
                lifetime=1.15,
                pierce=2 if self.evolved else 1,
                label=label,
            )
            spawned.append(proj)
        return spawned


class BfsShockwaveWeapon:
    """Vũ khí 4: Sóng xung kích BFS (Max Lv.5), tiến hóa cùng Stack thành Firewall."""

    def __init__(self, initial_level: int = 1) -> None:
        self.level: int = initial_level
        self.evolved: bool = False
        self.cooldown: float = 3.4
        self.radius: float = 175.0
        self.damage: float = 22.0
        self.knockback: float = 300.0
        self._timer: float = 1.4

    @property
    def is_maxed(self) -> bool:
        return self.level >= MAX_WEAPON_LEVEL

    def upgrade(self, boosted: bool = False) -> None:
        """Mở rộng bán kính sóng BFS giới hạn tại cấp 5."""
        delta = 2 if boosted else 1
        self.level = min(MAX_WEAPON_LEVEL, self.level + delta)
        self.radius = min(330.0, 175.0 + (self.level - 1) * 36.0)
        self.damage = 22.0 + (self.level - 1) * 9.0
        self.cooldown = max(1.75, 3.4 - (self.level - 1) * 0.36)

    def evolve(self) -> None:
        """Nâng cấp sóng xung kích thành sóng lửa Firewall Singularity."""
        self.level = MAX_WEAPON_LEVEL
        self.evolved = True
        self.radius = 380.0
        self.damage = 54.0
        self.knockback = 410.0
        self.cooldown = 1.65

    def update(
        self,
        dt: float,
        origin_x: float,
        origin_y: float,
        enemies: Sequence[BugEnemy],
    ) -> tuple[ShockwaveRing | None, list[BugEnemy]]:
        """Phát sóng đồng tâm gây sát thương và đẩy lùi theo lớp khoảng cách."""
        if self.level <= 0:
            return None, []
        self._timer -= dt
        if self._timer > 0.0:
            return None, []
        self._timer = self.cooldown

        col = GOLD_NEON if self.evolved else PURPLE_NEON
        ring = ShockwaveRing(origin_x, origin_y, self.radius, col)
        hit_enemies: list[BugEnemy] = []
        r_sq = self.radius * self.radius
        for enemy in enemies:
            if not enemy.alive:
                continue
            dx = enemy.x - origin_x
            dy = enemy.y - origin_y
            if dx * dx + dy * dy <= r_sq:
                hit_enemies.append(enemy)
        return ring, hit_enemies


class RecursionBoomerangWeapon:
    """Vũ khí 5: Lưỡi đệ quy bay xuyên bầy Bug rồi hoàn trả về tâm Nhân Kernel."""

    def __init__(self, initial_level: int = 0) -> None:
        self.level: int = initial_level
        self.evolved: bool = False
        self.cooldown: float = 2.0
        self._timer: float = 0.6

    @property
    def is_maxed(self) -> bool:
        return self.level >= MAX_WEAPON_LEVEL

    def upgrade(self, boosted: bool = False) -> None:
        """Mở khóa hoặc tăng cấp Recursion Boomerang tối đa cấp 5."""
        delta = 2 if boosted else 1
        self.level = min(MAX_WEAPON_LEVEL, self.level + delta)
        self.cooldown = max(1.05, 2.0 - (self.level - 1) * 0.22)

    def evolve(self) -> None:
        """Kích hoạt lưỡi xoáy kép trong tổ hợp Parallel Pipeline."""
        self.level = MAX_WEAPON_LEVEL
        self.evolved = True
        self.cooldown = 1.05

    def update(
        self,
        dt: float,
        origin_x: float,
        origin_y: float,
        enemies: Sequence[BugEnemy],
        pool: ObjectPool[Projectile],
        dmg_mult: float = 1.0,
    ) -> list[Projectile]:
        """Phóng lưỡi cắt đệ quy xuyên mục tiêu rồi quay ngược về nhân vật."""
        if self.level <= 0 or not enemies:
            return []
        self._timer -= dt
        if self._timer > 0.0:
            return []
        self._timer = self.cooldown

        nearest = min(
            enemies, key=lambda e: (e.x - origin_x) ** 2 + (e.y - origin_y) ** 2
        )
        base_ang = math.atan2(nearest.y - origin_y, nearest.x - origin_x)
        count = 4 if self.evolved else min(3, 1 + (self.level - 1) // 2)
        speed = 540.0 if self.evolved else 450.0
        damage = (42.0 if self.evolved else (22.0 + (self.level - 1) * 7.0)) * dmg_mult
        color = (167, 243, 208) if self.evolved else TEAL_NEON

        spawned: list[Projectile] = []
        for idx in range(count):
            spread = (
                idx * (2.0 * math.pi / count)
                if self.evolved
                else (idx - (count - 1) / 2.0) * 0.38
            )
            ang = base_ang + spread
            proj = pool.acquire()
            proj.spawn(
                x=origin_x,
                y=origin_y,
                vx=math.cos(ang) * speed,
                vy=math.sin(ang) * speed,
                damage=damage,
                color=color,
                radius=13.0 if self.evolved else 11.0,
                lifetime=2.6,
                pierce=99,
                label="R*",
                is_boomerang=True,
                return_time=0.58 if self.evolved else 0.50,
            )
            spawned.append(proj)
        return spawned


class HashLightningWeapon:
    """Vũ khí 6: Sét Bảng băm O(1) đánh tức thời và nhảy chuỗi sang Bug kế cận."""

    def __init__(self, initial_level: int = 0) -> None:
        self.level: int = initial_level
        self.evolved: bool = False
        self.cooldown: float = 1.75
        self._timer: float = 0.5
        self.range_radius: float = 520.0

    @property
    def is_maxed(self) -> bool:
        return self.level >= MAX_WEAPON_LEVEL

    def upgrade(self, boosted: bool = False) -> None:
        """Mở khóa hoặc tăng số tia sét O(1) giới hạn tại cấp 5."""
        delta = 2 if boosted else 1
        self.level = min(MAX_WEAPON_LEVEL, self.level + delta)
        self.cooldown = max(0.85, 1.75 - (self.level - 1) * 0.21)

    def evolve(self) -> None:
        """Kích hoạt sét lượng tử nhảy chuỗi 4 mục tiêu trong Quantum Compiler."""
        self.level = MAX_WEAPON_LEVEL
        self.evolved = True
        self.cooldown = 0.80
        self.range_radius = 660.0

    def update(
        self,
        dt: float,
        origin_x: float,
        origin_y: float,
        enemies: Sequence[BugEnemy],
        dmg_mult: float = 1.0,
    ) -> tuple[list[LightningArc], list[tuple[BugEnemy, float]]]:
        """Truy xuất O(1) giáng sét trực tiếp và nhảy chuỗi sang mục tiêu gần nhất."""
        if self.level <= 0 or not enemies:
            return [], []
        self._timer -= dt
        if self._timer > 0.0:
            return [], []
        self._timer = self.cooldown

        r_sq = self.range_radius * self.range_radius
        in_range = [
            e
            for e in enemies
            if e.alive and (e.x - origin_x) ** 2 + (e.y - origin_y) ** 2 <= r_sq
        ]
        if not in_range:
            return [], []

        strikes = 4 if self.evolved else min(4, 1 + (self.level - 1) // 1)
        picked = random.sample(in_range, k=min(strikes, len(in_range)))
        base_dmg = (
            44.0 if self.evolved else (24.0 + (self.level - 1) * 8.0)
        ) * dmg_mult
        arc_color = GOLD_NEON if self.evolved else (125, 211, 252)

        arcs: list[LightningArc] = []
        hits: list[tuple[BugEnemy, float]] = []
        hit_ids: set[int] = set()

        for primary in picked:
            arcs.append(
                LightningArc(
                    origin_x,
                    origin_y,
                    primary.x,
                    primary.y,
                    arc_color,
                    width=3 if self.evolved else 2,
                )
            )
            hits.append((primary, base_dmg))
            hit_ids.add(primary.entity_id)

            # Nhảy chuỗi sang 1 Bug gần kề trong bán kính 190px
            chain_cand = [
                e
                for e in in_range
                if e.alive
                and e.entity_id not in hit_ids
                and (e.x - primary.x) ** 2 + (e.y - primary.y) ** 2 <= 190.0 * 190.0
            ]
            if chain_cand:
                nxt = min(
                    chain_cand,
                    key=lambda e: (e.x - primary.x) ** 2 + (e.y - primary.y) ** 2,
                )
                arcs.append(
                    LightningArc(primary.x, primary.y, nxt.x, nxt.y, arc_color, width=2)
                )
                hits.append((nxt, base_dmg * 0.72))
                hit_ids.add(nxt.entity_id)

        return arcs, hits


def get_upgrade_options() -> list[UpgradeOption]:
    """Danh sách mô tả 6 vũ khí thuật toán cơ bản của trò chơi AlgoSurvivor."""
    return [
        UpgradeOption(
            key="binary_pulse",
            title="Binary Pulse",
            subtitle="Xung nhị phân 0/1",
            description="Tăng số tia 0/1, sát thương và khả năng xuyên mục tiêu.",
            color=CYAN_NEON,
        ),
        UpgradeOption(
            key="stack_shield",
            title="Stack Shield",
            subtitle="Khiên Ngăn xếp LIFO",
            description="Thêm tấm khiên bảo vệ lên đỉnh ngăn xếp và hồi nhanh hơn.",
            color=GREEN_NEON,
        ),
        UpgradeOption(
            key="queue_turret",
            title="Queue Turret",
            subtitle="Ụ pháo Hàng đợi FIFO",
            description="Mở rộng tầm quét hàng đợi và tăng tốc độ bắn khóa mục tiêu.",
            color=(56, 189, 248),
        ),
        UpgradeOption(
            key="bfs_shockwave",
            title="BFS Shockwave",
            subtitle="Sóng Duyệt rộng BFS",
            description=(
                "Mở rộng bán kính vòng sóng đồng tâm và tăng lực đẩy lùi kẻ địch."
            ),
            color=PURPLE_NEON,
        ),
        UpgradeOption(
            key="recursion_boomerang",
            title="Recursion Blade",
            subtitle="Lưỡi Đệ quy quay lui",
            description=(
                "Phóng lưỡi cắt xuyên qua kẻ địch rồi tự quay về vị trí nhân vật."
            ),
            color=TEAL_NEON,
        ),
        UpgradeOption(
            key="hash_lightning",
            title="Hash Lightning",
            subtitle="Sét Bảng băm O(1)",
            description="Phóng tia sét tức thời O(1) và lan sang mục tiêu đứng gần.",
            color=GOLD_NEON,
        ),
    ]


def build_levelup_choices(
    weapon_levels: dict[str, int],
    unlocked_evos: set[str],
    count: int = 3,
) -> list[UpgradeOption]:
    """Tạo 3 thẻ nâng cấp thông minh: ưu tiên Tiến hóa, bỏ qua vũ khí Max Lv.5."""
    choices: list[UpgradeOption] = []

    # 1. Ưu tiên cao nhất: các công thức Tiến hóa đã đủ cặp Max Level 5
    for recipe in EVOLUTION_RECIPES:
        if recipe.evo_id in unlocked_evos:
            continue
        if (
            weapon_levels.get(recipe.weapon_a, 0) >= MAX_WEAPON_LEVEL
            and weapon_levels.get(recipe.weapon_b, 0) >= MAX_WEAPON_LEVEL
        ):
            choices.append(
                UpgradeOption(
                    key=recipe.evo_id,
                    title=recipe.title,
                    subtitle=recipe.subtitle,
                    description=recipe.description,
                    color=recipe.color,
                    kind="evolution",
                    badge_text="TIẾN HÓA!",
                )
            )

    # 2. Lọc các vũ khí chưa đạt Max Level 5
    available_weapons: list[UpgradeOption] = []
    for opt in get_upgrade_options():
        lvl = weapon_levels.get(opt.key, 0)
        if lvl < MAX_WEAPON_LEVEL:
            tag = (
                "MỞ KHÓA"
                if lvl == 0
                else f"LV.{lvl} -> {min(MAX_WEAPON_LEVEL, lvl + 1)}"
            )
            available_weapons.append(
                UpgradeOption(
                    key=opt.key,
                    title=opt.title,
                    subtitle=opt.subtitle,
                    description=opt.description,
                    color=opt.color,
                    kind="weapon",
                    badge_text=tag,
                )
            )

    needed = max(0, count - len(choices))
    if available_weapons and needed > 0:
        choices.extend(
            random.sample(available_weapons, k=min(needed, len(available_weapons)))
        )

    # 3. Phần thưởng dự phòng khi toàn bộ vũ khí đã Max Lv.5 (chống tăng cấp vô hạn)
    fallback_bonuses = [
        UpgradeOption(
            key="bonus_overclock_dmg",
            title="Tăng Sát thương",
            subtitle="Tăng 12% sát thương vũ khí",
            description="Tăng thêm sức sát thương cho toàn bộ các vũ khí đang sử dụng.",
            color=RED_NEON,
            kind="bonus",
            badge_text="+12% DMG",
        ),
        UpgradeOption(
            key="bonus_heal",
            title="Hồi phục Máu",
            subtitle="Hồi ngay +40 HP",
            description="Phục hồi máu cho nhân vật để tiếp tục duy trì lượt chơi.",
            color=GREEN_NEON,
            kind="bonus",
            badge_text="+40 HP",
        ),
        UpgradeOption(
            key="bonus_databit",
            title="Thưởng Điểm BIT",
            subtitle="Nhận ngay +50 BIT",
            description="Tích lũy thêm điểm thưởng để mở khóa trang phục và nâng cấp.",
            color=GOLD_NEON,
            kind="bonus",
            badge_text="+50 BIT",
        ),
    ]
    for bonus in fallback_bonuses:
        if len(choices) >= count:
            break
        choices.append(bonus)

    return choices[:count]

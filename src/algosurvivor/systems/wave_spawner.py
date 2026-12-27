"""Hệ thống sinh Bug, Sniper tầm xa, vòng vây Ring Siege, 2 Mini-Boss và Boss cuối."""

from __future__ import annotations

import math
import random

from algosurvivor.config import (
    BOSS_SPAWN_TIME_SEC,
    DIFFICULTY_PRESETS,
    MINIBOSS_1_TIME_SEC,
    MINIBOSS_2_TIME_SEC,
    WORLD_HEIGHT,
    WORLD_WIDTH,
)
from algosurvivor.entities.enemy import BugEnemy


class WaveSpawner:
    """Điều phối đợt Bug, NullPointer Sniper, Ring Siege, Mini-Boss, Boss và Vô tận."""

    def __init__(self, difficulty: str = "normal") -> None:
        preset = DIFFICULTY_PRESETS.get(difficulty, DIFFICULTY_PRESETS["normal"])
        self.difficulty: str = (
            difficulty if difficulty in DIFFICULTY_PRESETS else "normal"
        )
        self.hp_mult: float = float(preset["hp_mult"])
        self.dmg_mult: float = float(preset["dmg_mult"])
        self.spawn_mult: float = float(preset["spawn_mult"])

        self.elapsed: float = 0.0
        self.elite_1_spawned: bool = False
        self.elite_2_spawned: bool = False
        self.miniboss_1_spawned: bool = False
        self.miniboss_2_spawned: bool = False
        self.boss_spawned: bool = False
        self.endless_mode: bool = False
        self.wave_index: int = 1
        self._spawn_timer: float = 0.45
        self._swarm_timer: float = 18.0
        self._ring_timer: float = 32.0
        self._endless_boss_timer: float = 50.0
        self.pending_warning: str = ""

    def _random_ring_position(
        self,
        center_x: float,
        center_y: float,
        min_r: float = 420.0,
        max_r: float = 650.0,
    ) -> tuple[float, float]:
        """Sinh tọa độ xuất hiện ngoài vùng nhìn gần nhân vật, nằm trong biên bản đồ."""
        angle = random.uniform(0.0, 2.0 * math.pi)
        radius = random.uniform(min_r, max_r)
        wx = max(56.0, min(WORLD_WIDTH - 56.0, center_x + math.cos(angle) * radius))
        wy = max(56.0, min(WORLD_HEIGHT - 56.0, center_y + math.sin(angle) * radius))
        return wx, wy

    def _current_scale(self) -> float:
        """Tính hệ số máu kẻ địch: tăng tuyến tính trong 3 phút, lũy tiến ở Vô tận."""
        base = 1.0 + (min(self.elapsed, 180.0) / 180.0) * 1.15
        if self.elapsed > 180.0:
            extra_min = (self.elapsed - 180.0) / 30.0
            base += (extra_min**1.45) * 0.65
        return base * self.hp_mult

    def enable_endless(self) -> None:
        """Kích hoạt chế độ Chơi tiếp Vô tận sau khi thắng ván chuẩn 3 phút."""
        self.endless_mode = True
        self._endless_boss_timer = 45.0
        self.pending_warning = "CHẾ ĐỘ VÔ TẬN - MẬT ĐỘ KẺ ĐỊCH TĂNG DẦN!"

    def spawn_ring_siege(
        self,
        player_x: float,
        player_y: float,
        count: int = 20,
        scale: float = 1.0,
        spawn_telegraph: float = 0.0,
    ) -> list[BugEnemy]:
        """Sinh vòng tròn Bug khép góc xung quanh nhân vật buộc dùng Dash phá vây."""
        ring: list[BugEnemy] = []
        radius = 350.0
        for i in range(count):
            ang = i * (2.0 * math.pi / count)
            wx = max(56.0, min(WORLD_WIDTH - 56.0, player_x + math.cos(ang) * radius))
            wy = max(56.0, min(WORLD_HEIGHT - 56.0, player_y + math.sin(ang) * radius))
            btype = "syntax_error" if i % 3 == 0 else "ddos_swarm"
            ring.append(
                BugEnemy(
                    btype,
                    wx,
                    wy,
                    scale=scale,
                    dmg_scale=self.dmg_mult,
                    spawn_telegraph=spawn_telegraph,
                )
            )
        return ring

    def spawn_deadlock_pair(
        self,
        player_x: float,
        player_y: float,
        scale: float = 1.0,
        spawn_telegraph: float = 0.0,
    ) -> list[BugEnemy]:
        """Sinh cặp Mini-Boss Deadlock Twins liên kết tia năng lượng đối diện nhau."""
        ax, ay = self._random_ring_position(player_x, player_y, 440.0, 540.0)
        bx = max(56.0, min(WORLD_WIDTH - 56.0, 2.0 * player_x - ax))
        by = max(56.0, min(WORLD_HEIGHT - 56.0, 2.0 * player_y - ay))
        twin_a = BugEnemy(
            "deadlock_twin",
            ax,
            ay,
            scale=scale * self.hp_mult,
            dmg_scale=self.dmg_mult,
            spawn_telegraph=spawn_telegraph,
        )
        twin_b = BugEnemy(
            "deadlock_twin",
            bx,
            by,
            scale=scale * self.hp_mult,
            dmg_scale=self.dmg_mult,
            partner_id=twin_a.entity_id,
            spawn_telegraph=spawn_telegraph,
        )
        twin_a.partner_id = twin_b.entity_id
        return [twin_a, twin_b]

    def update(self, dt: float, player_x: float, player_y: float) -> list[BugEnemy]:
        """Trả về danh sách Bug, Sniper, Ring Siege và Boss mới xuất hiện."""
        self.elapsed += dt
        if self.endless_mode:
            self.wave_index = 1 + int(self.elapsed // 35.0)
        else:
            self.wave_index = min(5, 1 + int(self.elapsed // 35.0))
        scale = self._current_scale()
        spawned: list[BugEnemy] = []

        # 0. Quái Tinh anh Elite Bug tại 30s và 90s tạo động lực Risk vs. Reward
        if not self.elite_1_spawned and self.elapsed >= 30.0:
            self.elite_1_spawned = True
            ex, ey = self._random_ring_position(player_x, player_y, 380.0, 480.0)
            spawned.append(
                BugEnemy(
                    "memory_leak",
                    ex,
                    ey,
                    scale=scale,
                    dmg_scale=self.dmg_mult,
                    is_elite=True,
                    spawn_telegraph=0.75,
                )
            )
            self.pending_warning = "KẺ ĐỊCH MẠNH MEMORYLEAK XUẤT HIỆN!"
        if not self.elite_2_spawned and self.elapsed >= 90.0:
            self.elite_2_spawned = True
            ex, ey = self._random_ring_position(player_x, player_y, 380.0, 480.0)
            spawned.append(
                BugEnemy(
                    "infinite_loop",
                    ex,
                    ey,
                    scale=scale,
                    dmg_scale=self.dmg_mult,
                    is_elite=True,
                    spawn_telegraph=0.75,
                )
            )
            self.pending_warning = "KẺ ĐỊCH MẠNH INFINITELOOP XUẤT HIỆN!"

        # 1. Mini-Boss 1 ở mốc 60 giây: StackOverflow Titan
        if not self.miniboss_1_spawned and self.elapsed >= MINIBOSS_1_TIME_SEC:
            self.miniboss_1_spawned = True
            bx, by = self._random_ring_position(player_x, player_y, 460.0, 560.0)
            spawned.append(
                BugEnemy(
                    "stackoverflow_titan",
                    bx,
                    by,
                    scale=self.hp_mult,
                    dmg_scale=self.dmg_mult,
                    spawn_telegraph=0.75,
                )
            )
            self.pending_warning = "CẢNH BÁO: MINI-BOSS STACKOVERFLOW TITAN XUẤT HIỆN!"

        # 2. Mini-Boss 2 ở mốc 120 giây: Deadlock Twins
        if not self.miniboss_2_spawned and self.elapsed >= MINIBOSS_2_TIME_SEC:
            self.miniboss_2_spawned = True
            spawned.extend(
                self.spawn_deadlock_pair(
                    player_x, player_y, scale=1.0, spawn_telegraph=0.75
                )
            )
            self.pending_warning = "CẢNH BÁO: CẶP MINI-BOSS DEADLOCK TWINS XUẤT HIỆN!"

        # 3. Final Boss ở mốc 150 giây: KernelPanic
        if not self.boss_spawned and self.elapsed >= BOSS_SPAWN_TIME_SEC:
            self.boss_spawned = True
            bx, by = self._random_ring_position(player_x, player_y, 480.0, 600.0)
            spawned.append(
                BugEnemy(
                    "kernel_panic",
                    bx,
                    by,
                    scale=self.hp_mult,
                    dmg_scale=self.dmg_mult,
                    spawn_telegraph=0.75,
                )
            )
            self.pending_warning = "CẢNH BÁO BOSS CUỐI: KERNELPANIC XUẤT HIỆN!"

        # 4. Boss định kỳ trong Chế độ Vô tận
        if self.endless_mode:
            self._endless_boss_timer -= dt
            if self._endless_boss_timer <= 0.0:
                self._endless_boss_timer = 50.0
                if self.wave_index % 2 == 0:
                    bx, by = self._random_ring_position(
                        player_x, player_y, 460.0, 580.0
                    )
                    spawned.append(
                        BugEnemy(
                            "stackoverflow_titan",
                            bx,
                            by,
                            scale=scale * 0.85,
                            dmg_scale=self.dmg_mult * 1.2,
                        )
                    )
                    self.pending_warning = "VÔ TẬN: STACKOVERFLOW TITAN TÁI XUẤT!"
                else:
                    bx, by = self._random_ring_position(
                        player_x, player_y, 480.0, 600.0
                    )
                    spawned.append(
                        BugEnemy(
                            "kernel_panic",
                            bx,
                            by,
                            scale=scale * 0.85,
                            dmg_scale=self.dmg_mult * 1.25,
                        )
                    )
                    self.pending_warning = (
                        "VÔ TẬN: BOSS KERNELPANIC CƯỜNG HÓA XUẤT HIỆN!"
                    )

        # 5. Sinh Bug và NullPointer Sniper định kỳ theo cấp sóng
        self._spawn_timer -= dt
        if self._spawn_timer <= 0.0:
            raw_interval = max(0.22, 0.96 - (min(self.elapsed, 180.0) / 180.0) * 0.64)
            self._spawn_timer = raw_interval / self.spawn_mult
            batch_size = min(11, int((3 + int(self.elapsed // 32.0)) * self.spawn_mult))
            pool_types = ["syntax_error", "syntax_error"]
            if self.elapsed >= 14.0:
                pool_types.append("null_sniper")
            if self.elapsed >= 22.0:
                pool_types.append("memory_leak")
            if self.elapsed >= 40.0:
                pool_types.append("infinite_loop")
            if self.elapsed >= 60.0:
                pool_types.extend(["ddos_swarm", "null_sniper"])

            for _ in range(max(2, batch_size)):
                bug_type = random.choice(pool_types)
                wx, wy = self._random_ring_position(player_x, player_y)
                spawned.append(
                    BugEnemy(bug_type, wx, wy, scale=scale, dmg_scale=self.dmg_mult)
                )

        # 6. Đợt vòng vây khép góc Ring Siege kèm cảnh báo mặt đất 0.75s
        self._ring_timer -= dt
        if self._ring_timer <= 0.0:
            self._ring_timer = 38.0
            ring_cnt = min(30, 18 + self.wave_index * 2)
            spawned.extend(
                self.spawn_ring_siege(
                    player_x,
                    player_y,
                    count=ring_cnt,
                    scale=scale,
                    spawn_telegraph=0.75,
                )
            )
            self.pending_warning = "VÒNG VÂY KẺ ĐỊCH - DÙNG [SPACE] LƯỚT NÉ ĐỂ THOÁT!"

        # 7. Định kỳ tung đợt DDoS Swarm tạo nhịp cao trào
        self._swarm_timer -= dt
        if self._swarm_timer <= 0.0 and self.elapsed >= 24.0:
            self._swarm_timer = 25.0
            swarm_count = min(56, 22 + self.wave_index * 6)
            spawned.extend(
                self.spawn_demo_swarm(
                    player_x, player_y, count=swarm_count, scale=scale
                )
            )

        return spawned

    def spawn_demo_swarm(
        self,
        player_x: float,
        player_y: float,
        count: int = 150,
        scale: float = 1.0,
    ) -> list[BugEnemy]:
        """Triệu hồi đàn DDoS Swarm bằng phím F3 phục vụ trình diễn va chạm."""
        swarm: list[BugEnemy] = []
        for _ in range(count):
            wx, wy = self._random_ring_position(player_x, player_y, 260.0, 620.0)
            swarm.append(
                BugEnemy("ddos_swarm", wx, wy, scale=scale, dmg_scale=self.dmg_mult)
            )
        return swarm

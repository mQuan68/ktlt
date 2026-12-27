"""Màn hình chơi chính PlayingState: 6 Vũ khí, 3 Kết hợp, Boss, Lướt né và Vô tận."""

from __future__ import annotations

import math
import random
from typing import Any

import pygame

from algosurvivor.config import (
    AMBER_NEON,
    CYAN_NEON,
    DEFAULT_CELL_SIZE,
    DIFFICULTY_PRESETS,
    GOLD_NEON,
    GREEN_NEON,
    MATCH_DURATION_SEC,
    MAX_WEAPON_LEVEL,
    PURPLE_NEON,
    RED_NEON,
    TEAL_NEON,
    WHITE_TEXT,
)
from algosurvivor.core.collision import (
    BruteForceStrategy,
    CollisionStats,
    CollisionStrategy,
    SpatialHashStrategy,
    circles_overlap,
)
from algosurvivor.core.engine import Camera2D
from algosurvivor.core.object_pool import ObjectPool
from algosurvivor.core.state_machine import GameState, StateManager
from algosurvivor.entities.base import Entity
from algosurvivor.entities.enemy import BugEnemy, EnemyBullet
from algosurvivor.entities.player import KernelPlayer
from algosurvivor.entities.projectile import (
    AoEHazardZone,
    FloatingText,
    LightningArc,
    Particle,
    PickupItem,
    Projectile,
    ShockwaveRing,
    XpGem,
)
from algosurvivor.entities.weapon import (
    EVOLUTION_MAP,
    EVOLUTION_RECIPES,
    BfsShockwaveWeapon,
    BinaryPulseWeapon,
    HashLightningWeapon,
    QueueTurretWeapon,
    RecursionBoomerangWeapon,
    StackShieldWeapon,
)
from algosurvivor.systems.profile import PROFILE_STORE, format_fps_label
from algosurvivor.systems.quiz_bank import QuizBank
from algosurvivor.systems.sound_synth import SoundSynth
from algosurvivor.systems.wave_spawner import WaveSpawner
from algosurvivor.ui.hud import (
    render_entities,
    render_top_hud,
    render_world_background,
    render_xray_panel,
    render_xray_world,
)
from algosurvivor.ui.theme import THEME_MANAGER
from algosurvivor.ui.widgets import FontCache

WAVE_PULSE_EVENT = pygame.USEREVENT + 1
MAX_ACTIVE_PARTICLES = 240


def _point_segment_dist_sq(
    px: float, py: float, ax: float, ay: float, bx: float, by: float
) -> float:
    """Tính bình phương khoảng cách từ điểm (px, py) tới đoạn thẳng AB."""
    abx = bx - ax
    aby = by - ay
    ab_len_sq = abx * abx + aby * aby
    if ab_len_sq <= 1e-6:
        return (px - ax) ** 2 + (py - ay) ** 2
    t = max(0.0, min(1.0, ((px - ax) * abx + (py - ay) * aby) / ab_len_sq))
    cx = ax + t * abx
    cy = ay + t * aby
    return (px - cx) ** 2 + (py - cy) ** 2


class PlayingState(GameState):
    """Màn hình chiến đấu chính của trò chơi AlgoSurvivor."""

    def __init__(
        self,
        manager: StateManager,
        level_mode: str = "THPT",
        difficulty: str | None = None,
        starter_weapon: str | None = None,
    ) -> None:
        super().__init__(manager)
        self.level_mode: str = level_mode.upper()
        self.difficulty: str = difficulty or PROFILE_STORE.difficulty
        if self.difficulty not in DIFFICULTY_PRESETS:
            self.difficulty = "normal"
        self.bit_mult: float = float(DIFFICULTY_PRESETS[self.difficulty]["bit_mult"])
        self.starter_weapon: str = starter_weapon or PROFILE_STORE.starter_weapon
        self.fonts = FontCache()
        self.camera = Camera2D()
        self.player = KernelPlayer(skin_id=PROFILE_STORE.equipped_skin)
        self.spawner = WaveSpawner(difficulty=self.difficulty)
        self.quiz_bank = QuizBank(level=self.level_mode)
        self.sound = SoundSynth()

        # Khởi đầu đúng 1 vũ khí đã chọn tại Menu (5 vũ khí còn lại mở dần khi lên cấp)
        self.binary_weapon = BinaryPulseWeapon(
            initial_level=1 if self.starter_weapon == "binary_pulse" else 0
        )
        self.stack_weapon = StackShieldWeapon(
            initial_level=1 if self.starter_weapon == "stack_shield" else 0
        )
        self.queue_weapon = QueueTurretWeapon(
            initial_level=1 if self.starter_weapon == "queue_turret" else 0
        )
        self.bfs_weapon = BfsShockwaveWeapon(
            initial_level=1 if self.starter_weapon == "bfs_shockwave" else 0
        )
        self.recursion_weapon = RecursionBoomerangWeapon(
            initial_level=1 if self.starter_weapon == "recursion_boomerang" else 0
        )
        self.hash_weapon = HashLightningWeapon(
            initial_level=1 if self.starter_weapon == "hash_lightning" else 0
        )
        self.unlocked_evolutions: set[str] = set()
        # Chống khiên bất tử Firewall gây sát thương 60 lần/giây lên cùng 1 Boss
        self._shield_hit_cd: dict[int, float] = {}

        # Strategy Pattern cho phát hiện va chạm (F2 chuyển nóng)
        self.spatial_strategy = SpatialHashStrategy(cell_size=DEFAULT_CELL_SIZE)
        self.brute_strategy = BruteForceStrategy()
        self.collision_strategy: CollisionStrategy = self.spatial_strategy
        self.collision_stats = CollisionStats(
            strategy_name=self.collision_strategy.name,
            entity_count=0,
            pair_count=0,
            checks_count=0,
            elapsed_ms=0.0,
        )

        # Object Pools giảm cấp phát rác bộ nhớ
        self.projectile_pool: ObjectPool[Projectile] = ObjectPool(
            factory=Projectile, reset_fn=lambda p: p.reset(), initial_size=110
        )
        self.particle_pool: ObjectPool[Particle] = ObjectPool(
            factory=Particle, reset_fn=lambda p: p.reset(), initial_size=200
        )

        # Danh sách đối tượng sống
        self.enemies: list[BugEnemy] = []
        self.projectiles: list[Projectile] = []
        self.enemy_bullets: list[EnemyBullet] = []
        self.xp_gems: list[XpGem] = []
        self.pickups: list[PickupItem] = []
        self.particles: list[Particle] = []
        self.shockwaves: list[ShockwaveRing] = []
        self.aoe_hazards: list[AoEHazardZone] = []
        self.lightning_arcs: list[LightningArc] = []
        self.floating_texts: list[FloatingText] = []

        self.show_xray: bool = False
        self.show_help: bool = False
        self.fps_estimate: float = 60.0
        self.boss_defeated: bool = False
        self.hitstop_timer: float = 0.0
        self.warning_text: str = ""
        self.warning_timer: float = 0.0
        self._recorded_bits: int = 0
        self._recorded_kills: int = 0
        self._pending_chest_bits: int = 0

    @property
    def weapon_levels(self) -> dict[str, int]:
        """Bảng ánh xạ cấp độ hiện tại của cả 6 vũ khí thuật toán."""
        return {
            "binary_pulse": self.binary_weapon.level,
            "stack_shield": self.stack_weapon.level,
            "queue_turret": self.queue_weapon.level,
            "bfs_shockwave": self.bfs_weapon.level,
            "recursion_boomerang": self.recursion_weapon.level,
            "hash_lightning": self.hash_weapon.level,
        }

    def on_enter(self, **kwargs: Any) -> None:
        """Đăng ký sự kiện hẹn giờ tùy chỉnh khi bắt đầu hoặc tiếp tục ván chơi."""
        pygame.time.set_timer(WAVE_PULSE_EVENT, 15000)

    def on_exit(self) -> None:
        """Hủy bộ hẹn giờ Custom Event khi rời khỏi màn chơi."""
        pygame.time.set_timer(WAVE_PULSE_EVENT, 0)

    def sync_profile_rewards(self) -> int:
        """Lưu phần DataBit và kỷ lục mới tích lũy vào ProfileStore cục bộ."""
        delta_bits = max(0, self.player.databits_earned - self._recorded_bits)
        delta_kills = max(0, self.player.kills - self._recorded_kills)
        self._recorded_bits = self.player.databits_earned
        self._recorded_kills = self.player.kills
        PROFILE_STORE.record_run(
            score=self.player.score,
            elapsed_sec=self.spawner.elapsed,
            kills=delta_kills,
            earned_bits=delta_bits,
        )
        return delta_bits

    def enter_endless_mode(self) -> None:
        """Tiếp tục ván chơi hiện tại sang Chế độ Vô tận sau khi chiến thắng."""
        self.boss_defeated = False
        self.spawner.enable_endless()
        self.player.heal(40.0)
        self.warning_text = self.spawner.pending_warning
        self.warning_timer = 3.0
        self.spawner.pending_warning = ""

    def toggle_collision_strategy(self) -> None:
        """Chuyển nóng giữa Spatial Hash Grid O(N) và Brute-Force O(N^2) qua phím F2."""
        if isinstance(self.collision_strategy, SpatialHashStrategy):
            self.collision_strategy = self.brute_strategy
            msg = "CHUYỂN SANG: BRUTE-FORCE O(N^2)"
            color = RED_NEON
        else:
            self.collision_strategy = self.spatial_strategy
            msg = "CHUYỂN SANG: SPATIAL HASH (64PX)"
            color = GREEN_NEON
        self.floating_texts.append(
            FloatingText(self.player.x, self.player.y - 44, msg, color, lifetime=1.35)
        )

    def spawn_demo_swarm(self, count: int = 150) -> None:
        """Triệu hồi nhanh đàn kẻ địch bằng phím F3 để kiểm tra tải va chạm."""
        swarm = self.spawner.spawn_demo_swarm(self.player.x, self.player.y, count=count)
        self.enemies.extend(swarm)
        self.floating_texts.append(
            FloatingText(
                self.player.x,
                self.player.y - 62,
                f"+{count} KẺ ĐỊCH! Tổng hiện tại: {len(self.enemies)}",
                AMBER_NEON,
                lifetime=1.4,
            )
        )

    def trigger_evolution(self, evo_id: str) -> bool:
        """Kích hoạt công thức Tiến hóa vũ khí đột biến theo mã evo_id."""
        recipe = EVOLUTION_MAP.get(evo_id)
        if recipe is None or evo_id in self.unlocked_evolutions:
            return False
        self.unlocked_evolutions.add(evo_id)
        if evo_id == "quantum_compiler":
            self.binary_weapon.evolve()
            self.hash_weapon.evolve()
        elif evo_id == "firewall_singularity":
            self.stack_weapon.evolve()
            self.bfs_weapon.evolve()
        elif evo_id == "parallel_pipeline":
            self.queue_weapon.evolve()
            self.recursion_weapon.evolve()

        self.camera.add_shake(11.0, 0.36)
        self.hitstop_timer = max(self.hitstop_timer, 0.055)
        self.shockwaves.append(
            ShockwaveRing(self.player.x, self.player.y, 340.0, GOLD_NEON)
        )
        self._spawn_burst(
            self.player.x, self.player.y, recipe.color, count=24, streaks=True
        )
        self.sound.play("evolution")
        self.warning_text = f"KẾT HỢP VŨ KHÍ: {recipe.title.upper()}!"
        self.warning_timer = 3.0
        self._add_floating_text(
            self.player.x,
            self.player.y - 54,
            f"KẾT HỢP: {recipe.title.upper()}!",
            GOLD_NEON,
            lifetime=1.8,
            big=True,
        )
        return True

    def find_ready_evolution(self) -> str | None:
        """Tìm công thức Tiến hóa đầu tiên đã đủ hai vũ khí đạt Max Level 5."""
        lvls = self.weapon_levels
        for recipe in EVOLUTION_RECIPES:
            if recipe.evo_id in self.unlocked_evolutions:
                continue
            if (
                lvls.get(recipe.weapon_a, 0) >= MAX_WEAPON_LEVEL
                and lvls.get(recipe.weapon_b, 0) >= MAX_WEAPON_LEVEL
            ):
                return recipe.evo_id
        return None

    def _trigger_levelup_safety_wave(self) -> None:
        """Phát sóng đẩy lùi quái sát người và miễn nhiễm 0.55s sau chọn thẻ."""
        self.player.invuln_timer = max(self.player.invuln_timer, 0.55)
        self.shockwaves.append(
            ShockwaveRing(self.player.x, self.player.y, 195.0, CYAN_NEON)
        )
        r_sq = 195.0 * 195.0
        for enemy in self.enemies:
            if not enemy.alive or enemy.is_spawning:
                continue
            dx = enemy.x - self.player.x
            dy = enemy.y - self.player.y
            if dx * dx + dy * dy <= r_sq:
                enemy.apply_knockback(self.player.x, self.player.y, 340.0)

    def apply_weapon_upgrade(self, option_key: str, boosted: bool) -> None:
        """Áp dụng nâng cấp vũ khí, tiến hóa đột biến hoặc phần thưởng dự phòng."""
        self._trigger_levelup_safety_wave()
        if option_key in EVOLUTION_MAP:
            self.trigger_evolution(option_key)
            if boosted:
                self.player.heal(25.0)
            return

        if option_key == "bonus_overclock_dmg":
            self.player.damage_multiplier += 0.18 if boosted else 0.12
            self.floating_texts.append(
                FloatingText(
                    self.player.x,
                    self.player.y - 38,
                    f"SÁT THƯƠNG x{self.player.damage_multiplier:.2f}",
                    RED_NEON,
                    1.3,
                )
            )
            return
        if option_key == "bonus_heal":
            self.player.heal(60.0 if boosted else 40.0)
            self.floating_texts.append(
                FloatingText(
                    self.player.x,
                    self.player.y - 38,
                    "HỒI PHỤC MÁU!",
                    GREEN_NEON,
                    1.3,
                )
            )
            return
        if option_key == "bonus_databit":
            gain = 80 if boosted else 50
            self.player.databits_earned += gain
            self.floating_texts.append(
                FloatingText(
                    self.player.x,
                    self.player.y - 38,
                    f"+{gain} DATABIT!",
                    GOLD_NEON,
                    1.3,
                )
            )
            return

        weapon_map = {
            "binary_pulse": self.binary_weapon,
            "stack_shield": self.stack_weapon,
            "queue_turret": self.queue_weapon,
            "bfs_shockwave": self.bfs_weapon,
            "recursion_boomerang": self.recursion_weapon,
            "hash_lightning": self.hash_weapon,
        }
        target_w = weapon_map.get(option_key)
        if target_w is not None:
            target_w.upgrade(boosted=boosted)

        if boosted:
            self.player.heal(12.0)
            self.floating_texts.append(
                FloatingText(
                    self.player.x,
                    self.player.y - 36,
                    "THƯỞNG +2 CẤP & +12 HP",
                    GREEN_NEON,
                    lifetime=1.3,
                )
            )
        else:
            self.floating_texts.append(
                FloatingText(
                    self.player.x,
                    self.player.y - 36,
                    "NÂNG CẤP +1 CẤP",
                    CYAN_NEON,
                    lifetime=1.1,
                )
            )

    def _add_floating_text(
        self,
        x: float,
        y: float,
        text: str,
        color: tuple[int, int, int],
        lifetime: float = 0.75,
        big: bool = False,
        vx: float = 0.0,
    ) -> None:
        """Thêm chữ nổi kèm tự động tách tầng Y chống chồng lấn trong pha cao trào."""
        if len(self.floating_texts) >= 20:
            popped = False
            for idx, existing in enumerate(self.floating_texts):
                if not existing.big:
                    self.floating_texts.pop(idx)
                    popped = True
                    break
            if not popped:
                self.floating_texts.pop(0)
        adj_y = y
        if big:
            for _ in range(4):
                clash = any(
                    ft.big and abs(ft.x - x) < 160.0 and abs(ft.y - adj_y) < 26.0
                    for ft in self.floating_texts
                )
                if not clash:
                    break
                adj_y -= 28.0
        else:
            for _ in range(3):
                clash = any(
                    abs(ft.x - x) < 34.0 and abs(ft.y - adj_y) < 18.0
                    for ft in self.floating_texts
                )
                if not clash:
                    break
                adj_y -= 18.0
        self.floating_texts.append(
            FloatingText(x, adj_y, text, color, lifetime=lifetime, big=big, vx=vx)
        )

    def _trim_particles_for_budget(self, incoming: int) -> None:
        """Giữ tổng hạt dưới ngưỡng 240 để bảo toàn 1% low FPS > 120 ở tải nặng."""
        overflow = len(self.particles) + incoming - MAX_ACTIVE_PARTICLES
        if overflow <= 0:
            return
        cut = min(overflow, len(self.particles))
        for idx in range(cut):
            self.particle_pool.release(self.particles[idx])
        del self.particles[:cut]

    def _spawn_burst(
        self,
        x: float,
        y: float,
        color: tuple[int, int, int],
        count: int = 8,
        streaks: bool = False,
    ) -> None:
        self._trim_particles_for_budget(count)
        for idx in range(count):
            ang = random.uniform(0.0, 2.0 * math.pi)
            spd = (
                random.uniform(90.0, 280.0) if streaks else random.uniform(60.0, 220.0)
            )
            part = self.particle_pool.acquire()
            part.spawn(
                x=x,
                y=y,
                vx=math.cos(ang) * spd,
                vy=math.sin(ang) * spd,
                color=color,
                radius=random.uniform(2.4, 4.4),
                lifetime=random.uniform(0.18, 0.36),
                is_streak=streaks or (idx % 2 == 0),
            )
            self.particles.append(part)

    def _spawn_directional_sparks(
        self,
        x: float,
        y: float,
        dir_x: float,
        dir_y: float,
        color: tuple[int, int, int],
        count: int = 3,
    ) -> None:
        """Bắn mảnh vỡ định hướng theo chiều lực đạn va chạm vào kẻ địch."""
        if len(self.particles) >= MAX_ACTIVE_PARTICLES - 20:
            count = min(count, 2)
        self._trim_particles_for_budget(count)
        base_ang = math.atan2(dir_y, dir_x)
        for _ in range(count):
            ang = base_ang + random.uniform(-0.52, 0.52)
            spd = random.uniform(140.0, 310.0)
            part = self.particle_pool.acquire()
            part.spawn(
                x=x,
                y=y,
                vx=math.cos(ang) * spd,
                vy=math.sin(ang) * spd,
                color=color,
                radius=random.uniform(2.0, 3.6),
                lifetime=random.uniform(0.14, 0.28),
                is_streak=True,
            )
            self.particles.append(part)

    def _damage_enemy(
        self,
        enemy: BugEnemy,
        amount: float,
        impact_vx: float = 0.0,
        impact_vy: float = 0.0,
    ) -> None:
        if not enemy.alive or enemy.is_spawning:
            return
        is_crit = random.random() < self.player.crit_chance
        final_dmg = amount * self.player.crit_multiplier if is_crit else amount
        killed = enemy.take_damage(final_dmg)

        # Hạt vỡ mảnh bắn văng theo chiều lực đạn khi trúng mục tiêu
        imp_len = math.hypot(impact_vx, impact_vy)
        if imp_len > 1.0:
            nx, ny = impact_vx / imp_len, impact_vy / imp_len
            self._spawn_directional_sparks(
                enemy.x,
                enemy.y,
                nx,
                ny,
                GOLD_NEON if is_crit else enemy.color,
                count=4 if is_crit else 2,
            )

        dmg_label = f"{int(final_dmg)}!" if is_crit else f"-{int(final_dmg)}"
        jitter_vx = random.uniform(-28.0, 28.0)
        self._add_floating_text(
            enemy.x + random.uniform(-6.0, 6.0),
            enemy.y - enemy.radius - 6,
            dmg_label,
            GOLD_NEON if is_crit else WHITE_TEXT,
            lifetime=0.50 if is_crit else 0.40,
            big=is_crit,
            vx=jitter_vx,
        )
        if is_crit:
            self._spawn_burst(enemy.x, enemy.y, GOLD_NEON, count=5, streaks=True)
            self.sound.play("crit")
        if killed:
            self.player.kills += 1
            self.player.score += enemy.xp_value * 12
            if enemy.databit_reward > 0:
                self.player.databits_earned += max(
                    1, int(round(enemy.databit_reward * self.bit_mult))
                )
            self._spawn_burst(
                enemy.x,
                enemy.y,
                enemy.color,
                count=20 if (enemy.is_major_boss or enemy.is_elite) else 8,
                streaks=True,
            )
            self.xp_gems.append(XpGem(enemy.x, enemy.y, enemy.xp_value))
            if enemy.is_major_boss:
                self.sound.play("boss_kill")
                self.hitstop_timer = max(self.hitstop_timer, 0.045)
            else:
                self.sound.play("hit")

            if enemy.is_elite:
                # Elite Bug luôn rơi kho báu XP KiloByte + DataBit + Nam châm/Hồi máu
                self.camera.add_shake(8.0, 0.24)
                self.hitstop_timer = max(self.hitstop_timer, 0.032)
                self.xp_gems.append(XpGem(enemy.x + 14.0, enemy.y, 55))
                self.pickups.append(
                    PickupItem(enemy.x - 16.0, enemy.y, "databit", value=10)
                )
                bonus_item = "magnet" if random.random() < 0.55 else "medkit"
                self.pickups.append(
                    PickupItem(enemy.x, enemy.y + 16.0, bonus_item, value=35)
                )
                self.floating_texts.append(
                    FloatingText(
                        enemy.x,
                        enemy.y - 34,
                        "HẠ QUÁI MẠNH! RƠI VẬT PHẨM",
                        GOLD_NEON,
                        1.4,
                        big=True,
                    )
                )
            elif enemy.bug_type == "memory_leak":
                for offset in (-18.0, 18.0):
                    self.enemies.append(
                        BugEnemy(
                            "memory_leak_mini",
                            enemy.x + offset,
                            enemy.y + offset * 0.5,
                            scale=self.spawner.hp_mult,
                            dmg_scale=self.spawner.dmg_mult,
                        )
                    )
            elif enemy.is_miniboss:
                # Mini-Boss luôn rơi Rương Tiến hóa kèm DataBit cân bằng
                self.pickups.append(PickupItem(enemy.x, enemy.y, "chest", value=25))
                self.camera.add_shake(10.0, 0.30)
                self.floating_texts.append(
                    FloatingText(
                        enemy.x,
                        enemy.y - 34,
                        "RƠI RƯƠNG NÂNG CẤP!",
                        GOLD_NEON,
                        1.6,
                        big=True,
                    )
                )
            elif enemy.is_boss:
                self.camera.add_shake(14.0, 0.45)
                if self.spawner.endless_mode:
                    self.pickups.append(PickupItem(enemy.x, enemy.y, "chest", value=40))
                else:
                    self.boss_defeated = True
            else:
                roll = random.random()
                if roll < 0.015:
                    self.pickups.append(PickupItem(enemy.x, enemy.y, "magnet"))
                elif roll < 0.036:
                    self.pickups.append(
                        PickupItem(enemy.x, enemy.y, "medkit", value=30)
                    )
                elif roll < 0.058:
                    self.pickups.append(
                        PickupItem(enemy.x, enemy.y, "databit", value=4)
                    )

    def _collect_pickup(self, item: PickupItem) -> None:
        item.alive = False
        if item.item_type == "magnet":
            for gem in self.xp_gems:
                gem.forced_magnet = True
            self.sound.play("magnet")
            self.floating_texts.append(
                FloatingText(
                    self.player.x,
                    self.player.y - 44,
                    "NAM CHÂM HÚT TOÀN BỘ XP!",
                    CYAN_NEON,
                    1.4,
                    big=True,
                )
            )
        elif item.item_type == "medkit":
            self.player.heal(float(item.value))
            self.sound.play("correct")
            self.floating_texts.append(
                FloatingText(
                    self.player.x,
                    self.player.y - 38,
                    f"+{item.value} HP HỒI MÁU!",
                    GREEN_NEON,
                    1.2,
                )
            )
        elif item.item_type == "databit":
            self.player.databits_earned += item.value
            self.sound.play("shoot")
            self.floating_texts.append(
                FloatingText(
                    self.player.x,
                    self.player.y - 32,
                    f"+{item.value} DATABIT",
                    GOLD_NEON,
                    0.95,
                )
            )
        elif item.item_type == "chest":
            # Mở hộp thoại chọn 1 trong 3 thẻ Tiến hóa hoặc nâng cấp +2 cấp vũ khí
            self.sound.play("chest")
            self.camera.add_shake(7.0, 0.22)
            self.player.databits_earned += item.value
            self._pending_chest_bits += item.value

    def _handle_collisions(self) -> None:
        """Thực thi Strategy va chạm trên toàn bộ thực thể động và xử lý kết quả."""
        collidables: list[Entity] = [self.player]
        collidables.extend(e for e in self.enemies if e.alive and not e.is_spawning)
        collidables.extend(p for p in self.projectiles if p.alive)
        collidables.extend(b for b in self.enemy_bullets if b.alive)

        pairs, self.collision_stats = self.collision_strategy.detect(collidables)

        for a, b in pairs:
            if not a.alive or not b.alive:
                continue
            ka, kb = a.kind, b.kind

            if ka == "projectile" and kb == "enemy":
                self._resolve_projectile_hit(a, b)  # type: ignore[arg-type]
            elif kb == "projectile" and ka == "enemy":
                self._resolve_projectile_hit(b, a)  # type: ignore[arg-type]
            elif ka == "player" and kb == "enemy":
                self._resolve_player_hit(b)  # type: ignore[arg-type]
            elif kb == "player" and ka == "enemy":
                self._resolve_player_hit(a)  # type: ignore[arg-type]
            elif ka == "player" and kb == "enemy_bullet":
                self._resolve_bullet_hit_player(b)  # type: ignore[arg-type]
            elif kb == "player" and ka == "enemy_bullet":
                self._resolve_bullet_hit_player(a)  # type: ignore[arg-type]
            elif ka == "enemy" and kb == "enemy":
                dx = b.x - a.x
                dy = b.y - a.y
                dist_sq = dx * dx + dy * dy
                if dist_sq > 0.01:
                    dist = math.sqrt(dist_sq)
                    overlap = (a.radius + b.radius - dist) * 0.25
                    if overlap > 0.0:
                        nx = dx / dist
                        ny = dy / dist
                        a.x -= nx * overlap
                        a.y -= ny * overlap
                        b.x += nx * overlap
                        b.y += ny * overlap

        # Va chạm tia nối giữa cặp Mini-Boss Deadlock Twins với Nhân Kernel
        enemy_by_id = {e.entity_id: e for e in self.enemies if e.alive}
        checked_links: set[tuple[int, int]] = set()
        for enemy in self.enemies:
            if enemy.bug_type == "deadlock_twin" and enemy.partner_id is not None:
                partner = enemy_by_id.get(enemy.partner_id)
                if partner is not None:
                    key = (
                        min(enemy.entity_id, partner.entity_id),
                        max(enemy.entity_id, partner.entity_id),
                    )
                    if key not in checked_links:
                        checked_links.add(key)
                        d2 = _point_segment_dist_sq(
                            self.player.x,
                            self.player.y,
                            enemy.x,
                            enemy.y,
                            partner.x,
                            partner.y,
                        )
                        if d2 <= (self.player.hurtbox_radius + 4.0) ** 2:
                            self._resolve_player_hit(enemy, force_contact=True)

        # Va chạm khiên Stack Shield (LIFO) / Firewall Singularity kèm hồi chiêu mỗi Bug
        if self.stack_weapon.plates:
            for enemy in self.enemies:
                if not enemy.alive or enemy.is_spawning or not self.stack_weapon.plates:
                    break
                if self._shield_hit_cd.get(enemy.entity_id, 0.0) > 0.0:
                    continue
                for plate in self.stack_weapon.plates:
                    dx = plate.x - enemy.x
                    dy = plate.y - enemy.y
                    r_sum = plate.radius + enemy.radius
                    if dx * dx + dy * dy <= r_sum * r_sum:
                        popped = self.stack_weapon.pop_top_shield()
                        if popped is not None:
                            self._shield_hit_cd[enemy.entity_id] = 0.26
                            dmg = (
                                self.stack_weapon.damage * self.player.damage_multiplier
                            )
                            self._damage_enemy(enemy, dmg)
                            enemy.apply_knockback(self.player.x, self.player.y, 280.0)
                            self._spawn_burst(
                                popped.x,
                                popped.y,
                                RED_NEON if self.stack_weapon.evolved else GREEN_NEON,
                                count=7,
                            )
                            if not self.stack_weapon.evolved:
                                self.floating_texts.append(
                                    FloatingText(
                                        popped.x,
                                        popped.y - 16,
                                        "CHẶN ĐÒN (LIFO)",
                                        GREEN_NEON,
                                        0.7,
                                    )
                                )
                            self.sound.play("shield")
                        break

    def _resolve_projectile_hit(self, proj: Projectile, enemy: BugEnemy) -> None:
        if enemy.entity_id in proj.hit_ids:
            return
        proj.hit_ids.add(enemy.entity_id)
        self._damage_enemy(enemy, proj.damage, impact_vx=proj.vx, impact_vy=proj.vy)
        proj.pierce -= 1
        if proj.pierce <= 0:
            proj.alive = False

    def _resolve_player_hit(
        self, enemy: BugEnemy, *, force_contact: bool = False
    ) -> None:
        if enemy.is_spawning:
            return
        if not force_contact:
            dx = self.player.x - enemy.x
            dy = self.player.y - enemy.y
            r_hurt = self.player.hurtbox_radius + enemy.radius
            if dx * dx + dy * dy > r_hurt * r_hurt:
                return
        if self.player.take_damage(enemy.damage):
            self.camera.add_shake(7.5, 0.18)
            self._spawn_burst(
                self.player.x, self.player.y, RED_NEON, count=10, streaks=True
            )
            self.floating_texts.append(
                FloatingText(
                    self.player.x,
                    self.player.y - 28,
                    f"-{int(enemy.damage)} HP",
                    RED_NEON,
                    0.7,
                )
            )
            self.sound.play("hit")

    def _resolve_bullet_hit_player(self, bullet: EnemyBullet) -> None:
        dx = self.player.x - bullet.x
        dy = self.player.y - bullet.y
        dist_sq = dx * dx + dy * dy
        r_hurt = self.player.hurtbox_radius + bullet.radius
        if dist_sq <= r_hurt * r_hurt:
            bullet.alive = False
            if self.player.take_damage(bullet.damage):
                self.camera.add_shake(6.5, 0.16)
                self._spawn_burst(bullet.x, bullet.y, RED_NEON, count=8, streaks=True)
                self.sound.play("hit")
        elif not bullet.grazed and self.player.alive:
            # Sượt qua vòng ngoài (Graze) -> tia lửa + thưởng nhẹ +2 XP
            bullet.grazed = True
            self.player.graze_count += 1
            self.player.xp += 2
            self.player.score += 15
            if self.player.graze_cooldown <= 0.0:
                self.player.graze_cooldown = 0.14
                self._spawn_burst(bullet.x, bullet.y, CYAN_NEON, count=4, streaks=True)
                self.sound.play("graze")
                self.floating_texts.append(
                    FloatingText(
                        self.player.x,
                        self.player.y - 30,
                        "NÉ SÁT +2 XP",
                        CYAN_NEON,
                        0.45,
                    )
                )

    def handle_event(self, event: pygame.event.Event) -> None:
        if event.type == pygame.KEYDOWN:
            if event.key in (pygame.K_p, pygame.K_ESCAPE):
                from algosurvivor.states.pause_state import PauseState

                self.manager.push(PauseState(self.manager, playing_state=self))
            elif event.key in (pygame.K_SPACE, pygame.K_LSHIFT, pygame.K_RSHIFT):
                keys = pygame.key.get_pressed()
                mx = float(keys[pygame.K_d] or keys[pygame.K_RIGHT]) - float(
                    keys[pygame.K_a] or keys[pygame.K_LEFT]
                )
                my = float(keys[pygame.K_s] or keys[pygame.K_DOWN]) - float(
                    keys[pygame.K_w] or keys[pygame.K_UP]
                )
                if self.player.trigger_dash(mx, my):
                    self.sound.play("dash")
                    self._spawn_burst(self.player.x, self.player.y, TEAL_NEON, count=9)
            elif event.key == pygame.K_F1:
                self.show_xray = not self.show_xray
            elif event.key == pygame.K_h:
                self.show_help = not self.show_help
            elif event.key == pygame.K_F2:
                self.toggle_collision_strategy()
            elif event.key == pygame.K_F3:
                self.spawn_demo_swarm(150)
            elif event.key == pygame.K_F4:
                new_pal = THEME_MANAGER.toggle()
                PROFILE_STORE.set_theme_mode(new_pal.mode)
                self.floating_texts.append(
                    FloatingText(
                        self.player.x,
                        self.player.y - 46,
                        f"GIAO DIỆN: {new_pal.display_name}",
                        CYAN_NEON,
                        1.1,
                    )
                )
            elif event.key == pygame.K_F5:
                new_fps = PROFILE_STORE.cycle_target_fps()
                lbl = format_fps_label(new_fps)
                self.floating_texts.append(
                    FloatingText(
                        self.player.x,
                        self.player.y - 46,
                        f"GIỚI HẠN FPS: {lbl} FPS",
                        GREEN_NEON,
                        1.2,
                    )
                )
            elif event.key == pygame.K_m:
                muted = PROFILE_STORE.toggle_sound_muted()
                self.floating_texts.append(
                    FloatingText(
                        self.player.x,
                        self.player.y - 46,
                        "ÂM THANH: TẮT" if muted else "ÂM THANH: BẬT",
                        AMBER_NEON,
                        1.0,
                    )
                )
        elif event.type == WAVE_PULSE_EVENT:
            self.floating_texts.append(
                FloatingText(
                    self.player.x,
                    self.player.y - 48,
                    f"ĐỢT QUÁI {self.spawner.wave_index} TĂNG MẬT ĐỘ",
                    PURPLE_NEON,
                    lifetime=1.1,
                )
            )

    def update(self, dt: float) -> None:
        if dt > 0.0:
            self.fps_estimate = self.fps_estimate * 0.9 + (1.0 / dt) * 0.1
        if self.hitstop_timer > 0.0:
            # Micro hit-stop tạo lực va đập nặng khi hạ Boss hoặc Tiến hóa
            self.hitstop_timer = max(0.0, self.hitstop_timer - dt)
            self.camera.update(self.player.x, self.player.y, dt)
            return
        if self.warning_timer > 0.0:
            self.warning_timer = max(0.0, self.warning_timer - dt)
        if self._shield_hit_cd:
            self._shield_hit_cd = {
                eid: rem - dt
                for eid, rem in self._shield_hit_cd.items()
                if rem - dt > 0.0
            }

        # 1. Đọc phím di chuyển liên tục (State Polling)
        keys = pygame.key.get_pressed()
        move_x = float(keys[pygame.K_d] or keys[pygame.K_RIGHT]) - float(
            keys[pygame.K_a] or keys[pygame.K_LEFT]
        )
        move_y = float(keys[pygame.K_s] or keys[pygame.K_DOWN]) - float(
            keys[pygame.K_w] or keys[pygame.K_UP]
        )
        self.player.apply_input(move_x, move_y, dt)
        self.player.update(dt)
        self.camera.update(self.player.x, self.player.y, dt)

        # 2. Sinh đợt Bug, Mini-Boss và Boss mới
        newly_spawned = self.spawner.update(dt, self.player.x, self.player.y)
        if newly_spawned:
            self.enemies.extend(newly_spawned)
        if self.spawner.pending_warning:
            self.warning_text = self.spawner.pending_warning
            self.warning_timer = 3.0
            self.spawner.pending_warning = ""
            self.sound.play("boss_warn")

        # 3. Cập nhật AI Bug, NullPointer Sniper, Mini-Boss và Boss 2 pha
        for enemy in self.enemies:
            if not enemy.alive:
                continue
            fire_kind = enemy.update_ai(self.player.x, self.player.y, dt)
            if fire_kind == "sniper":
                spd = 325.0
                self.enemy_bullets.append(
                    EnemyBullet(
                        enemy.x,
                        enemy.y,
                        enemy.charge_dir_x * spd,
                        enemy.charge_dir_y * spd,
                        damage=13.0 * self.spawner.dmg_mult,
                    )
                )
            elif fire_kind == "boss":
                count = 12 if enemy.is_enraged else 9
                speed = 245.0 if enemy.is_enraged else 210.0
                for i in range(count):
                    ang = enemy.age + i * (2.0 * math.pi / count)
                    self.enemy_bullets.append(
                        EnemyBullet(
                            enemy.x,
                            enemy.y,
                            math.cos(ang) * speed,
                            math.sin(ang) * speed,
                            damage=16.0 * self.spawner.dmg_mult,
                        )
                    )
            elif fire_kind == "boss_aoe":
                self.aoe_hazards.append(
                    AoEHazardZone(
                        self.player.x,
                        self.player.y,
                        radius=92.0,
                        duration=0.90,
                        damage=22.0 * self.spawner.dmg_mult,
                    )
                )
            elif fire_kind == "twin":
                for i in range(5):
                    ang = enemy.age + i * (2.0 * math.pi / 5.0)
                    self.enemy_bullets.append(
                        EnemyBullet(
                            enemy.x,
                            enemy.y,
                            math.cos(ang) * 190.0,
                            math.sin(ang) * 190.0,
                            damage=14.0 * self.spawner.dmg_mult,
                        )
                    )

        # 4. Kích hoạt toàn bộ 6 Vũ khí Thuật toán (bỏ qua Bug đang telegraph xuất hiện)
        dmg_m = self.player.damage_multiplier
        active_enemies = [e for e in self.enemies if e.alive and not e.is_spawning]
        new_bin = self.binary_weapon.update(
            dt,
            self.player.x,
            self.player.y,
            active_enemies,
            self.projectile_pool,
            dmg_m,
        )
        if new_bin:
            self.projectiles.extend(new_bin)
            self.sound.play("shoot")

        self.stack_weapon.update(dt, self.player.x, self.player.y)

        new_q = self.queue_weapon.update(
            dt,
            self.player.x,
            self.player.y,
            active_enemies,
            self.projectile_pool,
            dmg_m,
        )
        if new_q:
            self.projectiles.extend(new_q)

        ring, bfs_hits = self.bfs_weapon.update(
            dt, self.player.x, self.player.y, active_enemies
        )
        if ring is not None:
            self.shockwaves.append(ring)
            self.sound.play("shockwave")
            for target in bfs_hits:
                self._damage_enemy(
                    target,
                    self.bfs_weapon.damage * dmg_m,
                    impact_vx=target.x - self.player.x,
                    impact_vy=target.y - self.player.y,
                )
                target.apply_knockback(
                    self.player.x, self.player.y, self.bfs_weapon.knockback
                )

        new_rec = self.recursion_weapon.update(
            dt,
            self.player.x,
            self.player.y,
            active_enemies,
            self.projectile_pool,
            dmg_m,
        )
        if new_rec:
            self.projectiles.extend(new_rec)
            self.sound.play("shoot")

        new_arcs, hash_hits = self.hash_weapon.update(
            dt, self.player.x, self.player.y, active_enemies, dmg_m
        )
        if new_arcs:
            self.lightning_arcs.extend(new_arcs)
            self.sound.play("lightning")
            for target, hit_dmg in hash_hits:
                self._damage_enemy(target, hit_dmg)

        # 5. Cập nhật đạn, hạt, sóng, tia sét và chữ nổi
        for proj in self.projectiles:
            proj.update(dt, self.player.x, self.player.y)
        for bullet in self.enemy_bullets:
            bullet.update(dt)
        for part in self.particles:
            part.update(dt)
        for wave in self.shockwaves:
            wave.update(dt)
        for hz in self.aoe_hazards:
            if hz.update(dt):
                self.shockwaves.append(ShockwaveRing(hz.x, hz.y, hz.radius, RED_NEON))
                self._spawn_burst(hz.x, hz.y, RED_NEON, count=14, streaks=True)
                self.camera.add_shake(7.0, 0.20)
                self.sound.play("aoe_boom")
                dx = self.player.x - hz.x
                dy = self.player.y - hz.y
                r_hit = hz.radius + self.player.hurtbox_radius
                if dx * dx + dy * dy <= r_hit * r_hit and self.player.take_damage(
                    hz.damage
                ):
                    self.floating_texts.append(
                        FloatingText(
                            self.player.x,
                            self.player.y - 28,
                            f"-{int(hz.damage)} HP",
                            RED_NEON,
                            0.7,
                        )
                    )
        for arc in self.lightning_arcs:
            arc.update(dt)
        for ft in self.floating_texts:
            ft.update(dt)

        # 6. Phát hiện và xử lý va chạm theo Strategy
        self._handle_collisions()

        # 7. Thu thập ngọc XP và Vật phẩm rơi chiến thuật
        leveled_up = False
        for gem in self.xp_gems:
            gem.update_magnet(
                self.player.x, self.player.y, self.player.pickup_radius, dt
            )
            if circles_overlap(self.player, gem):
                gem.alive = False
                self.sound.play_xp_pickup()
                if self.player.add_xp(gem.value):
                    leveled_up = True

        for item in self.pickups:
            item.update(dt, self.player.x, self.player.y, self.player.pickup_radius)
            if circles_overlap(self.player, item):
                self._collect_pickup(item)

        # 8. Thu hồi đối tượng chết về Object Pool
        alive_projs: list[Projectile] = []
        for proj in self.projectiles:
            if proj.alive:
                alive_projs.append(proj)
            else:
                self.projectile_pool.release(proj)
        self.projectiles = alive_projs

        alive_parts: list[Particle] = []
        for part in self.particles:
            if part.alive:
                alive_parts.append(part)
            else:
                self.particle_pool.release(part)
        self.particles = alive_parts

        self.enemies = [e for e in self.enemies if e.alive]
        self.enemy_bullets = [b for b in self.enemy_bullets if b.alive]
        self.xp_gems = [g for g in self.xp_gems if g.alive]
        self.pickups = [p for p in self.pickups if p.alive]
        self.shockwaves = [w for w in self.shockwaves if w.alive]
        self.aoe_hazards = [h for h in self.aoe_hazards if h.alive]
        self.lightning_arcs = [a for a in self.lightning_arcs if a.alive]
        self.floating_texts = [t for t in self.floating_texts if t.alive]

        # 9. Chuyển trạng thái FSM nếu thua, thắng hoặc lên cấp
        if not self.player.alive:
            from algosurvivor.states.result_state import ResultState

            self.sync_profile_rewards()
            self.manager.change(
                ResultState(self.manager, playing_state=self, victory=False)
            )
            return

        if not self.spawner.endless_mode and (
            self.boss_defeated or self.spawner.elapsed >= MATCH_DURATION_SEC
        ):
            from algosurvivor.states.result_state import ResultState

            self.sync_profile_rewards()
            self.manager.change(
                ResultState(self.manager, playing_state=self, victory=True)
            )
            return

        if leveled_up:
            from algosurvivor.states.levelup_state import LevelUpState

            self.sound.play("levelup")
            question = self.quiz_bank.next_question()
            self.manager.push(
                LevelUpState(self.manager, playing_state=self, question=question)
            )

        if self._pending_chest_bits > 0:
            from algosurvivor.states.levelup_state import LevelUpState

            chest_bits = self._pending_chest_bits
            self._pending_chest_bits = 0
            self.manager.push(
                LevelUpState(
                    self.manager,
                    playing_state=self,
                    question=None,
                    from_chest=True,
                    chest_bits=chest_bits,
                )
            )

    def render(self, surface: pygame.Surface) -> None:
        render_world_background(surface, self.camera, self.fonts)
        render_entities(
            surface=surface,
            camera=self.camera,
            player=self.player,
            enemies=self.enemies,
            projectiles=self.projectiles,
            enemy_bullets=self.enemy_bullets,
            xp_gems=self.xp_gems,
            pickups=self.pickups,
            particles=self.particles,
            shockwaves=self.shockwaves,
            lightning_arcs=self.lightning_arcs,
            floating_texts=self.floating_texts,
            stack_shield=self.stack_weapon,
            queue_turret=self.queue_weapon,
            fonts=self.fonts,
            aoe_hazards=self.aoe_hazards,
        )

        if self.show_xray:
            render_xray_world(
                surface=surface,
                camera=self.camera,
                strategy=self.collision_strategy,
                player=self.player,
                enemies=self.enemies,
                projectiles=self.projectiles,
            )

        from algosurvivor.ui.hud import render_arena_vignette

        render_arena_vignette(surface)

        render_top_hud(
            surface=surface,
            camera=self.camera,
            player=self.player,
            elapsed=self.spawner.elapsed,
            wave_index=self.spawner.wave_index,
            endless_mode=self.spawner.endless_mode,
            level_mode=self.level_mode,
            binary_weapon=self.binary_weapon,
            stack_weapon=self.stack_weapon,
            queue_weapon=self.queue_weapon,
            bfs_weapon=self.bfs_weapon,
            recursion_weapon=self.recursion_weapon,
            hash_weapon=self.hash_weapon,
            enemies=self.enemies,
            pickups=self.pickups,
            warning_text=self.warning_text,
            warning_timer=self.warning_timer,
            fonts=self.fonts,
            fps_estimate=self.fps_estimate,
            show_help=self.show_help,
        )

        if self.show_xray:
            render_xray_panel(
                surface=surface,
                strategy=self.collision_strategy,
                stats=self.collision_stats,
                fsm_stack=self.manager.stack_names,
                fps=self.fps_estimate,
                enemy_count=len(self.enemies),
                proj_reuse=self.projectile_pool.reuse_count,
                part_reuse=self.particle_pool.reuse_count,
                fonts=self.fonts,
            )

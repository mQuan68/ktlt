"""Vẽ đối tượng 2D thích ứng Sáng/Tối, thanh HUD, bản đồ thu nhỏ và lưới va chạm F1."""

from __future__ import annotations

import math
from collections.abc import Sequence

import pygame

from algosurvivor.config import (
    GRID_TILE_SIZE,
    MATCH_DURATION_SEC,
    MAX_WEAPON_LEVEL,
    SCREEN_HEIGHT,
    SCREEN_WIDTH,
    WORLD_HEIGHT,
    WORLD_WIDTH,
)
from algosurvivor.core.collision import (
    CollisionStats,
    CollisionStrategy,
    SpatialHashStrategy,
)
from algosurvivor.core.engine import Camera2D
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
    BfsShockwaveWeapon,
    BinaryPulseWeapon,
    HashLightningWeapon,
    QueueTurretWeapon,
    RecursionBoomerangWeapon,
    StackShieldWeapon,
)
from algosurvivor.systems.profile import PROFILE_STORE, format_fps_label
from algosurvivor.ui.sprite_bank import SPRITE_BANK
from algosurvivor.ui.theme import adapt_color, get_theme
from algosurvivor.ui.widgets import (
    FontCache,
    blit_centered,
    draw_player_skin,
    draw_rounded_panel,
    draw_weapon_icon,
    get_bug_sprite,
    get_gem_sprite,
)

# Bản đồ tên sprite PNG cho từng loại Bug thường và Boss
_BUG_SPRITE_NAMES: dict[str, str] = {
    "syntax_error": "bug_syntax_error",
    "ddos_swarm": "bug_ddos_swarm",
    "memory_leak": "bug_memory_leak",
    "memory_leak_mini": "bug_leak_shard",
    "infinite_loop": "bug_infinite_loop",
    "null_sniper": "bug_null_sniper",
    "stackoverflow_titan": "boss_titan",
    "deadlock_twin": "boss_deadlock",
    "kernel_panic": "boss_kernel_panic",
}

_XP_SPRITE_NAMES: tuple[str, str, str] = ("xp_gem_bit", "xp_gem_byte", "xp_gem_kb")

# Hai lớp hạt dữ liệu cố định tạo chiều sâu Parallax 0.35x & 0.62x (zero alloc)
_PARALLAX_DEEP_NODES: tuple[tuple[int, int, int], ...] = tuple(
    ((i * 251 + 71) % 1280, (i * 173 + 47) % 720, 3 if i % 3 == 0 else 2)
    for i in range(26)
)
_PARALLAX_MID_NODES: tuple[tuple[int, int, int], ...] = tuple(
    ((i * 197 + 43) % 1280, (i * 131 + 29) % 720, 2 if i % 4 == 0 else 1)
    for i in range(34)
)

_LOW_HP_VIGNETTE: dict[tuple[int, int, int], pygame.Surface] = {}


def _get_low_hp_vignette(color: tuple[int, int, int]) -> pygame.Surface:
    """Tạo viền đỏ mờ Meta UI cảnh báo máu dưới 30% lưu đệm không tốn CPU."""
    cached = _LOW_HP_VIGNETTE.get(color)
    if cached is not None:
        return cached
    surf = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
    for ring, alpha in ((0, 72), (6, 44), (12, 22)):
        rect = pygame.Rect(
            ring, ring, SCREEN_WIDTH - ring * 2, SCREEN_HEIGHT - ring * 2
        )
        pygame.draw.rect(surf, (*color, alpha), rect, width=6)
    if pygame.display.get_surface() is not None:
        surf = surf.convert_alpha()
    _LOW_HP_VIGNETTE[color] = surf
    return surf


_BG_TILE_CACHE: dict[
    tuple[tuple[int, int, int], tuple[int, int, int], tuple[int, int, int]],
    pygame.Surface,
] = {}


def _get_bg_tile(
    bg: tuple[int, int, int],
    grid: tuple[int, int, int],
    grid_major: tuple[int, int, int],
) -> pygame.Surface:
    """Tạo và lưu đệm ô nền 256x256 gồm 4x4 lưới RAM để blit hàng loạt cực nhanh."""
    key = (bg, grid, grid_major)
    tile = _BG_TILE_CACHE.get(key)
    if tile is not None:
        return tile
    size = GRID_TILE_SIZE * 4
    surf = pygame.Surface((size, size))
    surf.fill(bg)
    for step in range(GRID_TILE_SIZE, size, GRID_TILE_SIZE):
        pygame.draw.line(surf, grid, (step, 0), (step, size), 1)
        pygame.draw.line(surf, grid, (0, step), (size, step), 1)
    pygame.draw.line(surf, grid_major, (0, 0), (0, size), 1)
    pygame.draw.line(surf, grid_major, (0, 0), (size, 0), 1)
    if pygame.display.get_surface() is not None:
        surf = surf.convert()
    _BG_TILE_CACHE[key] = surf
    return surf


def render_world_background(
    surface: pygame.Surface, camera: Camera2D, fonts: FontCache
) -> None:
    """Vẽ sàn mạch in PCB 512x512 tiền kết xuất kèm lớp chiều sâu parallax 0.55x."""
    th = get_theme()
    tile_name = (
        "bg_circuit_tile_light" if th.mode == "light" else "bg_circuit_tile_dark"
    )
    tile = SPRITE_BANK.get(tile_name, alpha=False)
    if tile is None:
        tile = _get_bg_tile(th.bg, th.grid, th.grid_major)
    tile_step = tile.get_width()

    ox = -int(camera.x - camera._offset_x) % tile_step
    oy = -int(camera.y - camera._offset_y) % tile_step
    if ox > 0:
        ox -= tile_step
    if oy > 0:
        oy -= tile_step

    tile_blits = [
        (tile, (tx, ty))
        for tx in range(ox, SCREEN_WIDTH, tile_step)
        for ty in range(oy, SCREEN_HEIGHT, tile_step)
    ]
    surface.blits(tile_blits, doreturn=False)

    # Lớp Parallax sâu 0.35x: cụm dấu cộng/nút mạch mờ tạo chiều sâu không gian
    dpx = int(camera.x * 0.35)
    dpy = int(camera.y * 0.35)
    deep_col = th.grid_major if th.mode == "light" else (22, 36, 66)
    for nx, ny, sz in _PARALLAX_DEEP_NODES:
        sx = (nx - dpx) % SCREEN_WIDTH
        sy = (ny - dpy) % SCREEN_HEIGHT
        pygame.draw.line(surface, deep_col, (sx - sz, sy), (sx + sz, sy), 1)
        pygame.draw.line(surface, deep_col, (sx, sy - sz), (sx, sy + sz), 1)

    # Lớp Parallax trung 0.62x: các nút dữ liệu trôi giúp cảm nhận rõ tốc độ & Dash
    px_shift = int(camera.x * 0.62)
    py_shift = int(camera.y * 0.62)
    node_col = (158, 180, 212) if th.mode == "light" else (34, 58, 102)
    for nx, ny, nrad in _PARALLAX_MID_NODES:
        sx = (nx - px_shift) % SCREEN_WIDTH
        sy = (ny - py_shift) % SCREEN_HEIGHT
        pygame.draw.circle(surface, node_col, (sx, sy), nrad)

    major_step = GRID_TILE_SIZE * 4
    end_x = int(camera.x + camera.view_width) + GRID_TILE_SIZE
    end_y = int(camera.y + camera.view_height) + GRID_TILE_SIZE
    mx_start = int(camera.x // major_step) * major_step
    my_start = int(camera.y // major_step) * major_step
    addr_blits: list[tuple[pygame.Surface, tuple[int, int]]] = []
    for wx in range(max(0, mx_start), min(WORLD_WIDTH, end_x), major_step):
        for wy in range(max(0, my_start), min(WORLD_HEIGHT, end_y), major_step):
            sx, sy = camera.world_to_screen(wx, wy)
            label = fonts.render_text(
                f"0x{wx // 16:02X}{wy // 16:02X}", 11, th.addr_text, mono=True
            )
            addr_blits.append((label, (int(sx) + 6, int(sy) + 4)))
    if addr_blits:
        surface.blits(addr_blits, doreturn=False)

    bx, by = camera.world_to_screen(0, 0)
    outer_border = pygame.Rect(
        int(bx) - 3, int(by) - 3, WORLD_WIDTH + 6, WORLD_HEIGHT + 6
    )
    border_rect = pygame.Rect(int(bx), int(by), WORLD_WIDTH, WORLD_HEIGHT)
    pygame.draw.rect(surface, th.grid_major, outer_border, width=6)
    pygame.draw.rect(surface, th.world_border, border_rect, width=2)


_VIGNETTE_STRIPS: dict[str, list[tuple[pygame.Surface, tuple[int, int]]]] = {}


def render_arena_vignette(surface: pygame.Surface) -> None:
    """Phủ viền tối 4 góc siêu mịn bằng 4 dải biên (bỏ tâm rỗng, nhanh gấp 3 lần)."""
    th = get_theme()
    mode = th.mode
    strips = _VIGNETTE_STRIPS.get(mode)
    if strips is None:
        v_name = "vfx_vignette_light" if mode == "light" else "vfx_vignette_dark"
        full = SPRITE_BANK.get_scaled(v_name, SCREEN_WIDTH, SCREEN_HEIGHT)
        if full is None:
            return
        # Chỉ giữ 4 dải mép (bỏ tâm 900x440 trong suốt để tối ưu tốc độ 120+ FPS)
        top_h = 140
        bot_h = 140
        side_w = 190
        mid_h = SCREEN_HEIGHT - top_h - bot_h
        specs = [
            (pygame.Rect(0, 0, SCREEN_WIDTH, top_h), (0, 0)),
            (
                pygame.Rect(0, SCREEN_HEIGHT - bot_h, SCREEN_WIDTH, bot_h),
                (0, SCREEN_HEIGHT - bot_h),
            ),
            (pygame.Rect(0, top_h, side_w, mid_h), (0, top_h)),
            (
                pygame.Rect(SCREEN_WIDTH - side_w, top_h, side_w, mid_h),
                (SCREEN_WIDTH - side_w, top_h),
            ),
        ]
        strips = []
        for rect, pos in specs:
            sub = full.subsurface(rect).copy()
            if pygame.display.get_surface() is not None:
                sub = sub.convert_alpha()
            strips.append((sub, pos))
        _VIGNETTE_STRIPS[mode] = strips
    surface.blits(strips, doreturn=False)


def _draw_offscreen_indicator(
    surface: pygame.Surface,
    target_x: float,
    target_y: float,
    camera: Camera2D,
    color: tuple[int, int, int],
    label: str,
    fonts: FontCache,
) -> None:
    """Vẽ mũi tên chỉ hướng ở mép màn hình nếu Boss hoặc Rương ở ngoài vùng nhìn."""
    sx, sy = camera.world_to_screen(target_x, target_y)
    margin = 40
    if margin <= sx <= SCREEN_WIDTH - margin and 84 <= sy <= SCREEN_HEIGHT - 48:
        return
    cx, cy = SCREEN_WIDTH / 2.0, SCREEN_HEIGHT / 2.0
    ang = math.atan2(sy - cy, sx - cx)
    ix = max(margin, min(SCREEN_WIDTH - margin, sx))
    iy = max(92, min(SCREEN_HEIGHT - 56, sy))
    tip = (ix + math.cos(ang) * 14, iy + math.sin(ang) * 14)
    left = (ix + math.cos(ang + 2.4) * 12, iy + math.sin(ang + 2.4) * 12)
    right = (ix + math.cos(ang - 2.4) * 12, iy + math.sin(ang - 2.4) * 12)
    pygame.draw.polygon(surface, color, [tip, left, right])
    txt = fonts.render_text(label, 11, color, bold=True, mono=True)
    tx = max(
        12, min(SCREEN_WIDTH - txt.get_width() - 12, int(ix) - txt.get_width() // 2)
    )
    ty = max(72, min(SCREEN_HEIGHT - 68, int(iy) - 24))
    surface.blit(txt, (tx, ty))


def render_entities(
    surface: pygame.Surface,
    camera: Camera2D,
    player: KernelPlayer,
    enemies: Sequence[BugEnemy],
    projectiles: Sequence[Projectile],
    enemy_bullets: Sequence[EnemyBullet],
    xp_gems: Sequence[XpGem],
    pickups: Sequence[PickupItem],
    particles: Sequence[Particle],
    shockwaves: Sequence[ShockwaveRing],
    lightning_arcs: Sequence[LightningArc],
    floating_texts: Sequence[FloatingText],
    stack_shield: StackShieldWeapon,
    queue_turret: QueueTurretWeapon,
    fonts: FontCache,
    aoe_hazards: Sequence[AoEHazardZone] = (),
) -> None:
    """Vẽ 4 tầng thị giác: Telegraph -> Pickups -> Vũ khí -> Quái -> Player/Đạn."""
    th = get_theme()
    two_pi = 2.0 * math.pi
    dense_clutter = len(projectiles) > 26 or len(enemies) > 70

    # -----------------------------------------------------------------
    # TẦNG 1.5: CẢNH BÁO MẶT ĐẤT (Telegraphing 0.75s-0.9s) & VÙNG NỔ AOE
    # -----------------------------------------------------------------
    for hz in aoe_hazards:
        sx, sy = camera.world_to_screen(hz.x, hz.y)
        if -150 <= sx <= SCREEN_WIDTH + 150 and -150 <= sy <= SCREEN_HEIGHT + 150:
            prog = 1.0 - max(0.0, hz.timer / max(0.01, hz.max_timer))
            diam = int(hz.radius * 2)
            zone_sp = SPRITE_BANK.get_rotated(
                "telegraph_aoe_zone",
                prog * 2.0,
                steps=24,
                scale_pct=max(50, int(round(diam * 100.0 / 128.0))),
            )
            if zone_sp is not None:
                surface.blit(
                    zone_sp,
                    (
                        int(sx) - zone_sp.get_width() // 2,
                        int(sy) - zone_sp.get_height() // 2,
                    ),
                )
            else:
                pygame.draw.circle(
                    surface, th.red, (int(sx), int(sy)), int(hz.radius), 2
                )
            # Vòng lõi phóng lớn dần báo chính xác thời khắc phát nổ
            inner_r = max(6, int(hz.radius * prog))
            pygame.draw.circle(surface, th.red, (int(sx), int(sy)), inner_r, width=2)

    for enemy in enemies:
        if not enemy.alive:
            continue
        if enemy.is_spawning:
            sx, sy = camera.world_to_screen(enemy.x, enemy.y)
            if -80 <= sx <= SCREEN_WIDTH + 80 and -80 <= sy <= SCREEN_HEIGHT + 80:
                prog = 1.0 - (
                    enemy.spawn_telegraph_timer / max(0.01, enemy.spawn_telegraph_max)
                )
                ring_scale = int(
                    round((enemy.radius * 2.8 / 64.0) * (1.35 - 0.45 * prog) * 100.0)
                )
                sp = SPRITE_BANK.get_rotated(
                    "telegraph_spawn_ring",
                    prog * 3.0,
                    steps=16,
                    scale_pct=max(45, min(220, ring_scale)),
                )
                if sp is not None:
                    surface.blit(
                        sp,
                        (int(sx) - sp.get_width() // 2, int(sy) - sp.get_height() // 2),
                    )
                else:
                    pygame.draw.circle(
                        surface, th.red, (int(sx), int(sy)), int(enemy.radius + 8), 2
                    )
        elif (
            enemy.bug_type in {"stackoverflow_titan", "null_sniper"}
            and enemy.telegraph_timer > 0.0
        ):
            sx, sy = camera.world_to_screen(enemy.x, enemy.y)
            beam_len = 440.0 if enemy.bug_type == "stackoverflow_titan" else 360.0
            ex = sx + enemy.charge_dir_x * beam_len
            ey = sy + enemy.charge_dir_y * beam_len
            pulse_w = 4 if (int(enemy.telegraph_timer * 18) % 2 == 0) else 2
            pygame.draw.line(
                surface, th.red, (int(sx), int(sy)), (int(ex), int(ey)), pulse_w
            )
            ret = SPRITE_BANK.get_rotated(
                "telegraph_reticle", enemy.age * 4.0, steps=18, scale_pct=85
            )
            if ret is not None:
                lx = sx + enemy.charge_dir_x * min(beam_len * 0.65, 220.0)
                ly = sy + enemy.charge_dir_y * min(beam_len * 0.65, 220.0)
                surface.blit(
                    ret,
                    (int(lx) - ret.get_width() // 2, int(ly) - ret.get_height() // 2),
                )

    # -----------------------------------------------------------------
    # TẦNG 2: VẬT PHẨM RƠI & NGỌC XP 3 CẤP ĐỘ (BIT / BYTE / KILOBYTE)
    # -----------------------------------------------------------------
    gem_blits: list[tuple[pygame.Surface, tuple[int, int]]] = []
    for gem in xp_gems:
        sx, sy = camera.world_to_screen(gem.x, gem.y)
        if -24 <= sx <= SCREEN_WIDTH + 24 and -24 <= sy <= SCREEN_HEIGHT + 24:
            sp_name = _XP_SPRITE_NAMES[min(2, gem.tier)]
            sp = SPRITE_BANK.get_rotated(sp_name, gem.age * 2.0, steps=12)
            if sp is None:
                ang_bin = int((gem.age * 2.0 % two_pi) * 12.0 / two_pi) % 12
                sp = get_gem_sprite(
                    gem.radius, adapt_color(gem.color), th.outline, ang_bin
                )
            elif gem.tier == 2 or (gem.tier == 1 and not dense_clutter):
                SPRITE_BANK.blit_glow(
                    surface,
                    sx,
                    sy,
                    36 if gem.tier == 2 else 24,
                    (255, 215, 0) if gem.tier == 2 else (0, 255, 157),
                    alpha=96 if gem.tier == 2 else 60,
                )
            gem_blits.append(
                (sp, (int(sx) - sp.get_width() // 2, int(sy) - sp.get_height() // 2))
            )
    if gem_blits:
        surface.blits(gem_blits, doreturn=False)

    pickup_sprite_map = {
        "magnet": "pickup_magnet",
        "medkit": "pickup_medkit",
        "databit": "pickup_databit",
        "chest": "pickup_evo_chest",
    }
    for item in pickups:
        sx, sy = camera.world_to_screen(item.x, item.y)
        if item.item_type == "chest":
            _draw_offscreen_indicator(
                surface, item.x, item.y, camera, th.gold, "RƯƠNG", fonts
            )
        if -36 <= sx <= SCREEN_WIDTH + 36 and -36 <= sy <= SCREEN_HEIGHT + 36:
            bob = 3.2 * math.sin(item.age * 5.2)
            # Bóng tiếp xúc cố định dưới sàn khi vật phẩm nhấp nhô tạo hiệu ứng nổi 3D
            SPRITE_BANK.blit_contact_shadow(
                surface, sx, sy + 4.0, item.radius * 0.95, alpha_scale=0.85
            )
            sp_name = pickup_sprite_map.get(item.item_type, "pickup_databit")
            sp = SPRITE_BANK.get(sp_name)
            if sp is not None:
                glow_d = 64 if item.item_type == "chest" else 38
                SPRITE_BANK.blit_glow(
                    surface,
                    sx,
                    sy + bob,
                    glow_d,
                    item.color,
                    alpha=120 if item.item_type == "chest" else 76,
                )
                surface.blit(
                    sp,
                    (
                        int(sx) - sp.get_width() // 2,
                        int(sy + bob) - sp.get_height() // 2,
                    ),
                )
                if item.item_type == "chest":
                    lbl = fonts.render_outlined_text(
                        "EVO", 11, th.gold, th.core_center, bold=True, mono=True
                    )
                    surface.blit(lbl, (int(sx) - lbl.get_width() // 2, int(sy) - 34))
            else:
                pygame.draw.circle(
                    surface,
                    adapt_color(item.color),
                    (int(sx), int(sy)),
                    int(item.radius),
                )

    # -----------------------------------------------------------------
    # TẦNG 2.5: SÓNG BFS, TIA SÉT HASH, ĐẠN NGƯỜI CHƠI & KHIÊN (KIỂM SOÁT NHIỄU)
    # -----------------------------------------------------------------
    for ring in shockwaves:
        sx, sy = camera.world_to_screen(ring.x, ring.y)
        life_ratio = max(0.0, ring.lifetime / max(0.01, ring.max_life))
        diam = max(16, int(ring.radius * 2))
        col = adapt_color(ring.color)
        if th.mode == "dark":
            strength = life_ratio * (0.48 if dense_clutter else 0.78)
            sp = SPRITE_BANK.get_additive(
                "vfx_shockwave_add", col, diam, diam, strength=strength
            )
            if sp is not None:
                pos = (int(sx) - sp.get_width() // 2, int(sy) - sp.get_height() // 2)
                surface.blit(sp, pos, special_flags=pygame.BLEND_ADD)
                continue
        else:
            alpha = int(min(185, max(24, life_ratio * (135 if dense_clutter else 180))))
            sp = SPRITE_BANK.get_tinted("vfx_shockwave_ring", col, diam, diam, alpha)
            if sp is not None:
                pos = (int(sx) - sp.get_width() // 2, int(sy) - sp.get_height() // 2)
                surface.blit(sp, pos)
                continue
        if ring.radius > 6:
            pygame.draw.circle(
                surface, col, (int(sx), int(sy)), int(ring.radius), width=2
            )

    if queue_turret.active_target is not None and queue_turret.active_target.alive:
        px, py = camera.world_to_screen(player.x, player.y)
        tx, ty = camera.world_to_screen(
            queue_turret.active_target.x, queue_turret.active_target.y
        )
        q_col = th.teal if queue_turret.evolved else th.cyan
        pygame.draw.line(surface, q_col, (int(px), int(py)), (int(tx), int(ty)), 1)
        pygame.draw.circle(
            surface,
            q_col,
            (int(tx), int(ty)),
            int(queue_turret.active_target.radius) + 6,
            1,
        )
        q_lbl = fonts.render_outlined_text(
            "PIPE#1" if queue_turret.evolved else "FIFO#1",
            11,
            q_col,
            th.core_center,
            bold=True,
            mono=True,
        )
        # Đặt nhãn dưới chân mục tiêu để tránh va chạm chữ sát thương nổi phía trên
        surface.blit(
            q_lbl,
            (
                int(tx) - q_lbl.get_width() // 2,
                int(ty) + int(queue_turret.active_target.radius) + 8,
            ),
        )

    for arc in lightning_arcs:
        pts = [camera.world_to_screen(ax, ay) for ax, ay in arc.points]
        col = adapt_color(arc.color)
        pygame.draw.lines(surface, col, False, pts, arc.width + 2)
        pygame.draw.lines(surface, (255, 255, 255), False, pts, max(1, arc.width - 1))

    # Đạn người chơi (giảm alpha nhẹ khi cuối trận có >35 đạn tránh mù mắt)
    proj_blits: list[tuple[pygame.Surface, tuple[int, int]]] = []
    for proj in projectiles:
        sx, sy = camera.world_to_screen(proj.x, proj.y)
        if -30 <= sx <= SCREEN_WIDTH + 30 and -30 <= sy <= SCREEN_HEIGHT + 30:
            sp: pygame.Surface | None = None
            if proj.is_boomerang:
                sp_name = (
                    "proj_recursion_evo"
                    if proj.radius >= 12.0
                    else "proj_recursion_blade"
                )
                sp = SPRITE_BANK.get_rotated(sp_name, proj.spin_angle, steps=12)
            elif proj.label in {"Q", "P"}:
                sp_name = (
                    "proj_pipeline_bolt" if proj.label == "P" else "proj_queue_bolt"
                )
                ang = math.atan2(proj.vy, proj.vx)
                sp = SPRITE_BANK.get_rotated(sp_name, ang, steps=24)
            elif proj.label in {"Q0", "Q1"}:
                sp = SPRITE_BANK.get("proj_quantum")
            else:
                sp_name = "proj_binary_0" if proj.label == "0" else "proj_binary_1"
                sp = SPRITE_BANK.get(sp_name)

            if sp is not None:
                if dense_clutter:
                    faded = SPRITE_BANK.get_faded(
                        "proj_quantum"
                        if proj.label in {"Q0", "Q1"}
                        else (
                            "proj_binary_0" if proj.label == "0" else "proj_binary_1"
                        ),
                        scale_pct=100,
                        alpha=176,
                    )
                    if proj.label in {"0", "1", "Q0", "Q1"} and faded is not None:
                        sp = faded
                proj_blits.append(
                    (
                        sp,
                        (int(sx) - sp.get_width() // 2, int(sy) - sp.get_height() // 2),
                    )
                )
            else:
                pygame.draw.circle(
                    surface,
                    adapt_color(proj.color),
                    (int(sx), int(sy)),
                    int(proj.radius),
                )
    if proj_blits:
        surface.blits(proj_blits, doreturn=False)

    # Khiên Stack Shield (LIFO) & Firewall Singularity (Vàng-Trắng Plasma tách đỏ địch)
    px, py = camera.world_to_screen(player.x, player.y)
    total_plates = len(stack_shield.plates)
    shield_col = th.gold if stack_shield.evolved else th.green
    if total_plates > 0:
        pygame.draw.circle(
            surface,
            shield_col,
            (int(px), int(py)),
            int(stack_shield.orbit_radius),
            width=2 if stack_shield.evolved else 1,
        )
    plate_sp = SPRITE_BANK.get(
        "shield_firewall_plate" if stack_shield.evolved else "shield_stack_plate"
    )
    for idx, plate in enumerate(stack_shield.plates):
        sx, sy = camera.world_to_screen(plate.x, plate.y)
        is_top = idx == total_plates - 1
        if plate_sp is not None:
            if is_top or stack_shield.evolved:
                SPRITE_BANK.blit_glow(surface, sx, sy, 44, shield_col, alpha=95)
            surface.blit(
                plate_sp,
                (
                    int(sx) - plate_sp.get_width() // 2,
                    int(sy) - plate_sp.get_height() // 2,
                ),
            )
            if is_top and not stack_shield.evolved:
                tag = fonts.render_text("TOP", 10, th.text, bold=True, mono=True)
                surface.blit(tag, (int(sx) - tag.get_width() // 2, int(sy) - 24))
        else:
            pygame.draw.circle(
                surface, shield_col, (int(sx), int(sy)), int(plate.radius), width=2
            )

    # -----------------------------------------------------------------
    # TẦNG 3: KẺ ĐỊCH (BUGS, ELITE, MINI-BOSS, BOSS 2 PHA) & HẠT VỠ MẢNH
    # -----------------------------------------------------------------
    shadow_blits: list[tuple[pygame.Surface, tuple[int, int]]] = []
    bug_blits: list[tuple[pygame.Surface, tuple[int, int]]] = []
    hp_bars: list[tuple[int, int, int, int, int, tuple[int, int, int]]] = []
    for enemy in enemies:
        if not enemy.alive or enemy.is_spawning:
            continue
        sx, sy = camera.world_to_screen(enemy.x, enemy.y)
        if enemy.is_major_boss or enemy.is_elite:
            ind_col = th.red if enemy.is_boss else th.gold
            ind_lbl = (
                "BOSS"
                if enemy.is_boss
                else ("MINI-BOSS" if enemy.is_miniboss else "ELITE")
            )
            _draw_offscreen_indicator(
                surface, enemy.x, enemy.y, camera, ind_col, ind_lbl, fonts
            )
        if -75 <= sx <= SCREEN_WIDTH + 75 and -75 <= sy <= SCREEN_HEIGHT + 75:
            r = enemy.radius
            if (not dense_clutter) or r >= 14.0:
                sh_res = SPRITE_BANK.get_contact_shadow(r, alpha_scale=0.88)
                if sh_res is not None:
                    sh_sp, sh_hw, sh_hh = sh_res
                    shadow_blits.append(
                        (sh_sp, (int(sx) - sh_hw, int(sy + r * 0.46) - sh_hh))
                    )
            if enemy.is_enraged:
                sp_name = "boss_kernel_enraged"
            else:
                sp_name = _BUG_SPRITE_NAMES.get(enemy.bug_type, "bug_syntax_error")

            if enemy.bug_type in {"memory_leak", "memory_leak_mini"}:
                rot = enemy.age * 0.9
            elif enemy.bug_type == "infinite_loop":
                rot = enemy.age * 3.5
            elif enemy.is_major_boss:
                rot = enemy.age * (1.8 if enemy.is_enraged else 0.9)
            else:
                rot = enemy.angle

            scale_pct = 145 if enemy.is_elite else 100
            if enemy.is_elite:
                SPRITE_BANK.blit_glow(
                    surface,
                    sx,
                    sy,
                    int(r * 3.4 + 5 * math.sin(enemy.age * 6.0)),
                    (255, 215, 0),
                    alpha=110,
                )
            elif enemy.is_major_boss:
                boss_glow = (255, 42, 95) if enemy.is_enraged else enemy.color
                SPRITE_BANK.blit_glow(
                    surface,
                    sx,
                    sy,
                    int(r * (3.2 if enemy.is_enraged else 2.7)),
                    boss_glow,
                    alpha=136 if enemy.is_enraged else 96,
                )

            sp = (
                SPRITE_BANK.get_flash(sp_name, rot, steps=24, scale_pct=scale_pct)
                if enemy.hit_flash > 0.0
                else SPRITE_BANK.get_rotated(
                    sp_name, rot, steps=24, scale_pct=scale_pct
                )
            )
            if sp is None:
                color = (
                    th.outline if enemy.hit_flash > 0.0 else adapt_color(enemy.color)
                )
                ang_bin = int((rot % two_pi) * 24.0 / two_pi) % 24
                sp = get_bug_sprite(
                    enemy.bug_type, r, color, th.outline, th.red, ang_bin
                )
            bug_blits.append(
                (sp, (int(sx) - sp.get_width() // 2, int(sy) - sp.get_height() // 2))
            )

            if not enemy.is_major_boss and (
                enemy.hp < enemy.max_hp or enemy.ghost_hp > enemy.hp + 0.5
            ):
                bar_w = int(r * 2.2)
                bar_x = int(sx - bar_w / 2)
                bar_y = int(sy - r - 9)
                fill_w = int(bar_w * max(0.0, enemy.hp / max(1.0, enemy.max_hp)))
                ghost_w = int(bar_w * max(0.0, enemy.ghost_hp / max(1.0, enemy.max_hp)))
                bar_col = th.gold if enemy.is_elite else adapt_color(enemy.color)
                hp_bars.append((bar_x, bar_y, bar_w, ghost_w, fill_w, bar_col))

    if shadow_blits:
        surface.blits(shadow_blits, doreturn=False)
    if bug_blits:
        surface.blits(bug_blits, doreturn=False)
    ghost_col = (248, 250, 252) if th.mode == "dark" else (244, 114, 140)
    for bar_x, bar_y, bar_w, ghost_w, fill_w, color in hp_bars:
        pygame.draw.rect(
            surface, th.bar_bg, (bar_x - 1, bar_y - 1, bar_w + 2, 6), border_radius=2
        )
        if ghost_w > fill_w:
            pygame.draw.rect(
                surface, ghost_col, (bar_x, bar_y, ghost_w, 4), border_radius=2
            )
        if fill_w > 0:
            pygame.draw.rect(surface, color, (bar_x, bar_y, fill_w, 4), border_radius=2)

    # Hạt hiệu ứng vỡ mảnh định hướng (gom lô blits & nén số bậc cache giữ >140 FPS)
    spark_blits: list[tuple[pygame.Surface, tuple[int, int]]] = []
    for part in particles:
        sx, sy = camera.world_to_screen(part.x, part.y)
        if -18 <= sx <= SCREEN_WIDTH + 18 and -18 <= sy <= SCREEN_HEIGHT + 18:
            ratio = max(0.15, part.lifetime / max(0.01, part.max_life))
            col = adapt_color(part.color)
            if part.is_streak:
                ang = math.atan2(part.vy, part.vx)
                ang_bin = int((ang % two_pi) * 12.0 / two_pi) % 12
                sw_p = 20 if ratio >= 0.55 else 12
                sh_p = 8 if ratio >= 0.55 else 4
                al_p = 228 if ratio >= 0.50 else 132
                sp = SPRITE_BANK.get_tinted(
                    "vfx_spark_streak",
                    col,
                    sw_p,
                    sh_p,
                    alpha=al_p,
                    angle_bin=ang_bin,
                    steps=12,
                )
                if sp is not None:
                    spark_blits.append(
                        (
                            sp,
                            (
                                int(sx) - sp.get_width() // 2,
                                int(sy) - sp.get_height() // 2,
                            ),
                        )
                    )
                    continue
            rad = max(1, int(part.radius * ratio))
            pygame.draw.circle(surface, col, (int(sx), int(sy)), rad)
    if spark_blits:
        surface.blits(spark_blits, doreturn=False)

    # -----------------------------------------------------------------
    # TẦNG 4 (CAO NHẤT): NHÂN VẬT, BÓNG MỜ DASH, LASER DEADLOCK & ĐẠN ĐỊCH
    # -----------------------------------------------------------------
    # Bóng mờ Dash trong suốt giảm dần alpha (không còn nhân bản đặc 100%)
    skin_sprite = f"player_{player.skin_id}"
    for gx, gy, life in player.afterimages:
        gsx, gsy = camera.world_to_screen(gx, gy)
        ratio = min(1.0, max(0.1, life / 0.24))
        ghost = SPRITE_BANK.get_faded(
            skin_sprite,
            scale_pct=int(62 + 34 * ratio),
            alpha=int(135 * ratio),
        )
        if ghost is not None:
            surface.blit(
                ghost,
                (int(gsx) - ghost.get_width() // 2, int(gsy) - ghost.get_height() // 2),
            )
        else:
            pygame.draw.circle(
                surface, th.cyan, (int(gsx), int(gsy)), int(player.radius * 0.7), 1
            )

    # Bóng tiếp xúc dưới chân Nhân Kernel & vòng định vị cá nhân chống lạc mắt
    SPRITE_BANK.blit_contact_shadow(surface, px, py, player.radius, alpha_scale=1.05)
    if dense_clutter:
        ring_r = int(player.radius + 9 + 1.5 * math.sin(player.pulse_phase * 1.4))
        pygame.draw.circle(surface, th.cyan, (int(px), int(py)), ring_r, width=1)

    flash = player.invuln_timer > 0.0 and int(player.invuln_timer * 20) % 2 == 0
    draw_player_skin(
        surface,
        px,
        py,
        player.radius,
        player.skin_id,
        player.pulse_phase,
        theme=th,
        flash_white=flash,
    )

    # Spatial Center-Out UI: Thanh HP kèm Ghost Drain Bar & hồi Dash dưới chân
    bar_w = 48
    bx = int(px) - bar_w // 2
    by = int(py + player.radius + 12)
    hp_r = max(0.0, player.hp / max(1.0, player.max_hp))
    ghost_r = max(hp_r, min(1.0, player.ghost_hp / max(1.0, player.max_hp)))
    hp_col = th.green if hp_r > 0.5 else (th.amber if hp_r > 0.28 else th.red)
    pygame.draw.rect(
        surface, th.core_center, (bx - 2, by - 2, bar_w + 4, 9), border_radius=4
    )
    pygame.draw.rect(
        surface, th.bar_bg, (bx - 1, by - 1, bar_w + 2, 7), border_radius=3
    )
    if ghost_r > hp_r:
        g_col = (248, 250, 252) if th.mode == "dark" else (244, 114, 140)
        pygame.draw.rect(
            surface, g_col, (bx, by, max(2, int(bar_w * ghost_r)), 5), border_radius=2
        )
    if hp_r > 0:
        pygame.draw.rect(
            surface, hp_col, (bx, by, max(2, int(bar_w * hp_r)), 5), border_radius=2
        )
    dash_w = 36
    dx = int(px) - dash_w // 2
    dy = by + 9
    dash_r = player.dash_ready_ratio
    dash_col = th.cyan if dash_r >= 1.0 else th.amber
    pygame.draw.rect(surface, th.bar_bg, (dx, dy, dash_w, 3), border_radius=2)
    if dash_r > 0:
        fill_d = max(2, int(dash_w * dash_r))
        pygame.draw.rect(surface, dash_col, (dx, dy, fill_d, 3), border_radius=2)

    # Tia năng lượng nối cặp Mini-Boss Deadlock Twins (Tầng 4 luôn hiện rõ)
    enemy_by_id = {e.entity_id: e for e in enemies if e.alive and not e.is_spawning}
    drawn_links: set[tuple[int, int]] = set()
    for enemy in enemy_by_id.values():
        if enemy.bug_type == "deadlock_twin" and enemy.partner_id is not None:
            partner = enemy_by_id.get(enemy.partner_id)
            if partner is not None:
                key = (
                    min(enemy.entity_id, partner.entity_id),
                    max(enemy.entity_id, partner.entity_id),
                )
                if key not in drawn_links:
                    drawn_links.add(key)
                    p1 = camera.world_to_screen(enemy.x, enemy.y)
                    p2 = camera.world_to_screen(partner.x, partner.y)
                    pygame.draw.line(
                        surface,
                        (255, 42, 85),
                        (int(p1[0]), int(p1[1])),
                        (int(p2[0]), int(p2[1])),
                        5,
                    )
                    pygame.draw.line(
                        surface,
                        (255, 255, 255),
                        (int(p1[0]), int(p1[1])),
                        (int(p2[0]), int(p2[1])),
                        2,
                    )

    # Đạn địch vẽ TRÊN CÙNG mọi đạn/sóng người chơi để không bao giờ bị che khuất!
    bullet_sp = SPRITE_BANK.get("enemy_bullet_orb")
    bullet_blits: list[tuple[pygame.Surface, tuple[int, int]]] = []
    for bullet in enemy_bullets:
        sx, sy = camera.world_to_screen(bullet.x, bullet.y)
        if -24 <= sx <= SCREEN_WIDTH + 24 and -24 <= sy <= SCREEN_HEIGHT + 24:
            if bullet_sp is not None:
                bullet_blits.append(
                    (
                        bullet_sp,
                        (
                            int(sx) - bullet_sp.get_width() // 2,
                            int(sy) - bullet_sp.get_height() // 2,
                        ),
                    )
                )
            else:
                pygame.draw.circle(
                    surface,
                    (255, 42, 85),
                    (int(sx), int(sy)),
                    int(bullet.radius),
                )
                pygame.draw.circle(surface, (255, 255, 255), (int(sx), int(sy)), 3)
    if bullet_blits:
        surface.blits(bullet_blits, doreturn=False)

    # Chữ nổi sát thương có viền tương phản sắc nét 2 nền + mờ mượt cuối vòng đời
    outline_col = (6, 10, 22) if th.mode == "dark" else (255, 255, 255)
    for ft in floating_texts:
        sx, sy = camera.world_to_screen(ft.x, ft.y)
        life_ratio = max(0.0, ft.lifetime / max(0.01, ft.max_life))
        fg_col = adapt_color(ft.color)
        txt = fonts.render_outlined_text(
            ft.text,
            21 if ft.big else 15,
            fg_col,
            outline_col,
            bold=True,
        )
        if life_ratio < 0.30:
            faded = txt.copy()
            faded.set_alpha(max(45, int(255 * (life_ratio / 0.30))))
            txt = faded
        surface.blit(
            txt, (int(sx) - txt.get_width() // 2, int(sy) - txt.get_height() // 2)
        )


def _render_minimap(
    surface: pygame.Surface,
    camera: Camera2D,
    player: KernelPlayer,
    enemies: Sequence[BugEnemy],
    pickups: Sequence[PickupItem],
) -> None:
    """Vẽ bản đồ thu nhỏ gọn nhẹ 112x112 góc dưới phải giảm che phủ màn hình."""
    th = get_theme()
    size = 112
    rect = pygame.Rect(SCREEN_WIDTH - size - 16, SCREEN_HEIGHT - size - 16, size, size)
    draw_rounded_panel(
        surface,
        rect,
        th.panel_bg,
        th.panel_border_soft,
        border_width=1,
        radius=10,
        alpha=172,
    )

    sx_scale = (size - 10) / WORLD_WIDTH
    sy_scale = (size - 10) / WORLD_HEIGHT
    ox = rect.left + 5
    oy = rect.top + 5

    # Đường tâm định vị mảnh bên trong Minimap
    pygame.draw.line(
        surface, th.grid, (rect.centerx, oy), (rect.centerx, rect.bottom - 5), 1
    )
    pygame.draw.line(
        surface, th.grid, (ox, rect.centery), (rect.right - 5, rect.centery), 1
    )

    cam_rect = pygame.Rect(
        int(ox + camera.x * sx_scale),
        int(oy + camera.y * sy_scale),
        max(10, int(camera.view_width * sx_scale)),
        max(6, int(camera.view_height * sy_scale)),
    )
    pygame.draw.rect(surface, th.grid_major, cam_rect, width=1)

    for enemy in enemies:
        if not enemy.alive:
            continue
        ex = int(ox + enemy.x * sx_scale)
        ey = int(oy + enemy.y * sy_scale)
        if enemy.is_boss:
            pygame.draw.circle(surface, th.red, (ex, ey), 4)
        elif enemy.is_miniboss:
            pygame.draw.circle(surface, th.gold, (ex, ey), 3)
        else:
            surface.fill(th.pink, pygame.Rect(ex, ey, 2, 2))

    for item in pickups:
        if item.item_type == "chest":
            ix = int(ox + item.x * sx_scale)
            iy = int(oy + item.y * sy_scale)
            pygame.draw.rect(surface, th.gold, pygame.Rect(ix - 2, iy - 2, 5, 5))

    px = int(ox + player.x * sx_scale)
    py = int(oy + player.y * sy_scale)
    pygame.draw.circle(surface, th.cyan, (px, py), 3)
    pygame.draw.circle(surface, th.outline, (px, py), 3, width=1)


def render_top_hud(
    surface: pygame.Surface,
    camera: Camera2D,
    player: KernelPlayer,
    elapsed: float,
    wave_index: int,
    endless_mode: bool,
    level_mode: str,
    binary_weapon: BinaryPulseWeapon,
    stack_weapon: StackShieldWeapon,
    queue_weapon: QueueTurretWeapon,
    bfs_weapon: BfsShockwaveWeapon,
    recursion_weapon: RecursionBoomerangWeapon,
    hash_weapon: HashLightningWeapon,
    enemies: Sequence[BugEnemy],
    pickups: Sequence[PickupItem],
    warning_text: str,
    warning_timer: float,
    fonts: FontCache,
    fps_estimate: float = 60.0,
    show_help: bool = False,
) -> None:
    """Vẽ thanh thông số HUD gọn nhẹ trên màn hình, thanh XP mép trên và ô vũ khí."""
    th = get_theme()

    # 0. Meta UI: Viền đỏ mờ nhấp nháy khi máu dưới 30%
    hp_ratio = max(0.0, player.hp / max(1.0, player.max_hp))
    if hp_ratio < 0.30 and (int(elapsed * 5.0) % 2 == 0 or hp_ratio < 0.16):
        surface.blit(_get_low_hp_vignette(th.red), (0, 0))

    # 1. Edge-to-Edge Peripheral XP Bar sát mép trên (1280x7 px) có điểm sáng đầu
    pygame.draw.rect(surface, th.bar_bg, (0, 0, SCREEN_WIDTH, 7))
    xp_ratio = min(1.0, player.xp / max(1, player.xp_to_next))
    xp_fill_w = int(SCREEN_WIDTH * xp_ratio)
    if xp_fill_w > 0:
        pygame.draw.rect(surface, th.cyan, (0, 0, xp_fill_w, 7))
        tip_col = (255, 255, 255) if th.mode == "dark" else th.blue
        pygame.draw.rect(
            surface, tip_col, (max(0, xp_fill_w - 4), 0, min(4, xp_fill_w), 7)
        )
    for frac in (0.25, 0.5, 0.75):
        tx = int(SCREEN_WIDTH * frac)
        pygame.draw.line(surface, th.bg, (tx, 0), (tx, 6), 1)

    # 2. Góc trên trái: Dải 6 ô biểu tượng vũ khí gọn gàng và dòng chỉ số nhân vật
    weapon_slots = [
        (
            "quantum_compiler" if binary_weapon.evolved else "binary_pulse",
            binary_weapon.level,
            binary_weapon.evolved,
            th.gold if binary_weapon.evolved else th.cyan,
        ),
        (
            "firewall_singularity" if stack_weapon.evolved else "stack_shield",
            stack_weapon.level,
            stack_weapon.evolved,
            th.gold if stack_weapon.evolved else th.green,
        ),
        (
            "parallel_pipeline" if queue_weapon.evolved else "queue_turret",
            queue_weapon.level,
            queue_weapon.evolved,
            th.teal if queue_weapon.evolved else th.blue,
        ),
        (
            "firewall_singularity" if bfs_weapon.evolved else "bfs_shockwave",
            bfs_weapon.level,
            bfs_weapon.evolved,
            th.gold if bfs_weapon.evolved else th.purple,
        ),
        (
            "parallel_pipeline" if recursion_weapon.evolved else "recursion_boomerang",
            recursion_weapon.level,
            recursion_weapon.evolved,
            th.teal if recursion_weapon.evolved else th.teal,
        ),
        (
            "quantum_compiler" if hash_weapon.evolved else "hash_lightning",
            hash_weapon.level,
            hash_weapon.evolved,
            th.gold if hash_weapon.evolved else th.amber,
        ),
    ]
    slot_sz = 38
    slot_gap = 5
    for idx, (wkey, wlvl, wevo, wcol) in enumerate(weapon_slots):
        sx = 16 + idx * (slot_sz + slot_gap)
        sy = 14
        srect = pygame.Rect(sx, sy, slot_sz, slot_sz)
        unlocked = wlvl > 0 or wevo
        draw_rounded_panel(
            surface,
            srect,
            th.panel_bg,
            wcol if unlocked else th.panel_border_soft,
            border_width=2 if wevo else 1,
            radius=8,
            alpha=220 if unlocked else 125,
        )
        draw_weapon_icon(
            surface,
            wkey,
            srect.centerx,
            srect.centery,
            24,
            wcol,
            dimmed=not unlocked,
        )
        if unlocked:
            btxt = "E" if wevo else ("M" if wlvl >= MAX_WEAPON_LEVEL else str(wlvl))
            bsurf = fonts.render_text(
                btxt, 10, th.gold if wevo else th.text, bold=True, mono=True
            )
            b_rect = pygame.Rect(srect.right - 14, srect.bottom - 13, 13, 12)
            pygame.draw.rect(surface, th.badge_bg, b_rect, border_radius=3)
            pygame.draw.rect(surface, wcol, b_rect, width=1, border_radius=3)
            blit_centered(surface, bsurf, b_rect)

    hp_col = th.green if hp_ratio > 0.5 else (th.amber if hp_ratio > 0.28 else th.red)
    ghost_hp_ratio = max(hp_ratio, min(1.0, player.ghost_hp / max(1.0, player.max_hp)))
    lv_s = fonts.render_text(
        f"LV {player.level} · {level_mode}", 12, th.cyan, bold=True, mono=True
    )
    hp_s = fonts.render_text(
        f"{int(player.hp)}/{int(player.max_hp)}", 12, hp_col, bold=True, mono=True
    )
    bit_s = fonts.render_text(
        f"BIT +{player.databits_earned}", 12, th.gold, bold=True, mono=True
    )
    hud_bar_w = 84
    min_stat_w = (
        lv_s.get_width()
        + 10
        + hud_bar_w
        + 8
        + hp_s.get_width()
        + 12
        + bit_s.get_width()
        + 20
    )
    # Cố định bề rộng chuẩn hóa (bội 24px) giúp _PANEL_CACHE trúng 100% ở 120+ FPS
    stat_w = max(312, ((min_stat_w + 23) // 24) * 24)
    stat_pill = pygame.Rect(16, 58, stat_w, 24)
    draw_rounded_panel(
        surface,
        stat_pill,
        th.panel_bg,
        th.panel_border_soft,
        border_width=1,
        radius=8,
        alpha=212,
    )
    status_y = stat_pill.top + 4
    cur_x = stat_pill.left + 10
    surface.blit(lv_s, (cur_x, status_y))
    hud_bar_x = cur_x + lv_s.get_width() + 10
    hud_bar_y = stat_pill.top + 7
    pygame.draw.rect(
        surface,
        th.bar_bg,
        (hud_bar_x, hud_bar_y, hud_bar_w, 10),
        border_radius=4,
    )
    if ghost_hp_ratio > hp_ratio:
        g_col = (248, 250, 252) if th.mode == "dark" else (244, 114, 140)
        pygame.draw.rect(
            surface,
            g_col,
            (hud_bar_x, hud_bar_y, max(3, int(hud_bar_w * ghost_hp_ratio)), 10),
            border_radius=4,
        )
    if hp_ratio > 0:
        pygame.draw.rect(
            surface,
            hp_col,
            (hud_bar_x, hud_bar_y, max(3, int(hud_bar_w * hp_ratio)), 10),
            border_radius=4,
        )
    hp_txt_x = hud_bar_x + hud_bar_w + 8
    surface.blit(hp_s, (hp_txt_x, status_y))
    surface.blit(bit_s, (hp_txt_x + hp_s.get_width() + 12, status_y))

    # 3. Giữa phía trên: Cụm đồng hồ sinh tồn & chỉ số siêu gọn
    center_panel = pygame.Rect(SCREEN_WIDTH // 2 - 116, 14, 232, 56)
    draw_rounded_panel(
        surface,
        center_panel,
        th.panel_bg,
        th.gold if endless_mode else th.panel_border_soft,
        border_width=1,
        radius=12,
        alpha=212,
    )
    if endless_mode:
        mins, secs = divmod(int(elapsed), 60)
        time_surf = fonts.render_text(
            f"VÔ TẬN {mins:02d}:{secs:02d}", 21, th.gold, bold=True, mono=True
        )
        wave_str = f"Đợt {wave_index} · Diệt {player.kills} · {player.score:,}"
    else:
        rem = max(0.0, MATCH_DURATION_SEC - elapsed)
        mins, secs = divmod(int(rem), 60)
        time_surf = fonts.render_text(
            f"{mins:02d}:{secs:02d}", 23, th.cyan, bold=True, mono=True
        )
        wave_str = f"Đợt {wave_index}/5 · Diệt {player.kills} · {player.score:,}"
    time_band = pygame.Rect(
        center_panel.left, center_panel.top + 4, center_panel.width, 30
    )
    stat_band = pygame.Rect(
        center_panel.left, center_panel.top + 34, center_panel.width, 18
    )
    blit_centered(surface, time_surf, time_band)
    stat_surf = fonts.render_text(wave_str, 12, th.muted, bold=True)
    blit_centered(surface, stat_surf, stat_band)

    # 4. Thanh máu Boss / Mini-Boss (chỉ hiện theo ngữ cảnh khi Boss xuất hiện)
    major_boss = next((e for e in enemies if e.is_boss and e.alive), None)
    if major_boss is None:
        major_boss = next((e for e in enemies if e.is_miniboss and e.alive), None)
    if major_boss is not None:
        boss_rect = pygame.Rect(SCREEN_WIDTH // 2 - 246, 78, 492, 34)
        b_col = th.red if major_boss.is_boss else th.gold
        draw_rounded_panel(
            surface, boss_rect, th.panel_bg, b_col, border_width=2, radius=10, alpha=248
        )
        ratio = max(0.0, major_boss.hp / max(1.0, major_boss.max_hp))
        g_ratio = max(
            ratio, min(1.0, major_boss.ghost_hp / max(1.0, major_boss.max_hp))
        )
        bar_inner_w = 468
        pygame.draw.rect(
            surface,
            th.bar_bg,
            (boss_rect.left + 12, boss_rect.top + 20, bar_inner_w, 8),
            border_radius=4,
        )
        if g_ratio > ratio:
            g_col = (248, 250, 252) if th.mode == "dark" else (244, 114, 140)
            pygame.draw.rect(
                surface,
                g_col,
                (
                    boss_rect.left + 12,
                    boss_rect.top + 20,
                    int(bar_inner_w * g_ratio),
                    8,
                ),
                border_radius=4,
            )
        pygame.draw.rect(
            surface,
            b_col,
            (boss_rect.left + 12, boss_rect.top + 20, int(bar_inner_w * ratio), 8),
            border_radius=4,
        )
        phase_tag = " [PHA 2]" if major_boss.is_enraged else ""
        boss_txt = (
            f"{major_boss.display_name.upper()}{phase_tag}  "
            f"({int(major_boss.hp)}/{int(major_boss.max_hp)} HP)"
        )
        blbl = fonts.render_text(boss_txt, 11, th.text, bold=True, mono=True)
        boss_lbl_band = pygame.Rect(
            boss_rect.left, boss_rect.top + 2, boss_rect.width, 16
        )
        blit_centered(surface, blbl, boss_lbl_band)

    # 5. Biểu ngữ cảnh báo Boss / Tiến hóa ngắn gọn
    if warning_timer > 0.0 and warning_text:
        warn_y = 118 if major_boss is not None else 80
        warn_rect = pygame.Rect(SCREEN_WIDTH // 2 - 270, warn_y, 540, 32)
        draw_rounded_panel(
            surface,
            warn_rect,
            th.panel_bg,
            th.red,
            border_width=2,
            radius=9,
            alpha=248,
        )
        w_surf = fonts.render_text(warning_text, 14, th.red, bold=True)
        blit_centered(surface, w_surf, warn_rect)

    # 6. Minimap gọn nhẹ góc dưới phải
    _render_minimap(surface, camera, player, enemies, pickups)

    # 7. Huy hiệu ngữ cảnh góc dưới trái (cố định bề rộng tránh miss _PANEL_CACHE)
    fps_now = int(round(fps_estimate))
    pill_txt = f"[P] Dừng  ·  [H] Phím  ·  {fps_now} FPS"
    pill_surf = fonts.render_text(pill_txt, 12, th.muted, mono=True)
    pill_w = max(248, ((pill_surf.get_width() + 47) // 24) * 24)
    pill_rect = pygame.Rect(16, SCREEN_HEIGHT - 38, pill_w, 24)
    draw_rounded_panel(
        surface,
        pill_rect,
        th.panel_bg,
        th.panel_border_soft,
        border_width=1,
        radius=8,
        alpha=186,
    )
    blit_centered(surface, pill_surf, pill_rect)

    if show_help:
        fps_cap = format_fps_label(PROFILE_STORE.target_fps)
        sound_lbl = "TẮT" if PROFILE_STORE.sound_muted else "BẬT"
        help_lines = [
            "[WASD / Mũi tên] Di chuyển 8 hướng   ·   [SPACE] Lướt né nhanh",
            "[F1] Xem lưới va chạm   ·   [F2] Đổi O(N^2) / Spatial Hash",
            f"[F3] Thêm 150 quái   ·   [F4] Giao diện: {th.display_name}",
            (
                f"[F5] Giới hạn: {fps_cap} FPS   ·   "
                f"[M] Âm thanh: {sound_lbl}   ·   [H] Ẩn"
            ),
        ]
        hbox = pygame.Rect(16, SCREEN_HEIGHT - 144, 512, 98)
        draw_rounded_panel(
            surface,
            hbox,
            th.panel_bg,
            th.cyan,
            border_width=1,
            radius=10,
            alpha=232,
        )
        hy = hbox.top + 10
        for hline in help_lines:
            hs = fonts.render_text(hline, 12, th.text, mono=True)
            surface.blit(hs, (hbox.left + 14, hy))
            hy += 20


def render_xray_world(
    surface: pygame.Surface,
    camera: Camera2D,
    strategy: CollisionStrategy,
    player: KernelPlayer,
    enemies: Sequence[BugEnemy],
    projectiles: Sequence[Projectile],
) -> None:
    """Vẽ lưới ô vuông Spatial Hash và vòng tròn bán kính va chạm trực tiếp."""
    th = get_theme()
    if isinstance(strategy, SpatialHashStrategy):
        cell = int(strategy.grid.cell_size)
        cell_border = th.xray_cell_border[:3]
        for cx, cy in strategy.grid.occupied_cells():
            sx, sy = camera.world_to_screen(cx * cell, cy * cell)
            if -cell <= sx <= SCREEN_WIDTH and -cell <= sy <= SCREEN_HEIGHT:
                pygame.draw.rect(
                    surface, cell_border, (int(sx), int(sy), cell, cell), width=1
                )

    px, py = camera.world_to_screen(player.x, player.y)
    # Vòng ngoài (xanh): Graze/Sprite 18px; Vòng trong (đỏ): Hurtbox 12.5px
    pygame.draw.circle(
        surface, th.green, (int(px), int(py)), int(player.radius), width=1
    )
    pygame.draw.circle(
        surface, th.red, (int(px), int(py)), int(player.hurtbox_radius), width=1
    )
    for enemy in enemies:
        sx, sy = camera.world_to_screen(enemy.x, enemy.y)
        if -45 <= sx <= SCREEN_WIDTH + 45 and -45 <= sy <= SCREEN_HEIGHT + 45:
            pygame.draw.circle(
                surface, th.xray_hitbox, (int(sx), int(sy)), int(enemy.radius), width=1
            )
    for proj in projectiles:
        sx, sy = camera.world_to_screen(proj.x, proj.y)
        if -25 <= sx <= SCREEN_WIDTH + 25 and -25 <= sy <= SCREEN_HEIGHT + 25:
            pygame.draw.circle(
                surface, th.cyan, (int(sx), int(sy)), int(proj.radius), width=1
            )


def render_xray_panel(
    surface: pygame.Surface,
    strategy: CollisionStrategy,
    stats: CollisionStats,
    fsm_stack: list[str],
    fps: float,
    enemy_count: int,
    proj_reuse: int,
    part_reuse: int,
    fonts: FontCache,
) -> None:
    """Vẽ bảng thông số va chạm (phím F1) ở góc phải màn hình."""
    th = get_theme()
    is_spatial = isinstance(strategy, SpatialHashStrategy)
    panel = pygame.Rect(SCREEN_WIDTH - 388, 16, 372, 232)
    accent = th.green if is_spatial else th.red
    draw_rounded_panel(
        surface, panel, th.panel_bg, accent, border_width=2, radius=12, alpha=232
    )

    surface.blit(
        fonts.render_text("THÔNG SỐ VA CHẠM [F1]", 15, accent, bold=True, mono=True),
        (panel.left + 16, panel.top + 10),
    )

    short_strat = (
        f"Spatial Hash ({int(strategy.grid.cell_size)}px)"
        if is_spatial
        else "Brute-Force O(N^2)"
    )
    time_col = th.amber if stats.elapsed_ms > 2.0 else th.green
    buckets = strategy.grid.bucket_count if is_spatial else 0
    fps_cap = format_fps_label(PROFILE_STORE.target_fps)

    lines = [
        (f"Chiến lược [F2]: {short_strat}", accent),
        (f"FPS thực tế:     {fps:5.1f} / {fps_cap} [F5]", th.text),
        (f"Đối tượng (N):   {stats.entity_count} (Quái: {enemy_count})", th.text),
        (f"Thời gian va:    {stats.elapsed_ms:.3f} ms/frame", time_col),
        (f"Số phép so sánh: {stats.checks_count:,} checks", th.text),
        (f"Cặp va chạm:     {stats.pair_count} pairs", th.text),
        (f"Pool tái dùng:   Đạn {proj_reuse} | Hạt {part_reuse}", th.cyan),
        (f"Ô lưới hoạt động: {buckets} cells", th.muted),
        (f"FSM Stack:       {' -> '.join(fsm_stack)}", th.muted),
    ]
    y = panel.top + 36
    for text, color in lines:
        line_surf = fonts.render_text(text, 12, color, mono=True)
        surface.blit(line_surf, (panel.left + 16, y))
        y += 21

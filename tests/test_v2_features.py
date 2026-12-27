"""Bộ kiểm thử đơn vị cho các tính năng trò chơi AlgoSurvivor."""

from __future__ import annotations

from pathlib import Path

from algosurvivor.config import MAX_WEAPON_LEVEL, WINDOW_TITLE
from algosurvivor.core.object_pool import ObjectPool
from algosurvivor.entities.enemy import BugEnemy
from algosurvivor.entities.player import KernelPlayer
from algosurvivor.entities.projectile import Projectile
from algosurvivor.entities.weapon import (
    BfsShockwaveWeapon,
    BinaryPulseWeapon,
    HashLightningWeapon,
    QueueTurretWeapon,
    RecursionBoomerangWeapon,
    StackShieldWeapon,
    build_levelup_choices,
)
from algosurvivor.systems.profile import ProfileStore
from algosurvivor.systems.wave_spawner import WaveSpawner
from algosurvivor.ui.theme import ThemeManager


def test_window_title_is_algosurvivor_only() -> None:
    """Tiêu đề cửa sổ game chỉ hiển thị gọn đúng tên AlgoSurvivor."""
    assert WINDOW_TITLE == "AlgoSurvivor"


def test_all_six_weapons_respect_max_level_cap() -> None:
    """Toàn bộ 6 vũ khí thuật toán phải dừng chính xác tại MAX_WEAPON_LEVEL = 5."""
    weapons = [
        BinaryPulseWeapon(),
        StackShieldWeapon(),
        QueueTurretWeapon(),
        BfsShockwaveWeapon(),
        RecursionBoomerangWeapon(initial_level=0),
        HashLightningWeapon(initial_level=0),
    ]
    for weapon in weapons:
        for _ in range(10):
            weapon.upgrade(boosted=True)
        assert weapon.level == MAX_WEAPON_LEVEL
        assert weapon.is_maxed is True


def test_recursion_boomerang_returns_to_owner() -> None:
    """Lưỡi Recursion Boomerang phải chuyển sang pha quay ngược về nhân vật."""
    rec = RecursionBoomerangWeapon(initial_level=1)
    pool: ObjectPool[Projectile] = ObjectPool(
        factory=Projectile, reset_fn=lambda p: p.reset()
    )
    enemy = BugEnemy("syntax_error", 200.0, 0.0)
    projs = rec.update(2.5, 0.0, 0.0, [enemy], pool)
    assert len(projs) == 1
    proj = projs[0]
    assert proj.is_boomerang is True
    assert proj.returning is False
    # Pha 1: bay ra xa khỏi nhân vật, Pha 2: quá return_time đổi chiều quay về
    proj.update(0.30, owner_x=0.0, owner_y=0.0)
    assert proj.x > 50.0
    proj.update(0.30, owner_x=0.0, owner_y=0.0)
    assert proj.returning is True
    assert proj.vx < 0.0


def test_hash_lightning_chains_to_nearby_enemy() -> None:
    """Hash Lightning O(1) phải giáng sét tức thời và nhảy chuỗi sang mục tiêu kề."""
    hl = HashLightningWeapon(initial_level=1)
    e1 = BugEnemy("syntax_error", 100.0, 0.0)
    e2 = BugEnemy("syntax_error", 180.0, 0.0)
    arcs, hits = hl.update(2.0, 0.0, 0.0, [e1, e2])
    assert len(arcs) == 2
    assert len(hits) == 2


def test_levelup_prioritizes_evolution_and_falls_back_when_all_maxed() -> None:
    """LevelUp phải ưu tiên Tiến hóa khi đủ Max Lv.5 và chuyển thưởng khi max hết."""
    lvls = {
        "binary_pulse": 5,
        "hash_lightning": 5,
        "stack_shield": 2,
        "bfs_shockwave": 1,
        "queue_turret": 1,
        "recursion_boomerang": 0,
    }
    choices = build_levelup_choices(lvls, unlocked_evos=set(), count=3)
    assert choices[0].kind == "evolution"
    assert choices[0].key == "quantum_compiler"

    all_max = {k: MAX_WEAPON_LEVEL for k in lvls}
    all_evos = {"quantum_compiler", "firewall_singularity", "parallel_pipeline"}
    fallback = build_levelup_choices(all_max, unlocked_evos=all_evos, count=3)
    assert len(fallback) == 3
    assert all(opt.kind == "bonus" for opt in fallback)


def test_player_dash_triggers_invulnerability_and_cooldown() -> None:
    """Kỹ năng Lướt né Dash phải bật miễn nhiễm tạm thời và vào hồi chiêu."""
    player = KernelPlayer(x=500.0, y=500.0)
    assert player.trigger_dash(1.0, 0.0) is True
    assert player.is_dashing is True
    assert player.invuln_timer > 0.0
    assert player.dash_cd_timer > 0.0
    # Không cho Dash liên tiếp khi chưa hết hồi chiêu
    assert player.trigger_dash(1.0, 0.0) is False


def test_wave_spawner_spawns_minibosses_boss_and_endless() -> None:
    """WaveSpawner phải sinh 2 Mini-Boss ở 60s/120s, Boss ở 150s và hỗ trợ Vô tận."""
    spawner = WaveSpawner()
    spawner.elapsed = 29.9
    el1 = spawner.update(0.2, 1200.0, 1200.0)
    assert any(e.is_elite and e.spawn_telegraph_timer > 0.0 for e in el1)

    spawner.elapsed = 59.9
    m1 = spawner.update(0.2, 1200.0, 1200.0)
    assert any(e.bug_type == "stackoverflow_titan" for e in m1)

    spawner.elapsed = 119.9
    m2 = spawner.update(0.2, 1200.0, 1200.0)
    twins = [e for e in m2 if e.bug_type == "deadlock_twin"]
    assert len(twins) == 2
    assert twins[0].partner_id == twins[1].entity_id

    spawner.elapsed = 149.9
    b = spawner.update(0.2, 1200.0, 1200.0)
    assert any(e.bug_type == "kernel_panic" for e in b)

    spawner.enable_endless()
    assert spawner.endless_mode is True


def test_profile_store_and_theme_manager(tmp_path: Path) -> None:
    """ProfileStore phải mua/trang bị Skin, lưu JSON và ThemeManager đổi Sáng/Tối."""
    save_file = tmp_path / "test_profile.json"
    store = ProfileStore(save_path=save_file)
    assert store.databits == 100
    assert store.buy_skin("cyber_hex") is False  # Giá 150 > 100

    store.add_databits(100)
    assert store.buy_skin("cyber_hex") is True
    assert store.equipped_skin == "cyber_hex"
    assert store.databits == 50

    store.set_theme_mode("light")
    reloaded = ProfileStore(save_path=save_file)
    assert reloaded.equipped_skin == "cyber_hex"
    assert reloaded.theme_mode == "light"

    tm = ThemeManager("dark")
    assert tm.is_light is False
    tm.toggle()
    assert tm.is_light is True
    assert tm.palette.bg != (10, 15, 30)


def test_meta_upgrades_difficulty_and_starter_persistence(tmp_path: Path) -> None:
    """ProfileStore phải mua Meta-Upgrades, lưu độ khó và vũ khí khởi đầu."""
    save_file = tmp_path / "meta_profile.json"
    store = ProfileStore(save_path=save_file)
    store.add_databits(200)
    assert store.buy_meta_upgrade("max_hp") is True
    assert store.get_meta_level("max_hp") == 1
    store.set_difficulty("hard")
    store.set_starter_weapon("hash_lightning")

    reloaded = ProfileStore(save_path=save_file)
    assert reloaded.get_meta_level("max_hp") == 1
    assert reloaded.difficulty == "hard"
    assert reloaded.starter_weapon == "hash_lightning"


def test_quiz_bank_shuffles_options_preserving_correct_answer() -> None:
    """QuizBank phải xáo trộn 3 phương án A/B/C mà vẫn giữ đúng đáp án chuẩn."""
    from algosurvivor.systems.quiz_bank import QuizBank

    bank = QuizBank(level="THPT")
    orig_map = {q.question_id: q.options[q.answer_index] for q in bank.questions}
    seen_indices: set[int] = set()
    for _ in range(40):
        q = bank.next_question(shuffle_options=True)
        assert q.options[q.answer_index] == orig_map[q.question_id]
        seen_indices.add(q.answer_index)
    assert seen_indices == {0, 1, 2}


def test_null_sniper_and_ring_siege_mechanics() -> None:
    """NullPointer Sniper phải ngắm bắn mục tiêu và Ring Siege sinh đủ vòng vây."""
    sniper = BugEnemy("null_sniper", 300.0, 0.0)
    sniper.sniper_cd = 0.0
    sniper.update_ai(0.0, 0.0, 0.05)
    assert sniper.telegraph_timer > 0.0
    fire = sniper.update_ai(0.0, 0.0, 0.70)
    assert fire == "sniper"

    spawner = WaveSpawner(difficulty="hard")
    ring = spawner.spawn_ring_siege(1200.0, 1200.0, count=20)
    assert len(ring) == 20


def test_player_records_topic_accuracy_stats() -> None:
    """KernelPlayer phải thống kê đúng tỷ lệ trả lời theo từng chủ đề Tin học."""
    player = KernelPlayer(apply_meta=False)
    player.record_topic_answer("Hệ nhị phân", True)
    player.record_topic_answer("Hệ nhị phân", False)
    player.record_topic_answer("Thuật toán", True)
    assert player.topic_stats["Hệ nhị phân"] == [1, 2]
    assert player.topic_stats["Thuật toán"] == [1, 1]


def test_target_fps_presets_cycle_and_persist(tmp_path: Path) -> None:
    """ProfileStore phải chuyển vòng 60 -> 120 -> 144 -> MAX và lưu vào JSON."""
    from algosurvivor.systems.profile import format_fps_label

    save_file = tmp_path / "fps_profile.json"
    store = ProfileStore(save_path=save_file)
    assert store.target_fps == 60
    assert store.cycle_target_fps() == 120
    assert format_fps_label(store.target_fps) == "120"
    assert store.cycle_target_fps() == 144
    assert store.cycle_target_fps() == 0
    assert format_fps_label(store.target_fps) == "MAX"
    assert store.cycle_target_fps() == 60

    store.set_target_fps(120)
    reloaded = ProfileStore(save_path=save_file)
    assert reloaded.target_fps == 120


def test_floating_damage_text_culling_limit() -> None:
    """Số chữ nổi sát thương đồng thời được giới hạn tối đa 20 để màn hình thoáng."""
    import pygame

    from algosurvivor.core.state_machine import StateManager
    from algosurvivor.states.playing_state import PlayingState

    pygame.init()
    state = PlayingState(StateManager(), level_mode="THPT")
    for idx in range(35):
        bug = BugEnemy("ddos_swarm", 1200.0 + idx * 5, 1200.0)
        bug.hp = 500.0
        state._damage_enemy(bug, 15.0)
    assert len(state.floating_texts) <= 20


def test_evolution_chest_opens_upgrade_choice_modal() -> None:
    """Nhặt Rương Tiến hóa phải mở hộp thoại cho tự chọn +2 cấp hoặc Tiến hóa."""
    import pygame

    from algosurvivor.core.state_machine import StateManager
    from algosurvivor.entities.projectile import PickupItem
    from algosurvivor.states.levelup_state import LevelUpState
    from algosurvivor.states.playing_state import PlayingState

    pygame.init()
    sm = StateManager()
    state = PlayingState(sm, level_mode="THPT", starter_weapon="binary_pulse")
    sm.change(state)
    state.pickups.append(PickupItem(state.player.x, state.player.y, "chest", value=25))
    state.update(1.0 / 60.0)

    assert isinstance(sm.current, LevelUpState)
    modal = sm.current
    assert modal.from_chest is True
    assert modal.phase == "upgrade"
    assert modal.answered_correct is True
    assert len(modal.upgrade_choices) == 3
    assert state.player.databits_earned >= 25

    # Kiểm chứng blit_centered không bị lệch/nhảy chữ khi Surface tạm tái sử dụng id()
    from algosurvivor.ui.widgets import blit_centered

    canvas_a = pygame.Surface((640, 120), pygame.SRCALPHA)
    canvas_b = pygame.Surface((640, 120), pygame.SRCALPHA)
    box = pygame.Rect(0, 0, 640, 120)
    font = pygame.font.SysFont("arial", 24, bold=True)
    for _ in range(12):
        short_s = font.render("A", True, (255, 255, 255))
        blit_centered(canvas_a, short_s, box)
        del short_s
        long_s = font.render(
            "CÂU HỎI ÔN TẬP TIN HỌC · TRẢ LỜI ĐÚNG +2 CẤP", True, (0, 0, 0)
        )
        canvas_a.fill((0, 0, 0, 0))
        blit_centered(canvas_a, long_s, box)
        bbox = canvas_a.get_bounding_rect()
        assert abs(bbox.centerx - box.centerx) <= 2

    modal.render(canvas_b)
    first_bytes = pygame.image.tobytes(canvas_b, "RGBA")
    for _ in range(5):
        canvas_b.fill((0, 0, 0, 0))
        modal.render(canvas_b)
        assert pygame.image.tobytes(canvas_b, "RGBA") == first_bytes

    chosen = modal.upgrade_choices[0]
    before_lvl = state.weapon_levels.get(chosen.key, 0)
    modal._choose_upgrade(0)
    assert sm.current is state
    # Đóng hộp thoại phải phát sóng an toàn và cấp miễn nhiễm ngắn
    assert state.player.invuln_timer >= 0.5
    assert len(state.shockwaves) >= 1
    if chosen.kind == "weapon":
        assert state.weapon_levels[chosen.key] == min(5, before_lvl + 2)

    # Kiểm chứng Hurtbox thân thiện (12.5px < 18px) và cơ chế né sát nút Graze
    from algosurvivor.entities.enemy import EnemyBullet

    state.player.invuln_timer = 0.0
    hp_before = state.player.hp
    graze_bullet = EnemyBullet(
        state.player.x + 22.0, state.player.y, 0.0, 0.0, damage=15.0
    )
    state._resolve_bullet_hit_player(graze_bullet)
    assert state.player.hp == hp_before
    assert graze_bullet.grazed is True
    assert state.player.graze_count >= 1


def test_glassmorphism_panel_preserves_top_interior_alpha() -> None:
    """Dải phản sáng kính trong draw_rounded_panel không được đục thủng alpha nền."""
    import pygame

    from algosurvivor.ui.theme import THEME_MANAGER
    from algosurvivor.ui.widgets import draw_rounded_panel

    pygame.init()
    orig_mode = THEME_MANAGER.palette.mode
    try:
        for mode in ("light", "dark"):
            THEME_MANAGER.set_mode(mode)
            canvas = pygame.Surface((420, 220), pygame.SRCALPHA)
            rect = pygame.Rect(10, 10, 400, 200)
            draw_rounded_panel(canvas, rect, border_width=3, radius=18, alpha=248)
            # Kiểm tra toàn bộ vùng trên bên trong (từng bị ghi đè alpha=2..48)
            for row in range(6, 40):
                px_alpha = canvas.get_at((rect.centerx, rect.top + row)).a
                assert px_alpha >= 244, (
                    f"{mode} row={row} lost opacity: alpha={px_alpha}"
                )
    finally:
        THEME_MANAGER.set_mode(orig_mode)


def test_levelup_weapon_evolution_hint_states() -> None:
    """Kiểm tra gợi ý ghép cặp tiến hóa trả đúng trạng thái theo cấp hiện có."""
    from algosurvivor.states.levelup_state import get_weapon_evolution_hint

    # Chưa mở vũ khí ghép cặp
    h1 = get_weapon_evolution_hint(
        "binary_pulse", {"binary_pulse": 2, "hash_lightning": 0}, set(), boosted=False
    )
    assert h1 is not None and h1[0] == "hash_lightning" and h1[3] == "missing_partner"

    # Đã sở hữu vũ khí ghép cặp ở cấp trung gian
    h2 = get_weapon_evolution_hint(
        "binary_pulse", {"binary_pulse": 2, "hash_lightning": 3}, set(), boosted=True
    )
    assert h2 is not None and h2[3] == "owned_partner" and "Lv.3/5" in h2[1]

    # Nâng +2 cấp giúp chạm đúng cặp Max Lv.5
    h3 = get_weapon_evolution_hint(
        "binary_pulse", {"binary_pulse": 3, "hash_lightning": 5}, set(), boosted=True
    )
    assert h3 is not None and h3[3] == "complete"

    # Đã kích hoạt tiến hóa
    h4 = get_weapon_evolution_hint(
        "binary_pulse",
        {"binary_pulse": 5, "hash_lightning": 5},
        {"quantum_compiler"},
        boosted=False,
    )
    assert h4 is not None and h4[3] == "done"

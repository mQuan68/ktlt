"""Màn hình Menu chính gọn thoáng gồm 5 nhóm chức năng và bảng Cài đặt [O]."""

from __future__ import annotations

import random

import pygame

from algosurvivor.config import (
    AMBER_NEON,
    CYAN_NEON,
    DIFFICULTY_PRESETS,
    GOLD_NEON,
    GREEN_NEON,
    PURPLE_NEON,
    RED_NEON,
    SCREEN_HEIGHT,
    SCREEN_WIDTH,
    TEAL_NEON,
)
from algosurvivor.core.state_machine import GameState, StateManager
from algosurvivor.systems.profile import (
    PROFILE_STORE,
    STARTER_WEAPON_KEYS,
    format_fps_label,
    get_skin_spec,
)
from algosurvivor.ui.hud import render_arena_vignette
from algosurvivor.ui.sprite_bank import SPRITE_BANK
from algosurvivor.ui.theme import THEME_MANAGER, adapt_color, get_theme
from algosurvivor.ui.widgets import (
    FontCache,
    NeonButton,
    blit_centered,
    draw_player_skin,
    draw_rounded_panel,
    draw_weapon_icon,
)

_DIFF_ORDER = ("easy", "normal", "hard")

_WEAPON_SPECS = (
    (
        "binary_pulse",
        "Binary",
        "Binary Pulse",
        "Nhị phân 0/1: Bắn tia số 0 và 1 vào kẻ địch gần nhất.",
        CYAN_NEON,
    ),
    (
        "stack_shield",
        "Stack",
        "Stack Shield",
        "Ngăn xếp LIFO: Tấm khiên ngoài cùng đỡ đòn trước.",
        GREEN_NEON,
    ),
    (
        "queue_turret",
        "Queue",
        "Queue Turret",
        "Hàng đợi FIFO: Bắn lần lượt kẻ địch vào tầm sớm nhất.",
        AMBER_NEON,
    ),
    (
        "bfs_shockwave",
        "BFS",
        "BFS Shockwave",
        "Duyệt rộng BFS: Tỏa vòng sóng đẩy lùi kẻ địch xung quanh.",
        PURPLE_NEON,
    ),
    (
        "recursion_boomerang",
        "Recur",
        "Recursion Blade",
        "Đệ quy quay lui: Phóng lưỡi cắt ra xa rồi quay về nhân vật.",
        TEAL_NEON,
    ),
    (
        "hash_lightning",
        "Hash",
        "Hash Lightning",
        "Bảng băm O(1): Phóng tia sét tức thời lan sang mục tiêu cạnh.",
        GOLD_NEON,
    ),
)

_WEAPON_SPEC_MAP = {item[0]: item for item in _WEAPON_SPECS}


class MenuState(GameState):
    """Màn hình chính thoáng >= 40%, vào game 1 thao tác và bảng Cài đặt [O]."""

    def __init__(self, manager: StateManager) -> None:
        super().__init__(manager)
        THEME_MANAGER.set_mode(PROFILE_STORE.theme_mode)
        self.fonts = FontCache()
        self._time: float = 0.0
        self.show_settings: bool = False
        self._stars: list[tuple[float, float, float, tuple[int, int, int]]] = [
            (
                random.uniform(0, SCREEN_WIDTH),
                random.uniform(0, SCREEN_HEIGHT),
                random.uniform(16.0, 44.0),
                random.choice([CYAN_NEON, GREEN_NEON, PURPLE_NEON, AMBER_NEON]),
            )
            for _ in range(28)
        ]

        # Cụm góc trên phải gọn gàng: Ví BIT, Cửa hàng và Cài đặt
        self.btn_shop = NeonButton(
            rect=pygame.Rect(962, 22, 142, 40),
            title="CỬA HÀNG [S]",
            accent_color=GOLD_NEON,
            title_size=13,
        )
        self.btn_settings = NeonButton(
            rect=pygame.Rect(1116, 22, 136, 40),
            title="CÀI ĐẶT [O]",
            accent_color=CYAN_NEON,
            title_size=13,
        )

        # Cụm nút trung tâm: 2 nút chọn cấp học THCS và THPT lớn rõ ràng
        card_w = 436
        card_h = 104
        gap = 32
        left_x = SCREEN_WIDTH // 2 - card_w - gap // 2
        right_x = SCREEN_WIDTH // 2 + gap // 2
        card_y = 248

        self.btn_thcs = NeonButton(
            rect=pygame.Rect(left_x, card_y, card_w, card_h),
            title="CHƠI CHẾ ĐỘ THCS",
            subtitle="Lớp 6 - 9  ·  Nhị phân, logic, thuật toán cơ bản",
            accent_color=CYAN_NEON,
            hotkey_label="[1]",
            title_size=22,
            primary=True,
        )
        self.btn_thpt = NeonButton(
            rect=pygame.Rect(right_x, card_y, card_w, card_h),
            title="CHƠI CHẾ ĐỘ THPT",
            subtitle="Lớp 10 - 12  ·  Python, Stack/Queue, Big-O, BFS",
            accent_color=GREEN_NEON,
            hotkey_label="[2]",
            title_size=22,
            primary=True,
        )

        # Dải chọn 6 biểu tượng vũ khí nhỏ gọn (Progressive Disclosure)
        tile_w = 96
        tile_h = 78
        tile_gap = 16
        total_w = tile_w * 6 + tile_gap * 5
        start_x = SCREEN_WIDTH // 2 - total_w // 2
        self.weapon_tiles: list[tuple[str, pygame.Rect]] = [
            (
                wkey,
                pygame.Rect(start_x + idx * (tile_w + tile_gap), 426, tile_w, tile_h),
            )
            for idx, (wkey, *_rest) in enumerate(_WEAPON_SPECS)
        ]

        # Nút trong hộp thoại Cài đặt [O]
        mx = SCREEN_WIDTH // 2 - 220
        self.btn_set_diff = NeonButton(
            pygame.Rect(mx, 242, 440, 48),
            "ĐỘ KHÓ: CHUẨN [D]",
            AMBER_NEON,
            title_size=16,
        )
        self.btn_set_fps = NeonButton(
            pygame.Rect(mx, 302, 440, 48),
            "GIỚI HẠN FPS: 60 [F5]",
            TEAL_NEON,
            title_size=16,
        )
        self.btn_set_theme = NeonButton(
            pygame.Rect(mx, 362, 440, 48),
            "GIAO DIỆN: TỐI [F4]",
            CYAN_NEON,
            title_size=16,
        )
        self.btn_set_sound = NeonButton(
            pygame.Rect(mx, 422, 440, 48),
            "ÂM THANH: BẬT [M]",
            GREEN_NEON,
            title_size=16,
        )
        self.btn_set_close = NeonButton(
            pygame.Rect(SCREEN_WIDTH // 2 - 120, 492, 240, 44),
            "HOÀN TẤT [ESC]",
            CYAN_NEON,
            title_size=15,
            primary=True,
        )

    def _start_game(self, level_mode: str) -> None:
        from algosurvivor.states.playing_state import PlayingState

        self.manager.change(
            PlayingState(
                self.manager,
                level_mode=level_mode,
                difficulty=PROFILE_STORE.difficulty,
                starter_weapon=PROFILE_STORE.starter_weapon,
            )
        )

    def _open_shop(self) -> None:
        from algosurvivor.states.shop_state import ShopState

        self.manager.change(ShopState(self.manager))

    def _cycle_difficulty(self) -> None:
        cur = PROFILE_STORE.difficulty
        idx = _DIFF_ORDER.index(cur) if cur in _DIFF_ORDER else 1
        PROFILE_STORE.set_difficulty(_DIFF_ORDER[(idx + 1) % len(_DIFF_ORDER)])

    def _cycle_starter_weapon(self) -> None:
        cur = PROFILE_STORE.starter_weapon
        idx = STARTER_WEAPON_KEYS.index(cur) if cur in STARTER_WEAPON_KEYS else 0
        PROFILE_STORE.set_starter_weapon(
            STARTER_WEAPON_KEYS[(idx + 1) % len(STARTER_WEAPON_KEYS)]
        )

    def _toggle_theme(self) -> None:
        new_pal = THEME_MANAGER.toggle()
        PROFILE_STORE.set_theme_mode(new_pal.mode)

    def handle_event(self, event: pygame.event.Event) -> None:
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_o:
                self.show_settings = not self.show_settings
            elif event.key == pygame.K_d:
                self._cycle_difficulty()
            elif event.key == pygame.K_F4:
                self._toggle_theme()
            elif event.key == pygame.K_F5:
                PROFILE_STORE.cycle_target_fps()
            elif event.key == pygame.K_m:
                PROFILE_STORE.toggle_sound_muted()
            elif event.key == pygame.K_ESCAPE:
                if self.show_settings:
                    self.show_settings = False
                else:
                    self.manager.clear()
            elif not self.show_settings:
                if event.key in (pygame.K_1, pygame.K_KP1):
                    self._start_game("THCS")
                elif event.key in (pygame.K_2, pygame.K_KP2, pygame.K_RETURN):
                    self._start_game("THPT")
                elif event.key == pygame.K_s:
                    self._open_shop()
                elif event.key == pygame.K_TAB:
                    self._cycle_starter_weapon()
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self.show_settings:
                if self.btn_set_diff.is_hovered(event.pos):
                    self._cycle_difficulty()
                elif self.btn_set_fps.is_hovered(event.pos):
                    PROFILE_STORE.cycle_target_fps()
                elif self.btn_set_theme.is_hovered(event.pos):
                    self._toggle_theme()
                elif self.btn_set_sound.is_hovered(event.pos):
                    PROFILE_STORE.toggle_sound_muted()
                elif self.btn_set_close.is_hovered(event.pos):
                    self.show_settings = False
                else:
                    modal = pygame.Rect(SCREEN_WIDTH // 2 - 260, 160, 520, 400)
                    if not modal.collidepoint(event.pos):
                        self.show_settings = False
                return

            if self.btn_thcs.is_hovered(event.pos):
                self._start_game("THCS")
            elif self.btn_thpt.is_hovered(event.pos):
                self._start_game("THPT")
            elif self.btn_shop.is_hovered(event.pos):
                self._open_shop()
            elif self.btn_settings.is_hovered(event.pos):
                self.show_settings = True
            else:
                for wkey, rect in self.weapon_tiles:
                    if rect.collidepoint(event.pos):
                        PROFILE_STORE.set_starter_weapon(wkey)
                        break

    def update(self, dt: float) -> None:
        self._time += dt
        self._stars = [
            (x, (y + spd * dt) % SCREEN_HEIGHT, spd, col)
            for x, y, spd, col in self._stars
        ]

    def _render_settings_modal(
        self, surface: pygame.Surface, mouse_pos: tuple[int, int]
    ) -> None:
        th = get_theme()
        dim = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
        dim.fill(th.overlay_dim)
        surface.blit(dim, (0, 0))

        modal = pygame.Rect(SCREEN_WIDTH // 2 - 260, 160, 520, 400)
        draw_rounded_panel(
            surface, modal, th.panel_bg, th.cyan, border_width=2, radius=18, alpha=250
        )
        hdr = self.fonts.render_text("CÀI ĐẶT TRÒ CHƠI", 24, th.text, bold=True)
        surface.blit(hdr, (modal.centerx - hdr.get_width() // 2, modal.top + 22))
        sub = self.fonts.render_text(
            "Mọi thiết lập được lưu tự động cho các ván chơi tiếp theo", 13, th.muted
        )
        surface.blit(sub, (modal.centerx - sub.get_width() // 2, modal.top + 56))

        diff_key = PROFILE_STORE.difficulty
        diff_lbl = str(DIFFICULTY_PRESETS[diff_key]["label"])
        fps_lbl = format_fps_label(PROFILE_STORE.target_fps)
        self.btn_set_diff.title = f"ĐỘ KHÓ: {diff_lbl} [D]"
        self.btn_set_diff.accent_color = (
            GREEN_NEON
            if diff_key == "easy"
            else (RED_NEON if diff_key == "hard" else AMBER_NEON)
        )
        self.btn_set_fps.title = f"GIỚI HẠN KHUNG HÌNH: {fps_lbl} FPS [F5]"
        self.btn_set_theme.title = f"GIAO DIỆN: {th.display_name} [F4]"
        self.btn_set_sound.title = (
            "ÂM THANH: ĐANG TẮT [M]"
            if PROFILE_STORE.sound_muted
            else "ÂM THANH: ĐANG BẬT [M]"
        )

        self.btn_set_diff.render(surface, self.fonts, mouse_pos)
        self.btn_set_fps.render(surface, self.fonts, mouse_pos)
        self.btn_set_theme.render(surface, self.fonts, mouse_pos)
        self.btn_set_sound.render(surface, self.fonts, mouse_pos)
        self.btn_set_close.render(surface, self.fonts, mouse_pos)

    def render(self, surface: pygame.Surface) -> None:
        th = get_theme()
        tile_name = (
            "bg_circuit_tile_light" if th.mode == "light" else "bg_circuit_tile_dark"
        )
        tile = SPRITE_BANK.get(tile_name, alpha=False)
        if tile is not None:
            t_step = tile.get_width()
            oy = int((self._time * 18) % t_step) - t_step
            blits = [
                (tile, (tx, ty))
                for tx in range(0, SCREEN_WIDTH, t_step)
                for ty in range(oy, SCREEN_HEIGHT, t_step)
            ]
            surface.blits(blits, doreturn=False)
        else:
            surface.fill(th.bg)
            offset = int((self._time * 20) % 64)
            for x in range(0, SCREEN_WIDTH + 64, 64):
                pygame.draw.line(surface, th.grid, (x, 0), (x, SCREEN_HEIGHT), 1)
            for y in range(-64 + offset, SCREEN_HEIGHT + 64, 64):
                pygame.draw.line(surface, th.grid, (0, y), (SCREEN_WIDTH, y), 1)

        for x, y, _, color in self._stars:
            pygame.draw.circle(surface, adapt_color(color), (int(x), int(y)), 2)

        render_arena_vignette(surface)

        # Cụm 1: Dải định danh tinh giản ở 2 góc trên
        brand = self.fonts.render_text(
            "CHUYÊN ĐỀ 33  ·  NHÓM 6 - ĐHSP HÀ NỘI",
            12,
            th.muted,
            bold=True,
            mono=True,
        )
        surface.blit(brand, (28, 34))

        bal_rect = pygame.Rect(822, 22, 128, 40)
        draw_rounded_panel(
            surface,
            bal_rect,
            th.panel_bg,
            th.gold,
            border_width=1,
            radius=10,
            alpha=232,
        )
        bal_txt = self.fonts.render_text(
            f"BIT: {PROFILE_STORE.databits:,}", 13, th.gold, bold=True, mono=True
        )
        blit_centered(surface, bal_txt, bal_rect)

        mouse_pos = pygame.mouse.get_pos()
        self.btn_shop.render(surface, self.fonts, mouse_pos)
        self.btn_settings.render(
            surface, self.fonts, mouse_pos, selected=self.show_settings
        )

        # Cụm 2: Quầng sáng trung tâm tinh tế + Skin & Tiêu đề ALGOSURVIVOR
        SPRITE_BANK.blit_glow(surface, SCREEN_WIDTH // 2, 138, 320, CYAN_NEON, alpha=42)
        title_surf = self.fonts.render_text("ALGOSURVIVOR", 58, th.text, bold=True)
        title_x = SCREEN_WIDTH // 2 - title_surf.get_width() // 2 + 28
        draw_player_skin(
            surface,
            title_x - 48,
            138,
            24.0,
            PROFILE_STORE.equipped_skin,
            self._time * 3.0,
            theme=th,
        )
        surface.blit(title_surf, (title_x, 102))

        diff_lbl = str(DIFFICULTY_PRESETS[PROFILE_STORE.difficulty]["label"])
        fps_lbl = format_fps_label(PROFILE_STORE.target_fps)
        skin_name = get_skin_spec(PROFILE_STORE.equipped_skin).name
        sub_surf = self.fonts.render_text(
            f"Độ khó: {diff_lbl}   ·   {fps_lbl} FPS   ·   Hình dạng: {skin_name}",
            14,
            th.muted,
            bold=True,
        )
        sub_pill = pygame.Rect(
            SCREEN_WIDTH // 2 - sub_surf.get_width() // 2 - 20,
            182,
            sub_surf.get_width() + 40,
            28,
        )
        draw_rounded_panel(
            surface,
            sub_pill,
            th.panel_bg,
            th.panel_border_soft,
            border_width=1,
            radius=14,
            alpha=204,
        )
        blit_centered(surface, sub_surf, sub_pill)

        # Cụm 3: Hai nút hành động chính nổi bật nhất màn hình
        self.btn_thcs.render(surface, self.fonts, mouse_pos)
        self.btn_thpt.render(surface, self.fonts, mouse_pos)

        # Cụm 4: Dải chọn 6 biểu tượng vũ khí nhỏ gọn + 1 dòng mô tả vũ khí đang chọn
        sec_lbl = self.fonts.render_text(
            "VŨ KHÍ KHỞI ĐẦU  [TAB]", 13, th.muted, bold=True, mono=True
        )
        surface.blit(sec_lbl, (SCREEN_WIDTH // 2 - sec_lbl.get_width() // 2, 396))

        starter_key = PROFILE_STORE.starter_weapon
        for (wkey, short_name, _full, _desc, wcol), (_, rect) in zip(
            _WEAPON_SPECS, self.weapon_tiles, strict=True
        ):
            is_sel = wkey == starter_key
            is_hov = (not self.show_settings) and rect.collidepoint(mouse_pos)
            ac = adapt_color(wcol)
            draw_rounded_panel(
                surface,
                rect,
                bg_color=th.card_hover if (is_sel or is_hov) else th.card_bg,
                border_color=ac if (is_sel or is_hov) else th.panel_border_soft,
                border_width=2 if is_sel else 1,
                radius=12,
                alpha=238,
            )
            if is_sel:
                pygame.draw.rect(
                    surface,
                    ac,
                    pygame.Rect(rect.left + 16, rect.top + 2, rect.width - 32, 3),
                    border_radius=2,
                )
            draw_weapon_icon(
                surface,
                wkey,
                rect.centerx,
                rect.top + 31,
                size=32,
                color=wcol,
                dimmed=not (is_sel or is_hov),
            )
            lbl = self.fonts.render_text(
                short_name, 13, ac if is_sel else th.text, bold=is_sel
            )
            lbl_band = pygame.Rect(rect.left, rect.bottom - 26, rect.width, 20)
            blit_centered(surface, lbl, lbl_band)

        _, _, full_name, sel_desc, sel_col = _WEAPON_SPEC_MAP[starter_key]
        desc_surf = self.fonts.render_text(
            f"{full_name}  -  {sel_desc}", 15, adapt_color(sel_col), bold=True
        )
        surface.blit(desc_surf, (SCREEN_WIDTH // 2 - desc_surf.get_width() // 2, 526))

        # Cụm 5: Dòng phím tắt tối giản không đóng hộp sát đáy
        hint = self.fonts.render_text(
            "[1] THCS   ·   [2] THPT   ·   [TAB] Đổi vũ khí   ·   "
            "[S] Cửa hàng   ·   [O] Cài đặt   ·   [F4] Sáng/Tối   ·   [F5] FPS",
            12,
            th.muted,
            mono=True,
        )
        surface.blit(hint, (SCREEN_WIDTH // 2 - hint.get_width() // 2, 668))

        if self.show_settings:
            self._render_settings_modal(surface, mouse_pos)

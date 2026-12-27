"""Màn hình tạm dừng PauseState: điều chỉnh cài đặt và theo dõi 3 công thức kết hợp."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pygame

from algosurvivor.config import (
    AMBER_NEON,
    CYAN_NEON,
    GREEN_NEON,
    MAX_WEAPON_LEVEL,
    PURPLE_NEON,
    RED_NEON,
    SCREEN_HEIGHT,
    SCREEN_WIDTH,
    TEAL_NEON,
)
from algosurvivor.core.state_machine import GameState, StateManager
from algosurvivor.entities.weapon import EVOLUTION_RECIPES
from algosurvivor.systems.profile import PROFILE_STORE, format_fps_label
from algosurvivor.ui.theme import THEME_MANAGER, adapt_color, get_theme
from algosurvivor.ui.widgets import FontCache, NeonButton, draw_rounded_panel

if TYPE_CHECKING:
    from algosurvivor.states.playing_state import PlayingState

_SHORT_WEAPON_NAMES = {
    "binary_pulse": "Binary",
    "stack_shield": "Stack",
    "queue_turret": "Queue",
    "bfs_shockwave": "BFS",
    "recursion_boomerang": "Recursion",
    "hash_lightning": "Hash",
}


class PauseState(GameState):
    """Lớp phủ tạm dừng kèm bảng tiến độ 3 công thức Tiến hóa vũ khí."""

    is_overlay: bool = True

    def __init__(self, manager: StateManager, playing_state: PlayingState) -> None:
        super().__init__(manager)
        self.playing_state = playing_state
        self.fonts = FontCache()

        bw = 390
        bh = 44
        bx = 228
        self.btn_resume = NeonButton(
            pygame.Rect(bx, 234, bw, bh),
            "TIẾP TỤC TRÒ CHƠI [P / ESC]",
            GREEN_NEON,
            title_size=16,
            primary=True,
        )
        self.btn_fps = NeonButton(
            pygame.Rect(bx, 286, bw, bh),
            "GIỚI HẠN FPS: 60 FPS [F5]",
            TEAL_NEON,
            title_size=15,
        )
        self.btn_theme = NeonButton(
            pygame.Rect(bx, 338, bw, bh),
            "ĐỔI GIAO DIỆN SÁNG/TỐI [F4]",
            CYAN_NEON,
            title_size=15,
        )
        self.btn_sound = NeonButton(
            pygame.Rect(bx, 390, bw, bh),
            "ÂM THANH: BẬT [M]",
            PURPLE_NEON,
            title_size=15,
        )
        self.btn_restart = NeonButton(
            pygame.Rect(bx, 442, bw, bh),
            "CHƠI LẠI TỪ ĐẦU [R]",
            AMBER_NEON,
            title_size=15,
        )
        self.btn_menu = NeonButton(
            pygame.Rect(bx, 494, bw, bh),
            "LƯU ĐIỂM & VỀ MENU [Q]",
            RED_NEON,
            title_size=15,
        )

    def _toggle_theme(self) -> None:
        new_pal = THEME_MANAGER.toggle()
        PROFILE_STORE.set_theme_mode(new_pal.mode)

    def _restart(self) -> None:
        from algosurvivor.states.playing_state import PlayingState

        self.playing_state.sync_profile_rewards()
        self.manager.change(
            PlayingState(
                self.manager,
                level_mode=self.playing_state.level_mode,
                difficulty=self.playing_state.difficulty,
                starter_weapon=self.playing_state.starter_weapon,
            )
        )

    def _to_menu(self) -> None:
        from algosurvivor.states.menu_state import MenuState

        self.playing_state.sync_profile_rewards()
        self.manager.change(MenuState(self.manager))

    def handle_event(self, event: pygame.event.Event) -> None:
        if event.type == pygame.KEYDOWN:
            if event.key in (pygame.K_p, pygame.K_ESCAPE):
                self.manager.pop()
            elif event.key == pygame.K_F4:
                self._toggle_theme()
            elif event.key == pygame.K_F5:
                PROFILE_STORE.cycle_target_fps()
            elif event.key == pygame.K_m:
                PROFILE_STORE.toggle_sound_muted()
            elif event.key == pygame.K_r:
                self._restart()
            elif event.key == pygame.K_q:
                self._to_menu()
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self.btn_resume.is_hovered(event.pos):
                self.manager.pop()
            elif self.btn_fps.is_hovered(event.pos):
                PROFILE_STORE.cycle_target_fps()
            elif self.btn_theme.is_hovered(event.pos):
                self._toggle_theme()
            elif self.btn_sound.is_hovered(event.pos):
                PROFILE_STORE.toggle_sound_muted()
            elif self.btn_restart.is_hovered(event.pos):
                self._restart()
            elif self.btn_menu.is_hovered(event.pos):
                self._to_menu()

    def update(self, dt: float) -> None:
        """Đóng băng logic chơi khi tạm dừng."""

    def render(self, surface: pygame.Surface) -> None:
        th = get_theme()
        dim = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
        dim.fill(th.overlay_dim)
        surface.blit(dim, (0, 0))

        box = pygame.Rect(194, 128, 892, 444)
        draw_rounded_panel(
            surface, box, th.panel_bg, th.cyan, border_width=3, radius=18, alpha=248
        )

        title = self.fonts.get(30, bold=True).render(
            "TẠM DỪNG TRÒ CHƠI", True, th.text
        )
        surface.blit(title, (box.centerx - title.get_width() // 2, box.top + 22))

        ps = self.playing_state
        p = ps.player
        sub_str = (
            f"Cấp {ps.level_mode}  •  LV {p.level}  •  Điểm: {p.score:,}  •  "
            f"Diệt: {p.kills} Bug  •  +{p.databits_earned} BIT"
        )
        sub = self.fonts.get(15).render(sub_str, True, th.muted)
        surface.blit(sub, (box.centerx - sub.get_width() // 2, box.top + 68))

        fps_lbl = format_fps_label(PROFILE_STORE.target_fps)
        self.btn_fps.title = f"GIỚI HẠN FPS: {fps_lbl} FPS [F5]"
        self.btn_theme.title = f"GIAO DIỆN: {th.display_name} [F4]"
        self.btn_sound.title = (
            "ÂM THANH: ĐANG TẮT [M]"
            if PROFILE_STORE.sound_muted
            else "ÂM THANH: ĐANG BẬT [M]"
        )

        mouse_pos = pygame.mouse.get_pos()
        self.btn_resume.render(surface, self.fonts, mouse_pos)
        self.btn_fps.render(surface, self.fonts, mouse_pos)
        self.btn_theme.render(surface, self.fonts, mouse_pos)
        self.btn_sound.render(surface, self.fonts, mouse_pos)
        self.btn_restart.render(surface, self.fonts, mouse_pos)
        self.btn_menu.render(surface, self.fonts, mouse_pos)

        # Cột phải: Bảng tiến độ 3 Công thức Tiến hóa vũ khí (kỷ luật màu 60-30-10)
        evo_panel = pygame.Rect(646, 234, 408, 304)
        draw_rounded_panel(
            surface,
            evo_panel,
            th.panel_alt,
            th.panel_border_soft,
            border_width=1,
            radius=14,
        )
        surface.blit(
            self.fonts.render_text(
                "TIẾN ĐỘ 3 CÔNG THỨC KẾT HỢP (ĐẠT CẤP 5)", 14, th.gold, bold=True
            ),
            (evo_panel.left + 16, evo_panel.top + 14),
        )
        lvls = ps.weapon_levels
        ry = evo_panel.top + 50
        for recipe in EVOLUTION_RECIPES:
            la = lvls.get(recipe.weapon_a, 0)
            lb = lvls.get(recipe.weapon_b, 0)
            is_evo = recipe.evo_id in ps.unlocked_evolutions
            is_ready = la >= MAX_WEAPON_LEVEL and lb >= MAX_WEAPON_LEVEL and not is_evo
            rc = adapt_color(recipe.color)
            item_box = pygame.Rect(evo_panel.left + 14, ry, evo_panel.width - 28, 72)
            draw_rounded_panel(
                surface,
                item_box,
                th.card_bg,
                th.green if is_evo else (th.gold if is_ready else th.panel_border_soft),
                border_width=2 if (is_evo or is_ready) else 1,
                radius=10,
            )
            surface.blit(
                self.fonts.get(16, bold=True).render(recipe.title, True, rc),
                (item_box.left + 12, item_box.top + 8),
            )
            if is_evo:
                st_txt, st_col = "ĐÃ MỞ!", th.green
            elif is_ready:
                st_txt, st_col = "SẴN SÀNG!", th.gold
            else:
                st_txt, st_col = "ĐANG NÂNG", th.muted
            st_s = self.fonts.render_text(st_txt, 12, st_col, bold=True, mono=True)
            surface.blit(
                st_s, (item_box.right - st_s.get_width() - 12, item_box.top + 10)
            )

            na = _SHORT_WEAPON_NAMES[recipe.weapon_a]
            nb = _SHORT_WEAPON_NAMES[recipe.weapon_b]
            prog = (
                f"{na} Lv.{la}/{MAX_WEAPON_LEVEL}  +  {nb} Lv.{lb}/{MAX_WEAPON_LEVEL}"
            )
            surface.blit(
                self.fonts.get(13, mono=True).render(prog, True, th.text),
                (item_box.left + 12, item_box.top + 40),
            )
            ry += 80

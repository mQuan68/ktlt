"""Màn hình tổng kết ResultState: điểm thưởng, thống kê theo chủ đề và Vô tận."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pygame

from algosurvivor.config import (
    CYAN_NEON,
    GOLD_NEON,
    GREEN_NEON,
    SCREEN_HEIGHT,
    SCREEN_WIDTH,
)
from algosurvivor.core.state_machine import GameState, StateManager
from algosurvivor.entities.weapon import EVOLUTION_MAP
from algosurvivor.systems.profile import PROFILE_STORE
from algosurvivor.ui.hud import render_arena_vignette
from algosurvivor.ui.sprite_bank import SPRITE_BANK
from algosurvivor.ui.theme import get_theme
from algosurvivor.ui.widgets import (
    FontCache,
    NeonButton,
    blit_centered,
    draw_rounded_panel,
)

if TYPE_CHECKING:
    from algosurvivor.states.playing_state import PlayingState


class ResultState(GameState):
    """Hiển thị kết quả sinh tồn, thống kê năng lực chủ đề Tin học và Chế độ Vô tận."""

    def __init__(
        self,
        manager: StateManager,
        playing_state: PlayingState,
        victory: bool,
    ) -> None:
        super().__init__(manager)
        self.playing_state = playing_state
        self.victory = victory
        self.can_endless = victory and not playing_state.spawner.endless_mode
        self.fonts = FontCache()

        y = 562
        bh = 52
        bw = 256
        gap = 18
        total_w = bw * 3 + gap * 2
        sx = SCREEN_WIDTH // 2 - total_w // 2
        if self.can_endless:
            self.btn_endless: NeonButton | None = NeonButton(
                pygame.Rect(sx, y, bw, bh),
                "CHƠI TIẾP VÔ TẬN [E]",
                GOLD_NEON,
                title_size=17,
                primary=True,
            )
            self.btn_retry = NeonButton(
                pygame.Rect(sx + bw + gap, y, bw, bh),
                "CHƠI LẠI [ENTER]",
                GREEN_NEON,
                title_size=16,
            )
            self.btn_menu = NeonButton(
                pygame.Rect(sx + (bw + gap) * 2, y, bw, bh),
                "VỀ MENU [ESC]",
                CYAN_NEON,
                title_size=16,
            )
        else:
            self.btn_endless = None
            self.btn_retry = NeonButton(
                pygame.Rect(sx, y, bw, bh),
                "CHƠI LẠI [ENTER]",
                GREEN_NEON,
                title_size=17,
                primary=True,
            )
            self.btn_shop = NeonButton(
                pygame.Rect(sx + bw + gap, y, bw, bh),
                "MỞ CỬA HÀNG [S]",
                GOLD_NEON,
                title_size=16,
            )
            self.btn_menu = NeonButton(
                pygame.Rect(sx + (bw + gap) * 2, y, bw, bh),
                "VỀ MENU [ESC]",
                CYAN_NEON,
                title_size=16,
            )

    def _continue_endless(self) -> None:
        self.playing_state.enter_endless_mode()
        self.manager.change(self.playing_state)

    def _retry(self) -> None:
        from algosurvivor.states.playing_state import PlayingState

        self.manager.change(
            PlayingState(
                self.manager,
                level_mode=self.playing_state.level_mode,
                difficulty=self.playing_state.difficulty,
                starter_weapon=self.playing_state.starter_weapon,
            )
        )

    def _open_shop(self) -> None:
        from algosurvivor.states.shop_state import ShopState

        self.manager.change(ShopState(self.manager))

    def _to_menu(self) -> None:
        from algosurvivor.states.menu_state import MenuState

        self.manager.change(MenuState(self.manager))

    def handle_event(self, event: pygame.event.Event) -> None:
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_e and self.can_endless:
                self._continue_endless()
            elif event.key in (pygame.K_RETURN, pygame.K_r):
                self._retry()
            elif event.key == pygame.K_s:
                self._open_shop()
            elif event.key == pygame.K_ESCAPE:
                self._to_menu()
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self.btn_endless is not None and self.btn_endless.is_hovered(event.pos):
                self._continue_endless()
            elif self.btn_retry.is_hovered(event.pos):
                self._retry()
            elif (
                self.btn_endless is None
                and hasattr(self, "btn_shop")
                and self.btn_shop.is_hovered(event.pos)
            ):
                self._open_shop()
            elif self.btn_menu.is_hovered(event.pos):
                self._to_menu()

    def update(self, dt: float) -> None:
        """Màn hình kết quả tĩnh."""

    def render(self, surface: pygame.Surface) -> None:
        th = get_theme()
        tile_name = (
            "bg_circuit_tile_light" if th.mode == "light" else "bg_circuit_tile_dark"
        )
        tile = SPRITE_BANK.get(tile_name, alpha=False)
        if tile is not None:
            t_step = tile.get_width()
            blits = [
                (tile, (tx, ty))
                for tx in range(0, SCREEN_WIDTH, t_step)
                for ty in range(0, SCREEN_HEIGHT, t_step)
            ]
            surface.blits(blits, doreturn=False)
        else:
            surface.fill(th.bg)
        render_arena_vignette(surface)

        accent = th.green if self.victory else th.red
        card = pygame.Rect(SCREEN_WIDTH // 2 - 446, 62, 892, 586)
        draw_rounded_panel(
            surface, card, th.panel_bg, accent, border_width=3, radius=20, alpha=248
        )

        title_text = (
            "HOÀN THÀNH MÀN CHƠI!"
            if self.victory
            else "KẾT THÚC LƯỢT CHƠI"
        )
        title_surf = self.fonts.get(34, bold=True).render(title_text, True, accent)
        surface.blit(
            title_surf, (card.centerx - title_surf.get_width() // 2, card.top + 22)
        )

        ps = self.playing_state
        p = ps.player
        mins, secs = divmod(int(ps.spawner.elapsed), 60)
        acc = (
            (p.correct_answers / p.total_answers * 100.0)
            if p.total_answers > 0
            else 0.0
        )

        mode_tag = (
            "CHẾ ĐỘ VÔ TẬN" if ps.spawner.endless_mode else f"TIN HỌC {ps.level_mode}"
        )
        sub_str = (
            f"{mode_tag}  •  Thời gian: {mins:02d}:{secs:02d}  •  "
            f"Ví hiện có: {PROFILE_STORE.databits:,} DataBit"
        )
        sub = self.fonts.get(15).render(sub_str, True, th.muted)
        surface.blit(sub, (card.centerx - sub.get_width() // 2, card.top + 68))

        # Lưới 4 chỉ số tổng kết
        metrics = [
            ("TỔNG ĐIỂM", f"{p.score:,}", th.cyan),
            ("KẺ ĐỊCH ĐÃ HẠ", f"{p.kills}", th.red),
            ("ĐIỂM THƯỞNG BIT", f"+{p.databits_earned}", th.gold),
            (
                "CÂU HỎI ĐÚNG",
                f"{p.correct_answers}/{p.total_answers} ({acc:.0f}%)",
                th.green,
            ),
        ]
        mw = 196
        mh = 88
        gap = 14
        start_x = card.centerx - (mw * 4 + gap * 3) // 2
        for idx, (mlbl, mval, mcol) in enumerate(metrics):
            mrect = pygame.Rect(start_x + idx * (mw + gap), card.top + 106, mw, mh)
            draw_rounded_panel(
                surface, mrect, th.panel_alt, mcol, border_width=2, radius=12
            )
            l_surf = self.fonts.render_text(mlbl, 12, th.muted, bold=True)
            v_surf = self.fonts.render_text(mval, 21, mcol, bold=True, mono=True)
            blit_centered(
                surface,
                l_surf,
                pygame.Rect(mrect.left, mrect.top + 8, mrect.width, 24),
            )
            blit_centered(
                surface,
                v_surf,
                pygame.Rect(mrect.left, mrect.top + 36, mrect.width, 42),
            )

        # Tổng kết vũ khí, Tiến hóa và thông số kỹ thuật
        summary_box = pygame.Rect(card.left + 32, card.top + 210, card.width - 64, 152)
        draw_rounded_panel(
            surface,
            summary_box,
            th.panel_alt,
            th.panel_border_soft,
            border_width=1,
            radius=12,
        )
        evo_names = [EVOLUTION_MAP[eid].title for eid in sorted(ps.unlocked_evolutions)]
        evo_line = (
            "Vũ khí kết hợp: " + ", ".join(evo_names)
            if evo_names
            else "Vũ khí kết hợp: Chưa mở (cần đạt cặp vũ khí cấp 5)"
        )
        rows = [
            (
                f"Vũ khí: Bin Lv.{ps.binary_weapon.level} | "
                f"Stk Lv.{ps.stack_weapon.level} | "
                f"Que Lv.{ps.queue_weapon.level} | BFS Lv.{ps.bfs_weapon.level} | "
                f"Rec Lv.{ps.recursion_weapon.level} | Hash Lv.{ps.hash_weapon.level}",
                th.text,
            ),
            (evo_line, th.gold),
            (
                f"Va chạm: {ps.collision_stats.strategy_name} "
                f"({ps.collision_stats.elapsed_ms:.3f} ms)  |  "
                f"Pool tái dùng: Đạn {ps.projectile_pool.reuse_count}, "
                f"Hạt {ps.particle_pool.reuse_count}",
                th.cyan,
            ),
        ]
        band_h = summary_box.height // 3
        for idx, (text, col) in enumerate(rows):
            txt_surf = self.fonts.render_text(text, 13, col, mono=True)
            row_band = pygame.Rect(
                summary_box.left,
                summary_box.top + idx * band_h,
                summary_box.width,
                band_h,
            )
            blit_centered(surface, txt_surf, row_band)

        # Bảng thống kê kết quả học tập theo từng chủ đề Tin học
        topic_box = pygame.Rect(card.left + 32, card.top + 378, card.width - 64, 102)
        draw_rounded_panel(
            surface,
            topic_box,
            th.panel_alt,
            th.panel_border_soft,
            border_width=1,
            radius=12,
        )
        t_hdr = self.fonts.get(13, bold=True).render(
            "KẾT QUẢ TRẢ LỜI CÂU HỎI TIN HỌC THEO CHỦ ĐỀ",
            True,
            th.green,
        )
        surface.blit(
            t_hdr, (topic_box.centerx - t_hdr.get_width() // 2, topic_box.top + 10)
        )
        if p.topic_stats:
            items = list(p.topic_stats.items())[:6]
            cols = min(3, len(items))
            col_w = (topic_box.width - 36) // max(1, cols)
            for idx, (topic_name, (ok_cnt, tot_cnt)) in enumerate(items):
                c_i = idx % 3
                r_i = idx // 3
                tx = topic_box.left + 20 + c_i * col_w
                ty = topic_box.top + 38 + r_i * 28
                pct = ok_cnt / max(1, tot_cnt) * 100.0
                tcol = (
                    th.green if pct >= 70.0 else (th.amber if pct >= 40.0 else th.red)
                )
                ts = self.fonts.get(13, mono=True).render(
                    f"{topic_name}: {ok_cnt}/{tot_cnt} ({pct:.0f}%)", True, tcol
                )
                surface.blit(ts, (tx, ty))
        else:
            empty_s = self.fonts.get(13).render(
                "Chưa có câu hỏi Tin học nào được trả lời trong lượt chơi này.",
                True,
                th.muted,
            )
            surface.blit(
                empty_s,
                (topic_box.centerx - empty_s.get_width() // 2, topic_box.top + 48),
            )

        mouse_pos = pygame.mouse.get_pos()
        if self.btn_endless is not None:
            self.btn_endless.render(surface, self.fonts, mouse_pos)
        else:
            self.btn_shop.render(surface, self.fonts, mouse_pos)
        self.btn_retry.render(surface, self.fonts, mouse_pos)
        self.btn_menu.render(surface, self.fonts, mouse_pos)

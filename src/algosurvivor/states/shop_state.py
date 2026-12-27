"""Trạng thái Cửa hàng (ShopState) gồm 2 tab: Kho 5 Skin và 4 Nâng cấp lõi vĩnh viễn."""

from __future__ import annotations

import pygame

from algosurvivor.config import (
    AMBER_NEON,
    CYAN_NEON,
    GOLD_NEON,
    GREEN_NEON,
    PURPLE_NEON,
    RED_NEON,
    SCREEN_HEIGHT,
    SCREEN_WIDTH,
)
from algosurvivor.core.state_machine import GameState, StateManager
from algosurvivor.systems.profile import (
    MAX_META_LEVEL,
    META_UPGRADES,
    PROFILE_STORE,
    SKIN_CATALOG,
    MetaUpgradeSpec,
    SkinSpec,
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
    draw_wrapped_text,
)


class ShopState(GameState):
    """Màn hình Cửa hàng 2 tab: mua/trang bị 5 Skin và 4 Nâng cấp lõi vĩnh viễn."""

    def __init__(self, manager: StateManager) -> None:
        super().__init__(manager)
        self.fonts = FontCache()
        self._time: float = 0.0
        self.active_tab: str = "skins"  # "skins" | "upgrades"
        self.selected_skin_idx: int = 0
        self.selected_meta_idx: int = 0
        for idx, spec in enumerate(SKIN_CATALOG):
            if spec.skin_id == PROFILE_STORE.equipped_skin:
                self.selected_skin_idx = idx
                break

        self.feedback_msg: str = ""
        self.feedback_color: tuple[int, int, int] = GREEN_NEON
        self.feedback_timer: float = 0.0

        self.btn_tab_skins = NeonButton(
            pygame.Rect(528, 86, 340, 42),
            "HÌNH DẠNG NHÂN VẬT (5) [TAB]",
            CYAN_NEON,
            title_size=15,
        )
        self.btn_tab_meta = NeonButton(
            pygame.Rect(884, 86, 340, 42),
            "NÂNG CẤP CHỈ SỐ (4) [TAB]",
            PURPLE_NEON,
            title_size=15,
        )

        self.skin_rects: list[pygame.Rect] = [
            pygame.Rect(528, 142 + idx * 92, 696, 80)
            for idx in range(len(SKIN_CATALOG))
        ]
        self.meta_rects: list[pygame.Rect] = [
            pygame.Rect(528, 142 + idx * 114, 696, 102)
            for idx in range(len(META_UPGRADES))
        ]

        self.btn_action = NeonButton(
            pygame.Rect(56, 560, 428, 60),
            "CHỌN HÌNH DẠNG [ENTER]",
            GREEN_NEON,
            title_size=19,
            primary=True,
        )
        self.btn_theme = NeonButton(
            pygame.Rect(910, 22, 178, 44), "SÁNG/TỐI [F4]", CYAN_NEON, title_size=15
        )
        self.btn_back = NeonButton(
            pygame.Rect(1100, 22, 124, 44), "QUAY LẠI", AMBER_NEON, title_size=15
        )

    @property
    def selected_skin(self) -> SkinSpec:
        return SKIN_CATALOG[self.selected_skin_idx]

    @property
    def selected_meta(self) -> MetaUpgradeSpec:
        return META_UPGRADES[self.selected_meta_idx]

    def _activate_selected(self) -> None:
        if self.active_tab == "skins":
            spec = self.selected_skin
            if PROFILE_STORE.is_unlocked(spec.skin_id):
                PROFILE_STORE.equip_skin(spec.skin_id)
                self.feedback_msg = f"Đã trang bị giao diện {spec.name}."
                self.feedback_color = GREEN_NEON
            elif PROFILE_STORE.buy_skin(spec.skin_id):
                self.feedback_msg = f"Mở khóa và trang bị thành công {spec.name}!"
                self.feedback_color = GOLD_NEON
            else:
                missing = spec.price - PROFILE_STORE.databits
                self.feedback_msg = f"Chưa đủ DataBit: cần thêm {missing} DataBit."
                self.feedback_color = RED_NEON
        else:
            mspec = self.selected_meta
            cost = PROFILE_STORE.get_meta_cost(mspec.upgrade_id)
            if cost is None:
                self.feedback_msg = f"{mspec.name} đã đạt cấp tối đa {MAX_META_LEVEL}!"
                self.feedback_color = GREEN_NEON
            elif PROFILE_STORE.buy_meta_upgrade(mspec.upgrade_id):
                new_lv = PROFILE_STORE.get_meta_level(mspec.upgrade_id)
                self.feedback_msg = (
                    f"Nâng cấp thành công {mspec.name} lên cấp {new_lv}!"
                )
                self.feedback_color = GOLD_NEON
            else:
                missing = cost - PROFILE_STORE.databits
                self.feedback_msg = f"Chưa đủ DataBit: cần thêm {missing} DataBit."
                self.feedback_color = RED_NEON
        self.feedback_timer = 2.6

    def _toggle_theme(self) -> None:
        new_palette = THEME_MANAGER.toggle()
        PROFILE_STORE.set_theme_mode(new_palette.mode)

    def _go_back(self) -> None:
        from algosurvivor.states.menu_state import MenuState

        self.manager.change(MenuState(self.manager))

    def handle_event(self, event: pygame.event.Event) -> None:
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                self._go_back()
            elif event.key == pygame.K_F4:
                self._toggle_theme()
            elif event.key == pygame.K_TAB:
                self.active_tab = "upgrades" if self.active_tab == "skins" else "skins"
            elif event.key in (pygame.K_UP, pygame.K_w):
                if self.active_tab == "skins":
                    self.selected_skin_idx = (self.selected_skin_idx - 1) % len(
                        SKIN_CATALOG
                    )
                else:
                    self.selected_meta_idx = (self.selected_meta_idx - 1) % len(
                        META_UPGRADES
                    )
            elif event.key in (pygame.K_DOWN, pygame.K_s):
                if self.active_tab == "skins":
                    self.selected_skin_idx = (self.selected_skin_idx + 1) % len(
                        SKIN_CATALOG
                    )
                else:
                    self.selected_meta_idx = (self.selected_meta_idx + 1) % len(
                        META_UPGRADES
                    )
            elif event.key in (pygame.K_RETURN, pygame.K_SPACE):
                self._activate_selected()
            elif pygame.K_1 <= event.key <= pygame.K_5:
                idx = event.key - pygame.K_1
                if self.active_tab == "skins" and idx < len(SKIN_CATALOG):
                    self.selected_skin_idx = idx
                elif self.active_tab == "upgrades" and idx < len(META_UPGRADES):
                    self.selected_meta_idx = idx
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self.btn_back.is_hovered(event.pos):
                self._go_back()
            elif self.btn_theme.is_hovered(event.pos):
                self._toggle_theme()
            elif self.btn_tab_skins.is_hovered(event.pos):
                self.active_tab = "skins"
            elif self.btn_tab_meta.is_hovered(event.pos):
                self.active_tab = "upgrades"
            elif self.btn_action.is_hovered(event.pos):
                self._activate_selected()
            elif self.active_tab == "skins":
                for idx, rect in enumerate(self.skin_rects):
                    if rect.collidepoint(event.pos):
                        self.selected_skin_idx = idx
                        break
            else:
                for idx, rect in enumerate(self.meta_rects):
                    if rect.collidepoint(event.pos):
                        self.selected_meta_idx = idx
                        break

    def update(self, dt: float) -> None:
        self._time += dt
        if self.feedback_timer > 0.0:
            self.feedback_timer = max(0.0, self.feedback_timer - dt)

    def render(self, surface: pygame.Surface) -> None:
        th = get_theme()
        tile_name = (
            "bg_circuit_tile_light" if th.mode == "light" else "bg_circuit_tile_dark"
        )
        tile = SPRITE_BANK.get(tile_name, alpha=False)
        if tile is not None:
            t_step = tile.get_width()
            oy = int((self._time * 16) % t_step) - t_step
            blits = [
                (tile, (tx, ty))
                for tx in range(0, SCREEN_WIDTH, t_step)
                for ty in range(oy, SCREEN_HEIGHT, t_step)
            ]
            surface.blits(blits, doreturn=False)
        else:
            surface.fill(th.bg)
        render_arena_vignette(surface)

        surface.blit(
            self.fonts.render_text(
                "CỬA HÀNG TRANG PHỤC & NÂNG CẤP", 28, th.text, bold=True
            ),
            (56, 20),
        )
        surface.blit(
            self.fonts.render_text(
                "Dùng điểm thưởng BIT tích lũy từ các lượt chơi "
                "và trả lời câu hỏi để mở khóa.",
                14,
                th.muted,
            ),
            (56, 54),
        )

        bal_rect = pygame.Rect(654, 22, 240, 44)
        draw_rounded_panel(
            surface, bal_rect, th.panel_bg, th.gold, border_width=2, radius=12
        )
        bal_txt = self.fonts.render_text(
            f"DATABIT: {PROFILE_STORE.databits:,}", 17, th.gold, bold=True, mono=True
        )
        blit_centered(surface, bal_txt, bal_rect)

        mouse_pos = pygame.mouse.get_pos()
        self.btn_theme.render(surface, self.fonts, mouse_pos)
        self.btn_back.render(surface, self.fonts, mouse_pos)
        self.btn_tab_skins.render(
            surface, self.fonts, mouse_pos, selected=(self.active_tab == "skins")
        )
        self.btn_tab_meta.render(
            surface, self.fonts, mouse_pos, selected=(self.active_tab == "upgrades")
        )

        # Khung bên trái: Sân khấu Hologram xem trước Skin & Tổng hợp chỉ số Meta
        preview_rect = pygame.Rect(56, 86, 428, 456)
        spec = self.selected_skin
        accent = (
            adapt_color(spec.primary_color)
            if self.active_tab == "skins"
            else adapt_color(self.selected_meta.color)
        )
        draw_rounded_panel(
            surface,
            preview_rect,
            th.panel_bg,
            th.panel_border_soft,
            border_width=1,
            radius=16,
        )

        stage_rect = pygame.Rect(82, 108, 376, 198)
        draw_rounded_panel(
            surface,
            stage_rect,
            th.panel_alt,
            accent,
            border_width=1,
            radius=12,
        )
        cx, cy = stage_rect.centerx, stage_rect.centery
        preview_skin_id = (
            spec.skin_id if self.active_tab == "skins" else PROFILE_STORE.equipped_skin
        )
        # Căn đồng tâm vòng bệ công nghệ, bóng đổ và Skin chính, để vệt Dash lướt trái
        hero_x = cx + 28
        pygame.draw.circle(surface, th.grid_major, (hero_x, cy), 70, width=1)
        pygame.draw.circle(surface, accent, (hero_x, cy), 52, width=1)
        SPRITE_BANK.blit_glow(surface, hero_x, cy, 164, accent, alpha=82)
        SPRITE_BANK.blit_contact_shadow(surface, hero_x, cy + 8, 34.0, alpha_scale=0.95)
        skin_sp_name = f"player_{preview_skin_id}"
        for ghost_idx in range(3, 0, -1):
            g_sp = SPRITE_BANK.get_faded(
                skin_sp_name,
                scale_pct=136 - ghost_idx * 20,
                alpha=110 - ghost_idx * 26,
            )
            if g_sp is not None:
                gx = hero_x - ghost_idx * 40
                surface.blit(
                    g_sp, (gx - g_sp.get_width() // 2, cy - g_sp.get_height() // 2)
                )
        draw_player_skin(
            surface, hero_x, cy, 32.0, preview_skin_id, self._time * 3.2, theme=th
        )

        if self.active_tab == "skins":
            surface.blit(
                self.fonts.get(24, bold=True).render(spec.name, True, accent),
                (preview_rect.left + 26, 322),
            )
            if PROFILE_STORE.equipped_skin == spec.skin_id:
                status_lbl, status_col = "ĐANG SỬ DỤNG", th.green
                self.btn_action.title = "ĐANG DÙNG HÌNH DẠNG NÀY"
                self.btn_action.accent_color = GREEN_NEON
            elif PROFILE_STORE.is_unlocked(spec.skin_id):
                status_lbl, status_col = "ĐÃ MỞ KHÓA", th.cyan
                self.btn_action.title = "CHỌN NGAY [ENTER]"
                self.btn_action.accent_color = CYAN_NEON
            else:
                status_lbl, status_col = f"GIÁ: {spec.price} BIT", th.gold
                self.btn_action.title = f"MỞ KHÓA - {spec.price} BIT [ENTER]"
                self.btn_action.accent_color = GOLD_NEON

            st_surf = self.fonts.get(14, bold=True, mono=True).render(
                status_lbl, True, status_col
            )
            surface.blit(st_surf, (preview_rect.right - st_surf.get_width() - 26, 328))
            draw_wrapped_text(
                surface,
                spec.description,
                self.fonts.get(15),
                th.text,
                pygame.Rect(preview_rect.left + 26, 362, preview_rect.width - 52, 66),
            )
        else:
            mspec = self.selected_meta
            cur_lv = PROFILE_STORE.get_meta_level(mspec.upgrade_id)
            cost = PROFILE_STORE.get_meta_cost(mspec.upgrade_id)
            surface.blit(
                self.fonts.get(23, bold=True).render(mspec.name, True, accent),
                (preview_rect.left + 26, 322),
            )
            lv_surf = self.fonts.get(14, bold=True, mono=True).render(
                f"CẤP {cur_lv}/{MAX_META_LEVEL}", True, th.gold
            )
            surface.blit(lv_surf, (preview_rect.right - lv_surf.get_width() - 26, 328))
            draw_wrapped_text(
                surface,
                f"{mspec.effect_label}. {mspec.description}",
                self.fonts.get(15),
                th.text,
                pygame.Rect(preview_rect.left + 26, 362, preview_rect.width - 52, 66),
            )
            if cost is None:
                self.btn_action.title = "ĐÃ ĐẠT CẤP TỐI ĐA"
                self.btn_action.accent_color = GREEN_NEON
            else:
                self.btn_action.title = f"NÂNG CẤP - {cost} BIT [ENTER]"
                self.btn_action.accent_color = GOLD_NEON

        # Tổng hợp chỉ số thực tế sau Meta-Upgrades
        hp_val = 100 + PROFILE_STORE.get_meta_level("max_hp") * 12
        spd_pct = PROFILE_STORE.get_meta_level("move_speed") * 5
        pick_pct = PROFILE_STORE.get_meta_level("pickup_range") * 16
        cdr_pct = PROFILE_STORE.get_meta_level("dash_cdr") * 10
        stats_box = pygame.Rect(
            preview_rect.left + 22, 438, preview_rect.width - 44, 88
        )
        draw_rounded_panel(
            surface,
            stats_box,
            th.panel_alt,
            th.panel_border_soft,
            border_width=1,
            radius=10,
        )
        mfont = self.fonts.get(12, mono=True)
        surface.blit(
            mfont.render(
                f"Máu tối đa: {hp_val} HP   |   Tốc độ: +{spd_pct}%", True, th.text
            ),
            (stats_box.left + 14, stats_box.top + 12),
        )
        surface.blit(
            mfont.render(
                f"Tầm hút XP: +{pick_pct}%   |   Hồi lướt né: -{cdr_pct}%",
                True,
                th.cyan,
            ),
            (stats_box.left + 14, stats_box.top + 36),
        )
        rec_line = (
            f"Kỷ lục: {PROFILE_STORE.best_score:,}  |  "
            f"Tổng diệt: {PROFILE_STORE.total_kills:,}"
        )
        surface.blit(
            mfont.render(rec_line, True, th.muted),
            (stats_box.left + 14, stats_box.top + 60),
        )

        self.btn_action.render(surface, self.fonts, mouse_pos)

        # Khung bên phải: Danh sách 5 Skin hoặc 4 Nâng cấp lõi
        if self.active_tab == "skins":
            for idx, (item, rect) in enumerate(
                zip(SKIN_CATALOG, self.skin_rects, strict=True)
            ):
                selected = idx == self.selected_skin_idx
                hovered = rect.collidepoint(mouse_pos)
                item_col = adapt_color(item.primary_color)
                draw_rounded_panel(
                    surface,
                    rect,
                    bg_color=th.card_hover if (selected or hovered) else th.card_bg,
                    border_color=item_col if selected else th.panel_border_soft,
                    border_width=2 if selected else 1,
                    radius=12,
                )
                draw_player_skin(
                    surface,
                    rect.left + 42,
                    rect.centery,
                    15.0,
                    item.skin_id,
                    self._time * 2.5 + idx,
                    theme=th,
                )
                surface.blit(
                    self.fonts.get(18, bold=True).render(
                        f"[{idx + 1}] {item.name}",
                        True,
                        item_col if selected else th.text,
                    ),
                    (rect.left + 80, rect.top + 12),
                )
                surface.blit(
                    self.fonts.get(13).render(item.description, True, th.muted),
                    (rect.left + 80, rect.top + 44),
                )
                if PROFILE_STORE.equipped_skin == item.skin_id:
                    tag_txt, tag_col = "ĐANG DÙNG", th.green
                elif PROFILE_STORE.is_unlocked(item.skin_id):
                    tag_txt, tag_col = "ĐÃ MUA", th.cyan
                else:
                    tag_txt, tag_col = f"{item.price} BIT", th.gold
                tag_s = self.fonts.render_text(
                    tag_txt, 14, tag_col, bold=True, mono=True
                )
                tag_box = pygame.Rect(
                    rect.right - tag_s.get_width() - 28,
                    rect.top,
                    tag_s.get_width() + 16,
                    rect.height,
                )
                blit_centered(surface, tag_s, tag_box)
        else:
            for idx, (mspec, rect) in enumerate(
                zip(META_UPGRADES, self.meta_rects, strict=True)
            ):
                selected = idx == self.selected_meta_idx
                hovered = rect.collidepoint(mouse_pos)
                mcol = adapt_color(mspec.color)
                cur_lv = PROFILE_STORE.get_meta_level(mspec.upgrade_id)
                cost = PROFILE_STORE.get_meta_cost(mspec.upgrade_id)
                draw_rounded_panel(
                    surface,
                    rect,
                    bg_color=th.card_hover if (selected or hovered) else th.card_bg,
                    border_color=mcol if selected else th.panel_border_soft,
                    border_width=2 if selected else 1,
                    radius=12,
                )
                surface.blit(
                    self.fonts.get(19, bold=True).render(
                        f"[{idx + 1}] {mspec.name}  ({mspec.effect_label})",
                        True,
                        mcol if selected else th.text,
                    ),
                    (rect.left + 20, rect.top + 12),
                )
                surface.blit(
                    self.fonts.get(14).render(mspec.description, True, th.muted),
                    (rect.left + 20, rect.top + 42),
                )
                # Thanh 5 vạch cấp độ
                for seg in range(MAX_META_LEVEL):
                    seg_rect = pygame.Rect(
                        rect.left + 20 + seg * 54, rect.top + 70, 46, 14
                    )
                    pygame.draw.rect(
                        surface,
                        mcol if seg < cur_lv else th.bar_bg,
                        seg_rect,
                        border_radius=4,
                    )
                price_txt = "MAX" if cost is None else f"{cost} BIT"
                price_col = th.green if cost is None else th.gold
                psurf = self.fonts.render_text(
                    price_txt, 15, price_col, bold=True, mono=True
                )
                pbox = pygame.Rect(
                    rect.right - psurf.get_width() - 30,
                    rect.top,
                    psurf.get_width() + 16,
                    rect.height,
                )
                blit_centered(surface, psurf, pbox)

        # Phản hồi giao dịch (chỉ đóng hộp khi có thông báo, bình thường chữ mờ thoáng)
        footer_rect = pygame.Rect(528, 622, 696, 44)
        if self.feedback_timer > 0.0:
            fb_col = adapt_color(self.feedback_color)
            draw_rounded_panel(
                surface, footer_rect, th.panel_bg, fb_col, border_width=1, radius=10
            )
            msg_surf = self.fonts.render_text(self.feedback_msg, 14, fb_col, bold=True)
        else:
            shop_hint = (
                "[TAB] Đổi Tab  ·  [1-5] Chọn  ·  "
                "[ENTER] Mua/Trang bị  ·  [ESC] Về Menu"
            )
            msg_surf = self.fonts.render_text(shop_hint, 12, th.muted, mono=True)
        blit_centered(surface, msg_surf, footer_rect)

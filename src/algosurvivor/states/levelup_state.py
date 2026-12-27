"""Màn hình hiện đè LevelUpState: Câu hỏi Tin học, Chọn thẻ nâng cấp và Tiến hóa."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pygame

from algosurvivor.config import (
    CYAN_NEON,
    GOLD_NEON,
    GREEN_NEON,
    MAX_WEAPON_LEVEL,
    SCREEN_HEIGHT,
    SCREEN_WIDTH,
)
from algosurvivor.core.state_machine import GameState, StateManager
from algosurvivor.entities.weapon import (
    EVOLUTION_RECIPES,
    EvolutionRecipe,
    UpgradeOption,
    build_levelup_choices,
)
from algosurvivor.systems.quiz_bank import QuizQuestion
from algosurvivor.ui.theme import adapt_color, get_theme
from algosurvivor.ui.widgets import (
    FontCache,
    NeonButton,
    blit_centered,
    draw_rounded_panel,
    draw_weapon_icon,
    draw_wrapped_text,
)

if TYPE_CHECKING:
    from algosurvivor.states.playing_state import PlayingState

_SHORT_WEAPON_NAMES: dict[str, str] = {
    "binary_pulse": "Binary",
    "stack_shield": "Stack",
    "queue_turret": "Queue",
    "bfs_shockwave": "BFS",
    "recursion_boomerang": "Recur",
    "hash_lightning": "Hash",
}

# Ánh xạ mỗi vũ khí cơ bản sang (công thức tiến hóa, mã vũ khí ghép cặp)
_WEAPON_SYNERGY_MAP: dict[str, tuple[EvolutionRecipe, str]] = {}
for _recipe in EVOLUTION_RECIPES:
    _WEAPON_SYNERGY_MAP[_recipe.weapon_a] = (_recipe, _recipe.weapon_b)
    _WEAPON_SYNERGY_MAP[_recipe.weapon_b] = (_recipe, _recipe.weapon_a)


def get_weapon_evolution_hint(
    weapon_key: str,
    weapon_levels: dict[str, int],
    unlocked_evos: set[str],
    boosted: bool = False,
) -> tuple[str, str, str, str] | None:
    """Trả về (partner_key, line1, line2, state) gợi ý ghép cặp tiến hóa cho vũ khí."""
    entry = _WEAPON_SYNERGY_MAP.get(weapon_key)
    if entry is None:
        return None
    recipe, partner_key = entry
    partner_name = _SHORT_WEAPON_NAMES.get(partner_key, partner_key)
    cur_lvl = weapon_levels.get(weapon_key, 0)
    partner_lvl = weapon_levels.get(partner_key, 0)
    next_lvl = min(MAX_WEAPON_LEVEL, cur_lvl + (2 if boosted else 1))

    if recipe.evo_id in unlocked_evos:
        return (partner_key, "ĐÃ GHÉP THÀNH CÔNG", recipe.title, "done")
    if next_lvl >= MAX_WEAPON_LEVEL and partner_lvl >= MAX_WEAPON_LEVEL:
        return (
            partner_key,
            f"ĐỦ CẶP + {partner_name} CẤP 5!",
            f"-> Mở khóa {recipe.title}",
            "complete",
        )
    if partner_lvl >= MAX_WEAPON_LEVEL:
        return (
            partner_key,
            f"GHÉP + {partner_name} (Cấp 5/5)",
            f"-> {recipe.title}",
            "ready_partner",
        )
    if partner_lvl > 0:
        return (
            partner_key,
            f"Ghép + {partner_name} (Lv.{partner_lvl}/5)",
            f"-> {recipe.title}",
            "owned_partner",
        )
    return (
        partner_key,
        f"Cần thêm {partner_name} (Chưa mở)",
        f"-> {recipe.title}",
        "missing_partner",
    )


class LevelUpState(GameState):
    """Lớp phủ lên cấp / mở Rương kèm gợi ý ghép cặp & thanh tiến độ 3 Tiến hóa."""

    is_overlay: bool = True

    def __init__(
        self,
        manager: StateManager,
        playing_state: PlayingState,
        question: QuizQuestion | None = None,
        from_chest: bool = False,
        chest_bits: int = 0,
    ) -> None:
        super().__init__(manager)
        self.playing_state = playing_state
        self.question = question
        self.from_chest: bool = from_chest or (question is None)
        self.chest_bits: int = chest_bits
        self.fonts = FontCache()

        # Mở Rương Mini-Boss vào thẳng chọn 3 thẻ thưởng +2 cấp hoặc Tiến hóa
        self.phase: str = "upgrade" if self.from_chest else "quiz"
        self.answered_correct: bool = self.from_chest
        self.selected_option_idx: int | None = None

        self.upgrade_choices: list[UpgradeOption] = build_levelup_choices(
            weapon_levels=playing_state.weapon_levels,
            unlocked_evos=playing_state.unlocked_evolutions,
            count=3,
        )

        self.quiz_buttons: list[NeonButton] = []
        if self.question is not None:
            btn_w = 780
            btn_h = 64
            bx = SCREEN_WIDTH // 2 - btn_w // 2
            for idx, opt_text in enumerate(self.question.options):
                letter = ["A", "B", "C"][idx]
                self.quiz_buttons.append(
                    NeonButton(
                        rect=pygame.Rect(bx, 316 + idx * 80, btn_w, btn_h),
                        title=f"{letter}. {opt_text}",
                        accent_color=CYAN_NEON,
                        hotkey_label=f"[{idx + 1}]",
                    )
                )

        # Bố cục 3 thẻ nâng cấp rộng rãi phía trên dải Tiến độ 3 Tiến hóa
        self.upgrade_rects: list[pygame.Rect] = []
        cw = 284
        ch = 230
        gap = 20
        total_w = cw * 3 + gap * 2
        start_x = SCREEN_WIDTH // 2 - total_w // 2
        for idx in range(3):
            self.upgrade_rects.append(
                pygame.Rect(start_x + idx * (cw + gap), 232, cw, ch)
            )

    def _submit_answer(self, choice_idx: int) -> None:
        if self.question is None:
            return
        self.selected_option_idx = choice_idx
        self.answered_correct = choice_idx == self.question.answer_index
        self.playing_state.player.total_answers += 1
        self.playing_state.player.record_topic_answer(
            self.question.topic, self.answered_correct
        )
        if self.answered_correct:
            self.playing_state.player.correct_answers += 1
            self.playing_state.player.score += 150
            self.playing_state.player.databits_earned += 10
            self.playing_state.sound.play("correct")
        else:
            self.playing_state.sound.play("wrong")
        self.phase = "upgrade"

    def _choose_upgrade(self, idx: int) -> None:
        option = self.upgrade_choices[idx]
        self.playing_state.apply_weapon_upgrade(
            option.key, boosted=self.answered_correct
        )
        self.manager.pop()

    def handle_event(self, event: pygame.event.Event) -> None:
        if event.type == pygame.KEYDOWN:
            key_map = {
                pygame.K_1: 0,
                pygame.K_KP1: 0,
                pygame.K_2: 1,
                pygame.K_KP2: 1,
                pygame.K_3: 2,
                pygame.K_KP3: 2,
            }
            if event.key in key_map:
                idx = key_map[event.key]
                if self.phase == "quiz":
                    self._submit_answer(idx)
                else:
                    self._choose_upgrade(idx)
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self.phase == "quiz":
                for idx, btn in enumerate(self.quiz_buttons):
                    if btn.is_hovered(event.pos):
                        self._submit_answer(idx)
                        break
            else:
                for idx, rect in enumerate(self.upgrade_rects):
                    if rect.collidepoint(event.pos):
                        self._choose_upgrade(idx)
                        break

    def update(self, dt: float) -> None:
        """Trạng thái đóng băng gameplay phía dưới nên không cần cập nhật vật lý."""

    def _render_card_synergy_hint(
        self,
        surface: pygame.Surface,
        rect: pygame.Rect,
        opt: UpgradeOption,
        weapon_levels: dict[str, int],
        unlocked_evos: set[str],
    ) -> None:
        """Vẽ hộp gợi ý ghép cặp tiến hóa nhỏ gọn ở chân mỗi thẻ chọn vũ khí."""
        th = get_theme()
        hint_box = pygame.Rect(rect.left + 12, rect.bottom - 54, rect.width - 24, 44)

        if opt.kind == "evolution":
            draw_rounded_panel(
                surface,
                hint_box,
                th.panel_alt,
                th.gold,
                border_width=1,
                radius=8,
                alpha=236,
            )
            l1 = self.fonts.render_text(
                "KẾT HỢP VŨ KHÍ CẤP 5", 11, th.gold, bold=True, mono=True
            )
            l2 = self.fonts.render_text(
                "Đã đủ 2 vũ khí đạt cấp 5!", 11, th.text, bold=True
            )
            blit_centered(
                surface,
                l1,
                pygame.Rect(hint_box.left, hint_box.top + 3, hint_box.width, 18),
            )
            blit_centered(
                surface,
                l2,
                pygame.Rect(hint_box.left, hint_box.top + 21, hint_box.width, 18),
            )
            return

        if opt.kind != "weapon":
            draw_rounded_panel(
                surface,
                hint_box,
                th.panel_alt,
                th.panel_border_soft,
                border_width=1,
                radius=8,
                alpha=215,
            )
            lbl = self.fonts.render_text(
                "Phần thưởng tăng lực tối ưu", 11, th.muted, bold=True
            )
            blit_centered(surface, lbl, hint_box)
            return

        hint = get_weapon_evolution_hint(
            opt.key,
            weapon_levels,
            unlocked_evos,
            boosted=self.answered_correct,
        )
        if hint is None:
            return
        partner_key, line1, line2, state = hint
        if state in {"complete", "ready_partner"}:
            b_col = th.gold
            l1_col = th.gold
            l2_col = th.text
        elif state == "owned_partner":
            b_col = th.cyan
            l1_col = th.cyan
            l2_col = th.text
        elif state == "done":
            b_col = th.green
            l1_col = th.green
            l2_col = th.muted
        else:
            b_col = th.panel_border_soft
            l1_col = th.muted
            l2_col = th.muted

        draw_rounded_panel(
            surface,
            hint_box,
            th.panel_alt,
            b_col,
            border_width=1,
            radius=8,
            alpha=228,
        )
        draw_weapon_icon(
            surface,
            partner_key,
            hint_box.left + 20,
            hint_box.centery,
            20,
            b_col,
            dimmed=(state == "missing_partner"),
        )
        tx = hint_box.left + 38
        surface.blit(
            self.fonts.render_text(line1, 11, l1_col, bold=True, mono=True),
            (tx, hint_box.top + 5),
        )
        surface.blit(
            self.fonts.render_text(
                line2, 11, l2_col, bold=(state != "missing_partner")
            ),
            (tx, hint_box.top + 23),
        )

    def _render_evolution_tracker(
        self,
        surface: pygame.Surface,
        modal: pygame.Rect,
        weapon_levels: dict[str, int],
        unlocked_evos: set[str],
        hovered_option: UpgradeOption | None,
    ) -> None:
        """Vẽ bảng theo dõi trực tiếp tiến độ 3 công thức Tiến hóa ngay trong modal."""
        th = get_theme()
        evo_panel = pygame.Rect(modal.left + 34, modal.top + 432, modal.width - 68, 112)
        draw_rounded_panel(
            surface,
            evo_panel,
            th.panel_alt,
            th.panel_border_soft,
            border_width=1,
            radius=12,
            alpha=236,
        )

        hdr_left = self.fonts.render_text(
            "TIẾN ĐỘ 3 CÔNG THỨC KẾT HỢP VŨ KHÍ  (ĐẠT CẶP CẤP 5)",
            12,
            th.gold,
            bold=True,
            mono=True,
        )
        surface.blit(hdr_left, (evo_panel.left + 14, evo_panel.top + 8))

        done_cnt = len(unlocked_evos)
        hdr_right = self.fonts.render_text(
            f"ĐÃ MỞ: {done_cnt}/{len(EVOLUTION_RECIPES)}",
            12,
            th.green if done_cnt > 0 else th.muted,
            bold=True,
            mono=True,
        )
        surface.blit(
            hdr_right,
            (evo_panel.right - hdr_right.get_width() - 14, evo_panel.top + 8),
        )

        card_gap = 12
        inner_w = evo_panel.width - 28
        rc_w = (inner_w - card_gap * 2) // 3
        rc_h = 70
        rc_y = evo_panel.top + 32
        delta_preview = 2 if self.answered_correct else 1
        offered_keys = {c.key for c in self.upgrade_choices}

        for idx, recipe in enumerate(EVOLUTION_RECIPES):
            rx = evo_panel.left + 14 + idx * (rc_w + card_gap)
            rc_rect = pygame.Rect(rx, rc_y, rc_w, rc_h)
            la = weapon_levels.get(recipe.weapon_a, 0)
            lb = weapon_levels.get(recipe.weapon_b, 0)
            is_evo = recipe.evo_id in unlocked_evos
            is_ready = la >= MAX_WEAPON_LEVEL and lb >= MAX_WEAPON_LEVEL and not is_evo
            rc_col = adapt_color(recipe.color)

            # Làm nổi bật công thức khi người chơi rê chuột vào thẻ vũ khí liên quan
            is_hovered_match = hovered_option is not None and hovered_option.key in {
                recipe.weapon_a,
                recipe.weapon_b,
                recipe.evo_id,
            }
            has_offered = bool(
                {recipe.weapon_a, recipe.weapon_b, recipe.evo_id} & offered_keys
            )

            if is_evo:
                border_c = th.green
                border_w = 2
            elif is_ready or is_hovered_match:
                border_c = rc_col if is_hovered_match else th.gold
                border_w = 2
            elif has_offered:
                border_c = th.cyan
                border_w = 1
            else:
                border_c = th.panel_border_soft
                border_w = 1

            draw_rounded_panel(
                surface,
                rc_rect,
                th.card_hover if is_hovered_match else th.card_bg,
                border_c,
                border_width=border_w,
                radius=10,
                alpha=240,
            )

            # Huy hiệu siêu vũ khí bên trái
            draw_weapon_icon(
                surface,
                recipe.evo_id,
                rc_rect.left + 22,
                rc_rect.centery,
                24,
                rc_col,
                dimmed=not (is_evo or is_ready or is_hovered_match),
            )

            tx = rc_rect.left + 44
            title_s = self.fonts.render_text(
                recipe.title,
                13,
                rc_col if (is_evo or is_ready or is_hovered_match) else th.text,
                bold=True,
            )
            surface.blit(title_s, (tx, rc_rect.top + 6))

            if is_evo:
                st_txt, st_col = "ĐÃ MỞ", th.green
            elif is_ready:
                st_txt, st_col = "SẴN SÀNG!", th.gold
            else:
                st_txt = f"{la + lb}/{MAX_WEAPON_LEVEL * 2}"
                st_col = th.cyan if (la > 0 and lb > 0) else th.muted
            st_s = self.fonts.render_text(st_txt, 11, st_col, bold=True, mono=True)
            surface.blit(st_s, (rc_rect.right - st_s.get_width() - 10, rc_rect.top + 7))

            na = _SHORT_WEAPON_NAMES[recipe.weapon_a]
            nb = _SHORT_WEAPON_NAMES[recipe.weapon_b]
            pair_txt = f"{na} {la}/5  +  {nb} {lb}/5"
            surface.blit(
                self.fonts.render_text(pair_txt, 11, th.muted, mono=True),
                (tx, rc_rect.top + 26),
            )

            # Hai dải 5 vạch tiến độ (Weapon A + B), có xem trước mức tăng khi rê chuột
            prev_a = (
                min(MAX_WEAPON_LEVEL, la + delta_preview)
                if (
                    hovered_option is not None and hovered_option.key == recipe.weapon_a
                )
                else la
            )
            prev_b = (
                min(MAX_WEAPON_LEVEL, lb + delta_preview)
                if (
                    hovered_option is not None and hovered_option.key == recipe.weapon_b
                )
                else lb
            )

            pip_w = 18
            pip_h = 7
            pip_gap = 3
            bar_y = rc_rect.bottom - 16
            # 5 vạch vũ khí A
            for seg in range(MAX_WEAPON_LEVEL):
                px = tx + seg * (pip_w + pip_gap)
                if is_evo or seg < la:
                    col = th.green if is_evo else rc_col
                elif seg < prev_a:
                    col = th.gold
                else:
                    col = th.bar_bg
                pygame.draw.rect(
                    surface, col, (px, bar_y, pip_w, pip_h), border_radius=2
                )
            # 5 vạch vũ khí B (cách nhẹ 12px)
            bx0 = tx + MAX_WEAPON_LEVEL * (pip_w + pip_gap) + 10
            for seg in range(MAX_WEAPON_LEVEL):
                px = bx0 + seg * (pip_w + pip_gap)
                if is_evo or seg < lb:
                    col = th.green if is_evo else rc_col
                elif seg < prev_b:
                    col = th.gold
                else:
                    col = th.bar_bg
                pygame.draw.rect(
                    surface, col, (px, bar_y, pip_w, pip_h), border_radius=2
                )

    def render(self, surface: pygame.Surface) -> None:
        th = get_theme()
        dim = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
        dim.fill(th.overlay_dim)
        surface.blit(dim, (0, 0))

        is_quiz = self.phase == "quiz" and self.question is not None
        modal = (
            pygame.Rect(SCREEN_WIDTH // 2 - 480, 96, 960, 528)
            if is_quiz
            else pygame.Rect(SCREEN_WIDTH // 2 - 480, 44, 960, 632)
        )
        has_evo = any(c.kind == "evolution" for c in self.upgrade_choices)
        if self.from_chest or (not is_quiz and has_evo):
            border_col = adapt_color(GOLD_NEON)
        elif not is_quiz and self.answered_correct:
            border_col = adapt_color(GREEN_NEON)
        else:
            border_col = th.cyan
        draw_rounded_panel(
            surface,
            modal,
            th.panel_bg,
            border_col,
            border_width=3,
            radius=18,
            alpha=248,
        )

        prompt_font = self.fonts.get(21, bold=True)
        mouse_pos = pygame.mouse.get_pos()

        if self.from_chest:
            badge_str = (
                f"RƯƠNG THƯỞNG BOSS  ·  +{self.chest_bits} BIT  ·  "
                f"CHỌN 1 THẺ NÂNG CẤP"
            )
        else:
            topic_lbl = self.question.topic.upper() if self.question else "TIN HỌC"
            badge_str = (
                f"LÊN CẤP {self.playing_state.player.level}  ·  "
                f"TIN HỌC {self.playing_state.level_mode}  ·  CHỦ ĐỀ: {topic_lbl}"
            )
        badge_col = th.gold if self.from_chest else th.amber
        top_badge = self.fonts.render_text(
            badge_str, 13, badge_col, bold=True, mono=True
        )
        blit_centered(
            surface,
            top_badge,
            pygame.Rect(
                modal.left, modal.top + (16 if is_quiz else 12), modal.width, 22
            ),
        )

        if is_quiz and self.question is not None:
            title_surf = self.fonts.render_text(
                "CÂU HỎI ÔN TẬP TIN HỌC  ·  TRẢ LỜI ĐÚNG +2 CẤP",
                26,
                th.text,
                bold=True,
            )
            blit_centered(
                surface,
                title_surf,
                pygame.Rect(modal.left, modal.top + 48, modal.width, 36),
            )

            q_box = pygame.Rect(modal.left + 56, modal.top + 102, modal.width - 112, 92)
            draw_rounded_panel(
                surface, q_box, th.panel_alt, th.cyan, border_width=1, radius=12
            )
            draw_wrapped_text(
                surface,
                self.question.prompt,
                prompt_font,
                th.text,
                pygame.Rect(
                    q_box.left + 20, q_box.top + 10, q_box.width - 40, q_box.height - 20
                ),
                align="center",
                valign="center",
            )

            for btn in self.quiz_buttons:
                btn.render(surface, self.fonts, mouse_pos)

            hint = self.fonts.render_text(
                "Nhấn phím [1], [2], [3] hoặc nhấp chuột chọn đáp án.", 15, th.muted
            )
            blit_centered(
                surface,
                hint,
                pygame.Rect(modal.left, modal.bottom - 44, modal.width, 28),
            )
            return

        # --- PHA CHỌN 1 TRONG 3 THẺ VŨ KHÍ KÈM GỢI Ý & TIẾN ĐỘ TIẾN HÓA ---
        if self.from_chest:
            status_text = (
                f"MỞ RƯƠNG THÀNH CÔNG! +{self.chest_bits} BIT  ·  "
                "CHỌN KẾT HỢP HOẶC +2 CẤP"
            )
            status_col = th.gold
            info_msg = (
                "Phần thưởng hạ Boss giữa trận: Chọn 1 trong 3 thẻ bên dưới "
                "để kết hợp vũ khí cấp 5 hoặc tăng ngay +2 cấp."
            )
        elif self.answered_correct and self.question is not None:
            status_text = "TRẢ LỜI ĐÚNG! THƯỞNG +2 CẤP VŨ KHÍ · +12 HP · +10 BIT"
            status_col = th.green
            info_msg = f"Giải thích kiến thức: {self.question.explanation}"
        elif self.question is not None:
            correct_letter = ["A", "B", "C"][self.question.answer_index]
            correct_val = self.question.options[self.question.answer_index]
            status_text = (
                f"ĐÁP ÁN ĐÚNG: {correct_letter}. {correct_val}  ·  NHẬN +1 CẤP"
            )
            status_col = th.red
            info_msg = f"Giải thích kiến thức: {self.question.explanation}"
        else:
            status_text = "CHỌN THẺ NÂNG CẤP VŨ KHÍ"
            status_col = th.cyan
            info_msg = "Chọn 1 trong 3 thẻ bên dưới để tiếp tục trò chơi."

        draw_wrapped_text(
            surface,
            status_text,
            self.fonts.get(19, bold=True),
            status_col,
            pygame.Rect(modal.left + 32, modal.top + 38, modal.width - 64, 34),
            align="center",
            valign="center",
        )

        exp_box = pygame.Rect(modal.left + 44, modal.top + 78, modal.width - 88, 72)
        draw_rounded_panel(
            surface, exp_box, th.panel_alt, status_col, border_width=1, radius=12
        )
        draw_wrapped_text(
            surface,
            info_msg,
            self.fonts.get(15),
            th.text,
            pygame.Rect(
                exp_box.left + 18,
                exp_box.top + 8,
                exp_box.width - 36,
                exp_box.height - 16,
            ),
            align="center",
            valign="center",
        )

        choose_lbl = self.fonts.render_text(
            "CHỌN 1 TRONG 3 THẺ NÂNG CẤP VŨ KHÍ:",
            16,
            th.text,
            bold=True,
        )
        blit_centered(
            surface,
            choose_lbl,
            pygame.Rect(modal.left, modal.top + 158, modal.width, 24),
        )

        weapon_levels = self.playing_state.weapon_levels
        unlocked_evos = self.playing_state.unlocked_evolutions
        hovered_option: UpgradeOption | None = None

        for idx, (opt, rect) in enumerate(
            zip(self.upgrade_choices, self.upgrade_rects, strict=True)
        ):
            hovered = rect.collidepoint(mouse_pos)
            if hovered:
                hovered_option = opt
            oc = adapt_color(opt.color)
            highlight = hovered or opt.kind == "evolution"
            draw_rounded_panel(
                surface,
                rect,
                bg_color=th.card_hover if hovered else th.card_bg,
                border_color=oc if highlight else th.panel_border_soft,
                border_width=2 if highlight else 1,
                radius=14,
                alpha=244,
            )
            pygame.draw.rect(
                surface,
                oc,
                pygame.Rect(rect.left + 16, rect.top + 2, rect.width - 32, 3),
                border_radius=2,
            )

            key_pill = pygame.Rect(rect.left + 14, rect.top + 12, 76, 22)
            pygame.draw.rect(surface, th.badge_bg, key_pill, border_radius=6)
            pygame.draw.rect(
                surface,
                oc if highlight else th.panel_border_soft,
                key_pill,
                width=1,
                border_radius=6,
            )
            key_surf = self.fonts.render_text(
                f"PHÍM [{idx + 1}]", 12, oc, bold=True, mono=True
            )
            blit_centered(surface, key_surf, key_pill)

            if opt.kind == "evolution":
                tag_str, tag_col = "KẾT HỢP!", th.gold
            elif opt.kind == "bonus":
                tag_str, tag_col = opt.badge_text, oc
            elif opt.badge_text == "MỞ KHÓA":
                tag_str = "MỞ (+2)" if self.answered_correct else "MỞ KHÓA"
                tag_col = status_col
            else:
                tag_str = "+2 CẤP" if self.answered_correct else "+1 CẤP"
                tag_col = status_col
            b_surf = self.fonts.render_text(tag_str, 12, tag_col, bold=True, mono=True)
            tag_pill = pygame.Rect(
                rect.right - b_surf.get_width() - 28,
                rect.top + 12,
                b_surf.get_width() + 14,
                22,
            )
            pygame.draw.rect(surface, th.badge_bg, tag_pill, border_radius=6)
            pygame.draw.rect(surface, tag_col, tag_pill, width=1, border_radius=6)
            blit_centered(surface, b_surf, tag_pill)

            if opt.kind in {"weapon", "evolution"}:
                draw_weapon_icon(
                    surface,
                    opt.key,
                    rect.left + 34,
                    rect.top + 66,
                    32,
                    oc,
                )
                title_x = rect.left + 62
            else:
                title_x = rect.left + 14
            t_size = 18 if len(opt.title) > 15 else 19
            surface.blit(
                self.fonts.render_text(opt.title, t_size, th.text, bold=True),
                (title_x, rect.top + 46),
            )
            surface.blit(
                self.fonts.render_text(opt.subtitle, 13, oc, bold=True),
                (title_x, rect.top + 72),
            )
            draw_wrapped_text(
                surface,
                opt.description,
                self.fonts.get(13),
                th.muted,
                pygame.Rect(rect.left + 14, rect.top + 102, rect.width - 28, 66),
                line_spacing=3,
            )

            self._render_card_synergy_hint(
                surface, rect, opt, weapon_levels, unlocked_evos
            )

        self._render_evolution_tracker(
            surface, modal, weapon_levels, unlocked_evos, hovered_option
        )

        hint = self.fonts.render_text(
            "Nhấn phím [1], [2], [3] hoặc nhấp chọn thẻ "
            "(di chuột lên thẻ để xem tiến độ).",
            14,
            th.muted,
        )
        blit_centered(
            surface,
            hint,
            pygame.Rect(modal.left, modal.bottom - 36, modal.width, 26),
        )

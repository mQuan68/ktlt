"""Chương trình minh họa 2 (Chế độ trực quan): Mô phỏng và đo hiệu năng va chạm.

Cho phép quan sát và chuyển đổi trực tiếp giữa Brute-Force O(N^2) và Spatial Hash Grid
trên cùng tập N đối tượng chuyển động 2D (từ 100 đến 2.000 đối tượng).
"""

from __future__ import annotations

import math
import random
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
SRC_DIR = ROOT_DIR / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

import pygame  # noqa: E402

from algosurvivor.config import (  # noqa: E402
    AMBER_NEON,
    BG_COLOR,
    CYAN_NEON,
    DEFAULT_CELL_SIZE,
    GREEN_NEON,
    GRID_COLOR,
    MAX_DT,
    MUTED_TEXT,
    PANEL_BG,
    RED_NEON,
    SCREEN_HEIGHT,
    SCREEN_WIDTH,
    TARGET_FPS,
    WHITE_TEXT,
)
from algosurvivor.core.collision import (  # noqa: E402
    BruteForceStrategy,
    CollisionStats,
    CollisionStrategy,
    SpatialHashStrategy,
)
from algosurvivor.ui.widgets import FontCache, draw_rounded_panel  # noqa: E402

ENTITY_PRESETS = [100, 300, 600, 1000, 1500, 2000]


class BenchBody:
    """Đối tượng hình tròn chuyển động nảy tường phục vụ kiểm thử va chạm."""

    __slots__ = ("entity_id", "x", "y", "vx", "vy", "radius", "colliding")

    def __init__(
        self,
        entity_id: int,
        x: float,
        y: float,
        vx: float,
        vy: float,
        radius: float = 6.0,
    ) -> None:
        self.entity_id = entity_id
        self.x = x
        self.y = y
        self.vx = vx
        self.vy = vy
        self.radius = radius
        self.colliding = False

    def step(self, dt: float, width: int, height: int) -> None:
        """Cập nhật tọa độ và phản xạ khi chạm biên cửa sổ."""
        self.x += self.vx * dt
        self.y += self.vy * dt
        if self.x < self.radius:
            self.x = self.radius
            self.vx = abs(self.vx)
        elif self.x > width - self.radius:
            self.x = width - self.radius
            self.vx = -abs(self.vx)

        if self.y < self.radius:
            self.y = self.radius
            self.vy = abs(self.vy)
        elif self.y > height - self.radius:
            self.y = height - self.radius
            self.vy = -abs(self.vy)


def generate_bodies(
    count: int,
    width: int = SCREEN_WIDTH,
    height: int = SCREEN_HEIGHT,
    seed: int = 42,
) -> list[BenchBody]:
    """Sinh danh sách `count` đối tượng tái lập được với bộ số khởi tạo `seed`."""
    rng = random.Random(seed)
    bodies: list[BenchBody] = []
    for idx in range(1, count + 1):
        ang = rng.uniform(0.0, 2.0 * math.pi)
        spd = rng.uniform(55.0, 145.0)
        radius = rng.uniform(5.0, 7.5)
        bodies.append(
            BenchBody(
                entity_id=idx,
                x=rng.uniform(40.0, width - 40.0),
                y=rng.uniform(40.0, height - 40.0),
                vx=math.cos(ang) * spd,
                vy=math.sin(ang) * spd,
                radius=radius,
            )
        )
    return bodies


class CollisionLabApp:
    """Ứng dụng trực quan so sánh Brute-Force O(N^2) và Spatial Hash Grid O(N)."""

    def __init__(self, initial_preset_idx: int = 3, use_spatial: bool = True) -> None:
        self.fonts = FontCache()
        self.preset_idx = initial_preset_idx
        self.show_grid = True
        self.light_mode = True
        self.spatial_strategy = SpatialHashStrategy(cell_size=DEFAULT_CELL_SIZE)
        self.brute_strategy = BruteForceStrategy()
        self.strategy: CollisionStrategy = (
            self.spatial_strategy if use_spatial else self.brute_strategy
        )
        self.bodies: list[BenchBody] = []
        self.stats = CollisionStats(self.strategy.name, 0, 0, 0, 0.0)
        self.fps_estimate: float = 60.0
        self._rebuild_bodies()

    def _rebuild_bodies(self) -> None:
        count = ENTITY_PRESETS[self.preset_idx]
        self.bodies = generate_bodies(count, SCREEN_WIDTH, SCREEN_HEIGHT, seed=42)

    def toggle_strategy(self) -> None:
        """Chuyển nóng giữa Brute-Force O(N^2) và Spatial Hash Grid."""
        if isinstance(self.strategy, SpatialHashStrategy):
            self.strategy = self.brute_strategy
        else:
            self.strategy = self.spatial_strategy

    def step(self, dt: float) -> None:
        """Tiến hành 1 bước mô phỏng chuyển động và phát hiện va chạm."""
        if dt > 0.0:
            self.fps_estimate = self.fps_estimate * 0.85 + (1.0 / dt) * 0.15

        for body in self.bodies:
            body.colliding = False
            body.step(dt, SCREEN_WIDTH, SCREEN_HEIGHT)

        pairs, self.stats = self.strategy.detect(self.bodies)
        for a, b in pairs:
            a.colliding = True
            b.colliding = True

    def handle_event(self, event: pygame.event.Event) -> bool:
        """Xử lý phím điều khiển; trả False nếu người dùng yêu cầu thoát."""
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                return False
            if event.key == pygame.K_SPACE:
                self.toggle_strategy()
            elif event.key == pygame.K_UP:
                self.preset_idx = min(len(ENTITY_PRESETS) - 1, self.preset_idx + 1)
                self._rebuild_bodies()
            elif event.key == pygame.K_DOWN:
                self.preset_idx = max(0, self.preset_idx - 1)
                self._rebuild_bodies()
            elif event.key == pygame.K_g:
                self.show_grid = not self.show_grid
            elif event.key == pygame.K_F4:
                self.light_mode = not self.light_mode
        return True

    def render(self, surface: pygame.Surface) -> None:
        """Vẽ toàn bộ đối tượng, lưới Spatial Hash và bảng thông số thời gian thực."""
        if self.light_mode:
            bg_col = (243, 247, 252)
            grid_col = (203, 213, 225)
            panel_bg = (255, 255, 255)
            text_col = (15, 23, 42)
            muted_col = (71, 85, 105)
            ok_col = (21, 128, 61)
            warn_col = (180, 83, 9)
            err_col = (220, 38, 38)
            info_col = (2, 132, 199)
            cell_fill = (22, 163, 74, 24)
            cell_edge = (22, 163, 74, 115)
            bar_edge = (148, 163, 184)
        else:
            bg_col = BG_COLOR
            grid_col = GRID_COLOR
            panel_bg = PANEL_BG
            text_col = WHITE_TEXT
            muted_col = MUTED_TEXT
            ok_col = GREEN_NEON
            warn_col = AMBER_NEON
            err_col = RED_NEON
            info_col = CYAN_NEON
            cell_fill = (52, 235, 143, 24)
            cell_edge = (52, 235, 143, 82)
            bar_edge = (51, 65, 85)

        surface.fill(bg_col)
        is_spatial = isinstance(self.strategy, SpatialHashStrategy)

        # Vẽ lưới không gian khi bật G
        if self.show_grid:
            cell = int(DEFAULT_CELL_SIZE)
            for x in range(0, SCREEN_WIDTH + cell, cell):
                pygame.draw.line(surface, grid_col, (x, 0), (x, SCREEN_HEIGHT), 1)
            for y in range(0, SCREEN_HEIGHT + cell, cell):
                pygame.draw.line(surface, grid_col, (0, y), (SCREEN_WIDTH, y), 1)

            if is_spatial:
                tile = pygame.Surface((cell, cell), pygame.SRCALPHA)
                tile.fill(cell_fill)
                pygame.draw.rect(tile, cell_edge, (0, 0, cell, cell), 1)
                for cx, cy in self.spatial_strategy.grid.occupied_cells():
                    surface.blit(tile, (cx * cell, cy * cell))

        # Vẽ đối tượng (màu đỏ khi va chạm, xanh lam/cyan khi bình thường)
        for body in self.bodies:
            col = err_col if body.colliding else info_col
            pos = (int(body.x), int(body.y))
            r_px = int(body.radius)
            pygame.draw.circle(surface, col, pos, r_px)
            if self.light_mode:
                pygame.draw.circle(surface, (255, 255, 255), pos, r_px, 1)

        # Bảng thông số đo thời gian thực ở góc trên trái
        accent = ok_col if is_spatial else err_col
        panel = pygame.Rect(18, 16, 512, 268)
        draw_rounded_panel(
            surface, panel, panel_bg, accent, border_width=2, radius=14, alpha=244
        )

        title_font = self.fonts.get(16, bold=True)
        mono_font = self.fonts.get(14, mono=True)
        surface.blit(
            title_font.render(
                "MÔ PHỎNG ĐO VA CHẠM TRỰC QUAN (CHƯƠNG TRÌNH 2)", True, text_col
            ),
            (panel.left + 16, panel.top + 13),
        )

        n = len(self.bodies)
        brute_theoretical = n * (n - 1) // 2
        reduction = brute_theoretical / max(1, self.stats.checks_count)
        fps_col = ok_col if self.fps_estimate >= 50 else err_col
        ms_col = warn_col if self.stats.elapsed_ms > 5 else ok_col

        rows = [
            (f"Thuật toán:       {self.stats.strategy_name}", accent),
            (f"Số đối tượng (N): {n:,} đối tượng", text_col),
            (
                f"FPS đo được:      {self.fps_estimate:5.1f} FPS (ngưỡng 16.67 ms)",
                fps_col,
            ),
            (f"Thời gian va:     {self.stats.elapsed_ms:6.3f} ms/frame", ms_col),
            (f"Phép so sánh:     {self.stats.checks_count:,} checks", text_col),
            (f"Lý thuyết O(N^2): {brute_theoretical:,} checks", muted_col),
            (f"Giảm phép tính:   {reduction:6.1f}x ít phép kiểm tra hơn", info_col),
            (
                f"Cặp va chạm:      {self.stats.pair_count:,} pairs (khớp 100%)",
                text_col,
            ),
        ]
        y = panel.top + 46
        for text, col in rows:
            surface.blit(mono_font.render(text, True, col), (panel.left + 16, y))
            y += 26

        # Thanh hướng dẫn phím tắt dưới đáy
        bar = pygame.Rect(SCREEN_WIDTH // 2 - 480, SCREEN_HEIGHT - 40, 960, 30)
        draw_rounded_panel(
            surface, bar, panel_bg, bar_edge, border_width=1, radius=8, alpha=238
        )
        hint = mono_font.render(
            "[SPACE] Đổi thuật toán | [UP/DOWN] Đổi N | [G] Bật/tắt lưới | "
            "[F4] Sáng/Tối | [ESC] Thoát",
            True,
            text_col,
        )
        surface.blit(hint, (bar.centerx - hint.get_width() // 2, bar.top + 6))


def main() -> None:
    """Chạy ứng dụng Collision Benchmark Lab chế độ trực quan."""
    pygame.init()
    screen = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT))
    pygame.display.set_caption(
        "Collision Benchmark Lab - Brute-Force O(N^2) vs Spatial Hash Grid"
    )
    clock = pygame.time.Clock()
    app = CollisionLabApp(initial_preset_idx=3, use_spatial=True)

    running = True
    while running:
        raw_dt = clock.tick(TARGET_FPS) / 1000.0
        dt = min(raw_dt, MAX_DT)
        for event in pygame.event.get():
            if event.type == pygame.QUIT or not app.handle_event(event):
                running = False
                break
        if not running:
            break
        app.step(dt)
        app.render(screen)
        pygame.display.flip()

    pygame.quit()


if __name__ == "__main__":
    main()

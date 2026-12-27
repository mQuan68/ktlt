"""Vòng lặp game Delta-time và hệ thống Camera 2D bám mượt nhân vật."""

from __future__ import annotations

import math
import random

import pygame

from algosurvivor.config import (
    MAX_DT,
    SCREEN_HEIGHT,
    SCREEN_WIDTH,
    TARGET_FPS,
    WINDOW_TITLE,
    WORLD_HEIGHT,
    WORLD_WIDTH,
)
from algosurvivor.core.state_machine import GameState, StateManager
from algosurvivor.systems.profile import PROFILE_STORE


class Camera2D:
    """Camera 2D bám mục tiêu, giới hạn trong biên bản đồ và hỗ trợ rung màn hình."""

    def __init__(
        self,
        view_width: int = SCREEN_WIDTH,
        view_height: int = SCREEN_HEIGHT,
        world_width: int = WORLD_WIDTH,
        world_height: int = WORLD_HEIGHT,
    ) -> None:
        self.view_width = view_width
        self.view_height = view_height
        self.world_width = world_width
        self.world_height = world_height
        self.x: float = (world_width - view_width) / 2.0
        self.y: float = (world_height - view_height) / 2.0
        self._shake_timer: float = 0.0
        self._shake_max_duration: float = 0.01
        self._shake_intensity: float = 0.0
        self._offset_x: float = 0.0
        self._offset_y: float = 0.0

    def add_shake(self, intensity: float = 6.0, duration: float = 0.16) -> None:
        """Kích hoạt rung camera vi mô có kiểm soát với đường cong tắt dần mượt."""
        clamped = min(11.0, max(0.0, intensity))
        if clamped >= self._shake_intensity or self._shake_timer <= 0.0:
            self._shake_intensity = clamped
            self._shake_max_duration = max(0.05, duration)
            self._shake_timer = max(self._shake_timer, duration)
        else:
            self._shake_timer = max(self._shake_timer, duration * 0.7)

    def update(self, target_x: float, target_y: float, dt: float) -> None:
        """Cập nhật vị trí camera bám mượt tâm mục tiêu và rung giảm dần theo bậc 2."""
        desired_x = target_x - self.view_width / 2.0
        desired_y = target_y - self.view_height / 2.0
        desired_x = max(0.0, min(self.world_width - self.view_width, desired_x))
        desired_y = max(0.0, min(self.world_height - self.view_height, desired_y))

        # Làm mượt độc lập tốc độ khung hình (60 FPS và 120 FPS bám giống hệt nhau)
        smooth = 1.0 - math.exp(-10.0 * dt)
        self.x += (desired_x - self.x) * smooth
        self.y += (desired_y - self.y) * smooth

        if self._shake_timer > 0.0:
            self._shake_timer = max(0.0, self._shake_timer - dt)
            decay = self._shake_timer / max(0.05, self._shake_max_duration)
            amp = self._shake_intensity * (decay * decay)
            self._offset_x = random.uniform(-amp, amp)
            self._offset_y = random.uniform(-amp, amp)
            if self._shake_timer == 0.0:
                self._shake_intensity = 0.0
                self._offset_x = 0.0
                self._offset_y = 0.0
        else:
            self._offset_x = 0.0
            self._offset_y = 0.0

    def world_to_screen(self, wx: float, wy: float) -> tuple[float, float]:
        """Chuyển tọa độ thế giới sang tọa độ pixel trên cửa sổ hiển thị."""
        return (wx - self.x + self._offset_x, wy - self.y + self._offset_y)

    def screen_to_world(self, sx: float, sy: float) -> tuple[float, float]:
        """Chuyển tọa độ chuột trên màn hình sang tọa độ thế giới."""
        return (sx + self.x, sy + self.y)


class GameEngine:
    """Bộ điều phối vòng lặp game 3 pha: Sự kiện -> Cập nhật (dt) -> Dựng hình."""

    def __init__(
        self,
        width: int = SCREEN_WIDTH,
        height: int = SCREEN_HEIGHT,
        title: str = WINDOW_TITLE,
        fps: int | None = None,
    ) -> None:
        pygame.init()
        self.width = width
        self.height = height
        self._fixed_fps: int | None = fps
        self.fps: int = PROFILE_STORE.target_fps if fps is None else fps
        self.screen = pygame.display.set_mode((width, height), pygame.DOUBLEBUF)
        pygame.display.set_caption(title)
        self.clock = pygame.time.Clock()
        self.state_manager = StateManager()
        self.running = False
        self.current_fps: float = float(self.fps or TARGET_FPS)

    def run(self, initial_state: GameState) -> None:
        """Khởi chạy vòng lặp chính với bộ điều nhịp chính xác cho 60/120/144 FPS."""
        self.state_manager.change(initial_state)
        self.running = True

        while self.running and not self.state_manager.is_empty:
            target = (
                PROFILE_STORE.target_fps if self._fixed_fps is None else self._fixed_fps
            )
            self.fps = target
            # Dùng tick_busy_loop chống giật nhịp trên Windows khi khóa 60/120/144 FPS
            if target > 0:
                raw_dt = self.clock.tick_busy_loop(target) / 1000.0
            else:
                raw_dt = self.clock.tick(0) / 1000.0
            dt = min(raw_dt, MAX_DT)
            self.current_fps = self.clock.get_fps() or float(target or TARGET_FPS)

            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    self.running = False
                    break
                self.state_manager.handle_event(event)

            if not self.running:
                break

            self.state_manager.update(dt)
            self.state_manager.render(self.screen)
            pygame.display.flip()

        self.state_manager.clear()
        pygame.quit()

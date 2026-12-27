"""Máy trạng thái hữu hạn dạng ngăn xếp (Stack-based FSM / State Pattern)."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any


class GameState(ABC):
    """Lớp cơ sở cho mọi trạng thái màn hình trong trò chơi."""

    is_overlay: bool = False

    def __init__(self, manager: StateManager) -> None:
        self.manager = manager

    @property
    def name(self) -> str:
        """Tên trạng thái hiển thị trên bảng thông số kỹ thuật (phím F1)."""
        return self.__class__.__name__

    def on_enter(self, **kwargs: Any) -> None:  # noqa: B027
        """Được gọi khi trạng thái được đẩy lên đỉnh ngăn xếp."""

    def on_exit(self) -> None:  # noqa: B027
        """Được gọi khi trạng thái bị gỡ khỏi ngăn xếp."""

    @abstractmethod
    def handle_event(self, event: Any) -> None:
        """Xử lý sự kiện từ hàng đợi sự kiện (bàn phím, chuột, timer)."""

    @abstractmethod
    def update(self, dt: float) -> None:
        """Cập nhật logic trạng thái theo bước thời gian delta-time `dt`."""

    @abstractmethod
    def render(self, surface: Any) -> None:
        """Vẽ nội dung trạng thái lên bề mặt hiển thị."""


class StateManager:
    """Quản lý vòng đời các trạng thái theo cơ chế ngăn xếp LIFO.

    Hỗ trợ các trạng thái phủ lớp mờ (`is_overlay = True`) như PauseState hoặc
    LevelUpState vẽ đè trực tiếp lên PlayingState đang đóng băng phía dưới.
    """

    def __init__(self) -> None:
        self._stack: list[GameState] = []

    @property
    def current(self) -> GameState | None:
        """Trạng thái đang hoạt động ở đỉnh ngăn xếp."""
        return self._stack[-1] if self._stack else None

    @property
    def is_empty(self) -> bool:
        """Kiểm tra ngăn xếp trạng thái đã rỗng hay chưa."""
        return len(self._stack) == 0

    @property
    def stack_names(self) -> list[str]:
        """Danh sách tên các trạng thái từ đáy lên đỉnh ngăn xếp."""
        return [state.name for state in self._stack]

    def push(self, state: GameState, **kwargs: Any) -> None:
        """Đẩy một trạng thái mới lên đỉnh ngăn xếp."""
        self._stack.append(state)
        state.on_enter(**kwargs)

    def pop(self) -> GameState | None:
        """Gỡ trạng thái ở đỉnh ngăn xếp và trả về trạng thái đó."""
        if not self._stack:
            return None
        state = self._stack.pop()
        state.on_exit()
        return state

    def change(self, state: GameState, **kwargs: Any) -> None:
        """Thay thế toàn bộ ngăn xếp hiện tại bằng một trạng thái mới."""
        while self._stack:
            old = self._stack.pop()
            old.on_exit()
        self._stack.append(state)
        state.on_enter(**kwargs)

    def clear(self) -> None:
        """Đóng toàn bộ các trạng thái đang mở."""
        while self._stack:
            old = self._stack.pop()
            old.on_exit()

    def handle_event(self, event: Any) -> None:
        """Chuyển tiếp sự kiện tới trạng thái trên đỉnh ngăn xếp."""
        if self._stack:
            self._stack[-1].handle_event(event)

    def update(self, dt: float) -> None:
        """Chỉ cập nhật trạng thái đỉnh ngăn xếp (trạng thái dưới tạm đóng băng)."""
        if self._stack:
            self._stack[-1].update(dt)

    def render(self, surface: Any) -> None:
        """Vẽ từ trạng thái không trong suốt gần nhất cho đến đỉnh ngăn xếp."""
        if not self._stack:
            return
        start_idx = len(self._stack) - 1
        while start_idx > 0 and self._stack[start_idx].is_overlay:
            start_idx -= 1
        for state in self._stack[start_idx:]:
            state.render(surface)

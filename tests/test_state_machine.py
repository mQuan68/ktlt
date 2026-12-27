"""Kiểm thử đơn vị cho Stack-based Finite State Machine (StateManager)."""

from __future__ import annotations

from typing import Any

from algosurvivor.core.state_machine import GameState, StateManager


class RecorderState(GameState):
    """Trạng thái giả lập ghi nhận vòng đời sự kiện, cập nhật và vẽ."""

    def __init__(
        self, manager: StateManager, label: str, overlay: bool = False
    ) -> None:
        super().__init__(manager)
        self._label = label
        self.is_overlay = overlay
        self.events: list[str] = []

    @property
    def name(self) -> str:
        return self._label

    def on_enter(self, **kwargs: Any) -> None:
        self.events.append("enter")

    def on_exit(self) -> None:
        self.events.append("exit")

    def handle_event(self, event: Any) -> None:
        self.events.append(f"event:{event}")

    def update(self, dt: float) -> None:
        self.events.append(f"update:{dt}")

    def render(self, surface: Any) -> None:
        surface.append(self._label)


def test_fsm_push_pop_and_overlay_rendering() -> None:
    """Lớp phủ (Pause/LevelUp) vẽ đè lên PlayingState nhưng đóng băng update."""
    manager = StateManager()
    play = RecorderState(manager, "PlayingState", overlay=False)
    pause = RecorderState(manager, "PauseState", overlay=True)

    manager.push(play)
    manager.push(pause)

    assert manager.stack_names == ["PlayingState", "PauseState"]
    manager.update(0.016)
    assert "update:0.016" in pause.events
    assert "update:0.016" not in play.events

    render_log: list[str] = []
    manager.render(render_log)
    assert render_log == ["PlayingState", "PauseState"]

    popped = manager.pop()
    assert popped is pause
    assert "exit" in pause.events
    assert manager.current is play


def test_fsm_change_clears_previous_stack() -> None:
    """Lệnh change() phải gọi on_exit toàn bộ ngăn xếp cũ trước trạng thái mới."""
    manager = StateManager()
    s1 = RecorderState(manager, "Menu")
    s2 = RecorderState(manager, "Pause", overlay=True)
    s3 = RecorderState(manager, "Result")

    manager.push(s1)
    manager.push(s2)
    manager.change(s3)

    assert "exit" in s1.events
    assert "exit" in s2.events
    assert manager.stack_names == ["Result"]

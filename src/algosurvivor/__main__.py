"""Điểm khởi chạy gói algosurvivor bằng lệnh `python -m algosurvivor`."""

from __future__ import annotations

from algosurvivor.core.engine import GameEngine
from algosurvivor.states.menu_state import MenuState
from algosurvivor.systems.profile import PROFILE_STORE
from algosurvivor.ui.theme import THEME_MANAGER


def main() -> None:
    """Khởi tạo chủ đề đã lưu, dựng GameEngine 60 FPS và chạy MenuState."""
    THEME_MANAGER.set_mode(PROFILE_STORE.theme_mode)
    engine = GameEngine()
    engine.run(MenuState(engine.state_manager))


if __name__ == "__main__":
    main()

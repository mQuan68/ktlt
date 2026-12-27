"""Lớp thực thể cơ sở và bộ cấp phát định danh duy nhất cho mọi đối tượng 2D."""

from __future__ import annotations

from itertools import count

_ID_GENERATOR = count(1)


def next_entity_id() -> int:
    """Sinh mã định danh nguyên dương duy nhất phục vụ Spatial Hash Grid."""
    return next(_ID_GENERATOR)


class Entity:
    """Thực thể 2D cơ sở với tọa độ, vận tốc, bán kính va chạm và trạng thái sống."""

    def __init__(
        self,
        x: float,
        y: float,
        radius: float,
        color: tuple[int, int, int],
        kind: str = "entity",
    ) -> None:
        self.entity_id: int = next_entity_id()
        self.x: float = float(x)
        self.y: float = float(y)
        self.vx: float = 0.0
        self.vy: float = 0.0
        self.radius: float = float(radius)
        self.color: tuple[int, int, int] = color
        self.kind: str = kind
        self.alive: bool = True

    def move(self, dt: float) -> None:
        """Cập nhật tọa độ theo vận tốc và bước thời gian delta-time."""
        self.x += self.vx * dt
        self.y += self.vy * dt

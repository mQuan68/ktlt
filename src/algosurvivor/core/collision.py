"""Chiến lược va chạm 2D theo Strategy Pattern (Brute-Force vs Spatial Hash)."""

from __future__ import annotations

import time
from abc import ABC, abstractmethod
from collections.abc import Sequence
from dataclasses import dataclass
from typing import TypeVar

from algosurvivor.core.spatial_hash import SpatialEntity, SpatialHashGrid

T = TypeVar("T", bound=SpatialEntity)


@dataclass(slots=True)
class CollisionStats:
    """Thông số đo lường hiệu năng va chạm trên một khung hình."""

    strategy_name: str
    entity_count: int
    pair_count: int
    checks_count: int
    elapsed_ms: float


def circles_overlap(a: SpatialEntity, b: SpatialEntity) -> bool:
    """Kiểm tra va chạm hình tròn bằng bình phương khoảng cách (tránh gọi sqrt)."""
    dx = a.x - b.x
    dy = a.y - b.y
    r_sum = a.radius + b.radius
    return dx * dx + dy * dy <= r_sum * r_sum


def aabb_overlap(
    ax: float,
    ay: float,
    aw: float,
    ah: float,
    bx: float,
    by: float,
    bw: float,
    bh: float,
) -> bool:
    """Kiểm tra va chạm hộp bao song song trục tọa độ (AABB)."""
    return ax < bx + bw and ax + aw > bx and ay < by + bh and ay + ah > by


class CollisionStrategy(ABC):
    """Giao diện chiến lược phát hiện va chạm (Strategy Pattern)."""

    @property
    @abstractmethod
    def name(self) -> str:
        """Tên hiển thị của chiến lược va chạm."""

    @abstractmethod
    def detect(self, entities: Sequence[T]) -> tuple[list[tuple[T, T]], CollisionStats]:
        """Phát hiện toàn bộ cặp thực thể va chạm kèm thống kê hiệu năng."""


class BruteForceStrategy(CollisionStrategy):
    """Chiến lược duyệt vét cạn từng cặp với độ phức tạp thời gian O(N^2)."""

    @property
    def name(self) -> str:
        return "Brute-Force O(N^2)"

    def detect(self, entities: Sequence[T]) -> tuple[list[tuple[T, T]], CollisionStats]:
        start = time.perf_counter()
        n = len(entities)
        collisions: list[tuple[T, T]] = []
        checks = 0

        for i in range(n):
            a = entities[i]
            aid = a.entity_id
            ax = a.x
            ay = a.y
            ar = a.radius
            for j in range(i + 1, n):
                b = entities[j]
                checks += 1
                dx = ax - b.x
                dy = ay - b.y
                r_sum = ar + b.radius
                if dx * dx + dy * dy <= r_sum * r_sum:
                    pair = (a, b) if aid < b.entity_id else (b, a)
                    collisions.append(pair)

        elapsed_ms = (time.perf_counter() - start) * 1000.0
        stats = CollisionStats(
            strategy_name=self.name,
            entity_count=n,
            pair_count=len(collisions),
            checks_count=checks,
            elapsed_ms=elapsed_ms,
        )
        return collisions, stats


class SpatialHashStrategy(CollisionStrategy):
    """Chiến lược phân vùng không gian bằng Spatial Hash Grid (trung bình O(N))."""

    def __init__(self, cell_size: float = 64.0) -> None:
        self.grid: SpatialHashGrid[SpatialEntity] = SpatialHashGrid(cell_size=cell_size)

    @property
    def name(self) -> str:
        return f"Spatial Hash Grid ({int(self.grid.cell_size)}px)"

    def detect(self, entities: Sequence[T]) -> tuple[list[tuple[T, T]], CollisionStats]:
        start = time.perf_counter()
        self.grid.build(entities)
        collisions, checks = self.grid.detect_pairs()
        elapsed_ms = (time.perf_counter() - start) * 1000.0
        stats = CollisionStats(
            strategy_name=self.name,
            entity_count=len(entities),
            pair_count=len(collisions),
            checks_count=checks,
            elapsed_ms=elapsed_ms,
        )
        return collisions, stats  # type: ignore[return-value]

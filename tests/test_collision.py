"""Kiểm thử đơn vị xác minh Spatial Hash Grid khớp 100% kết quả với Brute-Force."""

from __future__ import annotations

import random
from dataclasses import dataclass

import pytest

from algosurvivor.core.collision import (
    BruteForceStrategy,
    SpatialHashStrategy,
    aabb_overlap,
    circles_overlap,
)


@dataclass
class DummyBody:
    """Thực thể kiểm thử nhẹ không phụ thuộc Pygame."""

    entity_id: int
    x: float
    y: float
    radius: float


def _pair_ids(pairs: list[tuple[DummyBody, DummyBody]]) -> set[tuple[int, int]]:
    return {
        (min(a.entity_id, b.entity_id), max(a.entity_id, b.entity_id)) for a, b in pairs
    }


@pytest.mark.parametrize("count,seed", [(0, 1), (1, 2), (25, 10), (150, 42), (400, 99)])
def test_spatial_hash_matches_brute_force_exactly(count: int, seed: int) -> None:
    """Bảo đảm Spatial Hash không bỏ sót hoặc lặp cặp va chạm nào so với Brute-Force."""
    rng = random.Random(seed)
    entities = [
        DummyBody(
            entity_id=i + 1,
            x=rng.uniform(-200.0, 900.0),
            y=rng.uniform(-200.0, 600.0),
            radius=rng.uniform(4.0, 28.0),
        )
        for i in range(count)
    ]

    brute_pairs, brute_stats = BruteForceStrategy().detect(entities)
    spatial_pairs, spatial_stats = SpatialHashStrategy(cell_size=64.0).detect(entities)

    assert _pair_ids(spatial_pairs) == _pair_ids(brute_pairs)
    assert spatial_stats.pair_count == brute_stats.pair_count
    if count >= 150:
        assert spatial_stats.checks_count < brute_stats.checks_count


def test_boundary_spanning_entities_do_not_miss_collision() -> None:
    """Hai hình tròn nằm hai bên đường biên ô 64px vẫn phải được phát hiện va chạm."""
    a = DummyBody(entity_id=1, x=60.0, y=64.0, radius=10.0)
    b = DummyBody(entity_id=2, x=72.0, y=64.0, radius=10.0)
    pairs, stats = SpatialHashStrategy(cell_size=64.0).detect([a, b])
    assert _pair_ids(pairs) == {(1, 2)}
    assert stats.pair_count == 1


def test_circles_and_aabb_overlap_helpers() -> None:
    """Kiểm thử hàm trợ giúp va chạm hình tròn và AABB."""
    a = DummyBody(1, 0.0, 0.0, 10.0)
    b = DummyBody(2, 19.0, 0.0, 10.0)
    c = DummyBody(3, 25.0, 0.0, 10.0)
    assert circles_overlap(a, b) is True
    assert circles_overlap(a, c) is False
    assert aabb_overlap(0, 0, 10, 10, 5, 5, 10, 10) is True
    assert aabb_overlap(0, 0, 10, 10, 12, 0, 10, 10) is False

"""Cấu trúc dữ liệu Spatial Hash Grid 2D tối ưu hóa phát hiện va chạm."""

from __future__ import annotations

import math
from collections import defaultdict
from collections.abc import Iterable
from typing import Generic, Protocol, TypeVar


class SpatialEntity(Protocol):
    """Giao diện tối thiểu cho đối tượng tham gia lưới phân vùng không gian."""

    entity_id: int
    x: float
    y: float
    radius: float


T = TypeVar("T", bound=SpatialEntity)


class SpatialHashGrid(Generic[T]):
    """Lưới băm không gian 2D chia mặt phẳng thành các ô vuông kích thước cố định.

    Mỗi đối tượng được chèn vào mọi ô mà hình tròn bao quanh chạm tới. Nhờ theo dõi
    riêng tập đối tượng nằm đè qua ranh giới ô (`_multi_cell_ids`), các cặp đơn ô không
    cần tạo khóa kiểm tra trùng, giúp tăng tốc mạnh mà vẫn khớp 100% với Brute-Force.
    """

    def __init__(self, cell_size: float = 64.0) -> None:
        if cell_size <= 0:
            raise ValueError("cell_size phải lớn hơn 0.")
        self.cell_size: float = float(cell_size)
        self._buckets: dict[tuple[int, int], list[T]] = defaultdict(list)
        self._multi_cell_ids: set[int] = set()

    def clear(self) -> None:
        """Xóa toàn bộ thực thể trong lưới trước mỗi khung hình mới."""
        self._buckets.clear()
        self._multi_cell_ids.clear()

    def insert(self, entity: T) -> None:
        """Chèn một thực thể vào các ô lưới tương ứng với vị trí và bán kính."""
        inv = 1.0 / self.cell_size
        floor = math.floor
        x = entity.x
        y = entity.y
        r = entity.radius
        min_cx = floor((x - r) * inv)
        max_cx = floor((x + r) * inv)
        min_cy = floor((y - r) * inv)
        max_cy = floor((y + r) * inv)

        if min_cx == max_cx and min_cy == max_cy:
            self._buckets[(min_cx, min_cy)].append(entity)
            return

        self._multi_cell_ids.add(entity.entity_id)
        buckets = self._buckets
        for cx in range(min_cx, max_cx + 1):
            for cy in range(min_cy, max_cy + 1):
                buckets[(cx, cy)].append(entity)

    def build(self, entities: Iterable[T]) -> None:
        """Làm mới lưới và nạp đồng loạt danh sách thực thể với vòng lặp tối ưu."""
        self.clear()
        inv = 1.0 / self.cell_size
        floor = math.floor
        buckets = self._buckets
        multi_add = self._multi_cell_ids.add

        for entity in entities:
            x = entity.x
            y = entity.y
            r = entity.radius
            min_cx = floor((x - r) * inv)
            max_cx = floor((x + r) * inv)
            min_cy = floor((y - r) * inv)
            max_cy = floor((y + r) * inv)

            if min_cx == max_cx and min_cy == max_cy:
                buckets[(min_cx, min_cy)].append(entity)
            else:
                multi_add(entity.entity_id)
                for cx in range(min_cx, max_cx + 1):
                    for cy in range(min_cy, max_cy + 1):
                        buckets[(cx, cy)].append(entity)

    def query_radius(self, x: float, y: float, radius: float) -> list[T]:
        """Truy vấn nhanh các thực thể nằm gần tâm (x, y) trong phạm vi bán kính."""
        inv = 1.0 / self.cell_size
        floor = math.floor
        min_cx = floor((x - radius) * inv)
        max_cx = floor((x + radius) * inv)
        min_cy = floor((y - radius) * inv)
        max_cy = floor((y + radius) * inv)

        seen_ids: set[int] = set()
        found: list[T] = []
        for cx in range(min_cx, max_cx + 1):
            for cy in range(min_cy, max_cy + 1):
                bucket = self._buckets.get((cx, cy))
                if not bucket:
                    continue
                for entity in bucket:
                    if entity.entity_id not in seen_ids:
                        seen_ids.add(entity.entity_id)
                        found.append(entity)
        return found

    def detect_pairs(self) -> tuple[list[tuple[T, T]], int]:
        """Tìm toàn bộ cặp thực thể va chạm (hình tròn) và đếm số phép so sánh.

        Returns:
            Bộ (danh sách cặp va chạm không trùng lặp, tổng số cặp đã kiểm tra).
        """
        tested: set[int] = set()
        tested_add = tested.add
        multi_ids = self._multi_cell_ids
        collisions: list[tuple[T, T]] = []
        col_append = collisions.append
        checks = 0

        for bucket in self._buckets.values():
            count = len(bucket)
            if count < 2:
                continue
            for i in range(count - 1):
                a = bucket[i]
                aid = a.entity_id
                ax = a.x
                ay = a.y
                ar = a.radius
                a_multi = aid in multi_ids
                for j in range(i + 1, count):
                    b = bucket[j]
                    bid = b.entity_id
                    if aid == bid:
                        continue
                    # Chỉ cần kiểm tra trùng nếu cả hai đối tượng cùng nằm trên nhiều ô
                    if a_multi and bid in multi_ids:
                        key = (aid << 24) | bid if aid < bid else (bid << 24) | aid
                        if key in tested:
                            continue
                        tested_add(key)

                    checks += 1
                    dx = ax - b.x
                    dy = ay - b.y
                    r_sum = ar + b.radius
                    if dx * dx + dy * dy <= r_sum * r_sum:
                        col_append((a, b) if aid < bid else (b, a))

        return collisions, checks

    def occupied_cells(self) -> list[tuple[int, int]]:
        """Trả về tọa độ các ô đang chứa ít nhất một đối tượng (hỗ trợ vẽ lưới F1)."""
        return [cell for cell, items in self._buckets.items() if items]

    @property
    def bucket_count(self) -> int:
        """Số ô lưới đang có đối tượng nằm bên trong."""
        return len(self._buckets)

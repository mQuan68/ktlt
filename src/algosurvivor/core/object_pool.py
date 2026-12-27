"""Mẫu thiết kế Object Pool tái sử dụng đối tượng giảm áp lực Garbage Collector."""

from __future__ import annotations

from collections.abc import Callable, Iterable
from typing import Generic, TypeVar

T = TypeVar("T")


class ObjectPool(Generic[T]):
    """Hồ chứa đối tượng tái sử dụng cho đạn (Projectile) và hạt hiệu ứng (Particle)."""

    def __init__(
        self,
        factory: Callable[[], T],
        reset_fn: Callable[[T], None] | None = None,
        initial_size: int = 0,
    ) -> None:
        if initial_size < 0:
            raise ValueError("initial_size không được âm.")
        self._factory = factory
        self._reset_fn = reset_fn
        self._available: list[T] = []
        self._in_use: int = 0
        self._total_created: int = 0
        self._reuse_count: int = 0

        for _ in range(initial_size):
            self._available.append(self._factory())
            self._total_created += 1

    def acquire(self) -> T:
        """Lấy một đối tượng từ hồ chứa hoặc khởi tạo mới nếu hồ đang rỗng."""
        if self._available:
            obj = self._available.pop()
            self._reuse_count += 1
        else:
            obj = self._factory()
            self._total_created += 1
        self._in_use += 1
        return obj

    def release(self, obj: T) -> None:
        """Trả đối tượng đã hết vòng đời về lại hồ chứa để tái sử dụng."""
        if self._reset_fn is not None:
            self._reset_fn(obj)
        self._available.append(obj)
        if self._in_use > 0:
            self._in_use -= 1

    def release_many(self, objects: Iterable[T]) -> None:
        """Trả hàng loạt đối tượng về hồ chứa."""
        for obj in objects:
            self.release(obj)

    @property
    def available_count(self) -> int:
        """Số đối tượng đang sẵn sàng trong hồ."""
        return len(self._available)

    @property
    def in_use_count(self) -> int:
        """Số đối tượng đang được sử dụng trên màn hình."""
        return self._in_use

    @property
    def total_created(self) -> int:
        """Tổng số đối tượng từng được cấp phát thực sự."""
        return self._total_created

    @property
    def reuse_count(self) -> int:
        """Tổng số lần tái sử dụng thành công không cần cấp phát mới."""
        return self._reuse_count

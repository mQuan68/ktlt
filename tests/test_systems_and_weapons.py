"""Kiểm thử Object Pool, 4 Vũ khí thuật toán, Nhân Kernel và QuizBank THCS/THPT."""

from __future__ import annotations

import math

import pytest

from algosurvivor.core.object_pool import ObjectPool
from algosurvivor.entities.enemy import BugEnemy
from algosurvivor.entities.player import KernelPlayer
from algosurvivor.entities.projectile import Projectile
from algosurvivor.entities.weapon import (
    BfsShockwaveWeapon,
    QueueTurretWeapon,
    StackShieldWeapon,
)
from algosurvivor.systems.quiz_bank import QuizBank


def test_object_pool_reuses_released_objects() -> None:
    """Object Pool phải tái sử dụng đúng đối tượng đã trả về thay vì cấp phát mới."""
    pool: ObjectPool[Projectile] = ObjectPool(
        factory=Projectile, reset_fn=lambda p: p.reset(), initial_size=2
    )
    p1 = pool.acquire()
    p2 = pool.acquire()
    assert pool.total_created == 2
    assert pool.in_use_count == 2

    pool.release(p1)
    p3 = pool.acquire()
    assert p3 is p1
    assert pool.total_created == 2
    assert pool.reuse_count >= 3
    pool.release_many([p2, p3])
    assert pool.in_use_count == 0


def test_stack_shield_follows_strict_lifo_order() -> None:
    """Stack Shield phải pop đúng tấm khiên nạp vào sau cùng (LIFO)."""
    shield = StackShieldWeapon()
    assert len(shield.plates) == 2
    top_before = shield.plates[-1].plate_index
    popped = shield.pop_top_shield()
    assert popped is not None
    assert popped.plate_index == top_before
    assert len(shield.plates) == 1


def test_queue_turret_follows_strict_fifo_order() -> None:
    """Queue Turret phải khóa và bắn đúng Bug vào tầm đầu tiên (FIFO)."""
    turret = QueueTurretWeapon()
    pool: ObjectPool[Projectile] = ObjectPool(
        factory=Projectile, reset_fn=lambda p: p.reset()
    )
    e1 = BugEnemy("syntax_error", 100.0, 0.0)
    e2 = BugEnemy("syntax_error", 120.0, 0.0)

    # e1 vào tầm trước -> đứng đầu hàng đợi FIFO
    turret.update(0.3, 0.0, 0.0, [e1], pool)
    turret.update(0.3, 0.0, 0.0, [e1, e2], pool)
    assert turret.active_target is e1

    # Khi e1 chết -> tự động chuyển sang e2
    e1.alive = False
    turret.update(0.3, 0.0, 0.0, [e1, e2], pool)
    assert turret.active_target is e2


def test_bfs_shockwave_hits_only_enemies_inside_radius() -> None:
    """Sóng BFS chỉ tác động tới các Bug trong bán kính hiện tại."""
    bfs = BfsShockwaveWeapon()
    near_bug = BugEnemy("syntax_error", 80.0, 0.0)
    far_bug = BugEnemy("syntax_error", 500.0, 0.0)
    ring, hits = bfs.update(4.0, 0.0, 0.0, [near_bug, far_bug])
    assert ring is not None
    assert near_bug in hits
    assert far_bug not in hits


def test_player_diagonal_movement_is_normalized() -> None:
    """Di chuyển chéo (1, 1) phải giữ đúng vận tốc chuẩn, không tăng sqrt(2)."""
    player = KernelPlayer(x=500.0, y=500.0)
    player.apply_input(1.0, 1.0, dt=1.0)
    moved = math.hypot(player.x - 500.0, player.y - 500.0)
    assert moved == pytest.approx(player.speed, rel=1e-3)


@pytest.mark.parametrize("level", ["THCS", "THPT"])
def test_quiz_bank_loads_25_valid_questions(level: str) -> None:
    """Kiểm định cả hai tệp câu hỏi THCS và THPT đều có đủ 25 câu hợp lệ."""
    bank = QuizBank(level=level)
    assert len(bank.questions) == 25
    seen_ids = {bank.next_question().question_id for _ in range(25)}
    assert len(seen_ids) == 25

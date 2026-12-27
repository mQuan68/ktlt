"""Chương trình minh họa 2 (Tự động): Thực nghiệm định lượng & biểu đồ 300 DPI.

Đo thời gian va chạm (ms/frame), số phép kiểm tra cặp, hệ số tăng tốc và bộ nhớ đỉnh
(tracemalloc) cho Brute-Force O(N^2) và Spatial Hash Grid trên 7 mốc N = 50..2000,
kèm khảo sát ảnh hưởng của kích thước ô lưới cell_size tại N = 1000.
"""

from __future__ import annotations

import csv
import gc
import platform
import statistics
import sys
import time
import tracemalloc
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
SRC_DIR = ROOT_DIR / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

import matplotlib  # noqa: E402

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from algosurvivor.config import DEFAULT_CELL_SIZE, SCREEN_HEIGHT, SCREEN_WIDTH  # noqa: E402
from algosurvivor.core.collision import (  # noqa: E402
    BruteForceStrategy,
    CollisionStrategy,
    SpatialHashStrategy,
)
from benchmarks.collision_lab import generate_bodies  # noqa: E402

RESULTS_DIR = Path(__file__).resolve().parent / "results"
SCALING_COUNTS = [50, 100, 250, 500, 1000, 1500, 2000]
CELL_SIZES = [32, 48, 64, 96, 128]


def _frame_budget(entity_count: int) -> tuple[int, int]:
    """Chọn số khung warm-up và số khung đo thích ứng theo quy mô N."""
    if entity_count <= 250:
        return 5, 31
    if entity_count <= 500:
        return 5, 19
    if entity_count <= 1000:
        return 5, 15
    return 3, 7


def _measure_strategy(
    strategy: CollisionStrategy,
    entity_count: int,
    seed: int = 42,
) -> dict[str, float | int]:
    """Đo tách biệt thời gian CPU trung vị và bộ nhớ đỉnh (tracemalloc)."""
    bodies = generate_bodies(entity_count, SCREEN_WIDTH, SCREEN_HEIGHT, seed=seed)
    dt = 1.0 / 60.0
    warmup_frames, measured_frames = _frame_budget(entity_count)

    # Dọn rác và ổn định xung nhịp CPU trước khi đo
    gc.collect()
    time.sleep(0.25)

    # 1. Khởi động làm ấm (warm-up) ổn định bộ đệm Python
    for _ in range(warmup_frames):
        for body in bodies:
            body.step(dt, SCREEN_WIDTH, SCREEN_HEIGHT)
        strategy.detect(bodies)

    # 2. Đo thời gian CPU thuần túy bằng trung vị (tránh nhiễu nền hệ điều hành)
    samples_ms: list[float] = []
    total_checks = 0
    total_pairs = 0
    for _ in range(measured_frames):
        for body in bodies:
            body.step(dt, SCREEN_WIDTH, SCREEN_HEIGHT)
        _, stats = strategy.detect(bodies)
        samples_ms.append(stats.elapsed_ms)
        total_checks += stats.checks_count
        total_pairs += stats.pair_count

    # 3. Đo bộ nhớ đỉnh riêng biệt trên 1 khung hình đại diện
    gc.collect()
    tracemalloc.start()
    strategy.detect(bodies)
    _, peak_bytes = tracemalloc.get_traced_memory()
    tracemalloc.stop()

    return {
        "avg_ms": statistics.median(samples_ms),
        "avg_checks": round(total_checks / measured_frames),
        "avg_pairs": round(total_pairs / measured_frames),
        "peak_kb": peak_bytes / 1024.0,
    }


def run_scaling_experiment() -> list[dict[str, float | int]]:
    """Thí nghiệm 1: So sánh Brute-Force O(N^2) vs Spatial Hash Grid qua 7 mốc N."""
    rows: list[dict[str, float | int]] = []
    for count in SCALING_COUNTS:
        # Đo Spatial Hash trước khi Brute-Force làm nóng CPU ở quy mô N lớn
        spatial = _measure_strategy(
            SpatialHashStrategy(cell_size=DEFAULT_CELL_SIZE), count
        )
        brute = _measure_strategy(BruteForceStrategy(), count)

        # Kiểm chứng kết quả va chạm thực tế của 2 thuật toán khớp nhau 100%
        if brute["avg_pairs"] != spatial["avg_pairs"]:
            raise AssertionError(
                f"Sai lệch cặp tại N={count}: "
                f"brute={brute['avg_pairs']} vs spatial={spatial['avg_pairs']}"
            )

        speedup = float(brute["avg_ms"]) / max(1e-6, float(spatial["avg_ms"]))
        check_reduction = float(brute["avg_checks"]) / max(
            1.0, float(spatial["avg_checks"])
        )
        rows.append(
            {
                "entity_count": count,
                "brute_ms": round(float(brute["avg_ms"]), 4),
                "spatial_ms": round(float(spatial["avg_ms"]), 4),
                "speedup": round(speedup, 2),
                "brute_checks": int(brute["avg_checks"]),
                "spatial_checks": int(spatial["avg_checks"]),
                "check_reduction": round(check_reduction, 2),
                "pairs_matched": int(spatial["avg_pairs"]),
                "brute_peak_kb": round(float(brute["peak_kb"]), 1),
                "spatial_peak_kb": round(float(spatial["peak_kb"]), 1),
            }
        )
    return rows


def run_cell_size_experiment(entity_count: int = 1000) -> list[dict[str, float | int]]:
    """Thí nghiệm 2: Khảo sát ảnh hưởng kích thước ô lưới `cell_size` tại N = 1000."""
    rows: list[dict[str, float | int]] = []
    for cell_size in CELL_SIZES:
        strategy = SpatialHashStrategy(cell_size=float(cell_size))
        result = _measure_strategy(strategy, entity_count, seed=42)
        rows.append(
            {
                "entity_count": entity_count,
                "cell_size_px": cell_size,
                "avg_ms": round(float(result["avg_ms"]), 4),
                "avg_checks": int(result["avg_checks"]),
                "active_buckets": strategy.grid.bucket_count,
                "peak_kb": round(float(result["peak_kb"]), 1),
            }
        )
    return rows


def _save_csv(path: Path, rows: list[dict[str, float | int]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def _plot_scaling(rows: list[dict[str, float | int]], out_path: Path) -> None:
    plt.rcParams["font.family"] = "DejaVu Sans"
    ns = [int(r["entity_count"]) for r in rows]
    b_ms = [float(r["brute_ms"]) for r in rows]
    s_ms = [float(r["spatial_ms"]) for r in rows]
    b_chk = [int(r["brute_checks"]) / 1000.0 for r in rows]
    s_chk = [int(r["spatial_checks"]) / 1000.0 for r in rows]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.2, 4.9), dpi=300)
    fig.patch.set_facecolor("#FFFFFF")

    # Biểu đồ 1: Thời gian va chạm (ms/frame)
    ax1.plot(ns, b_ms, marker="o", lw=2.4, color="#DC2626", label="Brute-Force O(N²)")
    ax1.plot(
        ns, s_ms, marker="s", lw=2.4, color="#16A34A", label="Spatial Hash Grid (64px)"
    )
    ax1.axhline(
        16.67, color="#022160", ls="--", lw=1.4, label="Ngưỡng 60 FPS (16,67 ms)"
    )
    ax1.set_title(
        "Thời gian xử lý va chạm theo số lượng đối tượng N",
        fontsize=11.5,
        fontweight="bold",
        color="#022160",
    )
    ax1.set_xlabel("Số lượng đối tượng (N)", fontsize=10)
    ax1.set_ylabel("Thời gian trung vị (ms/frame)", fontsize=10)
    ax1.set_ylim(-max(b_ms) * 0.07, max(b_ms) * 1.16)
    ax1.grid(True, linestyle=":", alpha=0.6)
    ax1.legend(frameon=True, fontsize=9, loc="upper left")
    ax1.annotate(
        f"{b_ms[-2]:.1f} ms",
        (ns[-2], b_ms[-2]),
        textcoords="offset points",
        xytext=(-68, 10),
        fontsize=8.5,
        color="#DC2626",
        fontweight="bold",
    )
    ax1.annotate(
        f"{b_ms[-1]:.1f} ms",
        (ns[-1], b_ms[-1]),
        textcoords="offset points",
        xytext=(-58, 9),
        fontsize=8.5,
        color="#DC2626",
        fontweight="bold",
    )
    for x, ys in zip(ns[-2:], s_ms[-2:], strict=True):
        ax1.annotate(
            f"{ys:.2f} ms",
            (x, ys),
            textcoords="offset points",
            xytext=(-28, -14),
            fontsize=8.5,
            color="#16A34A",
            fontweight="bold",
        )

    # Biểu đồ 2: Số phép so sánh cặp (nghìn phép/frame)
    ax2.plot(ns, b_chk, marker="o", lw=2.4, color="#DC2626", label="Brute-Force O(N²)")
    ax2.plot(
        ns, s_chk, marker="s", lw=2.4, color="#16A34A", label="Spatial Hash Grid (64px)"
    )
    ax2.set_title(
        "Số phép kiểm tra cặp va chạm (nghìn phép/khung hình)",
        fontsize=11.5,
        fontweight="bold",
        color="#022160",
    )
    ax2.set_xlabel("Số lượng đối tượng (N)", fontsize=10)
    ax2.set_ylabel("Số phép kiểm tra (× 1.000)", fontsize=10)
    ax2.set_ylim(-60, max(b_chk) * 1.14)
    ax2.grid(True, linestyle=":", alpha=0.6)
    ax2.legend(frameon=True, fontsize=9, loc="upper left")
    ax2.annotate(
        f"{b_chk[-1]:,.0f}K",
        (ns[-1], b_chk[-1]),
        textcoords="offset points",
        xytext=(-52, 8),
        fontsize=8.5,
        color="#DC2626",
        fontweight="bold",
    )
    ax2.annotate(
        f"{s_chk[-1]:.1f}K",
        (ns[-1], s_chk[-1]),
        textcoords="offset points",
        xytext=(-32, 10),
        fontsize=8.5,
        color="#16A34A",
        fontweight="bold",
    )

    fig.tight_layout(pad=1.8)
    fig.savefig(out_path, dpi=300)
    plt.close(fig)


def _plot_cell_size(rows: list[dict[str, float | int]], out_path: Path) -> None:
    plt.rcParams["font.family"] = "DejaVu Sans"
    labels = [f"{int(r['cell_size_px'])}px" for r in rows]
    avg_ms = [float(r["avg_ms"]) for r in rows]
    checks = [int(r["avg_checks"]) for r in rows]
    buckets = [int(r["active_buckets"]) for r in rows]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.2, 4.7), dpi=300)
    fig.patch.set_facecolor("#FFFFFF")

    bars = ax1.bar(labels, avg_ms, width=0.54, color="#2563EB", alpha=0.90)
    ax1.set_title(
        "Thời gian xử lý va chạm theo cell_size (N = 1.000)",
        fontsize=11.5,
        fontweight="bold",
        color="#022160",
    )
    ax1.set_xlabel("Kích thước ô lưới (cell_size)", fontsize=10)
    ax1.set_ylabel("Thời gian trung vị (ms/frame)", fontsize=10, color="#1E40AF")
    ax1.set_ylim(0, max(avg_ms) * 1.22)
    ax1.grid(True, axis="y", linestyle=":", alpha=0.6)
    for bar, val in zip(bars, avg_ms, strict=True):
        ax1.text(
            bar.get_x() + bar.get_width() / 2.0,
            val + max(avg_ms) * 0.025,
            f"{val:.2f} ms",
            ha="center",
            va="bottom",
            fontsize=9,
            fontweight="bold",
            color="#022160",
        )

    x_pos = list(range(len(labels)))
    w = 0.36
    b1 = ax2.bar(
        [x - w / 2 for x in x_pos],
        [c / 1000.0 for c in checks],
        width=w,
        color="#D97706",
        label="Phép kiểm tra (× 1.000)",
    )
    ax2.set_title(
        "Đánh đổi giữa Phép so sánh và Số ô lưới (N = 1.000)",
        fontsize=11.5,
        fontweight="bold",
        color="#022160",
    )
    ax2.set_xticks(x_pos)
    ax2.set_xticklabels(labels)
    ax2.set_xlabel("Kích thước ô lưới (cell_size)", fontsize=10)
    ax2.set_ylabel("Số phép kiểm tra (× 1.000)", fontsize=10, color="#B45309")
    ax2.set_ylim(0, max(checks) / 1000.0 * 1.24)
    ax2.grid(True, axis="y", linestyle=":", alpha=0.6)
    for bar, chk in zip(b1, checks, strict=True):
        ax2.text(
            bar.get_x() + bar.get_width() / 2.0,
            bar.get_height() + 0.25,
            f"{chk / 1000.0:.1f}K",
            ha="center",
            va="bottom",
            fontsize=8.5,
            fontweight="bold",
            color="#B45309",
        )

    ax2_r = ax2.twinx()
    b2 = ax2_r.bar(
        [x + w / 2 for x in x_pos],
        buckets,
        width=w,
        color="#16A34A",
        alpha=0.85,
        label="Số ô lưới hoạt động",
    )
    ax2_r.set_ylabel("Số ô lưới hoạt động (buckets)", fontsize=10, color="#15803D")
    ax2_r.set_ylim(0, max(buckets) * 1.24)
    for bar, bkt in zip(b2, buckets, strict=True):
        ax2_r.text(
            bar.get_x() + bar.get_width() / 2.0,
            bkt + max(buckets) * 0.025,
            f"{bkt}",
            ha="center",
            va="bottom",
            fontsize=8.5,
            fontweight="bold",
            color="#15803D",
        )

    h1, l1 = ax2.get_legend_handles_labels()
    h2, l2 = ax2_r.get_legend_handles_labels()
    ax2.legend(h1 + h2, l1 + l2, loc="upper center", fontsize=8.5, ncol=2)

    fig.tight_layout(pad=1.8)
    fig.savefig(out_path, dpi=300)
    plt.close(fig)


def main() -> None:
    """Chạy toàn bộ thực nghiệm, xuất CSV và biểu đồ độ phân giải 300 DPI."""
    print(f"Môi trường đo: Python {platform.python_version()} | {platform.platform()}")
    # Chạy khảo sát cell_size trước khi chạy Brute-Force N=2000 để giữ xung CPU ổn định
    cell_rows = run_cell_size_experiment(entity_count=1000)
    time.sleep(1.0)
    scaling_rows = run_scaling_experiment()

    scaling_csv = RESULTS_DIR / "collision_benchmark.csv"
    cell_csv = RESULTS_DIR / "cell_size_benchmark.csv"
    scaling_png = RESULTS_DIR / "chart_collision_scaling.png"
    cell_png = RESULTS_DIR / "chart_cell_size_tuning.png"

    _save_csv(scaling_csv, scaling_rows)
    _save_csv(cell_csv, cell_rows)
    _plot_scaling(scaling_rows, scaling_png)
    _plot_cell_size(cell_rows, cell_png)

    print("\n=== THÍ NGHIỆM 1: BRUTE-FORCE O(N^2) vs SPATIAL HASH GRID (64px) ===")
    header = (
        f"{'N':>5} | {'Brute(ms)':>10} | {'Spatial(ms)':>11} | "
        f"{'Tăng tốc':>9} | {'Brute chk':>10} | {'Spatial chk':>11} | {'Khớp':>6}"
    )
    print(header)
    print("-" * len(header))
    for r in scaling_rows:
        print(
            f"{r['entity_count']:>5} | {r['brute_ms']:>10.3f} | "
            f"{r['spatial_ms']:>11.3f} | {r['speedup']:>8.2f}x | "
            f"{r['brute_checks']:>10,} | {r['spatial_checks']:>11,} | "
            f"{r['pairs_matched']:>6}"
        )

    print("\n=== THÍ NGHIỆM 2: KHẢO SÁT CELL_SIZE TẠI N = 1.000 ===")
    for r in cell_rows:
        print(
            f"cell={r['cell_size_px']:>3}px | avg={r['avg_ms']:.3f} ms | "
            f"checks={r['avg_checks']:,} | buckets={r['active_buckets']} | "
            f"peak={r['peak_kb']:.1f} KB"
        )
    print(f"\nĐã xuất kết quả CSV & biểu đồ PNG vào: {RESULTS_DIR}")


if __name__ == "__main__":
    main()

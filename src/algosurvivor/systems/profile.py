"""Quản lý hồ sơ người chơi, DataBit, 5 Skin, 4 Nâng cấp lõi vĩnh viễn và cài đặt."""

from __future__ import annotations

import contextlib
import json
from dataclasses import dataclass
from pathlib import Path

from algosurvivor.config import (
    AMBER_NEON,
    CYAN_NEON,
    DIFFICULTY_PRESETS,
    FPS_PRESETS,
    GOLD_NEON,
    GREEN_NEON,
    PURPLE_NEON,
    RED_NEON,
    ROOT_DIR,
    TARGET_FPS,
    TEAL_NEON,
)

DEFAULT_PROFILE_PATH = ROOT_DIR / "save_data.json"
MAX_META_LEVEL = 5

STARTER_WEAPON_KEYS: tuple[str, ...] = (
    "binary_pulse",
    "stack_shield",
    "queue_turret",
    "bfs_shockwave",
    "recursion_boomerang",
    "hash_lightning",
)


@dataclass(frozen=True, slots=True)
class SkinSpec:
    """Đặc tả một ngoại hình hình học cho Nhân Kernel trong cửa hàng Skin."""

    skin_id: str
    name: str
    price: int
    primary_color: tuple[int, int, int]
    secondary_color: tuple[int, int, int]
    shape_style: str
    description: str


@dataclass(frozen=True, slots=True)
class MetaUpgradeSpec:
    """Đặc tả một nâng cấp lõi vĩnh viễn mua bằng DataBit trong ShopState."""

    upgrade_id: str
    name: str
    effect_label: str
    description: str
    costs: tuple[int, int, int, int, int]
    color: tuple[int, int, int]


SKIN_CATALOG: tuple[SkinSpec, ...] = (
    SkinSpec(
        skin_id="kernel_core",
        name="Kernel Core",
        price=0,
        primary_color=CYAN_NEON,
        secondary_color=(56, 189, 248),
        shape_style="hex",
        description=(
            "Khối lục giác cơ bản cân đối, rõ nét và dễ quan sát khi di chuyển."
        ),
    ),
    SkinSpec(
        skin_id="cyber_hex",
        name="Cyber Hex",
        price=150,
        primary_color=GREEN_NEON,
        secondary_color=TEAL_NEON,
        shape_style="double_hex",
        description=(
            "Khối lục giác hai lớp màu xanh lá nổi bật trên cả hai nền Sáng/Tối."
        ),
    ),
    SkinSpec(
        skin_id="quantum_star",
        name="Quantum Star",
        price=280,
        primary_color=PURPLE_NEON,
        secondary_color=CYAN_NEON,
        shape_style="star8",
        description="Hình ngôi sao 8 cánh màu tím dễ nhận biết giữa đám đông kẻ địch.",
    ),
    SkinSpec(
        skin_id="matrix_prism",
        name="Matrix Prism",
        price=420,
        primary_color=TEAL_NEON,
        secondary_color=AMBER_NEON,
        shape_style="prism",
        description="Khối thoi 4 đỉnh gọn gàng phù hợp lối chơi di chuyển linh hoạt.",
    ),
    SkinSpec(
        skin_id="golden_architect",
        name="Golden Architect",
        price=600,
        primary_color=GOLD_NEON,
        secondary_color=AMBER_NEON,
        shape_style="architect",
        description=(
            "Khối đa giác 12 cạnh màu vàng dành cho người chơi tích lũy nhiều điểm."
        ),
    ),
)

META_UPGRADES: tuple[MetaUpgradeSpec, ...] = (
    MetaUpgradeSpec(
        upgrade_id="max_hp",
        name="Tăng Máu Tối đa",
        effect_label="+12 HP / cấp",
        description="Tăng lượng máu ban đầu của nhân vật trong mọi chế độ chơi.",
        costs=(60, 110, 170, 240, 320),
        color=RED_NEON,
    ),
    MetaUpgradeSpec(
        upgrade_id="move_speed",
        name="Tăng Tốc độ Di chuyển",
        effect_label="+5% tốc độ / cấp",
        description="Giúp nhân vật di chuyển 8 hướng nhanh hơn để tránh vòng vây.",
        costs=(60, 110, 170, 240, 320),
        color=CYAN_NEON,
    ),
    MetaUpgradeSpec(
        upgrade_id="pickup_range",
        name="Mở rộng Tầm hút",
        effect_label="+16% tầm hút / cấp",
        description="Thu thập điểm kinh nghiệm và vật phẩm từ khoảng cách xa hơn.",
        costs=(55, 100, 155, 220, 300),
        color=GREEN_NEON,
    ),
    MetaUpgradeSpec(
        upgrade_id="dash_cdr",
        name="Giảm Hồi chiêu Lướt né",
        effect_label="-10% chờ / cấp",
        description="Rút ngắn thời gian chờ giữa hai lần bấm phím lướt né nhanh.",
        costs=(70, 125, 190, 265, 350),
        color=TEAL_NEON,
    ),
)

SKIN_MAP: dict[str, SkinSpec] = {s.skin_id: s for s in SKIN_CATALOG}
META_MAP: dict[str, MetaUpgradeSpec] = {m.upgrade_id: m for m in META_UPGRADES}


def get_skin_spec(skin_id: str) -> SkinSpec:
    """Lấy thông tin Skin theo mã, tự quay về Kernel Core nếu mã không hợp lệ."""
    return SKIN_MAP.get(skin_id, SKIN_CATALOG[0])


def format_fps_label(fps: int) -> str:
    """Định dạng nhãn giới hạn FPS hiển thị trên giao diện."""
    return "MAX" if fps <= 0 else str(fps)


class ProfileStore:
    """Lưu trữ tiến trình cá nhân bằng JSON cục bộ ngoài phạm vi đồng bộ Git."""

    def __init__(self, save_path: Path | None = None) -> None:
        self.save_path: Path = save_path or DEFAULT_PROFILE_PATH
        self.databits: int = 100
        self.unlocked_skins: list[str] = ["kernel_core"]
        self.equipped_skin: str = "kernel_core"
        self.meta_levels: dict[str, int] = {m.upgrade_id: 0 for m in META_UPGRADES}
        self.theme_mode: str = "dark"
        self.sound_muted: bool = False
        self.target_fps: int = TARGET_FPS
        self.difficulty: str = "normal"
        self.starter_weapon: str = "binary_pulse"
        self.best_score: int = 0
        self.best_time_sec: float = 0.0
        self.total_kills: int = 0
        self.load()

    def load(self) -> None:
        """Đọc hồ sơ từ tệp JSON cục bộ, tự phục hồi an toàn nếu tệp chưa tồn tại."""
        if not self.save_path.exists():
            return
        try:
            raw = json.loads(self.save_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return
        if not isinstance(raw, dict):
            return

        self.databits = max(0, int(raw.get("databits", 100)))
        unlocked = raw.get("unlocked_skins", ["kernel_core"])
        if isinstance(unlocked, list):
            valid = [s for s in unlocked if isinstance(s, str) and s in SKIN_MAP]
            if "kernel_core" not in valid:
                valid.insert(0, "kernel_core")
            self.unlocked_skins = valid
        equipped = str(raw.get("equipped_skin", "kernel_core"))
        self.equipped_skin = (
            equipped if equipped in self.unlocked_skins else "kernel_core"
        )
        raw_meta = raw.get("meta_levels", {})
        if isinstance(raw_meta, dict):
            for mid in self.meta_levels:
                val = int(raw_meta.get(mid, 0))
                self.meta_levels[mid] = max(0, min(MAX_META_LEVEL, val))
        mode = str(raw.get("theme_mode", "dark"))
        self.theme_mode = "light" if mode == "light" else "dark"
        self.sound_muted = bool(raw.get("sound_muted", False))
        raw_fps = int(raw.get("target_fps", TARGET_FPS))
        self.target_fps = raw_fps if raw_fps in FPS_PRESETS else TARGET_FPS
        diff = str(raw.get("difficulty", "normal"))
        self.difficulty = diff if diff in DIFFICULTY_PRESETS else "normal"
        starter = str(raw.get("starter_weapon", "binary_pulse"))
        self.starter_weapon = (
            starter if starter in STARTER_WEAPON_KEYS else "binary_pulse"
        )
        self.best_score = max(0, int(raw.get("best_score", 0)))
        self.best_time_sec = max(0.0, float(raw.get("best_time_sec", 0.0)))
        self.total_kills = max(0, int(raw.get("total_kills", 0)))

    def save(self) -> None:
        """Ghi hồ sơ hiện tại xuống tệp JSON cục bộ."""
        payload = {
            "databits": self.databits,
            "unlocked_skins": self.unlocked_skins,
            "equipped_skin": self.equipped_skin,
            "meta_levels": self.meta_levels,
            "theme_mode": self.theme_mode,
            "sound_muted": self.sound_muted,
            "target_fps": self.target_fps,
            "difficulty": self.difficulty,
            "starter_weapon": self.starter_weapon,
            "best_score": self.best_score,
            "best_time_sec": round(self.best_time_sec, 1),
            "total_kills": self.total_kills,
        }
        with contextlib.suppress(OSError):
            self.save_path.write_text(
                json.dumps(payload, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )

    def is_unlocked(self, skin_id: str) -> bool:
        """Kiểm tra Skin đã được mở khóa hay chưa."""
        return skin_id in self.unlocked_skins

    def buy_skin(self, skin_id: str) -> bool:
        """Mua Skin bằng DataBit và tự động trang bị nếu giao dịch thành công."""
        spec = SKIN_MAP.get(skin_id)
        if spec is None:
            return False
        if self.is_unlocked(skin_id):
            self.equipped_skin = skin_id
            self.save()
            return True
        if self.databits < spec.price:
            return False
        self.databits -= spec.price
        self.unlocked_skins.append(skin_id)
        self.equipped_skin = skin_id
        self.save()
        return True

    def equip_skin(self, skin_id: str) -> bool:
        """Trang bị Skin đã sở hữu."""
        if not self.is_unlocked(skin_id):
            return False
        self.equipped_skin = skin_id
        self.save()
        return True

    def get_meta_level(self, upgrade_id: str) -> int:
        """Lấy cấp độ hiện tại của một nâng cấp lõi vĩnh viễn."""
        return self.meta_levels.get(upgrade_id, 0)

    def get_meta_cost(self, upgrade_id: str) -> int | None:
        """Trả về giá nâng cấp tiếp theo hoặc None nếu đã đạt Max Level 5."""
        spec = META_MAP.get(upgrade_id)
        if spec is None:
            return None
        lvl = self.get_meta_level(upgrade_id)
        if lvl >= MAX_META_LEVEL:
            return None
        return spec.costs[lvl]

    def buy_meta_upgrade(self, upgrade_id: str) -> bool:
        """Mua thêm 1 cấp Nâng cấp lõi vĩnh viễn bằng DataBit."""
        cost = self.get_meta_cost(upgrade_id)
        if cost is None or self.databits < cost:
            return False
        self.databits -= cost
        self.meta_levels[upgrade_id] = self.get_meta_level(upgrade_id) + 1
        self.save()
        return True

    def add_databits(self, amount: int) -> None:
        """Cộng thêm tiền tệ DataBit và lưu xuống đĩa."""
        if amount <= 0:
            return
        self.databits += amount
        self.save()

    def set_theme_mode(self, mode: str) -> None:
        """Lưu lựa chọn giao diện Sáng hoặc Tối."""
        self.theme_mode = "light" if mode == "light" else "dark"
        self.save()

    def set_difficulty(self, difficulty: str) -> None:
        """Lưu mức độ khó đang chọn."""
        if difficulty in DIFFICULTY_PRESETS:
            self.difficulty = difficulty
            self.save()

    def set_starter_weapon(self, weapon_key: str) -> None:
        """Lưu vũ khí khởi đầu đã chọn tại Menu."""
        if weapon_key in STARTER_WEAPON_KEYS:
            self.starter_weapon = weapon_key
            self.save()

    def toggle_sound_muted(self) -> bool:
        """Đảo trạng thái tắt/mở âm thanh và lưu cài đặt."""
        self.sound_muted = not self.sound_muted
        self.save()
        return self.sound_muted

    def set_target_fps(self, fps: int) -> int:
        """Lưu giới hạn FPS mục tiêu (60, 120, 144 hoặc 0 cho MAX)."""
        self.target_fps = fps if fps in FPS_PRESETS else TARGET_FPS
        self.save()
        return self.target_fps

    def cycle_target_fps(self) -> int:
        """Chuyển vòng qua các mức FPS chuẩn: 60 -> 120 -> 144 -> MAX."""
        idx = (
            FPS_PRESETS.index(self.target_fps) if self.target_fps in FPS_PRESETS else 0
        )
        return self.set_target_fps(FPS_PRESETS[(idx + 1) % len(FPS_PRESETS)])

    def record_run(
        self, score: int, elapsed_sec: float, kills: int, earned_bits: int
    ) -> None:
        """Cập nhật kỷ lục cá nhân và cộng DataBit nhận được sau ván chơi."""
        self.databits += max(0, earned_bits)
        self.total_kills += max(0, kills)
        if score > self.best_score:
            self.best_score = score
        if elapsed_sec > self.best_time_sec:
            self.best_time_sec = elapsed_sec
        self.save()


PROFILE_STORE = ProfileStore()

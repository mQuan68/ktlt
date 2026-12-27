"""Cấu hình toàn cục, hằng số vật lý và bảng màu Neon Vector 2D cho AlgoSurvivor."""

from __future__ import annotations

from pathlib import Path

# Đường dẫn thư mục gốc dự án và thư mục dữ liệu JSON
ROOT_DIR = Path(__file__).resolve().parents[2]
DATA_DIR = ROOT_DIR / "data"

# Thông số cửa sổ và thế giới trò chơi (bản đồ RAM 2D)
SCREEN_WIDTH = 1280
SCREEN_HEIGHT = 720
WINDOW_TITLE = "AlgoSurvivor"

WORLD_WIDTH = 2400
WORLD_HEIGHT = 2400
GRID_TILE_SIZE = 64

# Thông số vòng lặp game và ổn định vật lý
TARGET_FPS = 60
FPS_PRESETS: tuple[int, ...] = (60, 120, 144, 0)  # 0 = Không giới hạn (MAX)
MAX_DT = 0.05  # Kẹp delta-time tối đa 50 ms để chống lỗi tunneling
DEFAULT_CELL_SIZE = 64.0

# Thông số ván chơi tiêu chuẩn (3 phút sinh tồn + 2 Mini-Boss + Boss cuối)
MATCH_DURATION_SEC = 180.0
MINIBOSS_1_TIME_SEC = 60.0
MINIBOSS_2_TIME_SEC = 120.0
BOSS_SPAWN_TIME_SEC = 150.0
MAX_WEAPON_LEVEL = 5

# Ba mức độ khó cân bằng theo đối tượng người chơi (THCS, THPT, Cao thủ)
DIFFICULTY_PRESETS: dict[str, dict[str, float | str]] = {
    "easy": {
        "label": "DỄ",
        "hp_mult": 0.78,
        "dmg_mult": 0.78,
        "spawn_mult": 0.85,
        "bit_mult": 0.85,
    },
    "normal": {
        "label": "CHUẨN",
        "hp_mult": 1.0,
        "dmg_mult": 1.0,
        "spawn_mult": 1.0,
        "bit_mult": 1.0,
    },
    "hard": {
        "label": "THỬ THÁCH",
        "hp_mult": 1.35,
        "dmg_mult": 1.25,
        "spawn_mult": 1.25,
        "bit_mult": 1.30,
    },
}

# Bảng màu 2D mặc định cho chế độ giao diện Tối
BG_COLOR = (8, 12, 24)
GRID_COLOR = (17, 27, 48)
GRID_MAJOR_COLOR = (27, 44, 78)
BORDER_WORLD_COLOR = (0, 229, 255)

CYAN_NEON = (0, 229, 255)
BLUE_NEON = (56, 189, 248)
GREEN_NEON = (0, 255, 157)
AMBER_NEON = (255, 138, 0)
PURPLE_NEON = (184, 41, 255)
RED_NEON = (255, 42, 95)
PINK_NEON = (255, 77, 148)
TEAL_NEON = (45, 212, 191)
GOLD_NEON = (255, 215, 0)

WHITE_TEXT = (241, 245, 249)
MUTED_TEXT = (148, 163, 184)
DARK_TEXT = (15, 23, 42)

PANEL_BG = (13, 20, 38)
PANEL_BG_ALT = (19, 29, 52)
PANEL_BORDER = (0, 229, 255)
CARD_BG = (16, 26, 48)
CARD_HOVER_BG = (26, 42, 76)

# Phông chữ ưu tiên hỗ trợ đầy đủ Unicode tiếng Việt trên Windows / Linux / macOS
UI_FONT_CANDIDATES = ["segoeui", "arial", "tahoma", "dejavusans"]
MONO_FONT_CANDIDATES = ["consolas", "dejavusansmono", "couriernew"]

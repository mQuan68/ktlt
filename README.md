# AlgoSurvivor - Lập trình game 2D với Python

> **Học phần:** Kỹ thuật lập trình - Cao học K36, Khoa Công nghệ Thông tin, Trường Đại học Sư phạm Hà Nội  
> **Chuyên đề 33:** Lập trình game 2D với Python  
> **Nhóm thực hiện:** Nhóm 6  
> **Giảng viên hướng dẫn:** TS. Đặng Thành Trung

---

## 1. Giới thiệu

Kho mã nguồn này gồm hai chương trình minh họa phục vụ báo cáo **Chuyên đề 33: Lập trình game 2D với Python**, tập trung vào bốn kỹ thuật cốt lõi gồm vòng lặp game, xử lý sự kiện, phát hiện va chạm và quản lý trạng thái, kết hợp hỗ trợ ôn tập môn Tin học cấp THCS và THPT:

1. **Chương trình 1 - Trò chơi 2D `AlgoSurvivor` (`main.py`, `src/algosurvivor/`):**
   - Trò chơi hành động sinh tồn 2D góc nhìn từ trên xuống xây dựng bằng `pygame-ce`, hỗ trợ chuyển đổi trực tiếp giữa giao diện Tối và giao diện Sáng (`F4`, thuận tiện khi trình chiếu lớp học) cùng tùy chọn giới hạn khung hình `60 / 120 / 144 FPS` (`F5`).
   - Hình ảnh các đối tượng 2D (nhân vật, kẻ địch, đạn, vật phẩm, biểu tượng vũ khí) được dựng từ các khối hình học cơ bản bằng tệp Python (`tools/generate_assets.py`) rồi lưu sẵn dưới dạng tệp ảnh PNG nhỏ gọn trong `assets/sprites/`, giúp hiển thị ổn định ở tốc độ khung hình cao và không phụ thuộc nguồn ảnh bên ngoài.
   - Cho phép chọn cấp học **THCS** hoặc **THPT** với bộ 50 câu hỏi trắc nghiệm JSON bám sát Chương trình GDPT 2018 (tự động đảo vị trí đáp án A, B, C mỗi lượt hỏi), chọn 1 trong 6 vũ khí khởi đầu và 3 mức độ khó.
   - **6 vũ khí mô phỏng khái niệm Tin học** (tối đa cấp 5) kèm **3 công thức kết hợp tiến hóa**: `Binary Pulse` (nhị phân 0/1), `Stack Shield` (ngăn xếp LIFO), `Queue Turret` (hàng đợi FIFO dùng `collections.deque`), `BFS Shockwave` (duyệt rộng BFS), `Recursion Blade` (đệ quy quay lui) và `Hash Lightning` (bảng băm tra cứu `O(1)`), có gợi ý và thanh theo dõi tiến độ tiến hóa ngay trên màn hình nâng cấp.
   - Tích hợp các phím kiểm tra kỹ thuật trực tiếp trong trận: `F1` bật hiển thị lưới `Spatial Hash Grid`, vòng va chạm và thông số thời gian thực; `F2` đổi trực tiếp giữa `Brute-Force O(N^2)` và `Spatial Hash Grid`; `F3` thêm nhanh đối tượng để kiểm tra tải.

2. **Chương trình 2 - Đo và so sánh hiệu năng va chạm (`benchmarks/`):**
   - **Ứng dụng trực quan `collision_lab.py`:** Mô phỏng từ 100 đến 2.000 hình tròn di chuyển liên tục, cho phép bấm phím `SPACE` để đổi trực tiếp giữa `Brute-Force O(N^2)` và `Spatial Hash Grid`, quan sát tốc độ FPS, thời gian xử lý va chạm và số phép so sánh.
   - **Tệp đo tự động `run_experiments.py`:** Chạy thực nghiệm cố định `seed = 42` qua 7 quy mô từ 50 đến 2.000 đối tượng và khảo sát 5 kích thước ô lưới `cell_size` (32 px đến 128 px), xuất bảng số liệu CSV và biểu đồ 300 DPI tại `benchmarks/results/`.

---

## 2. Yêu cầu hệ thống

| Thành phần | Phiên bản yêu cầu |
| :--- | :--- |
| **Python** | Từ `3.10` trở lên (khuyến nghị `3.12`) |
| **Thư viện chính** | `pygame-ce >= 2.5.0`, `matplotlib >= 3.9.0` |
| **Kiểm thử và chuẩn mã** | `pytest >= 8.0.0`, `ruff >= 0.8.0` |

---

## 3. Hướng dẫn cài đặt và chạy chương trình

```bash
# 1. Tải kho mã nguồn
git clone https://github.com/mQuan68/ktlt.git
cd ktlt

# 2. Tạo và kích hoạt môi trường ảo
# Trên Windows PowerShell:
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1

# Trên macOS hoặc Linux:
python3 -m venv .venv
source .venv/bin/activate

# 3. Cài đặt các thư viện cần thiết
pip install -r requirements.txt

# 4. Chạy Chương trình 1: Trò chơi AlgoSurvivor
python main.py

# 5. Chạy Chương trình 2: Đo hiệu năng va chạm trực quan & xuất số liệu tự động
python -m benchmarks.collision_lab
python -m benchmarks.run_experiments

# 6. Chạy kiểm thử đơn vị và kiểm tra chuẩn PEP 8
pytest -v
ruff check .
```

---

## 4. Tóm tắt kết quả thực nghiệm va chạm

Đo thời gian xử lý trung vị (`median`) trên Python 3.12.6, Windows 10 với `seed = 42` và `cell_size = 64 px` trong khung `1280 x 720`:

| Quy mô `N` | Brute-Force (ms) | Spatial Hash (ms) | Hệ số tăng tốc | Phép so sánh Brute / Spatial | Cặp va chạm khớp |
| :---: | :---: | :---: | :---: | :---: | :---: |
| `50` | `0.207` | `0.044` | `4.72x` | `1,225` / `10` | `0` |
| `100` | `0.952` | `0.089` | `10.72x` | `4,950` / `46` | `2` |
| `250` | `6.477` | `0.315` | `20.54x` | `31,125` / `280` | `19` |
| `500` | `26.663` | `0.804` | `33.17x` | `124,750` / `1,144` | `72` |
| `1,000` | `123.778` | `2.164` | `57.19x` | `499,500` / `4,797` | `297` |
| `1,500` | `287.344` | `4.945` | `58.11x` | `1,124,250` / `10,638` | `711` |
| `2,000` | `477.538` | `6.930` | `68.91x` | `1,999,000` / `18,851` | `1,259` |

---

## 5. Phím điều khiển trong `AlgoSurvivor`

| Phím | Chức năng |
| :---: | :--- |
| `W`, `A`, `S`, `D` hoặc phím mũi tên | Di chuyển nhân vật theo 8 hướng |
| `SPACE` hoặc `SHIFT` | Lướt né nhanh (có thời gian hồi chiêu) |
| `1`, `2`, `3` hoặc chuột trái | Chọn đáp án câu hỏi Tin học và chọn thẻ nâng cấp vũ khí |
| `TAB` | Đổi vũ khí khởi đầu ở Menu hoặc chuyển mục trong Cửa hàng |
| `S` / `O` tại Menu chính | Mở Cửa hàng trang phục và nâng cấp / Mở bảng Cài đặt |
| `P` hoặc `ESC` | Tạm dừng trò chơi |
| `H` khi đang chơi | Bật hoặc tắt bảng nhắc phím tắt ở góc dưới trái |
| `F1` | Bật hoặc tắt hiển thị lưới `Spatial Hash`, vòng va chạm và bảng thông số |
| `F2` | Đổi trực tiếp thuật toán va chạm `Brute-Force O(N^2)` và `Spatial Hash Grid` |
| `F3` | Thêm nhanh đàn kẻ địch để kiểm tra tải |
| `F4` | Đổi giao diện Tối và Sáng |
| `F5` | Đổi giới hạn tốc độ khung hình (`60 / 120 / 144 / MAX FPS`) |
| `M` | Tắt hoặc bật âm thanh |

---

## 6. Cấu trúc thư mục

```text
ktlt/
├── main.py                  # Điểm khởi chạy trò chơi AlgoSurvivor
├── pyproject.toml           # Cấu hình dự án, pytest và ruff
├── requirements.txt         # Danh sách thư viện phụ thuộc
├── README.md                # Hướng dẫn cài đặt và sử dụng
├── assets/                  # Các hình vẽ 2D dạng PNG nhỏ gọn dựng từ hình học cơ bản
├── tools/                   # Tệp Python tạo bộ hình ảnh PNG (generate_assets.py)
├── data/                    # Ngân hàng 50 câu hỏi Tin học THCS và THPT (JSON)
├── src/algosurvivor/
│   ├── core/                # Vòng lặp game, FSM, va chạm, Spatial Hash, Object Pool
│   ├── entities/            # Nhân vật, kẻ địch, 6 vũ khí thuật toán, đạn và hạt
│   ├── states/              # 6 màn hình: Menu, Shop, Playing, LevelUp, Pause, Result
│   ├── systems/             # Sinh đợt quái, ngân hàng câu hỏi, âm thanh, lưu hồ sơ
│   └── ui/                  # Quản lý giao diện Sáng/Tối, HUD, Minimap và bảng thông số
├── benchmarks/              # Chương trình 2 đo hiệu năng va chạm và thư mục kết quả
└── tests/                   # Bộ kiểm thử đơn vị pytest
```

---

## 7. Thành viên Nhóm 6

| STT | Mã học viên | Họ và tên | Vai trò |
| :-: | :---: | :--- | :--- |
| 1 | `836151326` | Đỗ Minh Quân | Nhóm trưởng |
| 2 | `836151322` | Đoàn Thị Hương | Thành viên |
| 3 | `836151332` | Nguyễn Thị Lan | Thành viên |
| 4 | `836151323` | Nguyễn Kiều Minh | Thành viên |

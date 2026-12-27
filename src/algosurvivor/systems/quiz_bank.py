"""Bộ nạp, kiểm định và xáo trộn phương án A/B/C cho ngân hàng câu hỏi THCS/THPT."""

from __future__ import annotations

import json
import random
from dataclasses import dataclass
from pathlib import Path

from algosurvivor.config import DATA_DIR


@dataclass(frozen=True, slots=True)
class QuizQuestion:
    """Một câu hỏi trắc nghiệm ngắn hiển thị trong màn hình lên cấp."""

    question_id: str
    topic: str
    prompt: str
    options: tuple[str, str, str]
    answer_index: int
    explanation: str


class QuizBank:
    """Nạp dữ liệu JSON, rút câu không lặp và xáo trộn tự động đáp án A/B/C."""

    def __init__(self, level: str = "THCS", data_dir: Path | None = None) -> None:
        normalized = level.upper()
        if normalized not in {"THCS", "THPT"}:
            raise ValueError(
                f"Cấp học không hợp lệ: {level!r}. Chỉ nhận 'THCS' hoặc 'THPT'."
            )
        self.level: str = normalized
        base_dir = data_dir or DATA_DIR
        filename = (
            "questions_thcs.json" if normalized == "THCS" else "questions_thpt.json"
        )
        self.file_path: Path = base_dir / filename
        self.questions: list[QuizQuestion] = self._load_and_validate(self.file_path)
        self._deck: list[QuizQuestion] = []
        self._refill_deck()

    @staticmethod
    def _load_and_validate(path: Path) -> list[QuizQuestion]:
        if not path.exists():
            raise FileNotFoundError(f"Không tìm thấy tệp câu hỏi: {path}")
        raw = json.loads(path.read_text(encoding="utf-8"))
        items = raw.get("questions", [])
        if not isinstance(items, list) or not items:
            raise ValueError(f"Tệp câu hỏi {path.name} không có dữ liệu hợp lệ.")

        validated: list[QuizQuestion] = []
        for idx, item in enumerate(items):
            options = item.get("options", [])
            answer_index = item.get("answer_index")
            if not isinstance(options, list) or len(options) != 3:
                raise ValueError(f"Câu hỏi thứ {idx + 1} phải có đúng 3 lựa chọn.")
            if not isinstance(answer_index, int) or not (0 <= answer_index < 3):
                raise ValueError(
                    f"answer_index của câu hỏi thứ {idx + 1} phải thuộc 0..2."
                )
            validated.append(
                QuizQuestion(
                    question_id=str(item["id"]),
                    topic=str(item["topic"]),
                    prompt=str(item["prompt"]),
                    options=(str(options[0]), str(options[1]), str(options[2])),
                    answer_index=answer_index,
                    explanation=str(item["explanation"]),
                )
            )
        return validated

    def _refill_deck(self) -> None:
        self._deck = list(self.questions)
        random.shuffle(self._deck)

    def next_question(self, shuffle_options: bool = True) -> QuizQuestion:
        """Lấy câu tiếp theo không lặp, mặc định xáo trộn thứ tự 3 phương án A/B/C."""
        if not self._deck:
            self._refill_deck()
        raw_q = self._deck.pop()
        if not shuffle_options:
            return raw_q

        indexed = list(enumerate(raw_q.options))
        random.shuffle(indexed)
        new_opts = (indexed[0][1], indexed[1][1], indexed[2][1])
        new_ans = next(
            pos
            for pos, (orig_i, _) in enumerate(indexed)
            if orig_i == raw_q.answer_index
        )
        return QuizQuestion(
            question_id=raw_q.question_id,
            topic=raw_q.topic,
            prompt=raw_q.prompt,
            options=new_opts,
            answer_index=new_ans,
            explanation=raw_q.explanation,
        )

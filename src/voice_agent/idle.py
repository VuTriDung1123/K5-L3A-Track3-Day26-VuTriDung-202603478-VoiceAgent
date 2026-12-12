"""Xử lý im lặng và tự động kết thúc phiên hội thoại (Bài nâng cao D).

Sau ``IDLE_TIMEOUT_SECS`` giây người dùng im lặng:
- Lần 1: bot nhắc nhẹ ("Bạn còn câu hỏi nào khác không?").
- Lần 2 liên tiếp: bot chào tạm biệt và kết thúc phiên.
Khi người dùng nói trở lại, bộ đếm được đặt lại về 0.
"""

from __future__ import annotations

from dataclasses import dataclass

IDLE_PROMPTS = {
    "vi": "Bạn còn câu hỏi nào khác không?",
    "en": "Do you have any other questions?",
}

IDLE_GOODBYES = {
    "vi": "Cảm ơn bạn đã trò chuyện cùng trợ lý sinh viên, hẹn gặp lại bạn nhé!",
    "en": "Thank you for chatting, goodbye!",
}


@dataclass
class IdleSessionController:
    language: str = "vi"
    max_prompts: int = 1
    idle_count: int = 0

    @property
    def prompt_text(self) -> str:
        return IDLE_PROMPTS.get(self.language, IDLE_PROMPTS["en"])

    @property
    def goodbye_text(self) -> str:
        return IDLE_GOODBYES.get(self.language, IDLE_GOODBYES["en"])

    def reset(self) -> None:
        self.idle_count = 0

    def on_idle(self) -> tuple[str, bool]:
        """Trả về ``(câu_nói, nên_kết_thúc)`` cho sự kiện im lặng hiện tại."""
        self.idle_count += 1
        if self.idle_count <= self.max_prompts:
            return self.prompt_text, False
        return self.goodbye_text, True

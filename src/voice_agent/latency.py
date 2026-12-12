"""Đo latency tự động cho từng lượt hội thoại (Bài nâng cao C).

Observer lắng nghe ``UserStoppedSpeakingFrame`` / ``VADUserStoppedSpeakingFrame`` và
``BotStartedSpeakingFrame`` trên pipeline Pipecat, tính độ trễ từ lúc người dùng ngừng nói
đến lúc bot bắt đầu phát tiếng, rồi ghi vào file transcript JSONL.
"""

from __future__ import annotations

import math
import time
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from pathlib import Path

from loguru import logger

from .transcript import TranscriptLogger, read_transcript


@dataclass(frozen=True)
class LatencySummary:
    count: int
    mean: float
    median: float
    p90: float
    min: float
    max: float


def percentile(values: list[float], p: float) -> float:
    """Tính phân vị ``p`` (0..100) theo nội suy tuyến tính chuẩn."""
    if not values:
        raise ValueError("Danh sách latency rỗng")
    if not 0.0 <= p <= 100.0:
        raise ValueError("Phân vị p phải nằm trong [0, 100]")
    ordered = sorted(values)
    if len(ordered) == 1:
        return ordered[0]
    rank = (p / 100.0) * (len(ordered) - 1)
    lo = math.floor(rank)
    hi = math.ceil(rank)
    if lo == hi:
        return ordered[lo]
    weight = rank - lo
    return ordered[lo] + weight * (ordered[hi] - ordered[lo])


def extract_latencies(paths: Iterable[Path]) -> list[float]:
    """Đọc mọi bản ghi ``event="turn_latency"`` từ các file transcript JSONL."""
    values: list[float] = []
    for path in paths:
        for row in read_transcript(Path(path)):
            if row.get("event") == "turn_latency" and isinstance(
                row.get("latency_secs"), (int, float)
            ):
                values.append(float(row["latency_secs"]))
    return values


def summarize_latencies(values: list[float]) -> LatencySummary:
    """Tính count, mean, median, p90, min, max cho danh sách latency (giây)."""
    if not values:
        raise ValueError("Không có dữ liệu latency nào trong transcript.")
    return LatencySummary(
        count=len(values),
        mean=round(sum(values) / len(values), 3),
        median=round(percentile(values, 50.0), 3),
        p90=round(percentile(values, 90.0), 3),
        min=round(min(values), 3),
        max=round(max(values), 3),
    )


def create_latency_observer(
    transcript: TranscriptLogger,
    clock: Callable[[], float] | None = None,
):
    """Tạo Pipecat ``BaseObserver`` đo latency mỗi lượt user -> bot.

    Import Pipecat bên trong hàm để các hàm thống kê thuần Python dùng được offline
    mà không cần tải toàn bộ Pipecat.
    """
    from pipecat.frames.frames import (
        BotStartedSpeakingFrame,
        UserStoppedSpeakingFrame,
        VADUserStoppedSpeakingFrame,
    )
    from pipecat.observers.base_observer import BaseObserver, FramePushed

    timer = clock or time.monotonic

    class TurnLatencyObserver(BaseObserver):
        def __init__(self) -> None:
            super().__init__()
            self._transcript = transcript
            self._clock = timer
            self._seen_frames: set[int] = set()
            self._user_stopped_at: float | None = None
            self._user_stopped_wall: float | None = None
            self.latencies: list[float] = []

        async def on_push_frame(self, data: FramePushed) -> None:
            frame = data.frame
            frame_id = getattr(frame, "id", None)
            if frame_id is not None:
                if frame_id in self._seen_frames:
                    return
                self._seen_frames.add(frame_id)

            if isinstance(frame, (UserStoppedSpeakingFrame, VADUserStoppedSpeakingFrame)):
                self._user_stopped_at = self._clock()
                self._user_stopped_wall = round(time.time(), 3)
            elif isinstance(frame, BotStartedSpeakingFrame) and self._user_stopped_at is not None:
                latency_secs = round(max(0.0, self._clock() - self._user_stopped_at), 3)
                self.latencies.append(latency_secs)
                self._transcript.write(
                    "metric",
                    f"turn_latency={latency_secs:.3f}s",
                    event="turn_latency",
                    latency_secs=latency_secs,
                    user_stopped_ts=self._user_stopped_wall,
                    bot_started_ts=round(time.time(), 3),
                )
                logger.info("Turn latency: {:.3f}s", latency_secs)
                self._user_stopped_at = None
                self._user_stopped_wall = None

    return TurnLatencyObserver()

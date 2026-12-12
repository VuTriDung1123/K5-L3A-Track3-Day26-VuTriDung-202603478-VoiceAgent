"""Unit tests cho các bài nâng cao B (tool lịch trực), C (latency observer), D (idle timeout)."""

from __future__ import annotations

from datetime import date
from types import SimpleNamespace

import pytest

from voice_agent.cli import main as cli_main
from voice_agent.config import ConfigError, load_config
from voice_agent.idle import IdleSessionController
from voice_agent.latency import (
    create_latency_observer,
    extract_latencies,
    percentile,
    summarize_latencies,
)
from voice_agent.prompts import build_system_prompt
from voice_agent.services import build_llm
from voice_agent.tools import (
    GET_CAMPUS_SCHEDULE,
    get_campus_schedule,
    load_schedule,
    make_schedule_handler,
    normalize_day,
    schedule_tool_schema,
)
from voice_agent.transcript import TranscriptLogger, read_transcript

from .conftest import ROOT


# ---------------------------------------------------------------------- Bonus B
def test_project_schedule_json_loads_all_weekdays():
    schedule = load_schedule(ROOT / "knowledge" / "schedule.json")
    assert set(schedule.keys()) == {
        "thu_hai",
        "thu_ba",
        "thu_tu",
        "thu_nam",
        "thu_sau",
        "thu_bay",
        "chu_nhat",
    }


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("hôm nay", "thu_hai"),
        ("ngày mai", "thu_ba"),
        ("hôm qua", "chu_nhat"),
        ("Thứ Sáu", "thu_sau"),
        ("thu 7", "thu_bay"),
        ("CN", "chu_nhat"),
        ("2026-12-16", "thu_tu"),
    ],
)
def test_normalize_day_variants(raw, expected):
    monday = date(2026, 12, 14)  # Thứ Hai
    assert normalize_day(raw, today=monday) == expected


def test_get_campus_schedule_filters_by_service():
    schedule = load_schedule(ROOT / "knowledge" / "schedule.json")
    res = get_campus_schedule(schedule, day="thứ 6", service="phòng đào tạo")
    assert res["found"] is True
    assert res["day"] == "Thứ Sáu"
    assert res["service"] == "phong_dao_tao"
    assert "16:30" in res["schedule"]["phong_dao_tao"]


def test_get_campus_schedule_unknown_day_and_service():
    schedule = load_schedule(ROOT / "knowledge" / "schedule.json")
    bad_day = get_campus_schedule(schedule, day="thứ mười")
    assert bad_day["found"] is False and bad_day["reason"] == "unknown_day"

    bad_svc = get_campus_schedule(schedule, day="thứ hai", service="quán trà sữa")
    assert bad_svc["found"] is False and bad_svc["reason"] == "unknown_service"


async def test_schedule_tool_registers_and_handles(base_env):
    cfg = load_config(base_env)
    llm = build_llm(cfg, build_system_prompt(cfg))
    schedule = load_schedule(ROOT / "knowledge" / "schedule.json")
    llm.register_function(GET_CAMPUS_SCHEDULE, make_schedule_handler(schedule))
    assert llm.has_function(GET_CAMPUS_SCHEDULE)
    assert schedule_tool_schema().name == GET_CAMPUS_SCHEDULE
    assert GET_CAMPUS_SCHEDULE in build_system_prompt(cfg)

    captured = {}

    class Params:
        arguments = {"day": "Chủ Nhật", "service": "xe buýt"}

        @staticmethod
        async def result_callback(result):
            captured.update(result)

    await make_schedule_handler(schedule)(Params())
    assert captured["found"] is True
    assert "Nghỉ" in captured["schedule"]["xe_buyt"]


# ---------------------------------------------------------------------- Bonus C
def test_percentile_and_summary():
    values = [1.0, 1.2, 1.4, 1.6, 2.0]
    assert percentile(values, 50.0) == pytest.approx(1.4)
    assert percentile(values, 90.0) == pytest.approx(1.84)
    stats = summarize_latencies(values)
    assert stats.count == 5
    assert stats.mean == pytest.approx(1.44)
    assert stats.p90 == pytest.approx(1.84)
    assert stats.min == 1.0 and stats.max == 2.0


async def test_turn_latency_observer_records_turns_and_ignores_greeting(tmp_path):
    from pipecat.frames.frames import BotStartedSpeakingFrame, UserStoppedSpeakingFrame

    now = [10.0]
    transcript = TranscriptLogger("lat1", log_dir=tmp_path)
    observer = create_latency_observer(transcript, clock=lambda: now[0])

    # Greeting trước khi người dùng nói không được tính là latency.
    greet = BotStartedSpeakingFrame()
    await observer.on_push_frame(SimpleNamespace(frame=greet))
    assert observer.latencies == []

    # Lượt 1: người dùng ngừng nói tại t=10.0, bot bắt đầu nói tại t=11.35.
    stop1 = UserStoppedSpeakingFrame()
    await observer.on_push_frame(SimpleNamespace(frame=stop1))
    # Frame đi qua processor tiếp theo (cùng frame.id) không được ghi đè lại.
    now[0] = 10.5
    await observer.on_push_frame(SimpleNamespace(frame=stop1))
    now[0] = 11.35
    start1 = BotStartedSpeakingFrame()
    await observer.on_push_frame(SimpleNamespace(frame=start1))
    # Duplicate BotStartedSpeakingFrame cũng bị bỏ qua.
    await observer.on_push_frame(SimpleNamespace(frame=start1))

    # Lượt 2: 2.1s.
    now[0] = 20.0
    await observer.on_push_frame(SimpleNamespace(frame=UserStoppedSpeakingFrame()))
    now[0] = 22.1
    await observer.on_push_frame(SimpleNamespace(frame=BotStartedSpeakingFrame()))

    assert observer.latencies == [1.35, 2.1]
    rows = read_transcript(transcript.path)
    assert len(rows) == 2
    assert extract_latencies([transcript.path]) == [1.35, 2.1]


def test_cli_latency_command(tmp_path, capsys):
    log = TranscriptLogger("sess1", log_dir=tmp_path)
    log.write("user", "xin chào")
    log.write("metric", "turn_latency=1.200s", event="turn_latency", latency_secs=1.2)
    log.write("metric", "turn_latency=1.800s", event="turn_latency", latency_secs=1.8)
    log.write("metric", "turn_latency=2.400s", event="turn_latency", latency_secs=2.4)

    rc = cli_main(["latency", str(tmp_path / "transcript-*.jsonl")])
    out = capsys.readouterr().out
    assert rc == 0
    assert "3 lượt đo" in out
    assert "1.800s" in out
    assert "2.280s" in out


def test_cli_latency_missing_file_returns_nonzero(tmp_path, capsys):
    rc = cli_main(["latency", str(tmp_path / "nope-*.jsonl")])
    assert rc == 1


# ---------------------------------------------------------------------- Bonus D
def test_idle_timeout_config_validation(base_env):
    cfg = load_config({**base_env, "IDLE_TIMEOUT_SECS": "15"})
    cfg.validate()
    assert cfg.idle_timeout_secs == 15.0
    assert cfg.summary()["idle_timeout"] == "15.0s"

    with pytest.raises(ConfigError, match="IDLE_TIMEOUT_SECS"):
        load_config({**base_env, "IDLE_TIMEOUT_SECS": "-1"}).validate()


def test_idle_session_controller_transitions():
    ctrl = IdleSessionController(language="vi")
    msg1, end1 = ctrl.on_idle()
    assert end1 is False and "câu hỏi" in msg1

    # Người dùng nói lại -> reset bộ đếm.
    ctrl.reset()
    msg2, end2 = ctrl.on_idle()
    assert end2 is False and msg2 == msg1

    # Lần im lặng thứ 2 liên tiếp -> chào tạm biệt và kết thúc.
    msg3, end3 = ctrl.on_idle()
    assert end3 is True and "hẹn gặp lại" in msg3.lower()


# ------------------------------------------------------------ Free STT/TTS + OpenRouter
def test_free_stt_tts_and_openrouter_factory(base_env):
    from voice_agent.cli import ping_provider
    from voice_agent.services import build_stt, build_tts

    cfg = load_config(
        {
            **base_env,
            "LLM_BASE_URL": "https://openrouter.ai/api/v1",
            "LLM_MODEL": "openai/gpt-4.1-mini",
            "STT_PROVIDER": "google",
            "TTS_PROVIDER": "gtts",
        }
    )
    cfg.validate()
    assert type(build_stt(cfg)).__name__ == "GoogleWebSTTService"
    assert type(build_tts(cfg)).__name__ == "GTTSService"
    summary = cfg.summary()
    assert "openrouter.ai" in summary["llm"]
    assert "google:web-speech" in summary["stt"]
    assert "gtts:gtts" in summary["tts"]
    assert ping_provider(cfg, "google")[0] is True
    assert ping_provider(cfg, "gtts")[0] is True


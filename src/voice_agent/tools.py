"""Tool (function calling) mà LLM được phép gọi.

Logic tool viết thuần Python (``search_knowledge``) để test offline; phần adapter
cho Pipecat (``knowledge_tool_schema`` + ``make_knowledge_handler``) chỉ là lớp mỏng.
"""

from __future__ import annotations

import json
import re
from datetime import date, timedelta
from pathlib import Path
from typing import Any

from loguru import logger

from .config import AgentConfig
from .knowledge import KnowledgeBase, normalize

SEARCH_KNOWLEDGE = "search_knowledge"
GET_CAMPUS_SCHEDULE = "get_campus_schedule"

WEEKDAY_KEYS = (
    "thu_hai",
    "thu_ba",
    "thu_tu",
    "thu_nam",
    "thu_sau",
    "thu_bay",
    "chu_nhat",
)

DAY_ALIASES = {
    "thu hai": "thu_hai",
    "thu 2": "thu_hai",
    "t2": "thu_hai",
    "monday": "thu_hai",
    "mon": "thu_hai",
    "thu ba": "thu_ba",
    "thu 3": "thu_ba",
    "t3": "thu_ba",
    "tuesday": "thu_ba",
    "tue": "thu_ba",
    "thu tu": "thu_tu",
    "thu 4": "thu_tu",
    "t4": "thu_tu",
    "wednesday": "thu_tu",
    "wed": "thu_tu",
    "thu nam": "thu_nam",
    "thu 5": "thu_nam",
    "t5": "thu_nam",
    "thursday": "thu_nam",
    "thurs": "thu_nam",
    "thu sau": "thu_sau",
    "thu 6": "thu_sau",
    "t6": "thu_sau",
    "friday": "thu_sau",
    "fri": "thu_sau",
    "thu bay": "thu_bay",
    "thu 7": "thu_bay",
    "t7": "thu_bay",
    "saturday": "thu_bay",
    "sat": "thu_bay",
    "chu nhat": "chu_nhat",
    "cn": "chu_nhat",
    "sunday": "chu_nhat",
    "sun": "chu_nhat",
}

SERVICE_ALIASES = {
    "phong_dao_tao": ("dao tao", "hoc vu", "bang diem", "dang ky mon", "tin chi"),
    "phong_ctsv": ("ctsv", "cong tac sinh vien", "the sinh vien", "hoc bong", "ky tuc xa"),
    "phong_y_te": ("y te", "kham suc khoe", "so cuu", "benh"),
    "xe_buyt": ("xe buyt", "bus", "xe dua don"),
    "tu_van_tam_ly": ("tam ly", "tu van"),
}


def search_knowledge(kb: KnowledgeBase, cfg: AgentConfig, query: str) -> dict[str, Any]:
    """Kết quả trả cho LLM. Luôn có ``found``; khi found=false không có dữ liệu để bịa."""
    query = (query or "").strip()
    if not query:
        return {"found": False, "reason": "empty_query", "results": []}
    hits = kb.search(query, top_k=cfg.kb_top_k, min_score=cfg.kb_min_score)
    return {
        "found": bool(hits),
        "query": query,
        "results": [h.as_dict() for h in hits],
    }


def knowledge_tool_schema():
    from pipecat.adapters.llm.schemas.function_schema import FunctionSchema

    return FunctionSchema(
        name=SEARCH_KNOWLEDGE,
        description=(
            "Tìm câu trả lời trong tài liệu nội bộ. Gọi tool này cho mọi câu hỏi kiến thức "
            "trước khi trả lời."
        ),
        properties={
            "query": {
                "type": "string",
                "description": "Câu hỏi của người dùng, viết lại ngắn gọn, đủ từ khoá.",
            }
        },
        required=["query"],
    )


def make_knowledge_handler(kb: KnowledgeBase, cfg: AgentConfig):
    async def handler(params) -> None:
        query = str(params.arguments.get("query", ""))
        result = search_knowledge(kb, cfg, query)
        logger.info(
            "tool={} query={!r} found={} top_score={}",
            SEARCH_KNOWLEDGE,
            query,
            result["found"],
            result["results"][0]["score"] if result["results"] else None,
        )
        await params.result_callback(result)

    return handler


def load_schedule(path: Path) -> dict[str, dict[str, str]]:
    """Đọc lịch làm việc các phòng ban từ file JSON."""
    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise ValueError(f"{path}: lịch làm việc phải là JSON object")
    return raw


def normalize_day(day_text: str, today: date | None = None) -> str | None:
    """Chuẩn hoá thứ/ngày (vd: 'hôm nay', 'thứ 6', '2026-12-14') về key lịch."""
    ref = today or date.today()
    cleaned = (day_text or "").strip()
    if not cleaned:
        return WEEKDAY_KEYS[ref.weekday()]
    try:
        parsed = date.fromisoformat(cleaned)
        return WEEKDAY_KEYS[parsed.weekday()]
    except ValueError:
        pass
    norm = normalize(cleaned)
    if norm in {"hom nay", "today", "nay"}:
        return WEEKDAY_KEYS[ref.weekday()]
    if norm in {"ngay mai", "mai", "tomorrow"}:
        return WEEKDAY_KEYS[(ref + timedelta(days=1)).weekday()]
    if norm in {"hom qua", "qua", "yesterday"}:
        return WEEKDAY_KEYS[(ref - timedelta(days=1)).weekday()]
    if norm in DAY_ALIASES:
        return DAY_ALIASES[norm]
    for alias, key in DAY_ALIASES.items():
        if re.search(rf"\b{re.escape(alias)}\b", norm):
            return key
    return None


def _match_service(service_text: str) -> str | None:
    norm = normalize(service_text)
    if not norm:
        return None
    for key, keywords in SERVICE_ALIASES.items():
        if norm == key.replace("_", " ") or any(kw in norm for kw in keywords):
            return key
    return None


def get_campus_schedule(
    schedule: dict[str, dict[str, str]],
    day: str = "hôm nay",
    service: str = "",
    today: date | None = None,
) -> dict[str, Any]:
    """Tra cứu lịch trực phòng ban / xe buýt theo ngày hoặc thứ trong tuần."""
    day_key = normalize_day(day, today=today)
    if day_key is None or day_key not in schedule:
        return {
            "found": False,
            "reason": "unknown_day",
            "day": day,
            "schedule": {},
        }
    day_data = dict(schedule[day_key])
    label = day_data.pop("label", day_key)
    service_clean = (service or "").strip()
    if service_clean:
        svc_key = _match_service(service_clean)
        if svc_key and svc_key in day_data:
            return {
                "found": True,
                "day": label,
                "service": svc_key,
                "schedule": {svc_key: day_data[svc_key]},
            }
        return {
            "found": False,
            "reason": "unknown_service",
            "day": label,
            "service": service_clean,
            "available_services": sorted(day_data.keys()),
        }
    return {"found": True, "day": label, "schedule": day_data}


def schedule_tool_schema():
    from pipecat.adapters.llm.schemas.function_schema import FunctionSchema

    return FunctionSchema(
        name=GET_CAMPUS_SCHEDULE,
        description=(
            "Tra cứu lịch làm việc theo ngày hoặc thứ cụ thể (hôm nay, ngày mai, thứ Hai đến "
            "Chủ Nhật, hoặc YYYY-MM-DD) của Phòng Đào tạo, Phòng CTSV, Phòng Y tế, xe buýt trường "
            "và Trung tâm Tư vấn Tâm lý."
        ),
        properties={
            "day": {
                "type": "string",
                "description": (
                    "Thứ hoặc ngày cần tra cứu, ví dụ: 'hôm nay', 'ngày mai', 'thứ Sáu', "
                    "'Chủ Nhật', hoặc '2026-12-14'."
                ),
            },
            "service": {
                "type": "string",
                "description": (
                    "Tên phòng ban hoặc dịch vụ cần xem (tuỳ chọn), ví dụ: 'phòng đào tạo', "
                    "'phòng ctsv', 'y tế', 'xe buýt', 'tư vấn tâm lý'."
                ),
            },
        },
        required=["day"],
    )


def make_schedule_handler(schedule: dict[str, dict[str, str]]):
    async def handler(params) -> None:
        day = str(params.arguments.get("day", "hôm nay"))
        service = str(params.arguments.get("service", ""))
        result = get_campus_schedule(schedule, day=day, service=service)
        logger.info(
            "tool={} day={!r} service={!r} found={}",
            GET_CAMPUS_SCHEDULE,
            day,
            service,
            result["found"],
        )
        await params.result_callback(result)

    return handler

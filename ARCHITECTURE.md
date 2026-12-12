# Voice Agent Architecture Record — Trợ lý Sinh viên

Tài liệu kiến trúc cho bài lab Day 26 — Voice Agent hỏi đáp tiếng Việt (domain Hỗ trợ Sinh viên & Đời sống Học đường). Không ghi API key trong file này. `voice-agent submission-check` fail nếu còn chữ `TODO`.

## 1. System overview

**Domain:** Trung tâm Hỗ trợ Sinh viên & Đời sống Học đường (học vụ, tín chỉ, học phí, học bổng, ký túc xá, y tế, xe buýt, thực tập, tốt nghiệp).
**Người dùng mục tiêu:** sinh viên đại học muốn tra cứu nhanh quy định học vụ, thủ tục hành chính và lịch làm việc các phòng ban bằng giọng nói tiếng Việt trên trình duyệt.
**Phạm vi trả lời:**
- **Trong phạm vi (18 mục FAQ + 7 ngày lịch trực):** giờ làm việc Phòng Đào tạo / Phòng CTSV, đăng ký tín chỉ, học lại/cải thiện, điểm chuyên cần, giấy xác nhận & bảng điểm, bảo lưu, học bổng, học phí, ký túc xá (đăng ký, giờ cổng, chi phí), cấp lại thẻ sinh viên, tài khoản email/cổng sinh viên, khám sức khỏe & BHYT, xe buýt & gửi xe, thực tập, điều kiện tốt nghiệp, hỗ trợ khẩn cấp & tư vấn tâm lý, lịch làm việc theo thứ/ngày.
- **Ngoài phạm vi:** tin tức bên ngoài (giá vàng, thời tiết, bóng đá, công thức nấu ăn…) → từ chối lịch sự, không bịa thông tin.

```mermaid
flowchart LR
    U(["🧑 Sinh viên"]) -->|giọng nói| T1["WebRTC<br/>localhost:7860/client"]
    T1 --> VAD["Silero VAD<br/>stop 0.8s + Idle 15s"]
    VAD --> STT["STT<br/>Google Web Speech · vi-VN"]
    STT --> LLM["LLM<br/>OpenRouter · openai/gpt-4.1-mini"]
    LLM <-->|"search_knowledge"| KB[("📚 knowledge/faq.md<br/>18 mục")]
    LLM <-->|"get_campus_schedule"| SCH[("🗓️ knowledge/schedule.json<br/>7 ngày")]
    LLM --> TTS["TTS<br/>gTTS · vi (PyAV PCM)"]
    TTS --> T2["WebRTC"] -->|giọng nói| U
    VAD -.->|"TurnLatencyObserver"| LOG[("📝 logs/transcript-*.jsonl")]
    LLM -.->|"user/assistant turns"| LOG

    classDef io fill:#e3f2fd,stroke:#1e88e5,color:#0d47a1
    classDef ai fill:#ede7f6,stroke:#5e35b1,color:#311b92
    classDef data fill:#fff8e1,stroke:#f9a825,color:#5d4037
    class T1,T2 io
    class VAD,STT,LLM,TTS ai
    class KB,SCH,LOG data
```

**Tính năng nâng cao đã cài đặt (từ `docs/advanced/README.md`):**
- **Bài B — Tool thứ hai (`get_campus_schedule`):** đọc lịch trực thực tế theo thứ/ngày từ `knowledge/schedule.json`, chuẩn hoá các cách gọi tiếng Việt (`hôm nay`, `ngày mai`, `thứ 6`, `CN`, ngày ISO `YYYY-MM-DD`) và lọc theo dịch vụ (`phòng đào tạo`, `phòng ctsv`, `y tế`, `xe buýt`, `tư vấn tâm lý`).
- **Bài C — Đo latency tự động (`TurnLatencyObserver` + `voice-agent latency`):** observer kế thừa `pipecat.observers.base_observer.BaseObserver`, ghi nhận mốc `UserStoppedSpeakingFrame` / `VADUserStoppedSpeakingFrame` và `BotStartedSpeakingFrame` (bỏ qua lời chào mở đầu và chống đếm trùng frame), ghi `event="turn_latency"` vào JSONL. Lệnh `voice-agent latency logs/transcript-*.jsonl` tự động tính mean, median, p90, min, max.
- **Bài D — Xử lý im lặng (`IdleSessionController` + `IDLE_TIMEOUT_SECS`):** nối với `user_idle_timeout` và sự kiện `on_user_turn_idle` của `LLMUserAggregator`; im lặng lần 1 bot hỏi *"Bạn còn câu hỏi nào khác không?"*, lần 2 liên tiếp bot chào tạm biệt và đẩy `EndFrame()` kết thúc phiên.

## 2. Thành phần và cấu hình chốt

| Thành phần | Provider / model | Tham số chính | Lý do chọn |
| --- | --- | --- | --- |
| STT | Google Web Speech (`STT_PROVIDER=google`) qua `GoogleWebSTTService` | `AGENT_LANGUAGE=vi` (`vi-VN`) | Miễn phí, không cần key riêng, nhận dạng tiếng Việt tốt (~0.8s) |
| LLM | OpenRouter (`LLM_PROVIDER=openai`, `LLM_BASE_URL=https://openrouter.ai/api/v1`, `openai/gpt-4.1-mini`) | `temperature=0.2`, `max_tokens=150` | Tận dụng key OpenRouter tiết kiệm chi phí, hỗ trợ function calling ổn định |
| TTS | Google TTS (`TTS_PROVIDER=gtts`) qua `GTTSService` + PyAV | `AGENT_LANGUAGE=vi`, `sample_rate=24000` | Miễn phí, không cần key riêng, độ trễ thấp (~0.3s), giọng tiếng Việt rõ |
| VAD / turn-taking | Silero VAD + `IdleSessionController` | `VAD_STOP_SECS=0.8`, `VAD_CONFIDENCE=0.7`, `ALLOW_INTERRUPTIONS=true`, `IDLE_TIMEOUT_SECS=15` | Không cắt lời khi ngập ngừng, cho phép ngắt lời (barge-in) và tự kết thúc khi im lặng |
| Knowledge base & Schedule | 18 mục trong `knowledge/faq.md` + 7 ngày trong `knowledge/schedule.json` | `KB_TOP_K=2`, `KB_MIN_SCORE=0.25` | Chạy offline `voice-agent eval`: tăng `KB_MIN_SCORE` từ 0.20 lên 0.25 loại bỏ false positive (95% → 100%, 20/20 câu) |

## 3. Grounding và an toàn

```mermaid
flowchart TD
    Q["Câu hỏi người dùng (STT)"] --> C{"Chào hỏi /<br/>cảm ơn / tạm biệt?"}
    C -->|có| R1["Trả lời tự nhiên<br/>không gọi tool"]
    C -->|không| T{"Hỏi lịch theo ngày/thứ<br/>hay hỏi quy định FAQ?"}
    T -->|lịch theo ngày| S2["get_campus_schedule(day, service)"]
    T -->|quy định / thủ tục| S1["search_knowledge(query)"]
    S1 --> F{"found?"}
    S2 --> F
    F -->|true| R2["Trả lời ≤ 3 câu ngắn<br/>chỉ từ dữ liệu tool<br/>không markdown/emoji"]
    F -->|false| R3["'Xin lỗi, mình chưa có<br/>thông tin này trong tài liệu.'<br/>+ gợi ý chủ đề khác"]

    classDef ok fill:#e8f5e9,stroke:#43a047,color:#1b5e20
    classDef no fill:#ffebee,stroke:#e53935,color:#b71c1c
    classDef gate fill:#fff3e0,stroke:#fb8c00,color:#e65100
    class R1,R2 ok
    class R3 no
    class C,T,F gate
```

- **Bắt buộc grounding trong system prompt (`src/voice_agent/prompts.py`):** mọi câu hỏi kiến thức phải gọi `search_knowledge`; mọi câu hỏi lịch làm việc/xe buýt theo ngày phải gọi `get_campus_schedule`; cấm bịa đặt, cấm markdown/emoji/bảng, tối đa 3 câu ngắn.
- **Xử lý `found=false`:** tool trả `{"found": false, "results": []}` không có ngữ cảnh phụ để mô hình suy đoán; prompt bắt buộc nói nguyên văn câu từ chối và gợi ý hỏi chủ đề khác.
- **Tối ưu ngưỡng `KB_MIN_SCORE`:** khi đo offline với `KB_MIN_SCORE=0.20`, câu ngoài phạm vi *"kết quả trận bóng đá tối qua đội nào thắng"* đạt điểm `0.20` do trùng từ *"kết quả"* trong câu trả lời mục học bổng; trong khi toàn bộ 16 câu trong phạm vi đều đạt `0.50–1.00`. Đặt `KB_MIN_SCORE=0.25` giúp chặn hoàn toàn false positive mà vẫn giữ 100% recall.
- **An toàn dữ liệu và bí mật:** API key chỉ đặt trong `.env` (đã nằm trong `.gitignore`), `config.summary()` che key bằng `mask_secret`, `test_release_safety.py` quét rò rỉ key trên toàn bộ source/docs. Transcript JSONL (`logs/transcript-*.jsonl`) chỉ ghi text hội thoại và metric latency, không ghi âm thanh và không ghi API key.

## 4. Thí nghiệm tuning

Đo latency thực tế tự động bằng `TurnLatencyObserver` và tổng hợp bằng lệnh `voice-agent latency logs/transcript-<session>.jsonl` trên các phiên chạy WebRTC thật (`logs/transcript-545d0dc5.jsonl`, `8aab3114`, `2857eda4` + `6bfc0bce`, `13a06158`).

| # | Thay đổi so với baseline | Latency TB (s) | Latency p90 (s) | Số lần bị cắt lời | Đúng / tổng | Nhận xét |
| --- | --- | ---: | ---: | ---: | ---: | --- |
| 0 | Baseline (`VAD_STOP_SECS=0.2`, `LLM_TEMPERATURE=0.3`, `LLM_MAX_TOKENS=300`, `KB_TOP_K=3`, `KB_MIN_SCORE=0.20`) | 3.385 | 4.119 | 0 | 4/5 | Phản hồi khá nhanh nhưng nhạy khoảng lặng; 1 câu chỉ đúng một phần do STT nghe *"bảng điểm"* thành *"làm việc"* |
| 1 | `VAD_STOP_SECS=0.6` | 3.614 | 4.270 | 0 | 10/11 | Chậm hơn +0.23s; nói vấp/lặp từ giữa câu không bị cắt lời; 1 câu bị STT nghe *"nghỉ học có phép"* thành *"giá cà phê"* |
| 2 | `VAD_STOP_SECS=0.8` | 3.830 | 5.504 | 0 | 10/11 | Thoải mái khi ngập ngừng, nhưng latency TB tăng lên 3.83s do chờ VAD lâu + câu trả lời 300 token còn dài |
| 3 | #2 + `LLM_MAX_TOKENS=150`, `LLM_TEMPERATURE=0.2`, `KB_TOP_K=2`, `KB_MIN_SCORE=0.25` | 2.936 | 3.963 | 0 | 10/10 | **Nhanh nhất và chính xác nhất:** câu trả lời ngắn gọn, giảm prompt & thời gian tổng hợp TTS; từ chối ngoài phạm vi chỉ ~1.6s |

```mermaid
%%{init: {"themeVariables": {"xyChart": {"plotColorPalette": "#5e35b1"}}}}%%
xychart-beta
    title "Latency trung bình đo thực tế theo cấu hình (giây)"
    x-axis ["#0 baseline", "#1 VAD 0.6", "#2 VAD 0.8", "#3 chốt"]
    y-axis "giây" 0 --> 4.5
    bar [3.385, 3.614, 3.830, 2.936]
```

**Kết luận cấu hình chốt và trade-off:** Chọn **cấu hình #3** (`VAD_STOP_SECS=0.8`, `LLM_TEMPERATURE=0.2`, `LLM_MAX_TOKENS=150`, `KB_TOP_K=2`, `KB_MIN_SCORE=0.25`, `IDLE_TIMEOUT_SECS=15`). Việc tăng `VAD_STOP_SECS` từ `0.2` lên `0.8` ban đầu làm tăng độ trễ thêm ~0.45s (từ 3.385s lên 3.830s), nhưng khi kết hợp giảm `LLM_MAX_TOKENS` xuống `150`, `KB_TOP_K` xuống `2` và `KB_MIN_SCORE=0.25`, độ trễ trung bình giảm mạnh xuống **2.936s** (p90 **3.963s**) — thấp hơn cả baseline — đồng thời đạt **10/10** chính xác, không cắt lời và không bịa thông tin.

## 5. Failure policy

| Tình huống | Hành vi mong muốn | Đã kiểm tra? |
| --- | --- | --- |
| Câu hỏi ngoài tài liệu | `search_knowledge` trả `found=false`; bot từ chối lịch sự và gợi ý chủ đề khác | ✅ Đạt 4/4 câu ngoài phạm vi trong cả eval offline và giọng nói thật (~1.6s/lượt, 0 câu bịa) |
| STT nghe sai / câu mơ hồ | Hỏi lại một câu ngắn hoặc chỉ trả lời phần khớp tài liệu, không bịa phần nghe sai | ✅ Đã kiểm chứng thực tế: khi STT nghe nhầm *"nghỉ học có phép"* → *"giá cà phê"* hay *"phòng đào tạo"* → *"bóng đá 8"*, bot từ chối phần sai và chỉ trả lời phần có trong KB |
| Người dùng ngắt lời (barge-in) | `ALLOW_INTERRUPTIONS=true` dừng TTS ngay khi người dùng nói chen | ✅ Đã kiểm tra và quay trong video demo (`transcript-f056a69a.jsonl`): ngắt giữa câu điều kiện tốt nghiệp để chuyển sang hỏi lịch thứ Sáu Phòng Đào tạo |
| Provider lỗi 401/429/timeout | `voice-agent check --online` phát hiện trước khi chạy | ✅ Đã kiểm tra: báo HTTP 401 khi dùng key OpenRouter cho endpoint OpenAI mặc định, báo ✓ hợp lệ sau khi cấu hình `LLM_BASE_URL` |
| Người dùng im lặng lâu | `IDLE_TIMEOUT_SECS=15`: lần 1 nhắc *"Bạn còn câu hỏi nào khác không?"*, lần 2 chào tạm biệt và kết thúc bằng `EndFrame` | ✅ Đã kiểm tra cả unit test (`tests/test_advanced.py`) và phiên WebRTC thật (`transcript-1f51da29.jsonl`, `transcript-2857eda4.jsonl`) |

## 6. Reproducibility

- **Môi trường:** Python 3.14.0 · `pipecat-ai` 1.18.0 · Windows 11 (PowerShell) · mạng Wi-Fi gia đình, server WebRTC chạy local tại `http://localhost:7860/client`.
- **Cấu hình chốt (`.env`):** `LLM_PROVIDER=openai`, `LLM_BASE_URL=https://openrouter.ai/api/v1`, `LLM_MODEL=openai/gpt-4.1-mini`, `LLM_TEMPERATURE=0.2`, `LLM_MAX_TOKENS=150`, `STT_PROVIDER=google`, `TTS_PROVIDER=gtts`, `VAD_STOP_SECS=0.8`, `VAD_CONFIDENCE=0.7`, `ALLOW_INTERRUPTIONS=true`, `KB_TOP_K=2`, `KB_MIN_SCORE=0.25`, `IDLE_TIMEOUT_SECS=15`.
- **Kiểm tra offline & unit tests:**
  ```powershell
  ruff check .
  pytest -q
  voice-agent eval
  ```
- **Chạy agent & đo latency tự động:**
  ```powershell
  voice-agent check --online
  voice-agent run
  voice-agent latency logs/transcript-*.jsonl
  ```
- **Kiểm tra nộp bài:**
  ```powershell
  voice-agent submission-check
  ```

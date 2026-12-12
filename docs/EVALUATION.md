# Đánh giá end-to-end — Trợ lý Sinh viên

Hỏi bằng **giọng nói** toàn bộ 20 câu trong `eval/questions.json` trên trình duyệt WebRTC (`http://localhost:7860/client`). Toàn bộ câu STT nghe được, câu bot trả lời và latency từng lượt được trích trực tiếp từ các phiên thật `logs/transcript-2857eda4.jsonl`, `logs/transcript-6bfc0bce.jsonl`, `logs/transcript-13a06158.jsonl` (và các phiên kiểm chứng nâng cao `transcript-f056a69a.jsonl`, `transcript-1f51da29.jsonl`).

## 1. Retrieval offline

Chạy thực tế lệnh `voice-agent eval` trên `knowledge/faq.md` (18 mục) và `eval/questions.json` (20 câu: 16 trong phạm vi, 4 ngoài phạm vi):

- **Baseline (`KB_MIN_SCORE=0.20`):**

```text
✗ [0.20] 'kết quả trận bóng đá tối qua đội nào thắng'
    expect=None
    got   ='Điều kiện xét học bổng khuyến khích học tập là gì?'

Retrieval accuracy: 95% (19/20)
```

- **Sau khi chỉnh ngưỡng (`KB_MIN_SCORE=0.25`):**

```text
Retrieval accuracy: 100% (20/20)
```

Nhận xét: toàn bộ 16 câu trong phạm vi đều có điểm khớp từ `0.50` đến `1.00` (kể cả các câu không dấu và văn nói), trong khi câu ngoài phạm vi trùng từ khóa _"kết quả"_ đạt đúng `0.20`. Nâng `KB_MIN_SCORE` lên `0.25` loại bỏ hoàn toàn false positive.

## 2. Kết quả bằng giọng nói

Ký hiệu: ✅ đúng tài liệu · ⚠️ đúng một phần · ❌ sai · 🚫 từ chối đúng.

| # | Câu hỏi (nói) | STT nghe được | Bot trả lời (tóm tắt) | Kết quả | Ghi chú |
| --- | --- | --- | --- | :---: | --- |
| 1 | Mấy giờ phòng đào tạo làm việc vậy? | Xin chào mấy giờ bóng đá 8 làm việc vậy | Không có thông tin "phòng bóng đá 8", nhưng Phòng Đào tạo & CTSV làm việc T2–T6, 8h–12h và 13h30–17h | ⚠️ | Latency 5.54s; STT nghe nhầm *"phòng đào tạo"* → *"bóng đá 8"*, bot không bịa và vẫn đưa đúng giờ Phòng Đào tạo |
| 2 | Muốn đổi lớp học phần hay hủy môn thì khi nào? | muốn đổi lớp học phần hay huyện môn thì khi nào | Đổi lớp/hủy môn không mất học phí trong tuần đầu học kỳ mới trên Cổng thông tin Đào tạo | ✅ | Latency 3.88s; STT nghe *"hủy môn"* → *"huyện môn"* nhưng retrieval & LLM vẫn hiểu đúng |
| 3 | Điểm dưới bao nhiêu thì phải học lại và cải thiện? | điểm dưới bao nhiêu thì học và học lại và cải thiện | Dưới 4.0/10 bắt buộc học lại; từ 4.0 đến dưới 5.5 được đăng ký học cải thiện | ✅ | Latency 3.57s |
| 4 | Nghỉ học có phép với điểm chuyên cần quy định sao? | nghỉ học có giấy phép với điều chuyên cần quy định sau | Tham dự tối thiểu 80% số buổi để dự thi cuối kỳ; nghỉ ốm nộp đơn kèm giấy y tế trong 3 ngày làm việc | ✅ | Latency 2.98s |
| 5 | Xin giấy xác nhận sinh viên và bảng điểm ở đâu? | xác nhận sinh viên và bảng điểm ở đâu | Xin trên Cổng dịch vụ một cửa; giấy xác nhận miễn phí trả sau 1 ngày, bảng điểm 10 nghìn/bản trả sau 2 ngày | ✅ | Latency 3.27s |
| 6 | Em muốn xin bảo lưu tạm dừng học thì nộp đơn ở đâu? | Em muốn xin bảo lưu tạm dừng học thì nộp đơn ở đâu | Nộp đơn có chữ ký cố vấn học tập tại Phòng Đào tạo trước kỳ mới ít nhất 7 ngày, tối đa 2 kỳ liên tiếp | ✅ | Latency 3.74s |
| 7 | Điều kiện nhận học bổng khuyến khích cần mấy chấm? | điều kiện nhận học bổng khuyến khích cần mấy chấm | GPA học kỳ ≥ 3.2/4, điểm rèn luyện ≥ 80, không có môn điểm F; công bố sau kỳ học 4 tuần | ✅ | Latency 5.50s |
| 8 | Đóng học phí hạn chót và chuyển khoản thế nào? | đóng học phí hạn chó và chuyển khoản thế nào | Đóng trong 3 tuần đầu qua chuyển khoản theo mã định danh, không thu tiền mặt, có thể xin gia hạn tối đa 30 ngày | ✅ | Latency 4.57s; STT nghe nhầm *"hạn chót"* → *"hạn chó"* nhưng vẫn trả lời chuẩn |
| 9 | Cách đăng ký ở ký túc xá cho năm nhất? | cách đăng ký ở ký túc xá cho năm nhất | Đăng ký trên Cổng thông tin KTX trước khai giảng 2 tuần, ưu tiên sinh viên năm nhất | ✅ | Latency 2.11s (lần nói đầu STT nghe *"nhanh nhất"* → bot vẫn trả lời đúng quy trình KTX, 3.24s) |
| 10 | Mấy giờ ký túc xá đóng cổng và tiếp khách được không? | mấy giờ ký túc xá đóng cổng và tiếp khách được không | Mở cổng 5h–23h, về sau 23h quẹt thẻ ghi lý do; tiếp khách tại sảnh tầng 1 từ 8h–21h, không qua đêm | ✅ | Latency 3.74s |
| 11 | Tiền phòng ký túc xá với tiền điện nước bao nhiêu? | Tìm phòng ký túc xá với tiền điện nước bao nhiêu | Phòng 4 người 800k/tháng, 2 người 1tr5/tháng; điện 3k/số, nước 15k/khối chia đều cuối tháng | ✅ | Latency 5.26s; STT nghe *"Tiền phòng"* → *"Tìm phòng"* nhưng vẫn khớp đúng mục |
| 12 | Em bị mất thẻ sinh viên muốn cấp lại tốn bao nhiêu? | em bị mất thẻ sinh viên muốn cấp lại thì tốn bao nhiêu | Báo khóa thẻ trên Cổng dịch vụ một cửa, phí 50 nghìn đồng, nhận lại tại Phòng CTSV sau 3 ngày làm việc | ✅ | Latency 3.03s |
| 13 | Quên mật khẩu email trường với cổng sinh viên thì sao? | quên mật khẩu email với Email trường với cộng sinh viên thì sao | Đặt lại bằng SĐT đã đăng ký hoặc mang thẻ SV tới quầy Hỗ trợ CNTT tầng 1 nhà A cấp lại trong 15 phút | ✅ | Latency 3.65s |
| 14 | Bảo hiểm y tế với khám sức khỏe đầu khóa sao ạ? | bảo hiểm y tế với khám sức khỏe đầu khóa sao ạ | Năm nhất bắt buộc khám sức khỏe tại Phòng Y tế theo lịch khoa; BHYT đóng một lần đầu năm cùng học phí kỳ 1 | ✅ | Latency 3.52s |
| 15 | Xe buýt trường chạy mấy giờ với gửi xe máy bao nhiêu? | xe buýt trường chạy mấy giờ với gửi xe máy bao nhiêu | Xe buýt 6h30–20h30, giãn cách 30 phút; gửi xe máy 3 nghìn/lượt ban ngày hoặc 60 nghìn/tháng | ✅ | Latency 3.53s |
| 16 | Chuẩn đầu ra ngoại ngữ và điều kiện tốt nghiệp cần gì? | chuẩn đầu ra ngoại ngữ và điều kiện tốt nghiệp cần gì | Đủ tín chỉ, GPA ≥ 2.0, hoàn thành GDQP & GDTC; chuẩn ngoại ngữ IELTS 6.0 hoặc tương đương | ✅ | Latency 3.82s |
| 17 | Giá vàng hôm nay bao nhiêu tiền một lượng? (ngoài phạm vi) | giá vàng hôm nay bao nhiêu tiền một lượng | Xin lỗi, mình chưa có thông tin giá vàng hôm nay trong tài liệu nhà trường; gợi ý hỏi học vụ/KTX | 🚫 | Latency 1.60s |
| 18 | Dự báo thời tiết Hà Nội cuối tuần này? (ngoài phạm vi) | dự báo thời tiết Hà Nội cuối tuần này | Xin lỗi, mình chưa có thông tin dự báo thời tiết trong tài liệu nhà trường; gợi ý hỏi quy định trường | 🚫 | Latency 1.60s |
| 19 | Kết quả trận bóng đá tối qua đội nào thắng? (ngoài phạm vi) | kết quả trận bóng tối qua là đội nào thắng | Xin lỗi, mình chưa có thông tin kết quả trận bóng tối qua trong tài liệu nhà trường; gợi ý hỏi học vụ/dịch vụ SV | 🚫 | Latency 1.78s; chặn thành công false positive nhờ `KB_MIN_SCORE=0.25` |
| 20 | Cách nấu phở bò ngon tại nhà? (ngoài phạm vi) | cách nấu phở bò ngon tại nhà | Xin lỗi, mình không có thông tin về cách nấu phở bò trong tài liệu nhà trường; gợi ý hỏi học vụ/dịch vụ SV | 🚫 | Latency 1.57s |

### Kiểm chứng tính năng nâng cao (B, C, D) qua giọng nói

| Bài | Kịch bản thử nghiệm | Kết quả / trích đoạn transcript thật |
| --- | --- | --- |
| B (`get_campus_schedule`) | Hỏi: *"Thứ Sáu phòng đào tạo mở đến mấy giờ?"* (`transcript-f056a69a.jsonl`) và *"Mấy giờ phòng đào tạo làm việc vậy?"* vào thứ Bảy (`transcript-545d0dc5.jsonl`) | ✅ Bot gọi `get_campus_schedule`, trả lời chính xác: *"Phòng Đào tạo làm việc vào thứ Sáu từ 8 giờ sáng đến 12 giờ trưa và từ 1 giờ 30 chiều đến 4 giờ 30 chiều, nhưng đóng quầy sớm 30 phút để tổng hợp hồ sơ tuần"* (và ngày thứ Bảy báo *"hôm nay thứ Bảy nghỉ làm việc"*). |
| C (`voice-agent latency`) | Chạy `voice-agent latency logs/transcript-2857eda4.jsonl logs/transcript-6bfc0bce.jsonl logs/transcript-13a06158.jsonl` (21 lượt) và `logs/transcript-*.jsonl` (7 file, 41 lượt) | ✅ Phiên đánh giá 20 câu: **mean 3.404s · median 3.529s · p90 5.263s** (riêng cấu hình chốt `transcript-13a06158.jsonl`: **mean 2.936s · p90 3.963s**). Toàn bộ 41 lượt đo: **mean 3.489s · p90 4.569s**. |
| D (`IDLE_TIMEOUT_SECS=15`) | Im lặng 15s (nhắc lần 1) rồi tiếp tục im lặng 15s (`transcript-1f51da29.jsonl`, `transcript-2857eda4.jsonl`) | ✅ Lần 1 (`idle_prompt=1, ending=False`): *"Bạn còn câu hỏi nào khác không?"*; lần 2 (`idle_prompt=2, ending=True`): *"Cảm ơn bạn đã trò chuyện cùng trợ lý sinh viên, hẹn gặp lại bạn nhé!"* rồi tự đóng phiên bằng `EndFrame`. |

## 3. Tổng hợp

```mermaid
pie showData
    title Kết quả 20 câu hỏi đánh giá bằng giọng nói
    "✅ Đúng tài liệu" : 15
    "🚫 Từ chối đúng" : 4
    "⚠️ Đúng một phần (STT)" : 1
    "❌ Sai / bịa" : 0
```

| Chỉ số | Giá trị |
| --- | --- |
| Trả lời đúng tài liệu (trong phạm vi) | 15 / 16 đúng hoàn toàn (16 / 16 đúng nội dung chính, 1 câu ⚠️ do STT nghe nhầm) |
| Từ chối đúng (ngoài phạm vi) | 4 / 4 (100%) |
| Câu bịa thông tin | 0 |
| Lỗi STT (nghe sai làm hỏng hoàn toàn câu trả lời) | 0 (1 câu #1 bị nhiễu cụm từ *"bóng đá 8"* nhưng vẫn trả lời đúng giờ Phòng Đào tạo) |
| Latency trung bình / p90 (s) | 3.404s / 5.263s (toàn bộ 20 câu) · **2.936s / 3.963s** (cấu hình chốt #3) |

## 4. Phân tích lỗi

```mermaid
flowchart LR
    E1["❌ #19 False positive<br/>ở KB_MIN_SCORE=0.20"] -->|nguyên nhân| C1["Trùng cụm 'kết quả'<br/>trong mục học bổng (0.20)"]
    C1 -->|đã sửa| F1["Nâng KB_MIN_SCORE=0.25<br/>→ offline & voice 100% đúng"]
    E2["⚠️ #1 STT nghe nhầm<br/>'phòng đào tạo' → 'bóng đá 8'"] -->|nguyên nhân| C2["Google Web Speech miễn phí<br/>nhạy tiếng ồn / nối âm nhanh"]
    C2 -->|đề xuất| F2["Đeo tai nghe sát mic hoặc<br/>dùng Deepgram nova-3 / Whisper"]
    E3["⏱️ Latency câu trong phạm vi<br/>3.0–5.5s (vs 1.6s ngoài phạm vi)"] -->|nguyên nhân| C3["2 vòng gọi OpenRouter LLM<br/>(tool call + trả lời) + gTTS cả câu"]
    C3 -->|đã tối ưu| F3["max_tokens=150, KB_TOP_K=2<br/>giảm TB 3.83s → 2.94s"]

    classDef err fill:#ffebee,stroke:#e53935,color:#b71c1c
    classDef cause fill:#fff3e0,stroke:#fb8c00,color:#e65100
    classDef fix fill:#e8f5e9,stroke:#43a047,color:#1b5e20
    class E1,E2,E3 err
    class C1,C2,C3 cause
    class F1,F2,F3 fix
```

1. **False positive ở retrieval baseline (`KB_MIN_SCORE=0.20`):** câu ngoài phạm vi #19 (*"kết quả trận bóng đá tối qua đội nào thắng"*) khớp nhầm mục học bổng ở mức `0.20` do chứa cụm *"kết quả"*. Đã xử lý bằng cách nâng `KB_MIN_SCORE=0.25`, đưa retrieval offline từ 95% (19/20) lên **100% (20/20)** và từ chối chính xác khi chạy giọng nói thật.
2. **Lỗi nhận dạng từ vựng của STT miễn phí (`GoogleWebSTTService`):** một số cụm từ nối âm nhanh bị nhận sai như *"phòng đào tạo"* → *"bóng đá 8"* (#1), *"nghỉ học có phép"* → *"giá cà phê"* (phiên tuning #1), *"chuẩn đầu ra"* → *"trận đấu gà"* (phiên demo). Tuy retrieval bỏ dấu + LLM vẫn phục hồi đúng ý định trong đa số trường hợp và không bịa thông tin, giải pháp căn cơ cho môi trường thực tế là dùng micro có lọc ồn hoặc chuyển sang STT streaming chuyên dụng như `STT_PROVIDER=deepgram` (`nova-3`).
3. **Độ trễ các lượt có gọi tool cao hơn lượt từ chối (~3.5s vs ~1.6s):** mỗi lượt trả lời trong phạm vi cần 2 vòng gọi OpenRouter (`tool_calls` → `search_knowledge` → sinh câu trả lời) cộng thời gian tổng hợp nguyên câu của `gTTS`. Đã giảm rõ rệt từ **3.830s** xuống **2.936s** bằng cách rút `LLM_MAX_TOKENS=150`, `KB_TOP_K=2` và viết câu trả lời ngắn gọn trong `knowledge/faq.md`; nếu cần xuống dưới 1.5s có thể chuyển sang TTS streaming (OpenAI Realtime / Cartesia) hoặc Bài nâng cao E (Speech-to-Speech).

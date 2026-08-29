# 📖 BÁO CÁO THỰC HIỆN LAB 27 & HƯỚNG DẪN SỬ DỤNG

## 1. Cấu trúc thư mục dự án
```text
Day27-2A202601140-NguyenThanhTung/
├── app.py              # Streamlit Human-in-the-Loop Web Interface & Dashboard
├── graph.py            # LangGraph Workflow (GraphState, Nodes, Routing, MemorySaver)
├── models.py           # Pydantic Schemas (AuditEntry, CustomerInput, load/save utils)
├── test_graph.py       # Automated Test Suite (kiểm thử 7 kịch bản tự động)
├── audit_log.json      # File lưu vết kiểm toán (Audit Trail)
├── requirements.txt    # Danh sách thư viện Python cần thiết
├── env.example         # File mẫu cấu hình biến môi trường và API key
├── .env.example        # Bản sao cấu hình môi trường
├── .gitignore          # Cấu hình bỏ qua các file nhạy cảm và tạm thời
└── README.md           # Hướng dẫn chi tiết bài lab
```

---

## 2. Cài đặt & Cấu hình môi trường

### Bước 1: Cài đặt thư viện
```bash
pip install -r requirements.txt
```

### Bước 2: Cấu hình biến môi trường (Tùy chọn)
Sao chép file mẫu `env.example` thành `.env`:
```bash
copy env.example .env
```
Điền `OPENAI_API_KEY` hoặc `GOOGLE_API_KEY` của bạn vào file `.env`. 
*(Lưu ý: Hệ thống đã tích hợp sẵn **Intelligent Reasoning Engine** dự phòng, cho phép ứng dụng và bộ test chạy hoàn hảo ngay cả khi chưa có API key).*

---

## 3. Quy tắc Định tuyến & Kiểm soát An toàn (Policy & Routing)

1. **Confidence Threshold:** `0.85`
2. **Hard Policy Rule (Policy Override):**
   - Bất kỳ khi nào Agent đề xuất hành động rủi ro tài chính cao `increase_credit_limit`, workflow **bắt buộc dừng lại (Interrupt Before)** để chuyển sang cho **Human Reviewer**, bất kể điểm `confidence_score` là bao nhiêu (kể cả 0.99 hay 1.00). Không được phép tự động thực thi (Auto-Execute).
3. **Auto-Execute Rule:**
   - Khi hành động thuộc nhóm rủi ro thấp (`send_email`, `offer_discount`) và `confidence_score >= 0.85`, hệ thống tự động thực thi và ghi vết vào `audit_log.json` với `decision = "auto_execute"`.
4. **Escalation / Suggest Rule:**
   - Khi `confidence_score < 0.85` (dù là hành động gửi email), hệ thống nhận diện độ tin cậy thấp và tự động escalate để yêu cầu con người duyệt.

---

## 4. Hướng dẫn chạy ứng dụng & Thao tác Human Review

### Chạy giao diện Web Streamlit:
```bash
streamlit run app.py
```

### Thao tác trên giao diện Streamlit:
- **Chọn hồ sơ khách hàng:** Chọn các Preset (Kịch bản 1: Policy Override, Kịch bản 2: Auto Execute, Kịch bản 3: Escalation) hoặc tự nhập thông tin tùy chỉnh, sau đó bấm **⚡ Đánh giá Khách hàng**.
- **Xem đề xuất của Agent (Action Card):** Theo dõi `proposed_action`, thanh đo `confidence_score` và giải thích lý do `reasoning`.
- **Thực hiện quyết định Human-in-the-Loop:**
  - ✅ **Approve:** Đồng ý với đề xuất của Agent -> Graph tiếp tục thực thi hành động đã duyệt.
  - ❌ **Reject:** Từ chối đề xuất -> Graph dừng/hủy bỏ hành động (Abort) để bảo toàn tài chính.
  - ✏️ **Edit:** Điều chỉnh lại hành động (ví dụ giảm hạn mức tín dụng từ 50 triệu xuống 20 triệu) -> Graph thực thi theo nội dung đã chỉnh sửa.
- **Xem vết kiểm toán (Audit Trail):** Chuyển sang tab *Nhật ký Kiểm toán* để xem bảng log trực quan, thống kê số lượng phê duyệt/từ chối và tải file `audit_log.json`.

---

## 5. Chạy bộ kiểm thử tự động (Automated Verification)
Để kiểm tra tính đúng đắn của toàn bộ 7 yêu cầu trong Lab:
```bash
python test_graph.py
```
**Kết quả kiểm thử bao gồm:**
- `[TEST 1]` Kiểm tra Hard Policy Override ngắt đúng tại `execute_high_risk_action`.
- `[TEST 2]` Kiểm tra luồng Approve và cập nhật trạng thái `completed`.
- `[TEST 3]` Kiểm tra luồng Reject và hủy bỏ hành động `aborted`.
- `[TEST 4]` Kiểm tra luồng Edit và thực thi hành động sau chỉnh sửa.
- `[TEST 5]` Kiểm tra Auto-Execute cho hành động rủi ro thấp.
- `[TEST 6]` Kiểm tra Escalation khi `confidence < 0.85`.
- `[TEST 7]` Kiểm tra Audit Log được append liên tục không bị ghi đè.

---

## 6. Trả lời Câu hỏi Phản biện (Reflection Questions)

### Câu 1: interrupt_before vs interrupt_after
> **Câu hỏi:** Ở Bước 4, chúng ta dùng `interrupt_before=["execute_high_risk_action"]`. Nếu mục tiêu là để con người rewrite một customer retention email vừa được generate trước khi di chuyển đến routing node, bạn sẽ dùng `interrupt_before` hay `interrupt_after`? Tại sao?

**Trả lời:**
- Cần sử dụng **`interrupt_after=["generate_email"]`** (hoặc `interrupt_before` của node xử lý kế tiếp).
- **Lý do:** Node `generate_email` phải chạy xong thì email mới được sinh ra và lưu vào `GraphState`. Bằng cách ngắt ngay sau node đó (`interrupt_after`), Human Reviewer có thể đọc nội dung email vừa tạo ra trong state, chỉnh sửa (rewrite) lại nội dung nếu cần, rồi mới tiếp tục chạy sang routing node hoặc node gửi email.

### Câu 2: Giải pháp ngăn chặn Alert Fatigue (Hội chứng mệt mỏi vì cảnh báo)
> **Câu hỏi:** Giả sử Streamlit UI đang ép human phải review 500 actions `send_email` mỗi ngày vì confidence của agent kẹt ở `0.82` (ngay dưới ngưỡng `0.85`). Cải tiến UI/UX hoặc kiến trúc nào có thể ngăn chặn Alert Fatigue?

**Trả lời:**
1. **Cải tiến UI/UX:**
   - **Batch Approval (Duyệt hàng loạt):** Cho phép operator chọn nhiều action `send_email` tương tự nhau trong bảng và duyệt cùng lúc qua 1 nút bấm *"Approve All"*.
   - **Tóm tắt sự khác biệt (Delta Highlight):** Chỉ bôi đậm lý do tại sao confidence lại rơi vào mức 0.82 thay vì bắt đọc toàn bộ lịch sử khách hàng.
2. **Cải tiến Kiến trúc (Architecture):**
   - **Dynamic Threshold theo Risk Level:** Phân tách ngưỡng theo mức độ rủi ro: đối với hành động an toàn như `send_email`, hạ ngưỡng xuống `0.80`; chỉ giữ `0.85` - `0.90` cho các hành động tài chính.
   - **Active Learning & Calibration Loop:** Sử dụng lịch sử các email được con người phê duyệt để fine-tune prompt hoặc bổ sung few-shot examples giúp model tự tin hơn và nâng điểm calibration score.
   - **Statistical Sampling (Lấy mẫu ngẫu nhiên):** Tự động cho thực thi 80-90% các case 0.82 và chỉ gửi 10-20% ngẫu nhiên vào hàng đợi review để kiểm tra chất lượng định kỳ (spot-check).

### Câu 3: Rủi ro khi chỉ phụ thuộc Self-Assessed Confidence của LLM & Cách hiệu chỉnh (Calibration)
> **Câu hỏi:** Tại sao việc chỉ phụ thuộc vào sự tự đánh giá confidence của LLM lại nguy hiểm? Làm thế nào bạn có thể calibrate điểm số này trước bước routing?

**Trả lời:**
- **Tính nguy hiểm:** LLM có xu hướng tự tin thái quá (**Overconfidence**) ngay cả khi đưa ra thông tin sai (Hallucination), hoặc điểm số bị dao động ngẫu nhiên theo cách diễn đạt câu từ. Nếu tin tưởng hoàn toàn vào con số 0.95 do LLM tự báo trong khi nó đọc sai thu nhập TOI thực tế của khách hàng, hệ thống có thể tự động cấp hạn mức tín dụng trái quy định, gây thiệt hại tài chính nghiêm trọng cho ngân hàng.
- **Giải pháp Calibration trước Routing:**
  1. **Deterministic Rule Verification (Kiểm tra bằng mã lệnh & DB):** Luôn có hàm code Python/SQL độc lập truy vấn trực tiếp bảng lương/TOI và lịch sử nợ từ cơ sở dữ liệu lõi để kiểm tra điều kiện an toàn, không để LLM quyết định đơn độc.
  2. **Ensemble & Self-Consistency:** Thực hiện nhiều lượt suy luận với nhiệt độ (temperature) khác nhau hoặc qua nhiều mô hình; đo độ đồng thuận giữa các kết quả làm thước đo độ tin cậy thực nghiệm.
  3. **Hard Policy Rules Override:** Luôn duy trì quy tắc chính sách cứng (như trong Lab 27) để chặn toàn bộ các giao dịch tài chính nhạy cảm vào luồng Human Review, loại bỏ hoàn toàn rủi ro từ việc overconfidence của LLM.








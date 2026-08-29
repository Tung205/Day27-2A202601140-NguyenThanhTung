Lab 27: Xây dựng hệ thống Agent Human-in-the-Loop (HITL)

2. Mục tiêu & đầu ra
Bạn hoàn thành khi xây dựng được một LangGraph workflow đánh giá rủi ro khách hàng rời bỏ (churn risk) và xử lý hành động bằng cơ chế Human-in-the-Loop.

Workflow cần thực hiện được toàn bộ luồng:

Customer Data
      |
      v
Agent Reasoning
      |
      | proposed_action
      | confidence_score
      | reasoning
      v
Confidence Routing + Hard Rules
      |
      +-----------------------------+
      |                             |
      | Low-risk                    | High-risk / cần review
      v                             v
Auto Execute                  Interrupt Graph
                                    |
                                    v
                             Streamlit Review
                              /      |      \
                         Approve   Reject    Edit
                            |        |        |
                            +--------+--------+
                                     |
                                     v
                                Resume Graph
                                     |
                                     v
                                 Audit Log

Đầu ra cần có:

Một GraphState lưu:

customer_id
proposed_action
confidence_score
reasoning
human_decision
Một Pydantic AuditEntry có:

timestamp
agent_id
action
confidence
reviewer_id
decision
Một node:

evaluate_customer(state)

đánh giá khách hàng và trả về:

proposed_action

confidence_score

reasoning

Một conditional edge function:

route_action(state)

thực hiện:

Policy Override.

Auto-Execute.

Escalate/Suggest.

LangGraph được compile với:

MemorySaver()
interrupt_before=["execute_high_risk_action"]
Một Streamlit approval interface cho phép:

Approve.
Reject.
Edit.
Một audit trail ghi lại quyết định của agent và human reviewer.


Lab 27: Xây dựng hệ thống Agent Human-in-the-Loop (HITL)

Tập trung

Ghi chú
0

Hỗ trợ

Tiếng Việt

2

Quay lại

Tiếp
3. Chuẩn bị
Liệt kê công cụ, dữ liệu và điều kiện tối thiểu.

Python
Yêu cầu:

Python 3.10+

Thư viện
Cài các thư viện:

pip install langgraph langchain streamlit pydantic

Các thư viện chính:

langgraph
langchain
streamlit
pydantic

Cấu trúc project gợi ý
day27-hitl/
├── app.py
├── graph.py
├── models.py
├── audit_log.json
└── requirements.txt

Trong đó:

graph.py

chứa:

GraphState.
Agent nodes.
Routing.
Graph compilation.
models.py

chứa:

AuditEntry.
app.py

chứa:

Streamlit UI.
Human approval logic.
Resume graph logic.
audit_log.json

chứa:

Audit trail.



4. Thực hành
Bước 1 - Định nghĩa State và Audit Schema

Graph cần một persistent state để giữ proposed action của agent trong khi chờ human approval.

Tạo một GraphState sử dụng TypedDict.

State bao gồm các key:

customer_id
proposed_action
confidence_score
reasoning
human_decision

Ví dụ:

from typing import TypedDict

class GraphState(TypedDict):
    customer_id: str
    proposed_action: str
    confidence_score: float
    reasoning: str
    human_decision: str | None

GraphState cần tồn tại xuyên suốt workflow.

Ví dụ:

Agent đề xuất action
        |
        v
GraphState
        |
        | graph tạm dừng
        v
Human Review
        |
        | cập nhật decision
        v
GraphState

Tiếp theo, định nghĩa một Pydantic BaseModel có tên:

AuditEntry

bao gồm:

timestamp
agent_id
action
confidence
reviewer_id
decision

Ví dụ:

from pydantic import BaseModel

class AuditEntry(BaseModel):
    timestamp: str
    agent_id: str
    action: str
    confidence: float
    reviewer_id: str
    decision: str

Mục tiêu của audit schema là lưu lại đầy đủ:

Agent nào đưa ra quyết định?
Hành động được đề xuất là gì?
Confidence bao nhiêu?
Ai review?
Human quyết định gì?
Thời điểm nào?

Bước 2 - Implement Agent Reasoning Node

Giả lập một agent đánh giá:

Total Operating Income (TOI)

và:

churn probability

của khách hàng.

Tạo một node function:

evaluate_customer(state)

Ví dụ:

def evaluate_customer(state: GraphState):
    ...

Có thể:

Hardcode một mock LLM output.
Hoặc sử dụng một prompt cơ bản để generate mock output.
Agent cần đề xuất một action.

Action có thể là:

send_email

cho trường hợp:

low-risk

hoặc:

increase_credit_limit

cho trường hợp:

high-risk

Node phải output một:

confidence_score

trong khoảng:

0.0 -> 1.0

Ví dụ output:

{
    "proposed_action": "send_email",
    "confidence_score": 0.92,
    "reasoning": "Customer has moderate churn probability and no high-risk financial action is required."
}

Hoặc:

{
    "proposed_action": "increase_credit_limit",
    "confidence_score": 0.96,
    "reasoning": "Customer has high churn probability and increasing the credit limit may improve retention."
}

Lưu ý:

confidence_score cao KHÔNG có nghĩa là agent được phép bypass policy.

Hard policy rule ở bước tiếp theo có quyền override confidence.

Bước 3 - Implement Confidence Routing và Hard Rules

Tạo một conditional edge function:

route_action(state)

để xác định bước tiếp theo dựa trên output của agent.

Ví dụ:

def route_action(state: GraphState):
    ...

Routing phải thực hiện ba rule.

Rule 1 - Policy Override

Nếu action là:

increase_credit_limit

thì route thẳng đến:

execute_high_risk_action

bất kể:

confidence_score

là bao nhiêu.

Ví dụ:

action = increase_credit_limit
confidence = 0.99

vẫn phải:

Human Review

Không được auto-execute.

Luồng:

increase_credit_limit
        |
        | hard policy rule
        v
execute_high_risk_action
        |
        | interrupt_before
        v
Human Review

Rule 2 - Auto-Execute

Nếu:

confidence_score >= 0.85

và action là:

low-risk

thì route đến:

execute_low_risk_action

Ví dụ:

action = send_email
confidence_score = 0.91

thì:

Auto Execute

Rule 3 - Escalate/Suggest

Nếu:

confidence_score < 0.85

thì route đến:

execute_high_risk_action

để ép buộc human review.

Ví dụ:

action = send_email
confidence_score = 0.82

mặc dù action là low-risk nhưng confidence thấp hơn threshold nên:

Human Review

Tóm tắt routing:

                     proposed_action
                            |
                            v
                +-------------------------+
                | increase_credit_limit ? |
                +-------------------------+
                     | YES          | NO
                     v              v
                 High Risk     confidence >= 0.85 ?
                                      |
                               +------+------+
                               |             |
                              YES            NO
                               |             |
                               v             v
                          Low Risk       High Risk

Bước 4 - Compile Graph với Interrupts

Đây là phần lõi của HITL architecture.

Bạn phải pause graph trước khi bất kỳ destructive action hoặc high-risk action nào diễn ra.

Khởi tạo:

MemorySaver()

checkpointer.

Import:

from langgraph.checkpoint.memory import MemorySaver

Khởi tạo:

memory = MemorySaver()

Điều này là bắt buộc.

Nếu không có persistent checkpoint, graph có thể mất customer data trong khi chờ con người review.

Build state graph và kết nối các node.

Các node có thể gồm:

evaluate_customer
execute_low_risk_action
execute_high_risk_action

Sau đó compile graph:

from langgraph.checkpoint.memory import MemorySaver

memory = MemorySaver()

graph = builder.compile(
    checkpointer=memory,
    interrupt_before=["execute_high_risk_action"]
)

Điểm quan trọng:

interrupt_before=["execute_high_risk_action"]

có nghĩa là:

Graph KHÔNG chạy execute_high_risk_action ngay.

Graph dừng TRƯỚC node đó.

Luồng:

evaluate_customer
       |
       v
route_action
       |
       v
execute_high_risk_action
       X
       |
       | INTERRUPT BEFORE
       v
Human Review

State phải vẫn tồn tại trong lúc graph đang tạm dừng.

Bước 5 - Xây dựng Streamlit Approval Interface

Tạo một front-end dashboard nơi human operator review các pending actions.

Tạo:

app.py

Setup một Streamlit app.

Ví dụ chạy:

streamlit run app.py

Khởi tạo compiled graph trong:

session_state

để graph không bị tạo lại không cần thiết mỗi lần Streamlit rerun.

Sử dụng:

graph.get_state(config)

để lấy pending state hiện tại.

Trích xuất:

proposed_action
confidence_score
reasoning

Render một Action Card trong Streamlit.

Ví dụ thông tin:

Customer ID: CUST001

Proposed Action:
increase_credit_limit

Confidence:
0.91

Reasoning:
Customer has high churn probability...

Thêm ba button:

Approve
Reject
Edit

Approve

Human operator đồng ý với action.

Ví dụ:

human_decision = "approve"

Reject

Human operator từ chối action.

Ví dụ:

human_decision = "reject"

Edit

Human operator chỉnh sửa proposed action trước khi tiếp tục.

Ví dụ:

Agent:
increase_credit_limit = 50,000,000

Human Edit:
increase_credit_limit = 20,000,000

Khi một button được click, trigger:

graph.update_state(
    config,
    {"human_decision": decision}
)

Sau đó invoke graph lại:

graph.invoke(None, config)

để resume execution.

Luồng:

Graph interrupted
       |
       v
Streamlit UI
       |
       +-------- Approve
       |
       +-------- Reject
       |
       +-------- Edit
       |
       v
graph.update_state(...)
       |
       v
graph.invoke(None, config)
       |
       v
Resume Graph

Bước 6 - Ghi Audit Log

Chỉnh sửa node:

execute_high_risk_action

để kiểm tra:

state["human_decision"]

Nếu decision là:

Approve

thì:

execute action

Ví dụ:

increase_credit_limit

được phép thực hiện.

Nếu decision là:

Reject

thì:

abort action

Không thực hiện proposed action.

Nếu decision là:

Edit

thì thực hiện action sau khi đã được human operator chỉnh sửa.

Trong tất cả các trường hợp, khởi tạo một:

AuditEntry

và append vào một file JSON cục bộ.

Ví dụ:

{
  "timestamp": "2026-08-29T09:00:00",
  "agent_id": "churn-risk-agent",
  "action": "increase_credit_limit",
  "confidence": 0.94,
  "reviewer_id": "operator_01",
  "decision": "approve"
}

File:

audit_log.json

có thể có dạng:

[
  {
    "timestamp": "2026-08-29T09:00:00",
    "agent_id": "churn-risk-agent",
    "action": "increase_credit_limit",
    "confidence": 0.94,
    "reviewer_id": "operator_01",
    "decision": "approve"
  }
]

Mục tiêu:

Mọi quyết định quan trọng phải truy vết được.

Trong production, có thể ghi log vào:

PostgreSQL append-only database

để tăng độ tin cậy và khả năng kiểm toán.

Reflection Questions

Câu 1

Ở Bước 4, chúng ta đã dùng:

interrupt_before=["execute_high_risk_action"]

Nếu mục tiêu của bạn là để con người rewrite một customer retention email vừa được generate trước khi nó di chuyển đến một routing node, bạn sẽ dùng:

interrupt_before

hay:

interrupt_after

Tại sao?

Câu 2

Giả sử Streamlit UI của bạn hiện đang ép human phải review:

500 actions send_email mỗi ngày

vì confidence của agent bị kẹt ở:

0.82

ngay dưới threshold:

0.85

Hãy thay đổi cụ thể về UI/UX hoặc architecture nào bạn có thể thực hiện để ngăn chặn:

Alert Fatigue

(Hội chứng mệt mỏi vì cảnh báo)?

Câu 3

Bạn nhận thấy agent thường xuyên tự báo confidence là:

0.95

khi đề xuất:

increase_credit_limit

nhưng nó lại thường xuyên sai về thu nhập thực tế của khách hàng.

Tại sao việc chỉ phụ thuộc vào sự tự đánh giá confidence của LLM lại nguy hiểm?

Và làm thế nào bạn có thể calibrate điểm số này trước bước routing?


5. Kiểm tra kết quả
Nêu cách tự kiểm tra và lỗi thường gặp.

Kiểm tra State
Đảm bảo GraphState có:

customer_id
proposed_action
confidence_score
reasoning
human_decision

Kiểm tra:

[ ] State tồn tại xuyên suốt graph
[ ] State không mất khi graph bị interrupt
[ ] human_decision có thể được cập nhật từ Streamlit

Kiểm tra Agent Reasoning
Chạy một customer input.

Đảm bảo agent output:

[ ] proposed_action
[ ] confidence_score
[ ] reasoning

và:

0.0 <= confidence_score <= 1.0

Kiểm tra Hard Rule
Test:

proposed_action = increase_credit_limit
confidence_score = 0.99

Kết quả bắt buộc:

Human Review

Không được:

Auto Execute

Kiểm tra Auto-Execute
Test:

proposed_action = send_email
confidence_score = 0.90

Kết quả:

execute_low_risk_action

Kiểm tra Escalation
Test:

proposed_action = send_email
confidence_score = 0.82

Kết quả:

Human Review

Kiểm tra Interrupt
Đảm bảo graph compile với:

graph = builder.compile(
    checkpointer=memory,
    interrupt_before=["execute_high_risk_action"]
)

Khi route tới high-risk action:

[ ] execute_high_risk_action chưa được chạy
[ ] graph ở pending state
[ ] state vẫn còn dữ liệu customer

Kiểm tra Streamlit
Streamlit UI phải hiển thị:

[ ] proposed_action
[ ] confidence_score
[ ] reasoning
[ ] Approve
[ ] Reject
[ ] Edit

Test Approve:

Approve
   |
   v
update_state
   |
   v
resume graph
   |
   v
execute action

Test Reject:

Reject
   |
   v
update_state
   |
   v
resume graph
   |
   v
abort action

Kiểm tra Audit Log
Sau mỗi human decision, audit_log.json phải có entry mới.

Entry phải chứa:

timestamp
agent_id
action
confidence
reviewer_id
decision

Đảm bảo:

[ ] Approve được log
[ ] Reject được log
[ ] Edit được log
[ ] Không overwrite audit history cũ

Lỗi thường gặp
Graph mất state sau khi interrupt

Kiểm tra có dùng:

MemorySaver()

và truyền vào:

checkpointer=memory

hay chưa.

High-risk action chạy trước khi human review

Kiểm tra:

interrupt_before=["execute_high_risk_action"]

không phải interrupt sau khi action đã được thực hiện.

Hard rule bị confidence override

Sai:

confidence = 0.99
-> auto execute increase_credit_limit

Đúng:

increase_credit_limit
-> luôn human review

Hard policy phải được kiểm tra trước confidence threshold.

Streamlit bấm button nhưng graph không tiếp tục

Kiểm tra:

graph.update_state(config, ...)

và sau đó:

graph.invoke(None, config)

để resume graph.

Pending state không lấy được

Kiểm tra:

graph.get_state(config)

và config phải dùng cùng thread_id với lần invoke trước đó.

Audit log bị ghi đè

Không ghi một object mới đè lên toàn bộ lịch sử.

Cần:

Đọc audit entries hiện có.
Append AuditEntry mới.
Ghi lại danh sách.
Trong production nên dùng append-only database.

6. Nộp bài
Hình thức: cá nhân.

Artefact cần nộp:

Link repository GitHub cá nhân chứa bài làm Lab 27.
Repository cần có tối thiểu:

GraphState
AuditEntry
evaluate_customer
route_action
execute_low_risk_action
execute_high_risk_action
MemorySaver
interrupt_before
Streamlit approval interface
audit log

README cần mô tả:

Cách cài dependency.
Cách chạy LangGraph workflow.
Cách chạy Streamlit UI.
Confidence threshold đang sử dụng.
Hard policy rule.
Cách Approve, Reject và Edit.
Audit log được lưu ở đâu.
Ví dụ chạy:

pip install -r requirements.txt
streamlit run app.py

Repository không nên chứa:

API key
Access token
Password
Private key
.env chứa credential thật

---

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








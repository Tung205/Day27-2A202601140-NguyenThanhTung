import os
import sys
import json
import uuid
from datetime import datetime
import pandas as pd
import streamlit as st

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

from langgraph.checkpoint.memory import MemorySaver
from graph import build_hitl_graph, GraphState, CONFIDENCE_THRESHOLD, DEFAULT_REVIEWER_ID, AUDIT_LOG_FILE
from models import load_audit_entries, save_audit_entry, AuditEntry

# ------------------------------------------------------------------------------
# Page Configuration & Modern Styling
# ------------------------------------------------------------------------------
st.set_page_config(
    page_title="HITL Churn Risk Control Center | Lab 27",
    page_icon="🛡️",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom CSS for Premium UI
st.markdown("""
<style>
    .main-header {
        font-size: 2.2rem;
        font-weight: 700;
        background: linear-gradient(90deg, #1E3A8A, #3B82F6, #06B6D4);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        margin-bottom: 0.2rem;
    }
    .sub-header {
        color: #64748B;
        font-size: 1.05rem;
        margin-bottom: 1.5rem;
    }
    .action-card {
        background-color: #F8FAFC;
        border-radius: 12px;
        padding: 20px;
        border: 1px solid #E2E8F0;
        box-shadow: 0 4px 6px -1px rgba(0, 0, 0, 0.05);
        margin-bottom: 20px;
    }
    .badge-high-risk {
        background-color: #FEE2E2;
        color: #DC2626;
        padding: 4px 10px;
        border-radius: 8px;
        font-weight: 600;
        font-size: 0.85rem;
    }
    .badge-low-risk {
        background-color: #DCFCE7;
        color: #16A34A;
        padding: 4px 10px;
        border-radius: 8px;
        font-weight: 600;
        font-size: 0.85rem;
    }
    .badge-escalate {
        background-color: #FEF3C7;
        color: #D97706;
        padding: 4px 10px;
        border-radius: 8px;
        font-weight: 600;
        font-size: 0.85rem;
    }
    .metric-container {
        display: flex;
        gap: 15px;
        margin-bottom: 15px;
    }
</style>
""", unsafe_allow_html=True)


# ------------------------------------------------------------------------------
# Session State Initialization
# ------------------------------------------------------------------------------
if "memory" not in st.session_state:
    st.session_state.memory = MemorySaver()

if "graph" not in st.session_state:
    graph_instance, _ = build_hitl_graph(st.session_state.memory)
    st.session_state.graph = graph_instance

if "thread_id" not in st.session_state:
    st.session_state.thread_id = str(uuid.uuid4())

if "last_run_customer_id" not in st.session_state:
    st.session_state.last_run_customer_id = None

if "show_edit_form" not in st.session_state:
    st.session_state.show_edit_form = False


# ------------------------------------------------------------------------------
# Helper Functions
# ------------------------------------------------------------------------------
def get_current_config():
    return {"configurable": {"thread_id": st.session_state.thread_id}}

def reset_session():
    st.session_state.thread_id = str(uuid.uuid4())
    st.session_state.last_run_customer_id = None
    st.session_state.show_edit_form = False
    st.rerun()


# ------------------------------------------------------------------------------
# Sidebar: Settings & Customer Scenarios
# ------------------------------------------------------------------------------
with st.sidebar:
    st.image("https://img.icons8.com/isometric/512/security-checked.png", width=70)
    st.markdown("### ⚙️ HITL Control Settings")
    
    reviewer_id = st.text_input("Reviewer ID (Operator)", value=DEFAULT_REVIEWER_ID)
    
    st.markdown("---")
    st.markdown("### 📊 Policy Rules Summary")
    st.markdown(f"""
    - **Confidence Threshold:** `{CONFIDENCE_THRESHOLD}`
    - **Hard Policy Rule:** `increase_credit_limit` luôn kích hoạt **Human Review** (kể cả confidence = 1.0).
    - **Auto-Execute Rule:** Hành động Low-risk (`send_email`, `offer_discount`) có `confidence >= {CONFIDENCE_THRESHOLD}`.
    - **Escalation Rule:** `confidence < {CONFIDENCE_THRESHOLD}` chuyển sang **Human Review**.
    """)
    
    st.markdown("---")
    st.markdown(f"**Session Thread ID:** `{st.session_state.thread_id[:8]}...`")
    if st.button("🔄 Tạo Phiên Mới (New Thread)", use_container_width=True):
        reset_session()


# ------------------------------------------------------------------------------
# Main Content Area
# ------------------------------------------------------------------------------
st.markdown('<div class="main-header">🛡️ Human-in-the-Loop (HITL) Agent System</div>', unsafe_allow_html=True)
st.markdown('<div class="sub-header">LangGraph Churn Risk Management & Safe Action Approval Dashboard</div>', unsafe_allow_html=True)

tabs = st.tabs(["🚀 Đánh giá & Phê duyệt (HITL Execution)", "📜 Nhật ký Kiểm toán (Audit Trail)", "🧠 Câu hỏi Phản biện & Kiến trúc"])

# ==============================================================================
# TAB 1: WORKFLOW & APPROVAL INTERFACE
# ==============================================================================
with tabs[0]:
    col1, col2 = st.columns([1.1, 1.4], gap="large")

    # --- LEFT COLUMN: Customer Selection & Evaluation Trigger ---
    with col1:
        st.markdown("#### 👤 1. Chọn Hồ Sơ Khách Hàng")
        
        scenario = st.selectbox(
            "Chọn kịch bản kiểm thử (Preset Scenarios):",
            [
                "Kịch bản 1: VIP High Churn - Policy Override (Hạn mức tín dụng)",
                "Kịch bản 2: Regular Customer - Auto Execute (Gửi email ưu đãi)",
                "Kịch bản 3: Ambiguous Data - Escalation (Độ tin cậy thấp)",
                "Tùy chỉnh thông tin khách hàng (Custom Input)"
            ]
        )

        # Preset data configurations
        if "Kịch bản 1" in scenario:
            c_id = "CUST_VIP_101"
            c_name = "Nguyễn Văn Hoàng (VIP)"
            c_toi = 85000000.0
            c_churn = 0.88
            c_credit = 50000000.0
            c_notes = "Khách hàng VIP yêu cầu nâng hạn mức tín dụng lên 100,000,000 VND để giữ chân"
            c_req_action = "increase_credit_limit"
        elif "Kịch bản 2" in scenario:
            c_id = "CUST_REG_202"
            c_name = "Trần Thị Mai"
            c_toi = 30000000.0
            c_churn = 0.45
            c_credit = 20000000.0
            c_notes = "Khách hàng thường, churn vừa phải, gửi email ưu đãi dịch vụ"
            c_req_action = "send_email"
        elif "Kịch bản 3" in scenario:
            c_id = "CUST_ESC_303"
            c_name = "Lê Quang Hải"
            c_toi = 12000000.0
            c_churn = 0.82
            c_credit = 10000000.0
            c_notes = "low_confidence: Thu nhập thấp nhưng churn cao, cần rà soát"
            c_req_action = "send_email"
        else:
            c_id = "CUST_CUSTOM_999"
            c_name = "Khách Hàng Tự Nhập"
            c_toi = 40000000.0
            c_churn = 0.60
            c_credit = 25000000.0
            c_notes = ""
            c_req_action = None

        with st.form("customer_input_form"):
            st.text_input("Customer ID", value=c_id, key="f_cid")
            st.text_input("Tên khách hàng", value=c_name, key="f_cname")
            f_toi = st.number_input("Total Operating Income (TOI - VND)", value=c_toi, step=5000000.0)
            f_churn = st.slider("Churn Probability (Xác suất rời bỏ)", min_value=0.0, max_value=1.0, value=c_churn, step=0.01)
            f_credit = st.number_input("Hạn mức tín dụng hiện tại (VND)", value=c_credit, step=5000000.0)
            f_notes = st.text_area("Ghi chú / Yêu cầu", value=c_notes)

            submitted = st.form_submit_button("⚡ Đánh giá Khách hàng (Run Agent Evaluation)", use_container_width=True, type="primary")

        if submitted:
            # Tạo thread_id mới cho mỗi lần bấm đánh giá mới
            st.session_state.thread_id = str(uuid.uuid4())
            st.session_state.last_run_customer_id = st.session_state.f_cid
            st.session_state.show_edit_form = False
            config = get_current_config()

            customer_payload = {
                "customer_id": st.session_state.f_cid,
                "customer_name": st.session_state.f_cname,
                "toi": f_toi,
                "churn_probability": f_churn,
                "current_credit_limit": f_credit,
                "notes": f_notes,
                "requested_action": c_req_action
            }

            initial_state: GraphState = {
                "customer_id": st.session_state.f_cid,
                "proposed_action": "",
                "confidence_score": 0.0,
                "reasoning": "",
                "human_decision": None,
                "customer_data": customer_payload,
                "reviewer_id": reviewer_id,
                "edited_action": None,
                "execution_status": "starting",
                "execution_result": None
            }

            with st.spinner("🤖 Agent đang suy luận và phân tích rủi ro..."):
                # Invoke graph - graph will run evaluate_customer, route_action and either auto-execute or interrupt
                st.session_state.graph.invoke(initial_state, config)
            st.rerun()

    # --- RIGHT COLUMN: Agent Proposal & HITL Decision Interface ---
    with col2:
        st.markdown("#### 🎯 2. Trạng Thái Workflow & Human Decision")

        config = get_current_config()
        current_state = st.session_state.graph.get_state(config)
        state_values = current_state.values if current_state else {}
        next_nodes = current_state.next if current_state else ()

        if not state_values or "proposed_action" not in state_values or not state_values["proposed_action"]:
            st.info("👈 Hãy chọn hồ sơ khách hàng bên trái và bấm **'Đánh giá Khách hàng'** để bắt đầu quy trình HITL.")
        else:
            action = state_values.get("proposed_action", "")
            confidence = float(state_values.get("confidence_score", 0.0))
            reasoning = state_values.get("reasoning", "")
            status = state_values.get("execution_status", "")
            result = state_values.get("execution_result", "")
            cid = state_values.get("customer_id", "")

            # Identify risk type
            is_policy_override = "credit_limit" in action
            is_escalation = not is_policy_override and confidence < CONFIDENCE_THRESHOLD
            is_auto_executed = not is_policy_override and confidence >= CONFIDENCE_THRESHOLD and not next_nodes

            # Action Card Display
            st.markdown('<div class="action-card">', unsafe_allow_html=True)
            
            card_top_col1, card_top_col2 = st.columns([2, 1])
            with card_top_col1:
                st.markdown(f"### 📋 Đề xuất cho: `{cid}`")
            with card_top_col2:
                if is_policy_override:
                    st.markdown('<span class="badge-high-risk">⚠️ Policy Override</span>', unsafe_allow_html=True)
                elif is_escalation:
                    st.markdown('<span class="badge-escalate">⚡ Escalated</span>', unsafe_allow_html=True)
                else:
                    st.markdown('<span class="badge-low-risk">✅ Low Risk (Auto)</span>', unsafe_allow_html=True)

            st.markdown(f"**Proposed Action:** `{action}`")
            
            # Confidence Progress Bar
            conf_percent = int(confidence * 100)
            st.markdown(f"**Confidence Score:** `{confidence:.2f}` ({conf_percent}%)")
            st.progress(confidence)

            st.markdown("**Agent Reasoning:**")
            st.info(reasoning)
            st.markdown('</div>', unsafe_allow_html=True)

            # ------------------------------------------------------------------
            # CASE A: Graph is interrupted and waiting for Human Review
            # ------------------------------------------------------------------
            if "execute_high_risk_action" in next_nodes:
                st.warning("🚨 **GRAPH ĐANG TẠM DỪNG (INTERRUPT):** Hành động này thuộc nhóm rủi ro cao hoặc độ tin cậy thấp. Cần Human Reviewer đưa ra quyết định trước khi tiếp tục.")

                st.markdown("##### ✍️ Chọn hành động của Human Reviewer:")
                btn_col1, btn_col2, btn_col3 = st.columns(3)

                # APPROVE BUTTON
                with btn_col1:
                    if st.button("✅ Approve", use_container_width=True, type="primary"):
                        with st.spinner("Đang cập nhật trạng thái và tiếp tục graph..."):
                            st.session_state.graph.update_state(
                                config,
                                {"human_decision": "approve", "reviewer_id": reviewer_id}
                            )
                            st.session_state.graph.invoke(None, config)
                        st.success("Đã phê duyệt thành công!")
                        st.rerun()

                # REJECT BUTTON
                with btn_col2:
                    if st.button("❌ Reject", use_container_width=True):
                        with st.spinner("Đang từ chối và hủy bỏ hành động..."):
                            st.session_state.graph.update_state(
                                config,
                                {"human_decision": "reject", "reviewer_id": reviewer_id}
                            )
                            st.session_state.graph.invoke(None, config)
                        st.error("Đã từ chối hành động!")
                        st.rerun()

                # EDIT BUTTON TOGGLE
                with btn_col3:
                    if st.button("✏️ Edit Action", use_container_width=True):
                        st.session_state.show_edit_form = not st.session_state.show_edit_form

                # EDIT FORM
                if st.session_state.show_edit_form:
                    with st.container():
                        st.markdown("---")
                        st.markdown("##### ✏️ Chỉnh sửa thông tin đề xuất:")
                        edited_action_input = st.text_input(
                            "Hành động / Tham số sau chỉnh sửa",
                            value=f"{action} = 20,000,000 VND (Điều chỉnh từ mức đề xuất)",
                            key="edit_action_field"
                        )
                        edit_col1, edit_col2 = st.columns(2)
                        with edit_col1:
                            if st.button("💾 Xác nhận & Thực thi (Confirm Edit)", type="primary", use_container_width=True):
                                with st.spinner("Đang lưu chỉnh sửa và tiếp tục graph..."):
                                    st.session_state.graph.update_state(
                                        config,
                                        {
                                            "human_decision": "edit",
                                            "edited_action": edited_action_input,
                                            "reviewer_id": reviewer_id
                                        }
                                    )
                                    st.session_state.graph.invoke(None, config)
                                st.session_state.show_edit_form = False
                                st.rerun()
                        with edit_col2:
                            if st.button("Hủy bỏ chỉnh sửa", use_container_width=True):
                                st.session_state.show_edit_form = False
                                st.rerun()

            # ------------------------------------------------------------------
            # CASE B: Graph Completed
            # ------------------------------------------------------------------
            else:
                st.success("🎉 **WORKFLOW HOÀN THÀNH!**")
                if result:
                    st.markdown(f"**Kết quả thực thi:**\n> {result}")
                st.markdown(f"- **Final Execution Status:** `{status}`")
                st.markdown(f"- **Human Decision Recorded:** `{state_values.get('human_decision', 'N/A')}`")

            # Expandable State Inspector
            with st.expander("🔍 Chi tiết GraphState (State Inspector)"):
                st.json(state_values)


# ==============================================================================
# TAB 2: AUDIT TRAIL
# ==============================================================================
with tabs[1]:
    st.markdown("### 📜 Nhật ký Kiểm toán (Audit Trail Log)")
    st.caption("Mọi quyết định từ Agent và Human Reviewer được lưu vết đầy đủ theo chuẩn `AuditEntry` trong `audit_log.json`.")

    entries = load_audit_entries(AUDIT_LOG_FILE)

    if not entries:
        st.info("Chưa có bản ghi kiểm toán nào. Hãy thực hiện phê duyệt một hồ sơ để ghi log.")
    else:
        # Metrics summary
        total_logs = len(entries)
        approvals = sum(1 for e in entries if e.get("decision") == "approve")
        rejections = sum(1 for e in entries if e.get("decision") == "reject")
        edits = sum(1 for e in entries if e.get("decision") == "edit")
        auto_execs = sum(1 for e in entries if e.get("decision") == "auto_execute")

        m1, m2, m3, m4, m5 = st.columns(5)
        m1.metric("Tổng số quyết định", total_logs)
        m2.metric("Đã Phê Duyệt", approvals)
        m3.metric("Đã Từ Chối", rejections)
        m4.metric("Đã Chỉnh Sửa", edits)
        m5.metric("Tự Động Thực Thi", auto_execs)

        st.markdown("---")
        
        # Display Table
        df = pd.DataFrame(entries)
        # Format timestamp if present
        if "timestamp" in df.columns:
            df["timestamp"] = df["timestamp"].apply(lambda x: str(x)[:19].replace("T", " "))

        st.dataframe(
            df,
            use_container_width=True,
            column_config={
                "timestamp": "Thời gian",
                "agent_id": "Agent ID",
                "action": "Hành động",
                "confidence": st.column_config.ProgressColumn("Confidence", min_value=0.0, max_value=1.0, format="%.2f"),
                "reviewer_id": "Người duyệt",
                "decision": "Quyết định"
            }
        )

        col_dl1, col_dl2 = st.columns([1, 1])
        with col_dl1:
            json_str = json.dumps(entries, ensure_ascii=False, indent=2)
            st.download_button(
                "📥 Tải xuống Audit Log (JSON)",
                data=json_str,
                file_name="audit_log.json",
                mime="application/json",
                use_container_width=True
            )
        with col_dl2:
            if st.button("🗑️ Xóa sạch Audit Log (Reset Logs)", use_container_width=True):
                with open(AUDIT_LOG_FILE, "w", encoding="utf-8") as f:
                    json.dump([], f)
                st.success("Đã làm mới Audit Log!")
                st.rerun()


# ==============================================================================
# TAB 3: REFLECTION QUESTIONS & ARCHITECTURE
# ==============================================================================
with tabs[2]:
    st.markdown("### 🧠 Câu Hỏi Phản Biện & Phân Tích Kỹ Thuật (Lab 27)")
    
    st.markdown("""
    #### ❓ Câu 1: interrupt_before vs interrupt_after
    > **Câu hỏi:** Ở Bước 4, chúng ta dùng `interrupt_before=["execute_high_risk_action"]`. Nếu mục tiêu là để con người rewrite một customer retention email vừa được generate trước khi di chuyển đến routing node, bạn sẽ dùng `interrupt_before` hay `interrupt_after`? Tại sao?

    **Trả lời:**
    - Chúng ta nên sử dụng **`interrupt_after=["generate_email"]`** (hoặc `interrupt_before` của node kế tiếp).
    - **Lý do:** Node `generate_email` cần phải thực thi xong trước thì email mới được tạo ra và nằm trong `GraphState`. Sau khi `generate_email` hoàn thành, graph dừng lại (`interrupt_after`), cho phép Human Reviewer xem nội dung email vừa tạo, chỉnh sửa (rewrite) trong state, và sau đó khi resume, routing node hoặc send node sẽ nhận được bản email đã được con người hoàn thiện.

    ---

    #### ❓ Câu 2: Giải pháp ngăn chặn Alert Fatigue (Mệt mỏi vì cảnh báo)
    > **Câu hỏi:** Giả sử Streamlit UI đang ép human phải review 500 actions `send_email` mỗi ngày vì confidence của agent kẹt ở `0.82` (ngay dưới ngưỡng `0.85`). Cải tiến UI/UX hoặc kiến trúc nào có thể ngăn chặn Alert Fatigue?

    **Trả lời:**
    1. **Về UI/UX:**
       - **Batch Approval (Phê duyệt hàng loạt):** Gom nhóm các action `send_email` có cùng pattern rủi ro thấp vào một bảng danh sách và cho phép bấm *"Approve All Selected"*.
       - **Confidence Tiering & Visual Grouping:** Phân cấp màu sắc cảnh báo theo mức độ chênh lệch để operator ưu tiên ca khó trước.
    2. **Về Kiến trúc (Architecture):**
       - **Dynamic Threshold theo Action Risk:** Áp dụng threshold linh hoạt: đối với action an toàn như `send_email`, hạ threshold xuống `0.80`; chỉ giữ `0.85` hoặc `0.90` cho các action tài chính.
       - **Active Learning & Calibration Loop:** Sử dụng lịch sử audit log (các email đã được duyệt thành công) để fine-tune hoặc thêm few-shot examples cho agent nhằm nâng cao calibration confidence score.
       - **Shadow Mode / Sampling:** Thay vì bắt review 100% các case 0.82, có thể chỉ lấy mẫu ngẫu nhiên 10-20% để kiểm tra chất lượng (Spot-check audit), 80% còn lại cho auto-execute.

    ---

    #### ❓ Câu 3: Rủi ro khi chỉ phụ thuộc Self-Assessed Confidence của LLM & Cách hiệu chỉnh (Calibration)
    > **Câu hỏi:** Tại sao việc chỉ phụ thuộc vào sự tự đánh giá confidence của LLM lại nguy hiểm? Làm thế nào bạn có thể calibrate điểm số này trước bước routing?

    **Trả lời:**
    - **Tại sao nguy hiểm:** LLM thường bị **Overconfidence** (tự tin thái quá khi ảo giác / hallucination) hoặc **Inconsistency** (dễ bị ảnh hưởng bởi cách đặt câu prompt). Nếu agent tự gán `0.95` nhưng đọc sai dữ liệu thu nhập thực tế (TOI), hệ thống có thể gây tổn thất tài chính nghiêm trọng cho ngân hàng nếu bypass human review.
    - **Cách Calibrate trước Routing:**
      1. **Deterministic Rule Verification (Xác minh bằng mã nguồn/cơ sở dữ liệu):** Sử dụng các hàm Python / SQL để kiểm tra chéo TOI và lịch sử tín dụng từ Database thực tế thay vì tin vào con số LLM tự trích xuất.
      2. **Ensemble / Self-Consistency:** Gọi model nhiều lần với temperature > 0 hoặc dùng nhiều model khác nhau; đo độ nhất quán của câu trả lời làm thước đo confidence thực tế.
      3. **Hard Policy Rules (Kiểm soát cứng):** Luôn áp dụng Hard Policy Override (như trong Lab 27) đặt trên conditional routing để bất kỳ hành động nhạy cảm nào cũng phải qua con người, vô hiệu hóa hoàn toàn rủi ro overconfidence của LLM.
    """)

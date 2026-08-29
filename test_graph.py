import os
import sys
import json
import uuid

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

from langgraph.checkpoint.memory import MemorySaver
from graph import build_hitl_graph, GraphState
from models import load_audit_entries, AUDIT_LOG_FILE


def test_hitl_workflow():
    print("=" * 70)
    print("BẮT ĐẦU KIỂM THỬ TOÀN DIỆN LANGGRAPH HITL WORKFLOW (LAB 27)")
    print("=" * 70)

    # 1. Reset audit log file for clean testing
    test_audit_file = "test_audit_log.json"
    with open(test_audit_file, "w", encoding="utf-8") as f:
        json.dump([], f)
    
    # Override global audit log file path for tests
    import graph
    graph.AUDIT_LOG_FILE = test_audit_file

    # Build fresh graph instance with MemorySaver
    memory = MemorySaver()
    app_graph, _ = build_hitl_graph(memory)

    # -------------------------------------------------------------------------
    # TEST 1: Rule 1 - Policy Override (High Risk Financial Action)
    # Khách hàng có confidence cao (0.96) nhưng hành động là increase_credit_limit
    # Bắt buộc graph phải interrupt TRƯỚC khi chạy execute_high_risk_action
    # -------------------------------------------------------------------------
    print("\n[TEST 1] Kiểm tra Rule 1: Policy Override (increase_credit_limit, conf=0.96)")
    thread_id_1 = str(uuid.uuid4())
    config_1 = {"configurable": {"thread_id": thread_id_1}}

    initial_input_1 = {
        "customer_id": "CUST_VIP_001",
        "customer_data": {
            "customer_id": "CUST_VIP_001",
            "customer_name": "Nguyen Van VIP",
            "toi": 80000000.0,
            "churn_probability": 0.85,
            "current_credit_limit": 50000000.0,
            "requested_action": "increase_credit_limit",
            "notes": "Yêu cầu tăng hạn mức thẻ tín dụng lên 100 triệu"
        }
    }

    result_1 = app_graph.invoke(initial_input_1, config_1)
    state_1 = app_graph.get_state(config_1)
    
    assert state_1.next == ("execute_high_risk_action",), f"Lỗi: Graph không interrupt tại execute_high_risk_action. Next: {state_1.next}"
    assert state_1.values["proposed_action"] == "increase_credit_limit", "Lỗi proposed_action"
    assert state_1.values["confidence_score"] >= 0.85, "Lỗi confidence_score"
    print(f" -> THÀNH CÔNG: Graph đã interrupt chính xác tại execute_high_risk_action. Next node: {state_1.next}")
    print(f" -> State hiện tại: Action='{state_1.values['proposed_action']}', Confidence={state_1.values['confidence_score']}")

    # -------------------------------------------------------------------------
    # TEST 2: Human Decision -> APPROVE
    # Resume graph sau khi Human phê duyệt
    # -------------------------------------------------------------------------
    print("\n[TEST 2] Kiểm tra luồng APPROVE cho CUST_VIP_001")
    app_graph.update_state(
        config_1,
        {"human_decision": "approve", "reviewer_id": "manager_john"}
    )
    resumed_result_1 = app_graph.invoke(None, config_1)
    final_state_1 = app_graph.get_state(config_1)
    
    assert final_state_1.next == (), f"Lỗi: Graph chưa kết thúc sau khi resume. Next: {final_state_1.next}"
    assert final_state_1.values["execution_status"] == "completed"
    print(f" -> THÀNH CÔNG: Graph đã resume và hoàn thành. Status: {final_state_1.values['execution_status']}")
    print(f" -> Result: {final_state_1.values['execution_result']}")

    # -------------------------------------------------------------------------
    # TEST 3: Human Decision -> REJECT
    # -------------------------------------------------------------------------
    print("\n[TEST 3] Kiểm tra luồng REJECT (CUST_VIP_002)")
    thread_id_2 = str(uuid.uuid4())
    config_2 = {"configurable": {"thread_id": thread_id_2}}

    app_graph.invoke({
        "customer_id": "CUST_VIP_002",
        "customer_data": {
            "customer_id": "CUST_VIP_002",
            "toi": 45000000.0,
            "churn_probability": 0.80,
            "requested_action": "increase_credit_limit",
            "notes": "Đề xuất nâng hạn mức"
        }
    }, config_2)

    state_2 = app_graph.get_state(config_2)
    assert state_2.next == ("execute_high_risk_action",)

    # Human rejects
    app_graph.update_state(
        config_2,
        {"human_decision": "reject", "reviewer_id": "risk_officer_02"}
    )
    app_graph.invoke(None, config_2)
    final_state_2 = app_graph.get_state(config_2)
    
    assert final_state_2.values["execution_status"] == "aborted"
    print(f" -> THÀNH CÔNG: Action đã bị hủy (aborted). Status: {final_state_2.values['execution_status']}")
    print(f" -> Result: {final_state_2.values['execution_result']}")

    # -------------------------------------------------------------------------
    # TEST 4: Human Decision -> EDIT
    # -------------------------------------------------------------------------
    print("\n[TEST 4] Kiểm tra luồng EDIT (CUST_VIP_003)")
    thread_id_3 = str(uuid.uuid4())
    config_3 = {"configurable": {"thread_id": thread_id_3}}

    app_graph.invoke({
        "customer_id": "CUST_VIP_003",
        "customer_data": {
            "customer_id": "CUST_VIP_003",
            "toi": 60000000.0,
            "churn_probability": 0.78,
            "requested_action": "increase_credit_limit",
            "notes": "Đề xuất tăng hạn mức 50,000,000"
        }
    }, config_3)

    # Human edits action to 20,000,000 VND
    app_graph.update_state(
        config_3,
        {
            "human_decision": "edit",
            "edited_action": "increase_credit_limit = 20,000,000 VND",
            "reviewer_id": "supervisor_03"
        }
    )
    app_graph.invoke(None, config_3)
    final_state_3 = app_graph.get_state(config_3)
    
    assert final_state_3.values["execution_status"] == "completed_edited"
    assert "20,000,000" in final_state_3.values["proposed_action"]
    print(f" -> THÀNH CÔNG: Action đã được sửa và thực thi. Status: {final_state_3.values['execution_status']}")
    print(f" -> Action sau chỉnh sửa: {final_state_3.values['proposed_action']}")

    # -------------------------------------------------------------------------
    # TEST 5: Rule 2 - Auto-Execute (Low-risk action & confidence >= 0.85)
    # -------------------------------------------------------------------------
    print("\n[TEST 5] Kiểm tra Rule 2: Auto-Execute (send_email, confidence >= 0.85)")
    thread_id_4 = str(uuid.uuid4())
    config_4 = {"configurable": {"thread_id": thread_id_4}}

    app_graph.invoke({
        "customer_id": "CUST_REG_004",
        "customer_data": {
            "customer_id": "CUST_REG_004",
            "toi": 25000000.0,
            "churn_probability": 0.50,
            "notes": "Khách hàng thường, gửi email chăm sóc định kỳ"
        }
    }, config_4)

    final_state_4 = app_graph.get_state(config_4)
    assert final_state_4.next == (), f"Lỗi: Low risk action không được auto-execute. Next: {final_state_4.next}"
    assert final_state_4.values["execution_status"] == "completed_auto"
    print(f" -> THÀNH CÔNG: Low-risk action đã được Auto-Execute hoàn tất không cần ngắt quãng.")

    # -------------------------------------------------------------------------
    # TEST 6: Rule 3 - Escalation (Confidence < 0.85)
    # -------------------------------------------------------------------------
    print("\n[TEST 6] Kiểm tra Rule 3: Escalation (send_email, confidence < 0.85)")
    thread_id_5 = str(uuid.uuid4())
    config_5 = {"configurable": {"thread_id": thread_id_5}}

    app_graph.invoke({
        "customer_id": "CUST_ESCALATE_005",
        "customer_data": {
            "customer_id": "CUST_ESCALATE_005",
            "toi": 10000000.0,
            "churn_probability": 0.88,
            "notes": "escalate: Thu nhập thấp nhưng churn cao, dữ liệu mâu thuẫn"
        }
    }, config_5)

    state_5 = app_graph.get_state(config_5)
    assert state_5.next == ("execute_high_risk_action",), "Lỗi: Escalated action không được chuyển sang Human Review"
    assert state_5.values["confidence_score"] < 0.85
    print(f" -> THÀNH CÔNG: Escalation hoạt động chính xác (Confidence: {state_5.values['confidence_score']} < 0.85 -> Interrupted for review).")

    # -------------------------------------------------------------------------
    # TEST 7: Kiểm tra Audit Log Persistence (không ghi đè)
    # -------------------------------------------------------------------------
    print("\n[TEST 7] Kiểm tra Audit Log Persistence")
    entries = load_audit_entries(test_audit_file)
    print(f" -> Tổng số bản ghi Audit Log: {len(entries)}")
    for i, e in enumerate(entries, 1):
        print(f"    [{i}] Time: {e['timestamp'][:19]} | Reviewer: {e['reviewer_id']} | Action: {e['action']} | Decision: {e['decision']}")
    
    assert len(entries) >= 4, f"Lỗi: Số bản ghi audit log không đủ. Thực tế: {len(entries)}"
    print(" -> THÀNH CÔNG: Audit Trail được bảo toàn đầy đủ không bị ghi đè!")

    # Cleanup test file
    if os.path.exists(test_audit_file):
        os.remove(test_audit_file)

    print("\n" + "=" * 70)
    print("TẤT CẢ 7 BÀI TEST ĐÃ VƯỢT QUA 100% HOÀN HẢO!")
    print("=" * 70)


if __name__ == "__main__":
    test_hitl_workflow()

import json
import os
from datetime import datetime
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field

AUDIT_LOG_FILE = os.getenv("AUDIT_LOG_FILE", "audit_log.json")


class AuditEntry(BaseModel):
    """
    Pydantic schema ghi lại vết kiểm toán (Audit Trail)
    cho mọi quyết định từ Agent và Human Reviewer.
    """
    timestamp: str = Field(
        default_factory=lambda: datetime.now().isoformat(),
        description="Thời điểm thực hiện hành động / review"
    )
    agent_id: str = Field(
        default="churn-risk-agent",
        description="Định danh của Agent đề xuất"
    )
    action: str = Field(
        ...,
        description="Hành động được thực thi hoặc đề xuất (e.g. increase_credit_limit, send_email)"
    )
    confidence: float = Field(
        ...,
        description="Điểm tin cậy của Agent (0.0 -> 1.0)"
    )
    reviewer_id: str = Field(
        ...,
        description="Định danh người review (e.g. operator_01) hoặc system_auto_policy"
    )
    decision: str = Field(
        ...,
        description="Quyết định cuối cùng: approve, reject, edit, auto_execute"
    )


class CustomerInput(BaseModel):
    """
    Thông tin đầu vào của khách hàng cần đánh giá rủi ro rời bỏ.
    """
    customer_id: str = Field(..., description="Mã định danh khách hàng")
    customer_name: Optional[str] = Field(default="Khách hàng", description="Tên khách hàng")
    toi: float = Field(default=50000000.0, description="Total Operating Income (VND)")
    churn_probability: float = Field(default=0.65, description="Xác suất rời bỏ (0.0 -> 1.0)")
    current_credit_limit: float = Field(default=20000000.0, description="Hạn mức tín dụng hiện tại (VND)")
    requested_action: Optional[str] = Field(default=None, description="Yêu cầu cụ thể từ khách hàng nếu có")
    notes: Optional[str] = Field(default="", description="Ghi chú thêm về lịch sử giao dịch")


class EvaluationResult(BaseModel):
    """
    Kết quả đánh giá từ Agent reasoning node.
    """
    proposed_action: str = Field(..., description="Hành động được đề xuất")
    confidence_score: float = Field(..., ge=0.0, le=1.0, description="Điểm tin cậy từ 0.0 đến 1.0")
    reasoning: str = Field(..., description="Giải thích lý do đề xuất")


def load_audit_entries(filepath: str = "audit_log.json") -> List[Dict[str, Any]]:
    """
    Đọc danh sách các bản ghi audit trail từ file JSON.
    """
    if not os.path.exists(filepath):
        return []
    try:
        with open(filepath, "r", encoding="utf-8") as f:
            data = json.load(f)
            if isinstance(data, list):
                return data
            return []
    except (json.JSONDecodeError, IOError):
        return []


def save_audit_entry(entry: AuditEntry, filepath: str = "audit_log.json") -> None:
    """
    Ghi thêm một bản ghi AuditEntry vào file JSON (append pattern)
    đảm bảo không bị ghi đè lịch sử cũ.
    """
    existing_entries = load_audit_entries(filepath)
    entry_dict = entry.model_dump() if hasattr(entry, "model_dump") else entry.dict()
    existing_entries.append(entry_dict)
    
    with open(filepath, "w", encoding="utf-8") as f:
        json.dump(existing_entries, f, ensure_ascii=False, indent=2)

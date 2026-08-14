import json
from datetime import date, datetime
from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends, FastAPI, HTTPException, Query, status
from pydantic import BaseModel, Field, EmailStr

app = FastAPI(title="Procurement System - SCRUM-13 Demand Intake Wizard & Draft Management")

# In-memory storage for demonstration / mock persistence across requests
DB_REQUESTS: Dict[str, Dict[str, Any]] = {}
DB_VENDORS: List[Dict[str, Any]] = [
    {
        "vendor_id": "VEND-001",
        "company_name": "Acme Corp Sdn Bhd",
        "registration_number": "202001012345",
        "contact_person": "John Doe",
        "email": "john@acme.com",
        "office_tel": "03-12345678",
        "hp_number": "012-3456789",
        "match_status": "verified"
    },
    {
        "vendor_id": "VEND-002",
        "company_name": "Global Tech Solutions",
        "registration_number": "201901098765",
        "contact_person": "Jane Smith",
        "email": "jane@globaltech.com",
        "office_tel": "03-87654321",
        "hp_number": "019-8765432",
        "match_status": "potential_duplicate"
    }
]

DB_EMPLOYEES: List[Dict[str, Any]] = [
    {
        "employee_id": "EMP-101",
        "name": "Alice Wonderland",
        "department": "Procurement",
        "email": "alice@company.com",
        "contact": "012-1111111"
    },
    {
        "employee_id": "EMP-102",
        "name": "Bob Builder",
        "department": "Engineering",
        "email": "bob@company.com",
        "contact": "012-2222222"
    }
]

# Pydantic models for Six-Step Demand Intake Wizard & Draft Management

class Step1RequestData(BaseModel):
    category: str = Field(..., description="e.g. IT, Facility, Professional Services")
    request_type: str = Field(..., description="e.g. New Purchase, Renewal, Project")
    previous_cmt_id: Optional[str] = None
    description: str
    outsourcing_flag: bool = False
    urgency_level: str = Field("normal", description="low, normal, high, urgent")
    target_end_date: Optional[date] = None
    requester_id: str
    submitted_on_behalf_of: Optional[str] = None

class Step2BudgetData(BaseModel):
    budget_status: str = Field(..., description="e.g. approved, pending, unbudgeted")
    budget_amount: Optional[float] = None
    funding_type: str = Field(..., description="e.g. opex, capex")
    charge_account: Optional[str] = None

class Step3SupplierData(BaseModel):
    single_source_flag: bool = False
    vendor_id: Optional[str] = None
    company_name: Optional[str] = None
    registration_number: Optional[str] = None
    contact_person: Optional[str] = None
    email: Optional[str] = None
    office_tel: Optional[str] = None
    hp_number: Optional[str] = None
    justification_single_source: Optional[str] = None

class AttachmentItem(BaseModel):
    attachment_id: str
    file_name: str
    doc_type: str
    uploaded_by: str
    uploaded_at: str
    version: int = 1

class Step4DocumentsData(BaseModel):
    attachments: List[AttachmentItem] = []

class Step5ApprovalData(BaseModel):
    approver_id: Optional[str] = None
    comments: Optional[str] = None
    declared_compliant: bool = True

class DemandIntakeCreate(BaseModel):
    step: int = Field(1, ge=1, le=6)
    is_draft: bool = True
    step1: Optional[Step1RequestData] = None
    step2: Optional[Step2BudgetData] = None
    step3: Optional[Step3SupplierData] = None
    step4: Optional[Step4DocumentsData] = None
    step5: Optional[Step5ApprovalData] = None

class DemandIntakeUpdate(BaseModel):
    step: int = Field(..., ge=1, le=6)
    is_draft: Optional[bool] = None
    step1: Optional[Step1RequestData] = None
    step2: Optional[Step2BudgetData] = None
    step3: Optional[Step3SupplierData] = None
    step4: Optional[Step4DocumentsData] = None
    step5: Optional[Step5ApprovalData] = None

class ProcurementRequestRecord(BaseModel):
    request_id: str
    status: str  # draft, submitted, pending_approval, approved, rejected
    current_step: int
    is_draft: bool
    step1: Optional[Dict[str, Any]] = None
    step2: Optional[Dict[str, Any]] = None
    step3: Optional[Dict[str, Any]] = None
    step4: Optional[Dict[str, Any]] = None
    step5: Optional[Dict[str, Any]] = None
    approval_history: List[Dict[str, Any]] = []
    audit_log: List[Dict[str, Any]] = []
    created_at: str
    updated_at: str

# Mock API endpoint models
class VendorSearchRequest(BaseModel):
    query: str

class BudgetCheckRequest(BaseModel):
    charge_account: str
    amount: float
    funding_type: str

class NotifyRequest(BaseModel):
    request_id: str
    event: str
    recipients: List[str]


# Helper counter for PR-YYYY-NNNNN
def generate_request_id() -> str:
    year = datetime.now().year
    count = len(DB_REQUESTS) + 1
    return f"PR-{year}-{count:05d}"


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


# --- Mock Adapters as specified in Technical KB ---

@app.post("/mock/vendor-search")
def mock_vendor_search(body: VendorSearchRequest):
    if not body.query or not body.query.strip():
        raise HTTPException(status_code=400, detail="Invalid query")
    q = body.query.lower()
    matches = [
        v for v in DB_VENDORS
        if q in v["company_name"].lower() or (v["registration_number"] and q in v["registration_number"])
    ]
    if not matches:
        # fallback returning empty list or general match
        matches = []
    return {"matches": matches}


@app.post("/mock/budget-check")
def mock_budget_check(body: BudgetCheckRequest):
    if not body.charge_account:
        raise HTTPException(status_code=400, detail="Missing charge account")
    if body.funding_type not in ["opex", "capex"]:
        raise HTTPException(status_code=422, detail="Funding type / status mismatch")
    
    # Mock balance logic
    available_balance = 500000.00
    if body.amount > available_balance:
        budget_status = "exceeds_budget"
    else:
        budget_status = "approved"
        
    return {
        "budget_status": budget_status,
        "available_balance": available_balance
    }


@app.post("/mock/notify")
def mock_notify(body: NotifyRequest):
    return {
        "notification_id": f"NOTIF-{datetime.now().strftime('%Y%m%d%H%M%S')}",
        "status": "logged"
    }


@app.get("/mock/employee-directory")
def mock_employee_directory(query: Optional[str] = Query(None)):
    if not query:
        return {"employees": DB_EMPLOYEES}
    q = query.lower()
    filtered = [
        e for e in DB_EMPLOYEES
        if q in e["name"].lower() or q in e["department"].lower() or q in e["email"].lower()
    ]
    return {"employees": filtered}


# --- Six-Step Demand Intake Wizard & Draft Management APIs ---

@app.post("/api/demand-intake/requests", status_code=status.HTTP_201_CREATED)
def create_demand_intake(payload: DemandIntakeCreate):
    req_id = generate_request_id()
    now = datetime.utcnow().isoformat()
    
    initial_status = "draft" if payload.is_draft else "submitted"
    
    record = {
        "request_id": req_id,
        "status": initial_status,
        "current_step": payload.step,
        "is_draft": payload.is_draft,
        "step1": payload.step1.model_dump(mode="json") if payload.step1 else None,
        "step2": payload.step2.model_dump(mode="json") if payload.step2 else None,
        "step3": payload.step3.model_dump(mode="json") if payload.step3 else None,
        "step4": payload.step4.model_dump(mode="json") if payload.step4 else None,
        "step5": payload.step5.model_dump(mode="json") if payload.step5 else None,
        "approval_history": [
            {
                "history_id": f"HIST-{req_id}-1",
                "request_id": req_id,
                "from_status": None,
                "to_status": initial_status,
                "actor": payload.step1.requester_id if payload.step1 else "system",
                "comment": "Initial draft/submission created via wizard",
                "timestamp": now
            }
        ],
        "audit_log": [
            {
                "log_id": f"LOG-{req_id}-1",
                "request_id": req_id,
                "action": "CREATE_DEMAND_INTAKE",
                "actor": payload.step1.requester_id if payload.step1 else "system",
                "field_changed": "status",
                "old_value": None,
                "new_value": initial_status,
                "timestamp": now
            }
        ],
        "created_at": now,
        "updated_at": now
    }
    
    DB_REQUESTS[req_id] = record
    return record


@app.get("/api/demand-intake/requests")
def list_demand_intakes(
    requester_id: Optional[str] = None,
    status_filter: Optional[str] = Query(None, alias="status"),
    is_draft: Optional[bool] = None
):
    results = list(DB_REQUESTS.values())
    if requester_id:
        results = [r for r in results if r.get("step1") and r["step1"].get("requester_id") == requester_id]
    if status_filter:
        results = [r for r in results if r.get("status") == status_filter]
    if is_draft is not None:
        results = [r for r in results if r.get("is_draft") == is_draft]
    return {"requests": results}


@app.get("/api/demand-intake/requests/{request_id}")
def get_demand_intake(request_id: str):
    if request_id not in DB_REQUESTS:
        raise HTTPException(status_code=404, detail="Demand intake request not found")
    return DB_REQUESTS[request_id]


@app.put("/api/demand-intake/requests/{request_id}")
def update_demand_intake(request_id: str, payload: DemandIntakeUpdate):
    if request_id not in DB_REQUESTS:
        raise HTTPException(status_code=404, detail="Demand intake request not found")
    
    record = DB_REQUESTS[request_id]
    now = datetime.utcnow().isoformat()
    
    old_status = record["status"]
    
    if payload.step1 is not None:
        record["step1"] = payload.step1.model_dump(mode="json")
    if payload.step2 is not None:
        record["step2"] = payload.step2.model_dump(mode="json")
    if payload.step3 is not None:
        record["step3"] = payload.step3.model_dump(mode="json")
    if payload.step4 is not None:
        record["step4"] = payload.step4.model_dump(mode="json")
    if payload.step5 is not None:
        record["step5"] = payload.step5.model_dump(mode="json")
        
    record["current_step"] = payload.step
    if payload.is_draft is not None:
        record["is_draft"] = payload.is_draft
        if not payload.is_draft and old_status == "draft":
            record["status"] = "submitted"
            
    record["updated_at"] = now
    
    if record["status"] != old_status:
        record["approval_history"].append({
            "history_id": f"HIST-{request_id}-{len(record['approval_history'])+1}",
            "request_id": request_id,
            "from_status": old_status,
            "to_status": record["status"],
            "actor": "system_or_user",
            "comment": f"Status updated via wizard save/submit",
            "timestamp": now
        })
        
    record["audit_log"].append({
        "log_id": f"LOG-{request_id}-{len(record['audit_log'])+1}",
        "request_id": request_id,
        "action": "UPDATE_DEMAND_INTAKE",
        "actor": "system_or_user",
        "field_changed": "current_step",
        "old_value": str(record.get("current_step")),
        "new_value": str(payload.step),
        "timestamp": now
    })
    
    return record


@app.post("/api/demand-intake/requests/{request_id}/submit")
def submit_demand_intake(request_id: str):
    if request_id not in DB_REQUESTS:
        raise HTTPException(status_code=404, detail="Demand intake request not found")
    
    record = DB_REQUESTS[request_id]
    now = datetime.utcnow().isoformat()
    old_status = record["status"]
    
    record["is_draft"] = False
    record["status"] = "pending_approval"
    record["current_step"] = 6  # Step 6 is Status Tracking / Completed submission view
    record["updated_at"] = now
    
    record["approval_history"].append({
        "history_id": f"HIST-{request_id}-{len(record['approval_history'])+1}",
        "request_id": request_id,
        "from_status": old_status,
        "to_status": "pending_approval",
        "actor": record.get("step1", {}).get("requester_id", "requester"),
        "comment": "Demand intake submitted for approval",
        "timestamp": now
    })
    
    record["audit_log"].append({
        "log_id": f"LOG-{request_id}-{len(record['audit_log'])+1}",
        "request_id": request_id,
        "action": "SUBMIT_DEMAND_INTAKE",
        "actor": record.get("step1", {}).get("requester_id", "requester"),
        "field_changed": "status",
        "old_value": old_status,
        "new_value": "pending_approval",
        "timestamp": now
    })
    
    return record

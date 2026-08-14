from fastapi.testclient import TestClient
from app.main import app, DB_REQUESTS

client = TestClient(app)


def setup_function():
    DB_REQUESTS.clear()


def test_health():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_mock_vendor_search():
    # Valid search
    response = client.post("/mock/vendor-search", json={"query": "Acme"})
    assert response.status_code == 200
    data = response.json()
    assert "matches" in data
    assert len(data["matches"]) >= 1
    assert data["matches"][0]["company_name"] == "Acme Corp Sdn Bhd"

    # Invalid query
    response_err = client.post("/mock/vendor-search", json={"query": ""})
    assert response_err.status_code == 400


def test_mock_budget_check():
    response = client.post("/mock/budget-check", json={
        "charge_account": "ACC-12345",
        "amount": 10000.0,
        "funding_type": "opex"
    })
    assert response.status_code == 200
    data = response.json()
    assert data["budget_status"] == "approved"
    assert data["available_balance"] == 500000.00

    # Missing charge account
    res_err = client.post("/mock/budget-check", json={
        "charge_account": "",
        "amount": 10000.0,
        "funding_type": "opex"
    })
    assert res_err.status_code == 400

    # Invalid funding type
    res_err2 = client.post("/mock/budget-check", json={
        "charge_account": "ACC-12345",
        "amount": 10000.0,
        "funding_type": "invalid"
    })
    assert res_err2.status_code == 422


def test_mock_notify():
    response = client.post("/mock/notify", json={
        "request_id": "PR-2025-00001",
        "event": "submitted",
        "recipients": ["procurement@company.com"]
    })
    assert response.status_code == 201 or response.status_code == 200
    data = response.json()
    assert data["status"] == "logged"
    assert "notification_id" in data


def test_mock_employee_directory():
    response = client.get("/mock/employee-directory?query=Alice")
    assert response.status_code == 200
    data = response.json()
    assert "employees" in data
    assert len(data["employees"]) == 1
    assert data["employees"][0]["name"] == "Alice Wonderland"

    response_all = client.get("/mock/employee-directory")
    assert response_all.status_code == 200
    assert len(response_all.json()["employees"]) >= 2


def test_demand_intake_wizard_lifecycle():
    # 1. Create Draft (Step 1)
    payload_step1 = {
        "step": 1,
        "is_draft": True,
        "step1": {
            "category": "IT",
            "request_type": "New Purchase",
            "description": "Enterprise Cloud Migration Software",
            "outsourcing_flag": False,
            "urgency_level": "high",
            "requester_id": "EMP-102"
        }
    }
    create_res = client.post("/api/demand-intake/requests", json=payload_step1)
    assert create_res.status_code == 201
    created_data = create_res.json()
    req_id = created_data["request_id"]
    assert req_id.startswith("PR-")
    assert created_data["is_draft"] is True
    assert created_data["status"] == "draft"
    assert created_data["current_step"] == 1

    # 2. Update Draft (Advance to Step 2 & 3 with Budget and Supplier)
    payload_update = {
        "step": 3,
        "is_draft": True,
        "step2": {
            "budget_status": "approved",
            "budget_amount": 150000.0,
            "funding_type": "capex",
            "charge_account": "ACC-IT-001"
        },
        "step3": {
            "single_source_flag": False,
            "vendor_id": "VEND-001",
            "company_name": "Acme Corp Sdn Bhd"
        }
    }
    update_res = client.put(f"/api/demand-intake/requests/{req_id}", json=payload_update)
    assert update_res.status_code == 200
    updated_data = update_res.json()
    assert updated_data["current_step"] == 3
    assert updated_data["step2"]["budget_amount"] == 150000.0
    assert updated_data["step3"]["vendor_id"] == "VEND-001"

    # 3. Retrieve Draft / Resume
    get_res = client.get(f"/api/demand-intake/requests/{req_id}")
    assert get_res.status_code == 200
    assert get_res.json()["request_id"] == req_id

    # 4. List requests with filter
    list_res = client.get(f"/api/demand-intake/requests?is_draft=true")
    assert list_res.status_code == 200
    assert len(list_res.json()["requests"]) >= 1

    # 5. Submit Intake (Step 6 / Final status tracking)
    submit_res = client.post(f"/api/demand-intake/requests/{req_id}/submit")
    assert submit_res.status_code == 200
    submitted_data = submit_res.json()
    assert submitted_data["is_draft"] is False
    assert submitted_data["status"] == "pending_approval"
    assert submitted_data["current_step"] == 6
    assert len(submitted_data["approval_history"]) >= 2
    assert len(submitted_data["audit_log"]) >= 2

    # 6. Non-existent request error
    bad_get = client.get("/api/demand-intake/requests/PR-9999-99999")
    assert bad_get.status_code == 404

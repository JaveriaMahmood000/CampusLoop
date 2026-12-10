"""Automated check of the complete CampusLoop workflow.

Run from the project root:   python -m pytest -v
Uses a temporary database, so your real data/campusloop.db is never touched.
"""

from datetime import date

import pytest
from fastapi.testclient import TestClient

from app import database
from app.main import app

STUDENT = {"X-Role": "student"}
FACULTY = {"X-Role": "faculty"}
ADMIN = {"X-Role": "admin"}


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(database, "DATA_DIR", tmp_path)
    monkeypatch.setattr(database, "DB_PATH", tmp_path / "test.db")
    with TestClient(app) as test_client:  # runs the startup (creates + seeds the DB)
        yield test_client


def new_item(report_type="Found", **overrides):
    data = {
        "title": "Test backpack",
        "description": "Grey backpack with a laptop sleeve and a red zip.",
        "category": "Accessories",
        "location": "Central Library",
        "report_type": report_type,
        "report_date": date.today().isoformat(),
        "contact_name": "Test Student",
        "contact_email": "test.student@campus.example",
    }
    data.update(overrides)
    return data


def new_claim(email="claimant@campus.example"):
    return {
        "claimant_name": "Claim Maker",
        "claimant_email": email,
        "explanation": "I left this bag on the second floor yesterday evening.",
        "identifying_details": "Red zip, laptop sleeve, keyring inside.",
    }


def test_dashboard_statistics_come_from_database(client):
    stats = client.get("/api/stats", headers=STUDENT).json()
    assert stats["total_items"] == 9
    assert stats["unresolved_lost"] == 3
    assert stats["available_found"] == 4
    assert stats["returned"] == 1
    assert stats["pending_claims"] == 4
    assert len(stats["recent_items"]) == 6


def test_report_search_and_filter(client):
    lost = client.post("/api/items", json=new_item("Lost", title="Lost keys"), headers=STUDENT)
    assert lost.status_code == 201
    found = client.post("/api/items", json=new_item("Found"), headers=FACULTY)
    assert found.status_code == 201
    assert found.json()["reported_by"] == "Faculty"

    items = client.get("/api/items", headers=STUDENT).json()
    assert len(items) == 11
    assert items[0]["title"] == "Test backpack"  # newest first

    assert len(client.get("/api/items?search=umbrella", headers=STUDENT).json()) == 1
    assert len(client.get("/api/items?search=Cafeteria", headers=STUDENT).json()) == 1
    assert all(i["category"] == "Electronics"
               for i in client.get("/api/items?category=Electronics", headers=STUDENT).json())
    assert all(i["report_type"] == "Lost"
               for i in client.get("/api/items?report_type=Lost", headers=STUDENT).json())
    assert all(i["status"] == "Returned"
               for i in client.get("/api/items?status=Returned", headers=STUDENT).json())
    # wildcard characters are treated literally
    assert client.get("/api/items?search=%25", headers=STUDENT).json() == []


def test_validation_and_roles(client):
    bad = client.post("/api/items", json=new_item(contact_email="not-an-email"), headers=STUDENT)
    assert bad.status_code == 422
    future = client.post("/api/items", json=new_item(report_date="2999-01-01"), headers=STUDENT)
    assert future.status_code == 422
    assert client.post("/api/items", json=new_item(), headers=ADMIN).status_code == 403
    assert client.get("/api/admin/claims", headers=STUDENT).status_code == 403
    assert client.get("/api/items", headers={"X-Role": "visitor"}).status_code == 400


def test_claim_rules(client):
    # item 2 is a lost item: cannot be claimed
    assert client.post("/api/items/2/claims", json=new_claim(), headers=STUDENT).status_code == 400
    # item 7 is open and found
    first = client.post("/api/items/7/claims", json=new_claim(), headers=STUDENT)
    assert first.status_code == 201 and first.json()["status"] == "Pending"
    duplicate = client.post("/api/items/7/claims", json=new_claim("CLAIMANT@campus.example"), headers=STUDENT)
    assert duplicate.status_code == 409
    # item 9 is already returned
    assert client.post("/api/items/9/claims", json=new_claim(), headers=STUDENT).status_code == 409
    assert client.post("/api/items/999/claims", json=new_claim(), headers=STUDENT).status_code == 404


def test_admin_approval_rejection_and_return(client):
    # Item 1 has two pending claims (ids 1 and 2). Approve one.
    assert client.post("/api/items/1/claims", json=new_claim(), headers=STUDENT).status_code == 201
    approved = client.post("/api/admin/claims/1/approve", headers=ADMIN)
    assert approved.status_code == 200
    assert approved.json()["other_claims_rejected"] == 2
    assert client.get("/api/items/1", headers=STUDENT).json()["status"] == "Claimed"
    claims = {c["id"]: c["status"] for c in client.get("/api/admin/claims", headers=ADMIN).json()}
    assert claims[1] == "Approved" and claims[2] == "Rejected"

    # Reject a different pending claim (claim 3, item 3)
    assert client.post("/api/admin/claims/3/reject", headers=ADMIN).status_code == 200
    assert client.post("/api/admin/claims/3/reject", headers=ADMIN).status_code == 409

    # Return: only items with an approved claim
    assert client.post("/api/admin/items/3/return", headers=ADMIN).status_code == 409
    assert client.post("/api/admin/items/1/return", headers=ADMIN).status_code == 200
    assert client.post("/api/admin/items/1/return", headers=ADMIN).status_code == 409

    stats = client.get("/api/stats", headers=ADMIN).json()
    assert stats["returned"] == 2
    assert stats["pending_claims"] == 1  # only claim 4 is left pending


def test_found_item_email_is_private(client):
    found = client.get("/api/items/1", headers=STUDENT).json()
    assert found["contact_email"] is None
    assert client.get("/api/items/1", headers=ADMIN).json()["contact_email"]
    lost = client.get("/api/items/2", headers=STUDENT).json()
    assert lost["contact_email"]


def test_claim_tracking(client):
    result = client.get("/api/claims?email=Zainab.Ali@campus.example", headers=STUDENT).json()
    assert len(result) == 1 and result[0]["status"] == "Pending"


def test_data_survives_a_restart(tmp_path, monkeypatch):
    monkeypatch.setattr(database, "DATA_DIR", tmp_path)
    monkeypatch.setattr(database, "DB_PATH", tmp_path / "persist.db")
    with TestClient(app) as first:
        first.post("/api/items", json=new_item(title="Persistent item"), headers=STUDENT)
    with TestClient(app) as second:  # simulated restart
        titles = [i["title"] for i in second.get("/api/items", headers=STUDENT).json()]
        assert "Persistent item" in titles
        assert len(titles) == 10  # demo data was not inserted twice

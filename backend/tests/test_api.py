from datetime import timedelta
import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, SQLModel, create_engine
from sqlalchemy.pool import StaticPool

import app.database as db_module
from app.database import get_session
from app.main import app
from app.models import PackageConfig, utc_now
from app.services.reminder_service import process_overdue_reminders


@pytest.fixture(name="client")
def client_fixture():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    original_engine = db_module.engine
    db_module.engine = engine

    SQLModel.metadata.create_all(engine)
    with Session(engine) as session:
        session.add(
            PackageConfig(
                id=1,
                package_name="Default Package",
                active_slots_json='["Morning", "Afternoon", "Night"]',
                meals_per_day=3,
                low_balance_threshold=3,
                is_configured=False,
                onboarding_state="none",
            )
        )
        session.commit()

    def get_session_override():
        with Session(engine) as session:
            yield session

    app.dependency_overrides[get_session] = get_session_override
    with TestClient(app) as client:
        yield client, engine
    app.dependency_overrides.clear()
    db_module.engine = original_engine


def _meta_payload(text: str, sender: str = "919999999999") -> dict:
    return {
        "object": "whatsapp_business_account",
        "entry": [
            {
                "id": "12345",
                "changes": [
                    {
                        "field": "messages",
                        "value": {
                            "messages": [
                                {
                                    "from": sender,
                                    "id": "wamid.test",
                                    "timestamp": "1700000000",
                                    "type": "text",
                                    "text": {"body": text},
                                }
                            ]
                        },
                    }
                ],
            }
        ],
    }


def _meta_button_payload(btn_id: str, title: str, sender: str = "919999999999") -> dict:
    return {
        "object": "whatsapp_business_account",
        "entry": [
            {
                "id": "12345",
                "changes": [
                    {
                        "field": "messages",
                        "value": {
                            "messages": [
                                {
                                    "from": sender,
                                    "id": "wamid.btn",
                                    "timestamp": "1700000000",
                                    "type": "interactive",
                                    "interactive": {
                                        "type": "button_reply",
                                        "button_reply": {"id": btn_id, "title": title},
                                    },
                                }
                            ]
                        },
                    }
                ],
            }
        ],
    }


def test_default_unconfigured_package(client):
    test_client, _ = client
    res = test_client.get("/api/dashboard")
    assert res.status_code == 200
    data = res.json()
    assert data["remaining_meals"] == 0
    assert data["package"]["is_configured"] is False
    assert data["package"]["meals_per_day"] == 3


def test_whatsapp_onboarding_payment_day_and_buttons(client):
    test_client, _ = client

    # 1. "hi" -> asks meal count
    hi = test_client.post("/webhook/whatsapp", json=_meta_payload("hi"))
    assert hi.status_code == 200
    assert "How many meals a day" in hi.json()["reply"]

    # 2. "1" -> asks slot
    count_res = test_client.post("/webhook/whatsapp", json=_meta_payload("1"))
    assert "Which slot" in count_res.json()["reply"]

    # 3. "night" -> saves Night Only and asks monthly payment day
    slot_res = test_client.post("/webhook/whatsapp", json=_meta_payload("night"))
    assert "What day of the month" in slot_res.json()["reply"]

    # 4. "5" -> saves payment day = 5
    pay_res = test_client.post("/webhook/whatsapp", json=_meta_payload("5"))
    assert "5" in pay_res.json()["reply"]

    dash = test_client.get("/api/dashboard").json()
    assert dash["package"]["is_configured"] is True
    assert dash["package"]["active_slots"] == ["Night"]
    assert dash["package"]["payment_day_of_month"] == 5
    assert dash["next_payment_due_date"] is not None

    # 5. Advance + interactive button reply for Veg + Skip
    test_client.post("/webhook/whatsapp", json=_meta_payload("paid 3000 for 30 meals"))
    btn_veg = test_client.post("/webhook/whatsapp", json=_meta_button_payload("veg", "Veg"))
    assert btn_veg.status_code == 200
    assert btn_veg.json()["remaining_meals"] == 29
    assert "Veg (Night)" in btn_veg.json()["reply"]

    skip_res = test_client.post("/webhook/whatsapp", json=_meta_button_payload("skip", "Skip"))
    assert skip_res.status_code == 200
    assert skip_res.json()["remaining_meals"] == 29
    assert "Skipped (Night)" in skip_res.json()["reply"]


def test_auto_skip_after_24_hours(client):
    test_client, engine = client
    with Session(engine) as session:
        pkg = session.get(PackageConfig, 1)
        assert pkg is not None
        pkg.is_configured = True
        pkg.active_slots = ["Night"]
        pkg.meals_per_day = 1
        pkg.last_reminder_sent_at = utc_now() - timedelta(hours=25)
        pkg.pending_reminder_for_date = "2026-12-08"
        session.add(pkg)
        session.commit()

        skipped = process_overdue_reminders(session)
        assert skipped is True

    logs = test_client.get("/api/logs").json()
    assert len(logs) == 1
    assert logs[0]["entry_type"] == "skip"
    assert logs[0]["source"] == "cron"
    assert logs[0]["meals_delta"] == 0


def test_manual_crud_and_cycle_spend(client):
    test_client, _ = client
    pkg_res = test_client.put(
        "/api/package",
        json={
            "package_name": "Night Tiffin",
            "active_slots": ["Night"],
            "meals_per_day": 1,
            "payment_day_of_month": 10,
            "veg_price": 80,
            "nonveg_price": 120,
        },
    )
    assert pkg_res.status_code == 200
    assert pkg_res.json()["payment_day_of_month"] == 10

    test_client.post("/api/logs", json={"entry_type": "advance", "meals_credited": 10, "amount": 1000})
    test_client.post("/api/logs", json={"entry_type": "veg"})
    test_client.post("/api/logs", json={"entry_type": "nonveg"})
    test_client.post("/api/logs", json={"entry_type": "skip"})

    dash = test_client.get("/api/dashboard").json()
    assert dash["remaining_meals"] == 8
    assert dash["cycle_veg_count"] == 1
    assert dash["cycle_nonveg_count"] == 1
    assert dash["cycle_skip_count"] == 1
    assert dash["cycle_spend"] == 200.0

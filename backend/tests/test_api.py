from datetime import datetime, timedelta
import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, SQLModel, create_engine
from sqlalchemy.pool import StaticPool

import app.database as db_module
from app.database import get_session
from app.main import app
from app.models import PackageConfig, utc_now
from app.services.dashboard_service import IST
from app.services.reminder_service import (
    _due_reminder_date,
    process_overdue_reminders_for_user,
    run_daily_reminder_job,
)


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


def _register_user(client: TestClient, name: str, phone: str, password: str) -> dict:
    res = client.post(
        "/api/auth/register",
        json={"name": name, "phone_number": phone, "password": password},
    )
    assert res.status_code == 201
    return res.json()


def test_auth_and_user_isolation(client):
    test_client, _ = client
    assert test_client.get("/api/dashboard").status_code == 401

    u1 = _register_user(test_client, "Alice", "919111111111", "secret1")
    u2 = _register_user(test_client, "Bob", "919222222222", "secret2")

    h1 = {"Authorization": f"Bearer {u1['access_token']}"}
    h2 = {"Authorization": f"Bearer {u2['access_token']}"}

    test_client.post(
        "/api/logs",
        headers=h1,
        json={"entry_type": "advance", "meals_credited": 15},
    )
    assert test_client.get("/api/dashboard", headers=h1).json()["remaining_meals"] == 15
    assert test_client.get("/api/dashboard", headers=h2).json()["remaining_meals"] == 0


def test_whatsapp_unregistered_password_and_full_onboarding(client):
    test_client, _ = client

    # 1. Unregistered number
    unreg = test_client.post("/webhook/whatsapp", json=_meta_payload("hi", sender="919888888888"))
    assert unreg.status_code == 200
    assert "not registered yet" in unreg.json()["reply"]

    # 2. Register user on web
    reg = _register_user(test_client, "Atulya", "919431184757", "mypass123")
    headers = {"Authorization": f"Bearer {reg['access_token']}"}

    # 3. First WhatsApp message asks for password
    p1 = test_client.post("/webhook/whatsapp", json=_meta_payload("hi", sender="919431184757"))
    assert "password" in p1.json()["reply"].lower()

    # 4. Wrong password
    p2 = test_client.post("/webhook/whatsapp", json=_meta_payload("wrongpass", sender="919431184757"))
    assert "Incorrect password" in p2.json()["reply"]

    # 5. Correct password -> unlocks and starts onboarding
    p3 = test_client.post("/webhook/whatsapp", json=_meta_payload("mypass123", sender="919431184757"))
    assert "How many meals a day" in p3.json()["reply"]

    # 6. "2 morning night" -> asks Morning reminder time, then Night reminder time
    s1 = test_client.post("/webhook/whatsapp", json=_meta_payload("2 morning night", sender="919431184757"))
    assert "Morning" in s1.json()["reply"]
    s2 = test_client.post("/webhook/whatsapp", json=_meta_payload("9:30 AM", sender="919431184757"))
    assert "Night" in s2.json()["reply"]
    s3 = test_client.post("/webhook/whatsapp", json=_meta_payload("11:00 PM", sender="919431184757"))
    assert "What day of the month" in s3.json()["reply"]

    # 7. Payment day "5" -> asks prior meals
    s4 = test_client.post("/webhook/whatsapp", json=_meta_payload("5", sender="919431184757"))
    assert "already taken" in s4.json()["reply"]

    # 8. Prior meals: yes -> 4 veg -> 2 nonveg -> 30 advance => 24 remaining
    test_client.post("/webhook/whatsapp", json=_meta_payload("yes", sender="919431184757"))
    test_client.post("/webhook/whatsapp", json=_meta_payload("4", sender="919431184757"))
    test_client.post("/webhook/whatsapp", json=_meta_payload("2", sender="919431184757"))
    s8 = test_client.post("/webhook/whatsapp", json=_meta_payload("30", sender="919431184757"))
    assert s8.json()["remaining_meals"] == 24

    dash = test_client.get("/api/dashboard", headers=headers).json()
    assert dash["remaining_meals"] == 24
    assert dash["cycle_veg_count"] == 4
    assert dash["cycle_nonveg_count"] == 2
    assert dash["package"]["slot_reminder_times"]["Morning"] == "09:30"
    assert dash["package"]["slot_reminder_times"]["Night"] == "23:00"

    # 9. Interactive button reply
    btn = test_client.post(
        "/webhook/whatsapp",
        json=_meta_button_payload("night veg", "Veg (Night)", sender="919431184757"),
    )
    assert btn.json()["remaining_meals"] == 23


def test_per_slot_24h_auto_skip(client):
    test_client, engine = client
    reg = _register_user(test_client, "TestUser", "919777777777", "pass1234")
    uid = reg["user"]["id"]
    headers = {"Authorization": f"Bearer {reg['access_token']}"}

    with Session(engine) as session:
        pkg = session.exec(
            db_module.Session(engine).query(PackageConfig)
        ).first() if False else None
        from sqlmodel import select
        pkg = session.exec(select(PackageConfig).where(PackageConfig.user_id == uid)).first()
        assert pkg is not None
        pkg.is_configured = True
        pkg.active_slots = ["Morning", "Night"]
        pkg.meals_per_day = 2
        pkg.slot_reminders_state = {
            "Night": {
                "date": "2026-12-08",
                "sent_at": (utc_now() - timedelta(hours=25)).isoformat(),
            }
        }
        session.add(pkg)
        session.commit()

        skipped = process_overdue_reminders_for_user(session, uid)
        assert skipped == 1

    logs = test_client.get("/api/logs", headers=headers).json()
    assert len(logs) == 1
    assert logs[0]["entry_type"] == "skip"
    assert logs[0]["meal_slot"] == "Night"
    assert logs[0]["source"] == "cron"


def test_reminder_window_ist_and_no_1am_reminders():
    # 22:30 IST reminder triggers at 22:45 IST on the same day
    on_time_ist = datetime(2026, 12, 18, 22, 45, tzinfo=IST)
    due_date = _due_reminder_date("22:30", on_time_ist)
    assert due_date is not None
    assert due_date.isoformat() == "2026-12-18"

    # At 01:00 AM IST (> 60m after 22:30), it must NOT wake the user up
    one_am = datetime(2026, 12, 19, 1, 0, tzinfo=IST)
    assert _due_reminder_date("22:30", one_am) is None

    # Late-night 23:45 IST reminder caught at 00:10 AM IST wraps to yesterday's IST date
    late_wrap = datetime(2026, 12, 19, 0, 10, tzinfo=IST)
    wrapped_due = _due_reminder_date("23:45", late_wrap)
    assert wrapped_due is not None
    assert wrapped_due.isoformat() == "2026-12-18"


def test_vacation_pause_and_continue_resume(client):
    test_client, engine = client
    reg = _register_user(test_client, "VacayUser", "919666666666", "pass1234")
    uid = reg["user"]["id"]
    headers = {"Authorization": f"Bearer {reg['access_token']}"}

    # Verify WhatsApp and configure Night at 22:30
    test_client.post("/webhook/whatsapp", json=_meta_payload("hi", sender="919666666666"))
    test_client.post("/webhook/whatsapp", json=_meta_payload("pass1234", sender="919666666666"))
    test_client.post("/webhook/whatsapp", json=_meta_payload("1 night", sender="919666666666"))
    test_client.post("/webhook/whatsapp", json=_meta_payload("10:30 PM", sender="919666666666"))
    test_client.post("/webhook/whatsapp", json=_meta_payload("skip", sender="919666666666"))
    test_client.post("/webhook/whatsapp", json=_meta_payload("no", sender="919666666666"))

    # Say "vacation" -> pauses reminders and prevents auto-skip
    v = test_client.post("/webhook/whatsapp", json=_meta_payload("vacation", sender="919666666666"))
    assert "Vacation Mode ON" in v.json()["reply"]
    assert test_client.get("/api/dashboard", headers=headers).json()["package"]["is_paused"] is True

    with Session(engine) as session:
        due_utc = datetime(2026, 12, 18, 17, 5, tzinfo=IST)
        res = run_daily_reminder_job(session, now=due_utc)
        assert res["reminders_sent"] == 0
        assert res["auto_skipped"] == 0

    # Say "continue" -> resumes reminders
    c = test_client.post("/webhook/whatsapp", json=_meta_payload("continue", sender="919666666666"))
    assert "Welcome back" in c.json()["reply"]
    assert test_client.get("/api/dashboard", headers=headers).json()["package"]["is_paused"] is False

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, SQLModel, create_engine
from sqlalchemy.pool import StaticPool

import app.database as db_module
from app.database import get_session
from app.main import app
from app.models import PackageConfig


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
        yield client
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


def test_default_unconfigured_package(client: TestClient):
    res = client.get("/api/dashboard")
    assert res.status_code == 200
    data = res.json()
    assert data["remaining_meals"] == 0
    assert data["package"]["is_configured"] is False
    assert data["package"]["meals_per_day"] == 3


def test_whatsapp_interactive_onboarding_and_logging(client: TestClient):
    # 1. User says "hi" -> WhatsApp agent asks how many meals a day
    hi = client.post("/webhook/whatsapp", json=_meta_payload("hi"))
    assert hi.status_code == 200
    assert "How many meals a day" in hi.json()["reply"]

    # 2. User replies "1" -> WhatsApp agent asks which slot
    count_res = client.post("/webhook/whatsapp", json=_meta_payload("1"))
    assert count_res.status_code == 200
    assert "Which slot" in count_res.json()["reply"]

    # 3. User replies "night" -> saves Night Only (1 meal/day)
    slot_res = client.post("/webhook/whatsapp", json=_meta_payload("night"))
    assert slot_res.status_code == 200
    assert "Night Only" in slot_res.json()["reply"]

    dash = client.get("/api/dashboard").json()
    assert dash["package"]["is_configured"] is True
    assert dash["package"]["active_slots"] == ["Night"]
    assert dash["package"]["meals_per_day"] == 1

    # 4. Log advance via WhatsApp
    r1 = client.post("/webhook/whatsapp", json=_meta_payload("paid 3000 for 30 meals"))
    assert r1.status_code == 200
    assert r1.json()["remaining_meals"] == 30

    # 5. Log "nonveg" without slot -> auto-picks Night
    r2 = client.post("/webhook/whatsapp", json=_meta_payload("nonveg"))
    assert r2.status_code == 200
    assert r2.json()["remaining_meals"] == 29
    assert "Non-Veg (Night)" in r2.json()["reply"]

    # 6. Reconfigure anytime via "setup" -> "2 morning night"
    client.post("/webhook/whatsapp", json=_meta_payload("setup"))
    r_reconf = client.post("/webhook/whatsapp", json=_meta_payload("2 morning night"))
    assert r_reconf.status_code == 200
    assert "Morning & Night" in r_reconf.json()["reply"]

    dash2 = client.get("/api/dashboard").json()
    assert dash2["package"]["active_slots"] == ["Morning", "Night"]
    assert dash2["package"]["meals_per_day"] == 2


def test_manual_crud_and_low_balance(client: TestClient):
    # Configure to Night Only via API
    pkg_res = client.put(
        "/api/package",
        json={"package_name": "Night Tiffin", "active_slots": ["Night"], "meals_per_day": 1},
    )
    assert pkg_res.status_code == 200
    assert pkg_res.json()["is_configured"] is True

    adv = client.post(
        "/api/logs",
        json={"entry_type": "advance", "meals_credited": 4, "amount": 400, "notes": "Mini topup"},
    )
    assert adv.status_code == 201

    meal = client.post("/api/logs", json={"entry_type": "veg"})
    assert meal.status_code == 201
    meal_id = meal.json()["id"]
    assert meal.json()["meal_slot"] == "Night"

    dash = client.get("/api/dashboard").json()
    assert dash["remaining_meals"] == 3
    assert dash["is_low_balance"] is True

    patched = client.patch(f"/api/logs/{meal_id}", json={"entry_type": "nonveg", "notes": "Chicken curry"})
    assert patched.status_code == 200
    assert patched.json()["entry_type"] == "nonveg"

    deleted = client.delete(f"/api/logs/{meal_id}")
    assert deleted.status_code == 204
    assert client.get("/api/dashboard").json()["remaining_meals"] == 4


def test_webhook_verification(client: TestClient):
    res = client.get(
        "/webhook/whatsapp",
        params={
            "hub.mode": "subscribe",
            "hub.verify_token": "tiffintrack_verify_token",
            "hub.challenge": "987654",
        },
    )
    assert res.status_code == 200
    assert res.text == "987654"

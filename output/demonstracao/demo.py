"""Ambiente local e isolado para a apresentação do Nutri+."""

import asyncio
import os
import secrets
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BACKEND = ROOT / "backend"
os.chdir(BACKEND)
sys.path.insert(0, str(BACKEND))

import psycopg
from app.config.settings import get_settings
from cryptography.fernet import Fernet
from dotenv import dotenv_values
from sqlalchemy.engine import make_url

DB_NAME = "nutri_tcc_apresentacao_20261126"
original = make_url(get_settings().database_url)
if original.host not in {"localhost", "127.0.0.1", "::1"}:
    raise SystemExit("A demonstração exige PostgreSQL local.")
local = Path(__file__).with_name(".env")
if not local.exists():
    local.write_text(
        f"JWT_SECRET={secrets.token_urlsafe(48)}\n"
        f"OUTBOX_ENCRYPTION_KEY={Fernet.generate_key().decode()}\n"
        f"DEMO_PASSWORD={secrets.token_urlsafe(15)}\n"
    )
    local.chmod(0o600)
config = dotenv_values(local)
os.environ.update({k: v for k, v in config.items() if v is not None})
os.environ.update(
    DATABASE_URL=original.set(database=DB_NAME).render_as_string(hide_password=False),
    APP_ENV="development",
    WHATSAPP_ENABLED="false",
    WHATSAPP_SENDS_ENABLED="false",
    UAZAPI_BASE_URL="https://example.com",
    UAZAPI_WEBHOOK_BASE_URL="https://example.com",
    UAZAPI_ADMIN_TOKEN="",
    UAZAPI_INSTANCE_TOKEN="",
    SMTP_HOST="127.0.0.1",
    SMTP_PORT="1025",
    SMTP_USERNAME="",
    SMTP_PASSWORD="",
    CORS_ORIGINS='["http://127.0.0.1:5174","http://localhost:5174"]',
)
get_settings.cache_clear()


async def accounts():
    from app.care.account_models import ProfessionalProfileModel
    from app.database.session import AsyncSessionLocal
    from app.security.password import PasswordHasher
    from app.users.domain.enums import UserRole, UserStatus
    from app.users.infrastructure.models import UserModel
    from sqlalchemy import select

    rows = {}
    async with AsyncSessionLocal() as db, db.begin():
        for role, name in [
            (UserRole.ADMIN, "Admin Demonstração"),
            (UserRole.NUTRITIONIST, "Marina Demo"),
            (UserRole.PATIENT, "Ana Demo"),
        ]:
            email = f"{role.value}@nutri-demo.example.com"
            user = await db.scalar(select(UserModel).where(UserModel.email == email))
            if user is None:
                user = UserModel(
                    name=name,
                    email=email,
                    role=role,
                    status=UserStatus.ACTIVE,
                    email_notifications=False,
                    password_hash=PasswordHasher().hash(config["DEMO_PASSWORD"]),
                )
                db.add(user)
                await db.flush()
                if role == UserRole.NUTRITIONIST:
                    db.add(
                        ProfessionalProfileModel(
                            user_id=user.id,
                            name=name,
                            crn="CRN-6 00000 • DEMONSTRAÇÃO",
                            bio="Perfil fictício para o TCC.",
                        )
                    )
            rows[role.value] = str(user.id)
    return rows


def prepare():
    from psycopg import sql

    with psycopg.connect(
        original.render_as_string(hide_password=False).replace(
            "postgresql+psycopg:", "postgresql:"
        ),
        autocommit=True,
        connect_timeout=5,
    ) as c:
        if not c.execute(
            "SELECT 1 FROM pg_database WHERE datname=%s", (DB_NAME,)
        ).fetchone():
            c.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(DB_NAME)))
    subprocess.run([sys.executable, "-m", "alembic", "upgrade", "head"], check=True)
    ids = asyncio.run(accounts())
    from datetime import timedelta
    from uuid import uuid7

    from app.care.plan_router import local_today
    from app.main import app
    from fastapi.testclient import TestClient

    with TestClient(app) as client:

        def request(method, path, role, payload=None):
            response = client.request(
                method, "/api/v1" + path, headers=headers[role], json=payload
            )
            if response.status_code >= 400:
                raise RuntimeError(
                    f"{method} {path}: {response.status_code} {response.text}"
                )
            return response.json() if response.content else None

        headers = {}
        for role in ids:
            login = client.post(
                "/api/v1/auth/login",
                json={
                    "email": f"{role}@nutri-demo.example.com",
                    "password": config["DEMO_PASSWORD"],
                },
            )
            assert login.status_code == 200, login.text
            headers[role] = {"Authorization": f"Bearer {login.json()['access_token']}"}
        base = f"/patients/{ids['patient']}"
        request(
            "PUT",
            base + "/assignment",
            "admin",
            {"nutritionist_id": ids["nutritionist"]},
        )
        intake = request("GET", base + "/intake", "patient")
        if not intake["revision"]:
            data = {
                "version": 1,
                "goal": {"primary": "weight-loss", "details": "Mais disposição"},
                "food": {
                    "liked": ["Banana", "Arroz"],
                    "disliked": [],
                    "avoided": [],
                    "pattern": "omnivore",
                    "otherPattern": "",
                },
                "restrictions": {
                    "allergies": [],
                    "noAllergies": True,
                    "intolerances": [],
                    "noIntolerances": True,
                    "other": "",
                },
                "health": {
                    "conditions": [],
                    "medications": [],
                    "supplements": [],
                    "digestiveSymptoms": "",
                },
                "routine": {
                    "mealsPerDay": "4",
                    "eatingSchedule": "Rotina regular",
                    "waterLiters": "2.0",
                    "eatingOutFrequency": "Poucas vezes",
                    "difficulties": "Organizar refeições durante a semana",
                },
                "lifestyle": {
                    "activityType": "Caminhada",
                    "activityFrequency": "3 vezes/semana",
                    "sleepHours": "8",
                    "alcohol": "",
                    "smoking": "",
                },
            }
            data["observations"] = "Dados fictícios para demonstração acadêmica."
            request(
                "PUT",
                base + "/intake",
                "patient",
                {"intake": data, "expected_revision": 0},
            )
        today = local_today()
        goal = request("GET", base + "/weight-goal", "nutritionist")
        if not goal["revision"]:
            request(
                "PUT",
                base + "/weight-goal",
                "nutritionist",
                {"target_kg": 68, "expected_revision": 0},
            )
        if not request("GET", base + "/measurements", "nutritionist")["total"]:
            for days, weight in [
                (28, 74.0),
                (21, 73.5),
                (14, 72.8),
                (7, 72.2),
                (0, 71.6),
            ]:
                request(
                    "POST",
                    base + "/measurements",
                    "nutritionist",
                    {
                        "measured_on": (today - timedelta(days=days)).isoformat(),
                        "weight_kg": weight,
                        "body_fat_pct": 25,
                        "note": "Medição fictícia para apresentação.",
                    },
                )
        plans = request("GET", base + "/plans", "nutritionist")
        if not any(
            item["title"] == "Plano demonstrativo — 4 refeições"
            for item in plans["items"]
        ):
            content = {
                "title": "Plano demonstrativo — 4 refeições",
                "start_on": today.isoformat(),
                "end_on": (today + timedelta(days=30)).isoformat(),
                "water_liters": 2.0,
                "meals": [
                    {
                        "id": str(uuid7()),
                        "title": "Almoço",
                        "time": "12:30",
                        "foods": [{"id": str(uuid7()), "name": "Arroz", "grams": 100}],
                        "substitutions": [
                            {
                                "id": str(uuid7()),
                                "foods": [
                                    {"id": str(uuid7()), "name": "Batata", "grams": 120}
                                ],
                            }
                        ],
                        "calories": 400,
                        "protein": 30,
                        "carbs": 45,
                        "fats": 10,
                    }
                ],
            }
            content["meals"] = [
                {
                    "id": str(uuid7()),
                    "title": title,
                    "time": hour,
                    "foods": [
                        {"id": str(uuid7()), "name": name, "grams": grams}
                        for name, grams in foods
                    ],
                    "substitutions": [
                        {
                            "id": str(uuid7()),
                            "foods": [
                                {"id": str(uuid7()), "name": replacement, "grams": 100}
                            ],
                        }
                    ],
                    "calories": kcal,
                    "protein": protein,
                    "carbs": carbs,
                    "fats": fats,
                }
                for title, hour, foods, replacement, kcal, protein, carbs, fats in [
                    (
                        "Café da manhã",
                        "07:00",
                        [("Pão integral", 50), ("Ovo", 50), ("Banana", 80)],
                        "Aveia",
                        350,
                        15,
                        45,
                        12,
                    ),
                    (
                        "Almoço",
                        "12:30",
                        [
                            ("Arroz", 100),
                            ("Feijão", 100),
                            ("Frango", 100),
                            ("Salada", 100),
                        ],
                        "Batata",
                        550,
                        35,
                        65,
                        17,
                    ),
                    (
                        "Lanche",
                        "16:00",
                        [("Iogurte natural", 170), ("Maçã", 100)],
                        "Banana",
                        250,
                        10,
                        35,
                        8,
                    ),
                    (
                        "Jantar",
                        "19:00",
                        [("Batata", 150), ("Frango", 100), ("Legumes", 100)],
                        "Arroz",
                        450,
                        30,
                        50,
                        14,
                    ),
                ]
            ]
            content["guidance"] = (
                "Exemplo fictício para demonstração. Não constitui prescrição."
            )
            plan = request("POST", base + "/plans", "nutritionist", content)
            request(
                "POST",
                base + f"/plans/{plan['id']}/publish",
                "nutritionist",
                {"expected_revision": 1},
            )
        current = request("GET", base + "/plans/current", "patient")
        pdf = client.get(
            "/api/v1" + base + f"/plans/{current['id']}/pdf", headers=headers["patient"]
        )
        assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF-")
        Path(__file__).with_name("plano-demonstrativo.pdf").write_bytes(pdf.content)
        appointments = request("GET", "/appointments", "nutritionist")
        if not appointments["total"]:
            request(
                "POST",
                "/appointments",
                "nutritionist",
                {
                    "id": str(uuid7()),
                    "patient_id": ids["patient"],
                    "appointment_on": (today + timedelta(days=3)).isoformat(),
                    "appointment_at": "09:00",
                    "format": "Presencial",
                    "location": "Consultório demonstrativo — Unifor",
                    "guidance": "Consulta fictícia para apresentação do TCC.",
                },
            )
        conversation = request("GET", "/conversations", "patient")["items"][0]["id"]
        path = f"/conversations/{conversation}/messages"
        if not request("GET", path, "patient")["total"]:
            for role, text in [
                ("patient", "Olá! Já consigo consultar meu plano na plataforma."),
                (
                    "nutritionist",
                    "Olá, Ana! O plano e sua evolução estão disponíveis. Esta conversa é demonstrativa.",
                ),
            ]:
                request("POST", path, role, {"id": str(uuid7()), "text": text})
        denied = client.get(
            "/api/v1" + base + "/plans/current", headers=headers["admin"]
        )
        assert denied.status_code == 403
    print(
        "Demonstração preparada: login, vínculo, anamnese, evolução, plano, PDF, agenda e chat verificados."
    )
    print("Acesso: http://127.0.0.1:5174/login")
    print(
        "Contas: admin@nutri-demo.example.com | nutritionist@nutri-demo.example.com | patient@nutri-demo.example.com"
    )
    print("Senha:", config["DEMO_PASSWORD"])


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "serve":
        import uvicorn

        uvicorn.run("app.main:app", host="127.0.0.1", port=8001)
    else:
        prepare()

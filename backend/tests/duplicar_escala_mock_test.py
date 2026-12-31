# Teste de duplicar escala pela API (rota + captura de erro), sem Mongo real.
# Requer: pip install mongomock-motor. Rodar: python backend/tests/duplicar_escala_mock_test.py
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
os.environ.setdefault("MONGO_URL", "mongodb://x"); os.environ.setdefault("DB_NAME", "t"); [os.environ.setdefault(k, "x") for k in ("JWT_SECRET","ADMIN_EMAIL","ADMIN_PASSWORD","APP_PUBLIC_URL","EMAIL_FROM_NAME","EMERGENT_EMAIL_KEY","EMERGENT_PUSH_KEY","VAPID_PRIVATE_KEY","VAPID_PUBLIC_KEY","VAPID_SUBJECT")]
import motor.motor_asyncio as mm
from mongomock_motor import AsyncMongoMockClient
mm.AsyncIOMotorClient = AsyncMongoMockClient
import asyncio
import httpx
from fastapi import FastAPI
import core, tenant, escala_ciclo, escala_erros
tenant.definir("luh")
db = core.db
OK, FAIL = [], []
def chk(n, c, i=""): (OK if c else FAIL).append(n + ("" if c else f" -> {i}"))
ADM = {"id": "adm", "name": "Adm", "role": "ADMIN", "permissions": list(core.ALL)}
app = FastAPI()
app.include_router(escala_ciclo.router, prefix="/api")
app.middleware("http")(escala_erros.capturar)
for r in app.routes:  # sem login: todas as permissões respondem com o administrador do teste
    for d in getattr(getattr(r, "dependant", None), "dependencies", []):
        app.dependency_overrides[d.call] = lambda: ADM

async def main():
    await db.users.insert_many([{"id": i, "name": n, "role": "CORRETOR", "active": a, "produto": {"modo": "todos", "itens": []}} for i, n, a in (("c1", "Ana", True), ("c2", "Beto", True), ("c3", "Saiu", False))])
    await db.plantao_locais.insert_one({"id": "L", "nome": "BOTANICO", "ativo": True, "dias": list(range(7)), "prioridade": 1, "periodos": [{"id": "m", "nome": "Manhã", "inicio": "08:00", "fim": "13:00", "vagas": 1}]})
    await db.escalas.insert_one({"id": "E", "nome": "BOTANICO – Janeiro/2099", "status": "publicada", "inicio": "2099-01-01", "fim": "2099-01-31", "local_ids": ["L"], "participantes": ["c1", "c2", "c3"], "modo": "igualitario",
                                 "regras": [{"tipo": "fixo", "corretor_id": "c1", "dia_semana": 1, "local_id": "L", "periodo_id": "m"}, {"tipo": "fixo", "corretor_id": "c3", "dia_semana": 2, "local_id": "L", "periodo_id": "m"},
                                            {"tipo": "indisponivel", "corretor_id": "c2", "data_inicio": "2099-01-05"}]})
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
        dup = lambda **b: c.post("/api/escalas/E/duplicar", json=b)
        r = await dup(nome="Botânico verão", inicio="2099-02-01", fim="2099-02-28")
        d = r.json()
        chk("duplica sem erro", r.status_code == 200, d)
        chk("nome informado, período e rascunho", (d.get("nome"), d.get("inicio"), d.get("fim"), d.get("status")) == ("Botânico verão", "2099-02-01", "2099-02-28", "rascunho"), d)
        chk("um plantão por dia, com corretor ativo", len(d.get("plantoes", [])) == 28 and {p["corretor_id"] for p in d["plantoes"]} == {"c1", "c2"}, len(d.get("plantoes", [])))
        chk("regras: fica a de quem está na equipe; saem a de quem saiu e a indisponibilidade antiga", [x["corretor_id"] for x in d.get("regras", [])] == ["c1"], d.get("regras"))
        r = await dup(inicio="2099-03-01", fim="2099-03-31")
        chk("sem nome: nome automático", r.json().get("nome") == "BOTANICO – Março/2099", r.json().get("nome"))
        r = await dup(nome="x", inicio="2099-01-10", fim="2099-01-20")
        chk("mesmo local e período: avisa a escala existente", r.status_code == 409 and r.json()["detail"]["code"] == "escala_sobreposta", r.text)
        r = await dup(nome="x", inicio="2099-05-10", fim="2099-05-01")
        chk("data final antes da inicial: explica o problema", r.status_code == 400 and "anterior" in r.json()["detail"]["problemas"][0]["o_que"], r.text)
    o = await db.escalas.find_one({"id": "E"})
    chk("original intacta", o["status"] == "publicada" and len(o["regras"]) == 3)
    print("OK", len(OK)); print("FALHAS", FAIL)
    sys.exit(1 if FAIL else 0)
asyncio.run(main())

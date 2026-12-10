"""Roleta ligada à escala com a VAGA do plantão vazia, e produto com duas roletas (UNIQUE STAND e TENDA UNIQUE).
Caso real (10/12/2026, 15:27): vaga do Stand 13:30–18:00 vazia (0/1). A roleta do Stand tratava como "fora do horário" e
seguia a ordem normal: o lead foi para a Naiara, que não estava de plantão, enquanto a roleta da Tenda estava funcionando.
Roda sem banco real (mongomock_motor): pip install mongomock-motor; python -m pytest tests/test_roleta_vaga_vazia.py"""
import asyncio, os, sys
from datetime import datetime
from zoneinfo import ZoneInfo

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
for k, v in {"MONGO_URL": "mongodb://localhost", "DB_NAME": "teste_vaga_vazia", "JWT_SECRET": "x"}.items():
    os.environ.setdefault(k, v)
mm = pytest.importorskip("mongomock_motor")

TZ = ZoneInfo("America/Sao_Paulo")
DIA = "2026-12-10"  # quinta
TODOS_DIAS = [0, 1, 2, 3, 4, 5, 6]


def em(h, m=0):
    return datetime(2026, 12, 10, h, m, tzinfo=TZ)


def membro(n):
    return {"user_id": n, "nome": n, "qtd": None, "ausente": False, "photo_id": None}


async def montar(tenda=True):
    import core, roleta_plantao as rp, routes_sdr as rs, roleta_escala as re_, escala_vinculo as ev, notif_horario as nh, local_exclusoes as lx, represados as rep
    db, clk = mm.AsyncMongoMockClient()["t"], {"t": em(15, 27)}

    async def nada(*a, **k):
        return None

    async def bloq(ids):
        return set()
    for mod in (core, rp, rs, re_, ev, nh, lx, rep):
        mod.db = db
    rp.notify = rs.notify = re_.notify = rep.notify = nada
    async def ninguem():
        return []
    rp.gestores_ids = ninguem
    nh.bloqueados = bloq
    rp.now = rs.now = re_.now = rep.now = lambda: clk["t"]
    await db.escalas.insert_many([{"id": "eS", "nome": "Unique Stand", "status": "publicada", "local_ids": ["lS"]},
                                  {"id": "eT", "nome": "Unique Tenda", "status": "publicada", "local_ids": ["lT"]}])
    await db.plantao_locais.insert_many([{"id": "lS", "nome": "Stand", "empreendimento_id": "U"}, {"id": "lT", "nome": "Tenda", "empreendimento_id": "U"}])
    pls = [("pP", "lS", "eS", "Priscila", "09:00", "13:30"), ("pV", "lS", "eS", None, "13:30", "18:00")]
    if tenda:
        pls.append(("pK", "lT", "eT", "Klesia", "13:00", "18:00"))
    await db.plantoes.insert_many([{"id": i, "data": DIA, "escala_id": e, "corretor_id": c, "corretor_nome": c, "local_id": l, "local_nome": l,
                                    "inicio": a, "fim": b, "vaga": 1, "status": "ok", **({"presenca": {"hora": a}} if c else {})} for i, l, e, c, a, b in pls])
    base = {"status": "ativa", "tipo": "normal", "produto_id": "U", "dias": TODOS_DIAS, "hora_ini": "00:00", "hora_fim": "23:59", "pos": 0, "na_vez": 0,
            "volta": {}, "rodada": 1, "qtd_padrao": 1, "historico": []}
    await db.roletas.insert_one({**base, "id": "RS", "nome": "UNIQUE STAND", "created_at": "1", "escala": {"ativo": True, "locais": ["lS"], "participantes": "marcados"},
                                 "membros": [membro(n) for n in ("Jacinta", "Naiara", "Paula", "Priscila")]})
    if tenda:
        await db.roletas.insert_one({**base, "id": "RT", "nome": "TENDA UNIQUE", "created_at": "2", "escala": {"ativo": True, "locais": ["lT"], "participantes": "marcados"},
                                     "membros": [membro(n) for n in ("Klesia", "Irene")]})
    return db, clk, rs


async def novo_lead(db, rs, lid):
    lead = {"id": lid, "nome": lid, "produto": {"id": "U", "nome": "UNIQUE"}, "origem": "WhatsApp", "status": "novo", "corretor_id": None, "historico": []}
    await db.leads.insert_one(dict(lead))
    r = await rs.roleta_do_produto("U")
    rs._atende = lambda u, p: True
    import routes_meucrm
    routes_meucrm.perfil_ok = lambda u, t: True
    for n in ("Jacinta", "Naiara", "Paula", "Priscila", "Klesia", "Irene"):
        await db.users.update_one({"id": n}, {"$set": {"name": n}}, upsert=True)
    m = await rs.enviar_para_roleta(lead, r)
    return r["nome"], (m or {}).get("nome"), await db.leads.find_one({"id": lid}, {"_id": 0})


def test_vaga_vazia_lead_aguarda_sdr():
    async def go():
        db, clk, rs = await montar(tenda=False)
        roleta, quem, ld = await novo_lead(db, rs, "Fernando")
        assert roleta == "UNIQUE STAND" and quem is None and ld.get("roleta_fila") and not ld.get("oferta")
        r = await db.roletas.find_one({"id": "RS"}, {"_id": 0})
        assert r["escala_turno"]["modo"] == "vago" and any("Vaga do plantão vazia" in h["descricao"] for h in r["historico"])
        clk["t"] = em(19, 0)  # depois do plantão: fora do horário, segue a ordem normal da roleta (como antes)
        _, quem2, _ = await novo_lead(db, rs, "Outro")
        assert quem2 == "Jacinta"
    asyncio.run(go())


def test_produto_com_duas_roletas_vai_para_a_que_tem_plantao():
    async def go():
        db, clk, rs = await montar(tenda=True)
        roleta, quem, _ = await novo_lead(db, rs, "Fernando")
        assert (roleta, quem) == ("TENDA UNIQUE", "Klesia")
    asyncio.run(go())

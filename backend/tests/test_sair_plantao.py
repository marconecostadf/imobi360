"""Botão "Sair do plantão" (pedido do Marcone, 10/12/2026): o corretor presente toca em Sair, deixa de estar presente e
sai da Roleta do Plantão; a vez passa para os outros. Tocando de novo em "Estou no plantão" ele volta no fim da roleta.
Roda sem banco real (mongomock_motor): pip install mongomock-motor; python -m pytest tests/test_sair_plantao.py"""
import asyncio, os, sys
from datetime import datetime
from zoneinfo import ZoneInfo

import pytest
from fastapi import HTTPException

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
for k, v in {"MONGO_URL": "mongodb://localhost", "DB_NAME": "teste_sair", "JWT_SECRET": "x"}.items():
    os.environ.setdefault(k, v)
mm = pytest.importorskip("mongomock_motor")

TZ = ZoneInfo("America/Sao_Paulo")


async def cenario():
    import core, roleta_plantao as rp, routes_sdr as rs, escala_vinculo as ev, notif_horario as nh
    db, clk, avisos = mm.AsyncMongoMockClient()["t"], {"t": datetime(2026, 12, 10, 9, 0, tzinfo=TZ)}, []

    async def nota(ev_, tit, *a, **k):
        avisos.append(tit)

    async def bloq(ids):
        return set()

    async def nada(*a, **k):
        return None
    for mod in (core, rp, rs, ev, nh):
        mod.db = db
    rp.notify = rs.notify = nota
    nh.bloqueados = bloq
    rp.now = lambda: clk["t"]
    core.manager_of = nada
    rs.processar_fila = nada
    await db.escalas.insert_one({"id": "e", "nome": "Stand", "status": "publicada", "local_ids": ["l"]})
    await db.plantao_locais.insert_one({"id": "l", "nome": "Stand", "empreendimento_id": "U"})
    await db.plantoes.insert_many([{"id": f"p{n}", "data": "2026-12-10", "escala_id": "e", "corretor_id": n, "corretor_nome": n, "local_id": "l", "local_nome": "Stand",
                                    "inicio": "09:00", "fim": "18:00", "vaga": i, "status": "ok", "presenca": {"hora": "09:00"}} for i, n in enumerate(["Ana", "Bia", "Caio"])])
    await db.roletas.insert_one({"id": "R", "nome": "Plantão", "tipo": "plantao", "status": "ativa", "produto_id": "U", "membros": [], "pos": 0,
                                 "na_vez": 0, "volta": {}, "rodada": 1, "qtd_padrao": 1, "historico": []})

    async def membros():
        r = await db.roletas.find_one({"id": "R"}, {"_id": 0})
        await rp.sync(r)
        return [m["user_id"] for m in r["membros"]]

    async def lead():
        r = await db.roletas.find_one({"id": "R"}, {"_id": 0})
        await rp.sync(r)
        x = await rs._avancar(r)
        await rs._salvar_ponteiros(r)
        return x["nome"]

    out = {"inicio": await membros(), "l1": await lead()}
    clk["t"] = datetime(2026, 12, 10, 10, 0, tzinfo=TZ)
    out["sair"] = await rp.sair_plantao("pBia", rp.SairIn(motivo="almoço"), {"id": "Bia", "name": "Bia"})
    out["apos_sair"] = await membros()
    out["leads"] = [await lead(), await lead(), await lead()]
    out["meu"] = await rp.meu_hoje({"id": "Bia", "name": "Bia"})
    out["painel"] = (await rp.presenca_hoje({"id": "adm"}))["contagem"]
    out["avisos"] = list(avisos)
    try:
        await rp.sair_plantao("pBia", None, {"id": "Ana", "name": "Ana"})
    except HTTPException as e:
        out["outro"] = e.status_code
    clk["t"] = datetime(2026, 12, 10, 11, 0, tzinfo=TZ)
    out["voltar"] = await rp.marcar_presenca("pBia", None, None, {"id": "Bia", "name": "Bia"})
    out["apos_voltar"] = await membros()
    out["pl"] = await db.plantoes.find_one({"id": "pBia"}, {"_id": 0})
    return out


def test_sair_e_voltar_do_plantao():
    o = asyncio.run(cenario())
    assert o["inicio"] == ["Ana", "Bia", "Caio"]
    assert o["sair"]["saida"]["hora"] == "10:00" and o["sair"]["saida"]["motivo"] == "almoço"
    assert "Bia" not in o["apos_sair"]
    assert "Bia" not in o["leads"]
    assert o["meu"][0]["situacao"] == "saiu" and o["meu"][0]["saida"]
    assert o["painel"]["saiu"] == 1 and o["painel"]["chegou"] == 2
    assert any("saiu do plantão" in a for a in o["avisos"])
    assert o["outro"] == 404
    assert o["voltar"]["voltou"] and o["apos_voltar"][-1] == "Bia"
    assert not o["pl"].get("saida") and o["pl"]["saidas"][0]["voltou_hora"] == "11:00"


async def cenario_sdr():
    import core, roleta_plantao as rp, routes_sdr as rs, escala_vinculo as ev, notif_horario as nh, roleta_painel as rpn
    db, clk, avisos = mm.AsyncMongoMockClient()["t"], {"t": datetime(2026, 12, 10, 10, 0, tzinfo=TZ)}, []

    async def nota(ev_, tit, msg, *a, **k):
        avisos.append((tit, k.get("extra_users")))

    async def bloq(ids):
        return set()

    async def nada(*a, **k):
        return None
    for mod in (core, rp, rs, ev, nh, rpn):
        mod.db = db
    rp.notify = rs.notify = nota
    nh.bloqueados = bloq
    rp.now = lambda: clk["t"]
    core.manager_of = nada
    rs.processar_fila = nada
    await db.escalas.insert_one({"id": "e", "nome": "Stand", "status": "publicada", "local_ids": ["l"]})
    await db.plantao_locais.insert_one({"id": "l", "nome": "Stand", "empreendimento_id": "U"})
    await db.plantoes.insert_many([{"id": f"p{n}", "data": "2026-12-10", "escala_id": "e", "corretor_id": n, "corretor_nome": n, "local_id": "l", "local_nome": "Stand",
                                    "inicio": "09:00", "fim": "18:00", "vaga": i, "status": "ok", "presenca": {"hora": "09:00"} if n != "Caio" else None} for i, n in enumerate(["Ana", "Bia", "Caio"])])
    await db.roletas.insert_one({"id": "R", "nome": "Plantão", "tipo": "plantao", "status": "ativa", "produto_id": "U", "membros": [], "pos": 0,
                                 "na_vez": 0, "volta": {}, "rodada": 1, "qtd_padrao": 1, "historico": []})
    sdr = {"id": "sdr", "name": "Sara SDR"}
    out = {}
    out["painel"] = {x["user_id"]: x["plantao"] for x in (await rp.painel("R", sdr))["participantes"]}
    out["sair"] = await rp.sdr_sair("Bia", rp.SairIn(motivo="foi embora"), sdr)
    r = await db.roletas.find_one({"id": "R"}, {"_id": 0})
    await rp.sync(r)
    out["membros"] = [m["user_id"] for m in r["membros"]]
    out["pl"] = await db.plantoes.find_one({"id": "pBia"}, {"_id": 0})
    out["avisos"] = list(avisos)
    for uid in ("Bia", "Caio"):
        try:
            await rp.sdr_sair(uid, None, sdr)
        except HTTPException as e:
            out[f"erro_{uid}"] = e.status_code
    out["voltar"] = await rp.sdr_voltar("Bia", sdr)
    r = await db.roletas.find_one({"id": "R"}, {"_id": 0})
    await rp.sync(r)
    out["membros2"] = [m["user_id"] for m in r["membros"]]
    return out


def test_sdr_tira_e_volta_corretor_do_plantao():
    o = asyncio.run(cenario_sdr())
    assert o["painel"] == {"Ana": {"estado": "presente", "hora": "09:00"}, "Bia": {"estado": "presente", "hora": "09:00"}}
    assert o["sair"]["saida"]["por"] == "Sara SDR" and o["sair"]["saida"]["motivo"] == "foi embora"
    assert o["membros"] == ["Ana"] and o["pl"]["saida"]["hora"] == "10:00"
    assert any(t == "Você saiu do plantão" and u == ["Bia"] for t, u in o["avisos"])
    assert o["erro_Bia"] == 400 and o["erro_Caio"] == 400  # já saiu / não marcou presença
    assert o["voltar"]["voltou"] and o["membros2"] == ["Ana", "Bia"]

"""Roleta do Plantão com escalas VINCULADAS de horários diferentes (ex.: Unique Stand 09–18 e Unique Tenda 10–18).
Quando o plantão da outra escala começa, a rodada continua: ninguém recebe de novo antes de todos receberem.
Caso real (10/12/2026): Priscila, Jacy e de novo Jacy, quando o 3º deveria ser o Paul.
Roda sem banco real (mongomock_motor): pip install mongomock-motor; python -m pytest tests/test_plantao_vinculadas_rodada.py"""
import asyncio, os, sys
from datetime import datetime
from zoneinfo import ZoneInfo

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
for k, v in {"MONGO_URL": "mongodb://localhost", "DB_NAME": "teste_plantao_vinc", "JWT_SECRET": "x"}.items():
    os.environ.setdefault(k, v)
mm = pytest.importorskip("mongomock_motor")

TZ = ZoneInfo("America/Sao_Paulo")
DIA = "2026-12-10"


def em(h, m=0):
    return datetime(2026, 12, 10, h, m, tzinfo=TZ)


async def cenario(tres=False):
    import core, roleta_plantao as rp, routes_sdr as rs, escala_vinculo as ev, notif_horario as nh
    db, clk = mm.AsyncMongoMockClient()["t"], {"t": None}

    async def nada(*a, **k):
        return None

    async def bloq(ids):
        return set()
    for mod in (core, rp, rs, ev, nh):
        mod.db = db
    rp.notify = rs.notify = nada
    nh.bloqueados = bloq
    rp.now = lambda: clk["t"]
    await db.escalas.insert_many([{"id": "eS", "nome": "Unique Stand", "status": "publicada", "local_ids": ["lS"], "vinculadas": ["eT"]},
                                  {"id": "eT", "nome": "Unique Tenda", "status": "publicada", "local_ids": ["lT"], "vinculadas": ["eS"]},
                                  {"id": "eA", "nome": "Unique Ação", "status": "publicada" if tres else "rascunho", "local_ids": ["lA"], "vinculadas": ["eT"]}])
    await db.plantao_locais.insert_many([{"id": "lS", "nome": "Stand", "empreendimento_id": "U"}, {"id": "lT", "nome": "Tenda", "empreendimento_id": "U"},
                                        {"id": "lA", "nome": "Ação", "empreendimento_id": "U"}])
    pl = [("Jacy", "lS", "eS", "09:00", 1), ("Priscila", "lS", "eS", "09:00", 2), ("Paul", "lT", "eT", "10:00", 1), ("Marta", "lA", "eA", "10:30", 1)]
    await db.plantoes.insert_many([{"id": f"p{n}", "data": DIA, "escala_id": e, "corretor_id": n, "corretor_nome": n, "local_id": l, "local_nome": l,
                                    "inicio": i, "fim": "14:00" if n == "Marta" else "18:00", "vaga": v, "status": "ok"} for n, l, e, i, v in pl])
    await db.roletas.insert_one({"id": "R", "nome": "Plantão Unique", "tipo": "plantao", "status": "ativa", "produto_id": "U", "membros": [], "pos": 0,
                                 "na_vez": 0, "volta": {}, "rodada": 1, "qtd_padrao": 1, "historico": []})

    async def sync_em(h, m):
        clk["t"] = em(h, m)
        r = await db.roletas.find_one({"id": "R"}, {"_id": 0})
        await rp.sync(r)
        return r

    async def presenca(n, h, m):
        await db.plantoes.update_one({"id": f"p{n}"}, {"$set": {"presenca": {"hora": f"{h:02d}:{m:02d}"}}})
        await sync_em(h, m)

    async def lead(h, m):
        r = await sync_em(h, m)
        x = await rs._avancar(r)
        await rs._salvar_ponteiros(r)
        return x["nome"]

    await presenca("Priscila", 9, 1)
    await presenca("Jacy", 9, 5)
    rec = [await lead(9, 30), await lead(9, 50)]
    await presenca("Paul", 10, 0)  # o plantão da escala vinculada (Tenda) começa às 10h
    rec.append(await lead(10, 20))
    if tres:  # 3ª escala (Ação, vinculada à Tenda = em cadeia com o Stand) entra às 10h30 e sai às 14h
        await presenca("Marta", 10, 30)
    rec += [await lead(10, 40), await lead(11, 0), await lead(11, 20)]
    if tres:
        rec += [await lead(14, 10), await lead(14, 20)]
    return rec


def test_rodada_continua_quando_escala_vinculada_comeca():
    assert asyncio.run(cenario()) == ["Priscila", "Jacy", "Paul", "Priscila", "Jacy", "Paul"]


def test_tres_escalas_vinculadas_stand_tenda_acao():
    assert asyncio.run(cenario(tres=True)) == ["Priscila", "Jacy", "Paul", "Marta", "Priscila", "Jacy", "Paul", "Priscila"]

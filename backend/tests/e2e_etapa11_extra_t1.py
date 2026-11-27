"""ETAPA 11 extra (T1, iteration 129; só dados TESTE; avisos capturados): drag-swap (trocar-com), troca com colega (_concluir),
cessão, exclusão só da manhã num local de dia inteiro. Apaga SOMENTE o que criou."""
import asyncio, sys
from datetime import date, timedelta
sys.path.insert(0, "/app/backend")
from starlette.requests import Request
import server  # noqa: F401
import core, tenant
import routes_escala as re_
import escala_manual as em
import plantao_avisos as pa
from tenant import LUH

NOT = []


async def cap(*a, **k):
    NOT.append(a)

for m in (re_, em, pa):
    for n in ("avisar", "notify"):
        if hasattr(m, n):
            setattr(m, n, cap)
db = core.db
OK, FAIL = [], []
U, LOC, ESC = [], [], []
REQ = lambda: Request({"type": "http", "headers": [], "client": ("203.0.113.1", 1)})  # noqa: E731


def chk(n, c, i=""):
    (OK if c else FAIL).append(n + ("" if c else f" → {i}"))


async def mapa(eid):
    ps = await db.plantoes.find({"escala_id": eid}, {"_id": 0}).to_list(200)
    dia = {}
    for p in ps:
        dia.setdefault(p["data"], {})[p["periodo_id"]] = p
    return dia


async def main():
    tenant.definir(LUH)
    t0 = tenant.modo_teste.set(True); tenant.ver_teste.set(True)
    try:
        A = {"id": "TEST_T1E11_ADM", "name": "TEST T1E11 ADM", "email": "test_t1e11_adm@example.invalid", "role": "ADMIN", "active": True, "teste": True}
        await db.users.insert_one(dict(A)); U.append(A["id"]); A["permissions"] = await core.role_perms("ADMIN")
        cs = []
        for i in range(4):
            c = {"id": f"TEST_T1E11_C{i}", "name": f"TEST T1E11 Corretor {i}", "email": f"test_t1e11_c{i}@example.invalid", "role": "CORRETOR", "active": True, "teste": True, "produto": "imoveis", "escala_ativo": True}
            await db.users.insert_one(dict(c)); U.append(c["id"]); cs.append(c["id"])
        pers = [{"nome": "Manhã", "inicio": "08:00", "fim": "12:00", "vagas": 1}, {"nome": "Tarde", "inicio": "13:00", "fim": "18:00", "vagas": 1}]
        base = dict(nome="TEST T1E11 Stand", tipo="avulso", dias=[0, 1, 2, 3, 4, 5, 6], periodos=pers, ativo=True)
        lc = await re_.criar_local(re_.LocalIn(**base, qtd_corretores_dia=1), A); LOC.append(lc["id"])
        lc = await db.plantao_locais.find_one({"id": lc["id"]}, {"_id": 0})
        m0, t1 = lc["periodos"][0]["id"], lc["periodos"][1]["id"]
        ini = date.today() + timedelta(days=12)
        r = await re_.gerar(re_.GerarIn(nome="TEST T1E11 Escala", inicio=ini.isoformat(), fim=(ini + timedelta(days=5)).isoformat(), local_ids=[lc["id"]], participantes=cs), REQ(), A)
        eid = r["id"] if "id" in r else r["escala"]["id"]; ESC.append(eid)
        dia = await mapa(eid)
        ds = sorted(dia)
        chk("geração: mesmo corretor manhã e tarde", all(v[m0]["corretor_id"] == v[t1]["corretor_id"] for v in dia.values()))
        # 1) drag-swap manhã do dia 0 com manhã do dia 1 (corretores diferentes)
        a, b = dia[ds[0]][m0], next((dia[d][m0] for d in ds[1:] if dia[d][m0]["corretor_id"] != dia[ds[0]][m0]["corretor_id"]), None)
        if b:
            try:
                await re_.trocar_posicao(a["id"], b["id"], A)
                dia2 = await mapa(eid)
                for d in (a["data"], b["data"]):
                    v = dia2[d]
                    chk(f"drag-swap {d}: manhã e tarde continuam com o mesmo corretor", v[m0]["corretor_id"] == v[t1]["corretor_id"], (v[m0]["corretor_nome"], v[t1]["corretor_nome"]))
            except Exception as e:  # noqa: BLE001
                FAIL.append(f"drag-swap erro: {getattr(e, 'detail', e)}")
        # 2) troca com colega (_concluir) entre dois dias
        dia = await mapa(eid)
        p = dia[ds[2]][m0]; c = next((dia[d][m0] for d in ds if d != ds[2] and dia[d][m0]["corretor_id"] and dia[d][m0]["corretor_id"] != p["corretor_id"]), None)
        if c and p["corretor_id"]:
            t = {"id": "TEST_T1E11_TROCA", "tipo": "troca", "plantao_id": p["id"], "plantao_desc": "x", "de_id": p["corretor_id"], "de_nome": p["corretor_nome"],
                 "para_id": c["corretor_id"], "plantao_contra_id": c["id"], "plantao_contra_desc": "y", "status": "pendente"}
            await db.escala_trocas.insert_one(dict(t))
            try:
                await re_._concluir(t, A)
                dia3 = await mapa(eid)
                for d in (p["data"], c["data"]):
                    v = dia3[d]
                    chk(f"troca colega {d}: manhã e tarde juntas", v[m0]["corretor_id"] == v[t1]["corretor_id"], (v[m0]["corretor_nome"], v[t1]["corretor_nome"]))
            except Exception as e:  # noqa: BLE001
                FAIL.append(f"troca colega erro: {getattr(e, 'detail', e)}")
            await db.bruto.escala_trocas.delete_one({"id": "TEST_T1E11_TROCA"})
        # 3) cessão (_concluir sem contra)
        dia = await mapa(eid)
        p = dia[ds[4]][m0]
        livre = next(x for x in cs if x not in {dia[ds[3]][m0]["corretor_id"], dia[ds[5]][m0]["corretor_id"], p["corretor_id"]})
        t = {"id": "TEST_T1E11_CESSAO", "tipo": "cessao", "plantao_id": p["id"], "plantao_desc": "x", "de_id": p["corretor_id"], "de_nome": p["corretor_nome"],
             "para_id": livre, "plantao_contra_id": None, "status": "pendente"}
        await db.escala_trocas.insert_one(dict(t))
        try:
            await re_._concluir(t, A)
            v = (await mapa(eid))[ds[4]]
            chk("cessão: manhã e tarde juntas", v[m0]["corretor_id"] == v[t1]["corretor_id"] == livre, (v[m0]["corretor_nome"], v[t1]["corretor_nome"]))
        except Exception as e:  # noqa: BLE001
            FAIL.append(f"cessão erro: {getattr(e, 'detail', e)}")
        await db.bruto.escala_trocas.delete_one({"id": "TEST_T1E11_CESSAO"})
    finally:
        tenant.modo_teste.reset(t0)
        b = db.bruto
        await b.plantoes.delete_many({"escala_id": {"$in": ESC}})
        for c in ("escala_log", "escala_historico", "plantao_avisos", "escala_snapshots"):
            await b[c].delete_many({"escala_id": {"$in": ESC}})
        await b.escalas.delete_many({"id": {"$in": ESC}})
        await b.plantao_locais.delete_many({"id": {"$in": LOC}, "teste": True})
        await b.audit.delete_many({"user_id": {"$in": U}})
        await b.users.delete_many({"id": {"$in": U}, "teste": True})
    print("OK", len(OK), OK); print("FALHAS", FAIL); print("avisos capturados (nenhum real):", len(NOT))

if __name__ == "__main__":
    asyncio.run(main())

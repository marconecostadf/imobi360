"""ETAPA 11 (só dados TESTE; avisos capturados): local com 2 períodos e 1 corretor no dia → o mesmo corretor faz manhã e tarde
(montagem, troca manual, retirada, indisponível, aviso único); locais reais sem mudança. Apaga SOMENTE o que criou."""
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


async def erro(coro):
    try:
        await coro
    except Exception as e:  # noqa: BLE001
        return getattr(e, "detail", str(e))


async def main():
    tenant.definir(LUH)
    t0 = tenant.modo_teste.set(True); tenant.ver_teste.set(True)
    try:
        reais0 = await db.bruto.plantao_locais.find({"teste": {"$ne": True}}, {"_id": 0}).to_list(50)
        chk("locais reais com 2 períodos receberam a quantidade da regra atual (≥2)", all(l.get("qtd_corretores_dia", 0) >= 2 for l in reais0 if len(l.get("periodos") or []) == 2) and
            all(l.get("qtd_corretores_dia") is None for l in reais0 if len(l.get("periodos") or []) != 2), [(l["nome"], l.get("qtd_corretores_dia")) for l in reais0])
        A = {"id": "TEST_E11_ADM", "name": "TEST E11 ADM", "email": "test_e11_adm@example.invalid", "role": "ADMIN", "active": True, "teste": True}
        await db.users.insert_one(dict(A)); U.append(A["id"]); A["permissions"] = await core.role_perms("ADMIN")
        cs = []
        for i in range(4):
            c = {"id": f"TEST_E11_C{i}", "name": f"TEST E11 Corretor {i}", "email": f"test_e11_c{i}@example.invalid", "role": "CORRETOR", "active": True, "teste": True, "produto": "imoveis", "escala_ativo": True}
            await db.users.insert_one(dict(c)); U.append(c["id"]); cs.append(c["id"])
        pers = [{"nome": "Manhã", "inicio": "08:00", "fim": "12:00", "vagas": 2}, {"nome": "Tarde", "inicio": "13:00", "fim": "18:00", "vagas": 2}]
        base = dict(nome="TEST E11 Stand", tipo="avulso", dias=[0, 1, 2, 3, 4, 5, 6], periodos=pers, ativo=True)
        chk("2 períodos sem a quantidade → pede o campo", "quantidade de corretores no dia" in str(await erro(re_.criar_local(re_.LocalIn(**base), A))))
        lc = await re_.criar_local(re_.LocalIn(**base, qtd_corretores_dia=1, um_plantao_por_dia=True), A); LOC.append(lc["id"])
        lc = await db.plantao_locais.find_one({"id": lc["id"]}, {"_id": 0})
        chk("1 corretor no dia: vagas fixas em 1 e regra 'um plantão por dia' não se aplica", [p["vagas"] for p in lc["periodos"]] == [1, 1] and lc["um_plantao_por_dia"] is False and lc["qtd_corretores_dia"] == 1)
        lc2 = await re_.criar_local(re_.LocalIn(**{**base, "nome": "TEST E11 Stand 2"}, qtd_corretores_dia=2), A); LOC.append(lc2["id"])
        chk("2 ou mais: mantém as vagas por período (como hoje)", [p["vagas"] for p in (await db.plantao_locais.find_one({"id": lc2["id"]}))["periodos"]] == [2, 2])
        um = await re_.criar_local(re_.LocalIn(**{**base, "nome": "TEST E11 Stand 3", "periodos": pers[:1]}), A); LOC.append(um["id"])
        chk("1 período: campo não aparece (fica vazio)", (await db.plantao_locais.find_one({"id": um["id"]})).get("qtd_corretores_dia") is None)
        ini = date.today() + timedelta(days=10)
        p_t = lc["periodos"][1]["id"]
        regras = [{"corretor_id": cs[1], "tipo": "indisponivel", "data_inicio": (ini + timedelta(days=2)).isoformat(), "periodo_id": p_t}]
        r = await re_.gerar(re_.GerarIn(nome="TEST E11 Escala", inicio=ini.isoformat(), fim=(ini + timedelta(days=6)).isoformat(), local_ids=[lc["id"]], participantes=cs, regras=regras), REQ(), A)
        ESC.append(r["id"] if "id" in r else r["escala"]["id"])
        eid = ESC[0]
        ps = await db.plantoes.find({"escala_id": eid}, {"_id": 0}).to_list(100)
        dia = {}
        for p in ps:
            dia.setdefault(p["data"], {})[p["periodo_id"]] = p
        m0, t0_ = lc["periodos"][0]["id"], p_t
        chk("montagem: 7 dias × manhã + tarde", len(dia) == 7 and all(len(v) == 2 for v in dia.values()), {d: len(v) for d, v in dia.items()})
        chk("montagem: o MESMO corretor na manhã e na tarde todos os dias", all(v[m0]["corretor_id"] and v[m0]["corretor_id"] == v[t0_]["corretor_id"] for v in dia.values()), [(d, v[m0]["corretor_id"], v[t0_]["corretor_id"]) for d, v in dia.items()])
        d2 = (ini + timedelta(days=2)).isoformat()
        chk("indisponível só à tarde → não faz o dia inteiro", dia[d2][m0]["corretor_id"] != cs[1], dia[d2][m0]["corretor_id"])
        cont = {}
        for v in dia.values():
            cont[v[m0]["corretor_id"]] = cont.get(v[m0]["corretor_id"], 0) + 1
        chk("equilíbrio: dia inteiro conta como 1 plantão (diferença ≤ 1)", max(cont.values()) - min(cont.values()) <= 1, cont)
        # troca manual: muda manhã → tarde acompanha
        d0 = ini.isoformat()
        pm, pt = dia[d0][m0], dia[d0][t0_]
        novo = next(c for c in cs if c != pm["corretor_id"] and c != cs[1])
        await re_.atribuir(pm["id"], re_.PlantaoPut(corretor_id=novo, confirmar=True, motivo="TEST troca"), A)
        a1, a2 = await db.plantoes.find_one({"id": pm["id"]}), await db.plantoes.find_one({"id": pt["id"]})
        chk("troca manual na manhã leva a tarde junto (mesmo corretor)", a1["corretor_id"] == a2["corretor_id"] == novo, (a1["corretor_id"], a2["corretor_id"]))
        # troca para quem está indisponível à tarde → bloqueia o dia inteiro
        pm2 = dia[d2][m0]
        e = await erro(re_.atribuir(pm2["id"], re_.PlantaoPut(corretor_id=cs[1], confirmar=False, motivo="TEST"), A))
        chk("não escala no dia inteiro quem está indisponível à tarde", "dia inteiro" in str(e) or "indispon" in str(e).lower(), e)
        # retirar → libera os dois períodos
        await em.retirar(pm["id"], A, "TEST retirada")
        b1, b2 = await db.plantoes.find_one({"id": pm["id"]}), await db.plantoes.find_one({"id": pt["id"]})
        chk("retirar o corretor libera manhã e tarde", not b1.get("corretor_id") and not b2.get("corretor_id"), (b1.get("corretor_id"), b2.get("corretor_id")))
        # aviso de plantão: um só por dia inteiro (08:00–18:00)
        await db.escalas.update_one({"id": eid}, {"$set": {"status": "publicada"}})
        d1 = (ini + timedelta(days=1)).isoformat()
        cands = await pa._candidatos({"id": {"$in": [dia[d1][m0]["id"], dia[d1][t0_]["id"]]}})
        chk("aviso de plantão: um único aviso do dia inteiro (08:00–18:00)", len(cands) == 1 and cands[0]["inicio"] == "08:00" and cands[0]["fim"] == "18:00", [(c["inicio"], c["fim"]) for c in cands])
        # local com 2+: comportamento atual
        r2 = await re_.gerar(re_.GerarIn(nome="TEST E11 Escala 2", inicio=ini.isoformat(), fim=(ini + timedelta(days=6)).isoformat(), local_ids=[lc2["id"]], participantes=cs), REQ(), A)
        ESC.append(r2["id"] if "id" in r2 else r2["escala"]["id"])
        ps2 = await db.plantoes.find({"escala_id": ESC[1]}, {"_id": 0}).to_list(200)
        chk("2 ou mais: 2 vagas por período, como hoje", len(ps2) == 7 * 4, len(ps2))
        reais1 = await db.bruto.plantao_locais.find({"teste": {"$ne": True}}, {"_id": 0}).to_list(50)
        chk("locais reais intactos", reais0 == reais1)
    finally:
        tenant.modo_teste.reset(t0)
        b = db.bruto
        await b.plantoes.delete_many({"escala_id": {"$in": ESC}})
        for c in ("escala_log", "escala_historico", "plantao_avisos"):
            await b[c].delete_many({"escala_id": {"$in": ESC}})
        await b.escalas.delete_many({"id": {"$in": ESC}})
        await b.plantao_locais.delete_many({"id": {"$in": LOC}, "teste": True})
        await b.audit.delete_many({"user_id": {"$in": U}})
        await b.users.delete_many({"id": {"$in": U}, "teste": True})
    print("OK", len(OK)); print("FALHAS", FAIL); print("avisos capturados (nenhum real):", len(NOT))

if __name__ == "__main__":
    asyncio.run(main())

# Iter85 — retest iter84 fixes: percentual inválido -> 400, um_plantao_por_dia=false (2 turnos split/inversão/80%),
#   candidatos/manter-vago 400 em escala publicada, link "Plantão vago" (vdata/vlocal/vper) resolvível na cópia editável
import os
from datetime import datetime, timezone

import pytest
import requests
from pymongo import MongoClient

BASE = os.environ["REACT_APP_BACKEND_URL"].rstrip("/") + "/api"
PW = "Teste@123"
MDB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
TS = datetime.now().strftime("%H%M%S")
C = {"escalas": set(), "locais": [], "sol": set(), "since": None}
MSG = "Percentual do período inválido (1 a 100%)"


def login(email, pw=PW):
    s = requests.Session()
    r = s.post(f"{BASE}/auth/login", json={"email": email, "password": pw, "forcar": True})
    assert r.status_code == 200, r.text
    s.headers["Authorization"] = f"Bearer {r.json()['token']}"
    return s


def uid(k):
    return MDB.users.find_one({"email": f"teste.{k}@luhimoveis.com.br"})["id"]


def mk_local(s, nome, um=False):
    body = {"nome": nome, "um_plantao_por_dia": um, "tipo": "avulso", "dias": [0, 1, 2, 3, 4, 5, 6], "prioridade": 60,
            "periodos": [{"nome": "Manhã", "inicio": "08:00", "fim": "12:00", "vagas": 1}, {"nome": "Tarde", "inicio": "13:00", "fim": "18:00", "vagas": 1}]}
    r = s.post(f"{BASE}/plantao-locais", json=body)
    assert r.status_code == 200, r.text
    C["locais"].append(r.json()["id"])
    return r.json()


def gerar_raw(s, lid, ini, fim, part, regras=None, nome="G"):
    r = s.post(f"{BASE}/escalas/gerar", json={"nome": f"TEST_E85 {nome} {TS}", "inicio": ini, "fim": fim, "local_ids": [lid], "participantes": part,
                                               "modo": "igualitario", "regras": regras or []})
    if r.status_code == 200:
        C["escalas"].add(r.json()["id"])
    return r


def cel(e, L, d, i):
    return [p for p in e["plantoes"] if p["data"] == d and p["periodo_id"] == L["periodos"][i]["id"]]


@pytest.fixture(scope="module")
def S():
    C["since"] = datetime.now(timezone.utc).isoformat()
    adm = login("admin@luhimoveis.com.br", "Admin@123")
    ger = login("teste.gerente@luhimoveis.com.br")
    ids = {k: uid(k) for k in ("ana", "bruno", "carla", "gerente")}
    L = {"inv": mk_local(adm, f"TEST_L85 inv {TS}", False), "pct": mk_local(adm, f"TEST_L85 pct {TS}", False),
         "val": mk_local(adm, f"TEST_L85 val {TS}", True), "pub": mk_local(adm, f"TEST_L85 pub {TS}", True)}
    yield {"adm": adm, "ger": ger, "ids": ids, "L": L}
    for x in MDB.escalas.find({"local_ids": {"$in": C["locais"]}}, {"_id": 0, "id": 1}):
        C["escalas"].add(x["id"])
    es = list(C["escalas"])
    pls = [p["id"] for p in MDB.plantoes.find({"$or": [{"escala_id": {"$in": es}}, {"local_id": {"$in": C["locais"]}}]}, {"_id": 0, "id": 1})]
    MDB.plantoes.delete_many({"id": {"$in": pls}})
    for c in ("escala_log", "escala_snap"):
        MDB[c].delete_many({"escala_id": {"$in": es}})
    MDB.escalas.delete_many({"id": {"$in": es}})
    MDB.escalas_lixeira.delete_many({"$or": [{"escala_id": {"$in": es}}, {"local_ids": {"$in": C["locais"]}}]})
    MDB.escala_conflitos.delete_many({"escalas.plantao_id": {"$in": pls}})
    MDB.escala_solicitacoes.delete_many({"id": {"$in": list(C["sol"])}})
    MDB.escala_trocas.delete_many({"plantao_id": {"$in": pls}})
    rx = {"$regex": f"TEST_E85|TEST_L85|{'|'.join(es) or 'zzz'}"}
    nids = [n["id"] for n in MDB.notifications.find({"created_at": {"$gte": C["since"]}, "$or": [{"message": rx}, {"link": rx}]}, {"_id": 0, "id": 1})]
    MDB.notifications.delete_many({"id": {"$in": nids}})
    MDB.push_fila.delete_many({"notif_id": {"$in": nids}})
    MDB.activities.delete_many({"created_at": {"$gte": C["since"]}, "$or": [{"message": rx}, {"link": rx}]})
    MDB.audit.delete_many({"created_at": {"$gte": C["since"]}, "$or": [{"entity_id": {"$in": es + C["locais"]}}, {"actor_name": {"$regex": "^TESTE –"}}]})
    MDB.plantao_locais.delete_many({"id": {"$in": C["locais"]}})


# ---- percentual inválido -> 400 (nunca 500); vazio = 100%
class TestPercentualInvalido:
    @pytest.mark.parametrize("pct", ["abc", 0, 150, -5, "0", "101", "inf", "nan"])
    def test_invalido(self, S, pct):
        a, b = S["ids"]["ana"], S["ids"]["bruno"]
        r = gerar_raw(S["ger"], S["L"]["val"]["id"], "2028-05-01", "2028-05-03", [a, b], [{"tipo": "periodo", "corretor_id": a, "periodo": "manha", "percentual": pct}], f"inv{pct}")
        print(pct, r.status_code, r.text[:120])
        assert r.status_code == 400, f"{pct}: {r.status_code} {r.text[:200]}"
        assert MSG in r.text

    @pytest.mark.parametrize("pct,ini", [("", "2028-05-05"), (None, "2028-05-09")])
    def test_vazio_100(self, S, pct, ini):
        a, b = S["ids"]["ana"], S["ids"]["bruno"]
        L = S["L"]["val"]
        fim = ini[:-2] + f"{int(ini[-2:]) + 2:02d}"
        r = gerar_raw(S["ger"], L["id"], ini, fim, [a, b], [{"tipo": "periodo", "corretor_id": a, "periodo": "manha", "percentual": pct}], f"vz{pct}")
        assert r.status_code == 200, r.text
        e = r.json()
        t = sum(1 for p in e["plantoes"] if p["corretor_id"] == a and p["periodo_id"] == L["periodos"][1]["id"])
        m = sum(1 for p in e["plantoes"] if p["corretor_id"] == a and p["periodo_id"] == L["periodos"][0]["id"])
        assert t == 0 and m > 0, (m, t)


# ---- um_plantao_por_dia=false: split manhã/tarde, inversão, 80% -> 8/2
class TestDoisTurnos:
    def test_split_inversao(self, S):
        a, b = S["ids"]["ana"], S["ids"]["bruno"]
        L = S["L"]["inv"]
        r = gerar_raw(S["ger"], L["id"], "2028-06-01", "2028-06-10", [a, b], [], "split")
        assert r.status_code == 200, r.text
        e = r.json()
        ds = sorted({p["data"] for p in e["plantoes"]})
        pares = [(cel(e, L, d, 0)[0]["corretor_id"], cel(e, L, d, 1)[0]["corretor_id"]) for d in ds]
        print(pares)
        assert all(x and y and x != y for x, y in pares), f"mesmo corretor nos 2 turnos: {pares}"
        for i in range(1, len(ds)):
            assert pares[i] == (pares[i - 1][1], pares[i - 1][0]), f"sem inversão em {ds[i]}: {pares}"

    def test_pct80(self, S):
        a, b = S["ids"]["ana"], S["ids"]["bruno"]
        L = S["L"]["pct"]
        r = gerar_raw(S["ger"], L["id"], "2028-07-01", "2028-07-10", [a, b], [{"tipo": "periodo", "corretor_id": a, "periodo": "manha", "percentual": 80}], "p80")
        assert r.status_code == 200, r.text
        e = r.json()
        m = sum(1 for p in e["plantoes"] if p["corretor_id"] == a and p["periodo_id"] == L["periodos"][0]["id"])
        t = sum(1 for p in e["plantoes"] if p["corretor_id"] == a and p["periodo_id"] == L["periodos"][1]["id"])
        dup = [d for d in sorted({p["data"] for p in e["plantoes"]}) if cel(e, L, d, 0)[0]["corretor_id"] == cel(e, L, d, 1)[0]["corretor_id"]]
        print("80%:", m, t, "dup:", dup, [x["mensagem"] for x in e["avisos"] if x["tipo"] == "regra_quebrada"])
        assert (m, t) == (8, 2) or any(x.get("regra") == "Percentual de período" for x in e["avisos"]), (m, t)  # inversão tem prioridade sobre o percentual
        assert not dup


# ---- publicada: candidatos/manter-vago 400; link Plantão vago resolve na cópia
class TestPublicadaLink:
    def test_fluxo(self, S):
        a, b = S["ids"]["ana"], S["ids"]["bruno"]
        L = S["L"]["pub"]
        r = gerar_raw(S["ger"], L["id"], "2028-08-01", "2028-08-02", [a, b], [], "pub")
        assert r.status_code == 200, r.text
        e = r.json()
        assert S["adm"].post(f"{BASE}/escalas/{e['id']}/publicar", params={"confirmar": True}).status_code == 200
        p = next(p for p in e["plantoes"] if p["corretor_id"])
        dono = login(MDB.users.find_one({"id": p["corretor_id"]})["email"])
        r = dono.post(f"{BASE}/escala/solicitacoes", json={"tipo": "outro", "plantao_id": p["id"], "motivo": "TEST_ sair"})
        assert r.status_code == 200, r.text
        C["sol"].add(r.json()["id"])
        r = S["ger"].post(f"{BASE}/escala/solicitacoes/{r.json()['id']}/decidir", json={"decisao": "atendida", "alteracoes": [{"acao": "remover", "plantao_id": p["id"]}]})
        assert r.status_code == 200, r.text
        n = MDB.notifications.find_one({"user_id": S["ids"]["gerente"], "title": "Plantão vago", "created_at": {"$gte": C["since"]}, "link": {"$regex": e["id"]}})
        assert n, "sem notificação"
        print("link:", n["link"])
        assert f"editar={e['id']}&st=publicada" in n["link"] and f"vdata={p['data']}&vlocal={p['local_id']}&vper={p['periodo_id']}" in n["link"]
        r = S["ger"].get(f"{BASE}/plantoes/{p['id']}/candidatos")
        print("candidatos publicada:", r.status_code, r.text[:120])
        assert r.status_code == 400
        r = S["ger"].post(f"{BASE}/plantoes/{p['id']}/manter-vago", json={"motivo": "TEST_ x"})
        print("manter-vago publicada:", r.status_code, r.text[:120])
        assert r.status_code == 400
        # cópia editável tem a vaga vazia no mesmo slot
        r = S["ger"].post(f"{BASE}/escalas/{e['id']}/editar")
        assert r.status_code == 200, r.text
        cp = r.json()
        C["escalas"].add(cp["id"])
        assert cp["status"] == "alteracao"
        v = [x for x in cp["plantoes"] if x["data"] == p["data"] and x["local_id"] == p["local_id"] and x["periodo_id"] == p["periodo_id"] and not x["corretor_id"]]
        assert v, "cópia sem a vaga"
        r = S["ger"].get(f"{BASE}/plantoes/{v[0]['id']}/candidatos")
        assert r.status_code == 200, r.text
        cd = r.json()
        livres = cd["disponiveis"] + cd["com_quebra"]
        print({k: [u["name"] for u in cd[k]] for k in ("disponiveis", "com_quebra", "indisponiveis")})
        assert livres
        r = S["ger"].put(f"{BASE}/plantoes/{v[0]['id']}", json={"corretor_id": livres[0]["id"], "confirmar": True, "motivo": "TEST_ cobre"})
        assert r.status_code == 200, r.text
        assert r.json()["corretor_id"] == livres[0]["id"]

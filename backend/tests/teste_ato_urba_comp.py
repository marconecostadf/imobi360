"""Comparativo de cenários: linha ATO URBA logo abaixo da Entrada (offline, sem gravar nada)."""
import io, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from dotenv import load_dotenv
load_dotenv(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".env"))
from pymongo import MongoClient
from pypdf import PdfReader
from calc import calcular, brl
from routes_comercial import _orc_pdf

D = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
txt = lambda b: "\n".join(pg.extract_text() or "" for pg in PdfReader(io.BytesIO(b)).pages)
F = []


def ok(c, m):
    print("OK   " if c else "FALHA", m)
    c or F.append(m)


def cen(motor, lt, lot, params, nome):
    r = calcular(motor, lot, lt.get("regras") or {}, params)
    assert r.get("planos"), r.get("erros")
    return {"nome": nome, "resultado": r, "plano_id": r["planos"][0]["id"], "params": params, "_lote": {"loteamento_nome": lt["nome"], "quadra": lot["quadra"], "lote": lot["lote"], "area": lot.get("area")}}


def orc(cs):
    return {"numero": 1, "loteamento_nome": "x", "organizacao": "Quadra", "quadra": "1", "lote": "1", "cliente_nome": "TESTE", "corretor_name": "TESTE",
            "created_at": "2026-09-01T12:00:00", "validade": "2026-09-08", "regras": {}, "cenarios": cs}


def linhas(t):
    return [x.strip() for x in t.splitlines() if x.strip()]


un = D.loteamentos.find_one({"motor": "unique"}, {"_id": 0}); lu = D.lots.find_one({"loteamento_id": un["id"], "status": "disponivel"}, {"_id": 0})
bo = D.loteamentos.find_one({"motor": "botanico"}, {"_id": 0}); lb = D.lots.find_one({"loteamento_id": bo["id"], "status": "disponivel"}, {"_id": 0})
cs = [cen("unique", un, lu, {"entrada_tipo": "pct", "entrada_valor": v, "prazo": 60}, f"Urba {v}%") for v in (3, 2, 1)]
esper = [f"{brl(c['resultado']['entrada']['urba'])} ({c['resultado']['entrada']['urba_pct']:g}%)" for c in cs]
print("esperado:", esper)
t = txt(_orc_pdf(orc(cs), {}))
L = linhas(t)
ok("ATO URBA" in L, "linha ATO URBA presente no comparativo")
i_e, i_a, i_p = L.index("Entrada"), L.index("ATO URBA"), L.index("Parcelas da entrada")
ok(i_e < i_a < i_p, "ATO URBA logo abaixo da Entrada (antes de Parcelas da entrada)")
ok(all(e in t for e in esper), "valor e % de cada cenário (3%, 2%, 1%) = valor calculado")
from reportlab.platypus import Paragraph  # noqa
src = open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "routes_comercial.py")).read()
ok("muda = len(set(vals)) > 1" in src, "destaque em negrito quando o valor muda (regra já existente)")
cs2 = [cs[0], cen("botanico", bo, lb, {"prazo": 60}, "Botânico")]
t2 = txt(_orc_pdf(orc(cs2), {}))
L2 = linhas(t2)
j = L2.index("ATO URBA")
ok(esper[0] in t2 and "—" in L2[j:j + 4], "Unique com valor; Botânico com —")
t1 = txt(_orc_pdf(orc([cs[0]]), {}))
ok("ATO URBA" not in t1, "impressão com um único cenário sem a linha nova")
ok(not any(w in t + t2 + t1 for w in ("Price", "Correção", "Índice de correção")), "continua sem palavras de correção/Price")
print("FALHAS:", F)

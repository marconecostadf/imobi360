"""Gera proposta (todos os produtos) e orçamento impresso offline, extrai o texto e grava em JSON (antes/depois)."""
import io, json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from dotenv import load_dotenv
load_dotenv(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".env"))
from pymongo import MongoClient
from pypdf import PdfReader
from calc import calcular
import docs
from routes_impressao import _proposta_pdf
from routes_comercial import _orc_pdf

D = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
txt = lambda b: "\n".join(pg.extract_text() or "" for pg in PdfReader(io.BytesIO(b)).pages)
CLI = {"nome": "TESTE Cliente", "doc_numero": "12345678909", "whatsapp": "61999990000", "email": "c@t.local", "conjuge": {}, "endereco": {}}
USER = {"name": "TESTE", "permissions": []}
out = {}
for lt in D.loteamentos.find({"motor": {"$ne": None}}, {"_id": 0}):
    lot = D.lots.find_one({"loteamento_id": lt["id"]}, {"_id": 0}, sort=[("status", 1)])
    if not lot:
        continue
    regras = lt.get("regras") or {}
    for pz in (60, 120, 180):
        r = calcular(lt["motor"], lot, regras, {"prazo": pz, "dia_vencimento": 10})
        if r.get("planos") and not r.get("erros"):
            break
    if not r.get("planos"):
        out[lt["nome"]] = {"erro": r.get("erros")}
        continue
    p = {"numero": "T1", "created_at": "2026-09-01T12:00:00", "cliente": CLI, "corretor": {"name": "TESTE Corretor"}, "gerente": {}, "empresa": {"razao_social": "LUH IMÓVEIS"},
         "loteamento": {**lt, "organizacao": lt.get("organizacao") or "Quadra"}, "lote": lot, "resultado": r, "plano_id": r["planos"][0]["id"], "assinaturas": [], "params": {}}
    d = {}
    try:
        for n, b in docs.gerar_documentos(p, {}):
            d[n] = txt(b)
    except Exception as e:
        d["gerar_err"] = repr(e)
    if lt["motor"] in ("reserva_vale", "casas_vale"):
        import openpyxl
        fn = "rv_casas_vista.xlsx" if lt["motor"] == "casas_vale" else docs.RV_MODELOS.get(lt["nome"], "rv_mirante.xlsx")
        ws = openpyxl.load_workbook(io.BytesIO(docs.fill_rv(open(os.path.join(docs.TEMPLATES_DIR, fn), "rb").read(), p))).active
        d["proposta_de_compra (planilha, área impressa)"] = "\n".join(f"{c.coordinate}={c.value}" for row in ws.iter_rows(max_col=48, max_row=58) for c in row if c.value not in (None, ""))
    if lt["motor"] == "unique":
        d["ficha_fluxo_pagamento_urba.pdf"] = txt(docs.unique_pdf(p, {}))
    d["imprimir proposta (via cliente)"] = txt(_proposta_pdf(p, {}, USER, False))
    o = {"numero": 1, "loteamento_nome": lt["nome"], "organizacao": "Quadra", "quadra": lot["quadra"], "lote": lot["lote"], "area": lot.get("area"), "cliente_nome": "TESTE Cliente",
         "corretor_name": "TESTE", "created_at": "2026-09-01T12:00:00", "validade": "2026-09-08", "regras": regras,
         "cenarios": [{"nome": "C1", "resultado": json.loads(json.dumps(r)), "plano_id": r["planos"][0]["id"], "params": {}}]}
    d["orçamento impresso"] = txt(_orc_pdf(o, {}))
    o["cenarios"].append({**o["cenarios"][0], "nome": "C2", "resultado": json.loads(json.dumps(r))})
    d["orçamento impresso (comparativo)"] = txt(_orc_pdf(o, {}))
    out[lt["nome"]] = d
json.dump(out, open(sys.argv[1], "w"), ensure_ascii=False, indent=1)
RX = re.compile(r"corre[cç][aã]o|reajust|[ií]ndice|\bprice\b|IPCA|INCC|IGP|INPC", re.I)
for prod, d in out.items():
    for n, t in d.items():
        if isinstance(t, str):
            hits = sorted(set(m.group(0) for m in RX.finditer(t)))
            print(f"{prod} | {n} | {hits or 'limpo'}")

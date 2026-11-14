# Parcelas editáveis da loteadora + "Aplicar desconto de tabela" (calc puro, dados reais só leitura)
import os, sys, asyncio
sys.path.insert(0, "/app/backend")
from dotenv import load_dotenv
load_dotenv("/app/backend/.env")
from motor.motor_asyncio import AsyncIOMotorClient
import calc

def _get(motor, q):
    async def f():
        db = AsyncIOMotorClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
        l = await db.loteamentos.find_one({"motor": motor}, {"_id": 0})
        return l, await db.lots.find_one({"loteamento_id": l["id"], **q}, {"_id": 0})
    return asyncio.run(f())


def _serie(r, pid):
    return [(s["qtd"], s["valor"]) for s in next(p for p in r["planos"] if p["id"] == pid)["series"]]


def _edit(parte, v1):
    v = parte["valor"]
    n = len(parte["parcelas"])
    rest = round((v - v1) / (n - 1), 2)
    ps = [{"valor": v1, "vencimento": "2026-12-05", "editada": True}] + [{"valor": rest, "vencimento": f"2027-{i:02d}-05"} for i in range(1, n)]
    ps[-1]["valor"] = round(v - v1 - rest * (n - 2), 2)
    return ps


def test_botanico_desconto_tabela_liga_desliga():
    l, lot = _get("botanico", {"valor_final": 149963.48})
    base = {"entrada_valor": 8, "entrada_tipo": "pct"}
    on = calc.calcular("botanico", lot, l["regras"], base)
    off = calc.calcular("botanico", lot, l["regras"], {**base, "aplicar_desconto_tabela": False})
    assert _serie(on, "228") == [(228, 852.56)]
    assert off["valor_final"] == 149963.48 and _serie(off, "228") != [(228, 852.56)]
    assert off["descontos_tabela"][0]["aplicado"] is False and "Black Friday" in off["descontos_tabela"][0]["rotulo"]
    assert _serie(calc.calcular("botanico", lot, l["regras"], {**base, "aplicar_desconto_tabela": True}), "228") == [(228, 852.56)]


def test_botanico_parcelas_loteadora_editaveis_e_independentes():
    l, lot = _get("botanico", {"valor_final": 149963.48})
    p = {"parc_loteadora_qtd": 5, "parc_inter_qtd": 3}
    r = calc.calcular("botanico", lot, l["regras"], p)
    g = calc.parte_loteadora(r["entrada"]["partes"], l["regras"])
    imob0 = [x["valor"] for x in next(x for x in r["entrada"]["partes"] if calc.is_imob(x["nome"], l["regras"]))["parcelas"]]
    ps = _edit(g, 500)
    r2 = calc.calcular("botanico", lot, l["regras"], {**p, "parcelas_lot": ps})
    assert not r2["erros"]
    g2 = calc.parte_loteadora(r2["entrada"]["partes"], l["regras"])
    assert g2["parcelas"][0]["valor"] == 500 and abs(sum(x["valor"] for x in g2["parcelas"]) - g["valor"]) < 0.005
    assert [x["valor"] for x in next(x for x in r2["entrada"]["partes"] if calc.is_imob(x["nome"], l["regras"]))["parcelas"]] == imob0
    ps[1]["valor"] -= 50
    assert any("loteadora/construtora" in e and "a menos" in e for e in calc.calcular("botanico", lot, l["regras"], {**p, "parcelas_lot": ps})["erros"])
    ps[1]["valor"] = 0
    assert any("zero" in e for e in calc.calcular("botanico", lot, l["regras"], {**p, "parcelas_lot": ps})["erros"])


def test_unique_entrada_parcelada_editada_nao_muda_financiamento():
    l, lot = _get("unique", {"quadra": "01", "lote": "14"})
    p = {"entrada_parcelas": 4}
    r = calc.calcular("unique", lot, l["regras"], p)
    g = calc.parte_loteadora(r["entrada"]["partes"], l["regras"])
    assert len(g["parcelas"]) == 4
    r2 = calc.calcular("unique", lot, l["regras"], {**p, "parcelas_lot": _edit(g, 100)})
    assert not r2["erros"]
    assert [(pl["id"], pl["series"]) for pl in r["planos"]] == [(pl["id"], pl["series"]) for pl in r2["planos"]]
    assert r["saldo"] == r2["saldo"]


def test_unique_desconto_tabela_mantem_desconto_urba():
    l, lot = _get("unique", {"quadra": "01", "lote": "14"})
    p = {"entrada_valor": 10, "urba_avista": True}
    on = calc.calcular("unique", lot, l["regras"], p)
    off = calc.calcular("unique", lot, l["regras"], {**p, "aplicar_desconto_tabela": False})
    assert on["valor_base"] == lot["valor_final"] and off["valor_base"] == lot["valor_tabela"]
    assert abs(off["valor_final"] - lot["valor_tabela"] * 0.9) < 0.01 and abs(on["valor_final"] - lot["valor_final"] * 0.9) < 0.01


def test_lote_sem_desconto_tabela_nao_tem_botao():
    l, lot = _get("unique", {"desconto_tabela": {"$in": [0, None]}})
    if lot:
        assert calc.calcular("unique", lot, l["regras"], {})["descontos_tabela"] == []

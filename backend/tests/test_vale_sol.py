import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import tabelas_vale_sol
from calc import calcular

FX = os.path.join(os.path.dirname(__file__), "fixtures", "vale_sol")
REGRAS = {"taxa_mensal_pct": 0, "entrada_padrao_pct": 5, "entrada_min_pct": 5, "prazo_max": 300, "planos": [24, 48, 120, 180, 240, 300],
          "planos_anuais": [180, 240, 300], "coordenacao_pct": 0.5, "dias_vencimento": []}


def _ler(f):
    return tabelas_vale_sol.ler(open(os.path.join(FX, f), "rb").read())


def test_contagem_lotes_visiveis():
    assert len(_ler("e1.pdf")["items"]) == 8
    assert len(_ler("e1a.pdf")["items"]) == 8
    assert len(_ler("e2a.pdf")["items"]) == 97
    assert len(_ler("e2b.pdf")["items"]) == 45


def test_motor_bate_com_impressos():
    sem = {(i["quadra"], i["lote"]): i for i in _ler("e2a.pdf")["items"]}
    for a in _ler("e2b.pdf")["items"]:
        sem[(a["quadra"], a["lote"])]["planos_impressos"].update({k: v for k, v in a["planos_impressos"].items() if k.startswith("anual_")})
    for it in sem.values():
        r = calcular("padrao", it, REGRAS, {})
        got = {"entrada": r["entrada"]["total"], "a_parcelar": r["saldo"], "coordenacao": r["coordenacao"]["valor"]}
        for p in r["planos"]:
            got[p["id"]] = p["series"][0]["valor"]
            if len(p["series"]) > 1:
                got[p["id"] + "_b"] = p["series"][1]["valor"]
        for k, v in it["planos_impressos"].items():
            if not k.endswith("_total"):
                assert abs(got[k] - v) <= 0.011, (it["quadra"], it["lote"], k, v, got[k])

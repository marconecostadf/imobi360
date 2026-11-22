"""Diagnóstico (somente leitura) do Botânico: roda o gerador em memória, sem gravar nada."""
import asyncio, copy, sys
from collections import Counter
sys.path.insert(0, "/app/backend")
from core import db
import escala_gen
from routes_escala import corretores_ativos
from escala_regras import restricoes_de
from escala_turnos import prefs_map, excecoes_qtd

INI, FIM = "2026-12-01", "2026-12-31"


def resumo(nome, slots, avisos):
    por = {}
    for s in slots:
        k = (s["data"], s["periodo_nome"])
        v = por.setdefault(k, [s["necessario"], 0])
        v[1] += 1 if s.get("corretor_id") else 0
    c = Counter(f"{v[1]}/{v[0]}" for v in por.values())
    vag = [a for a in avisos if a["tipo"] == "vaga_aberta"]
    rq = Counter(a["regra"] for a in avisos if a["tipo"] == "regra_quebrada")
    print(f"\n== {nome}: dias-turno {len(por)} · preenchidas/configuradas {dict(c)} · vaga_aberta avisos {len(vag)} · regras quebradas {dict(rq)}")
    for a in vag[:3]:
        print("   ", a["mensagem"][:230])


async def main():
    lc0 = await db.plantao_locais.find_one({"nome": "BOTANICO"}, {"_id": 0})
    todos = {c["id"]: c for c in await corretores_ativos()}
    part = list(todos)
    base = dict(restricoes=await restricoes_de(part), prefs=await prefs_map(part, INI), excecoes_qtd=await excecoes_qtd([lc0["id"]]))

    def run(nome, lc=None, corr=None, regras=(), modo="igualitario", quantidades=None, exc_qtd=None, externos=None):
        lc = lc or lc0
        cs = corr or todos
        sl, av = escala_gen.gerar(INI, FIM, [lc], cs, list(regras), modo, {}, quantidades or {}, [], externos=externos or [],
                                  restricoes=base["restricoes"], regras_on={"dupla": True, "consecutivo": True}, prefs=base["prefs"],
                                  excecoes_qtd=exc_qtd if exc_qtd is not None else base["excecoes_qtd"])
        resumo(nome, sl, av)
        return sl, av

    aptos = [c for c in part if escala_gen.atende(todos[c], lc0)]
    print("Botânico gravado:", {k: lc0.get(k) for k in ("dias", "periodos", "qtd", "um_plantao_por_dia", "prioridade")})
    print("Corretores ativos:", len(part), "· atendem Botânico:", len(aptos), "· descartados (não vendem):", [todos[c]["name"] for c in part if c not in aptos])
    print("Exceções de quantidade/exclusões do local:", base["excecoes_qtd"])

    run("A) preview como está")
    p = lc0["periodos"][0]
    two = {**lc0, "periodos": [{**p, "id": "TM", "nome": "manhã", "inicio": "09:00", "fim": "13:00", "turno": "manha", "vagas": 2},
                               {**p, "id": "TT", "nome": "tarde", "inicio": "13:00", "fim": "18:00", "turno": "tarde", "vagas": 2}]}
    run("B) 2 turnos × 2 vagas", two)
    run("C) 2 turnos, um_plantao_por_dia", {**two, "um_plantao_por_dia": True})
    run("D) grade 'qtd' gravada com 1 por dia/turno", {**lc0, "qtd": {str(d): {p["id"]: 1} for d in lc0["dias"]}})
    run("E) grade 'qtd' com id de turno antigo", {**lc0, "qtd": {str(d): {"turno-antigo": 1} for d in lc0["dias"]}})
    run("F) exceção de quantidade 1 no período", exc_qtd=[{"local_id": lc0["id"], "inicio": INI, "fim": FIM, "qtd": 1, "motivo": "TESTE"}])
    poucos = {c: todos[c] for c in aptos[:3]}
    run("G) só 3 corretores aptos", corr=poucos)
    fix = [{"corretor_id": c, "tipo": "fixo", "dia_semana": 1, "local_id": lc0["id"]} for c in aptos[:6]]
    run("H) 6 corretores com plantão fixo (seg)", regras=fix)
    run("I) personalizado: cota 2 p/ cada", modo="personalizado", quantidades={c: 2 for c in aptos})
    lim = [{"corretor_id": c, "tipo": "limite", "max_semana": 1} for c in aptos]
    run("J) limite 1 por semana p/ todos", regras=lim)
    ext = [(c, f"2026-12-{d:02d}", "OUTRO") for c in aptos[:5] for d in range(1, 32)]
    run("K) 5 corretores em escala de maior prioridade no mês", externos=ext)


asyncio.run(main())

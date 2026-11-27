"""Regressão ESCALA – montagem automática (função pura escala_gen, sem banco)."""
import escala_gen as g

OK, FAIL = [], []


def chk(nome, cond, info=""):
    (OK if cond else FAIL).append(nome + ("" if cond else f" → {info}"))


PERS = [{"id": "m", "nome": "Manhã", "inicio": "08:00", "fim": "13:00", "vagas": 1}, {"id": "t", "nome": "Tarde", "inicio": "13:00", "fim": "18:00", "vagas": 1}]
BOT = {"id": "L1", "nome": "Botânico", "empreendimento_id": "bot", "dias": [0, 1, 2, 3, 4, 5, 6], "periodos": PERS}
GAR = {"id": "L2", "nome": "GARDEN", "empreendimento_id": "gar", "dias": [5], "periodos": [{"id": "g", "nome": "Dia", "inicio": "09:00", "fim": "17:00", "vagas": 1}]}
SEM = ("2026-12-07", "2026-12-13")  # segunda a domingo


def corr(n, **x):
    return {k: {"name": f"C{k}", "produto": {"modo": "todos"}, **x.get(k, {})} for k in "abcdefgh"[:n]}


def por(slots, k):
    return [s for s in slots if s["corretor_id"] == k]


def conf(slots, avisos, locais, regras=None, regras_on=None, modo="igualitario"):
    return {i["regra"]: i for i in g.conformidade(slots, avisos, locais, {"dupla": True, "consecutivo": True, **(regras_on or {})}, regras or [], modo)}


def justificada(item):
    return item["status"] in ("CUMPRIDA", "NÃO SE APLICA") or (item["status"] == "QUEBRADA" and all(o.get("motivo") for o in item["ocorrencias"]))


async def main():
    C = corr(4)
    # regras obrigatórias
    regras = [{"corretor_id": "b", "tipo": "indisponivel", "data_inicio": "2026-12-09", "data_fim": "2026-12-10"}]
    sl, av = g.gerar(*SEM, [BOT], C, regras)
    chk("indisponibilidade respeitada", not [s for s in por(sl, "b") if "2026-12-09" <= s["data"] <= "2026-12-10"], por(sl, "b"))
    sl, _ = g.gerar(*SEM, [BOT], C, [], externos=[("a", "2026-12-08", "L9")])
    chk("prioridade entre escalas: corretor já em escala de maior prioridade no dia não entra", not [s for s in por(sl, "a") if s["data"] == "2026-12-08"])
    lc = {**BOT, "dias": [0, 2, 4]}
    sl, _ = g.gerar(*SEM, [lc], C, [])
    chk("dias de funcionamento do local", {g.wd(g.date.fromisoformat(s["data"])) for s in sl} == {0, 2, 4}, sorted({s["data"] for s in sl}))
    exc = [{"exclusao": True, "local_id": "L1", "inicio": "2026-12-09", "fim": "2026-12-09", "turno": "dia", "motivo": "Feriado"}]
    sl, _ = g.gerar(*SEM, [BOT], C, [], excecoes_qtd=exc)
    chk("data de exclusão sem plantão", not [s for s in sl if s["data"] == "2026-12-09" and s["corretor_id"]], [s for s in sl if s["data"] == "2026-12-09"])
    Cf = corr(3, c={"produto": {"modo": "focado", "itens": ["bot"]}})
    sl, av = g.gerar(*SEM, [BOT, GAR], Cf, [])
    chk("produtos que vende: focado no Botânico não vai ao Garden", not [s for s in por(sl, "c") if s["local_id"] == "L2"])
    um = {**BOT, "um_plantao_por_dia": True}
    sl, av = g.gerar(*SEM, [um], C, [])
    dup = {(s["corretor_id"], s["data"]) for s in sl if s["corretor_id"] and len([x for x in sl if x["corretor_id"] == s["corretor_id"] and x["data"] == s["data"]]) > 1}
    chk("parâmetro ligado: mesmo corretor não faz os dois plantões do dia", not dup, dup)
    chk("conformidade: regra obrigatória de um plantão por dia CUMPRIDA", conf(sl, av, [um])["Não permitir o mesmo corretor nos dois plantões do mesmo dia"]["status"] == "CUMPRIDA")
    # 2 vagas por turno (caso Botânico), inclusive ao regerar
    b2 = {**BOT, "periodos": [{**p, "vagas": 2} for p in PERS]}
    C6 = corr(6)
    sl, av = g.gerar(*SEM, [b2], C6, [])
    cel = {}
    for s in sl:
        cel.setdefault((s["data"], s["periodo_id"]), []).append(s["corretor_id"])
    chk("2 vagas por turno preenchidas com 2 corretores diferentes", len(cel) == 14 and all(len(v) == 2 and all(v) and len(set(v)) == 2 for v in cel.values()), cel)
    alvo = ("2026-12-08", "m")
    fica = [s for s in sl if (s["data"], s["periodo_id"]) != alvo or s["vaga"] == 0]
    sl2, _ = g.gerar(*SEM, [b2], C6, [], faltando=lambda lc, d, p, q: 1 if (d, p["id"]) == alvo else 0, existentes=fica,
                     ocupados=[(s["corretor_id"], s["data"], s["inicio"], s["fim"]) for s in fica if s["corretor_id"]])  # como na rota real (escala_manual/escala_turnos)
    novo = [s for s in sl2 if (s["data"], s["periodo_id"]) == alvo]
    ja = next(s["corretor_id"] for s in fica if (s["data"], s["periodo_id"]) == alvo)
    chk("regerar completa a 2ª vaga do turno com outro corretor", len(novo) == 1 and novo[0]["corretor_id"] and novo[0]["corretor_id"] != ja, (novo, ja))
    # regras de preferência com quebra justificada
    sl, av = g.gerar(*SEM, [b2], C6, [])
    cf = conf(sl, av, [b2])
    for r in ("Evitar dupla repetida", "Evitar dias consecutivos", "Inversão manhã/tarde", "Variação de duplas", "Equilíbrio de plantões"):
        chk(f"preferência '{r}': cumprida ou quebra justificada", r in cf and justificada(cf[r]), cf.get(r))
    sl, av = g.gerar(*SEM, [BOT], C, [])
    n = {k: len(por(sl, k)) for k in C}
    chk("equilíbrio: diferença máxima de 1 plantão", max(n.values()) - min(n.values()) <= 1, n)
    rp = [{"corretor_id": "a", "tipo": "periodo", "periodo": "manha", "percentual": 70}]
    sl, av = g.gerar("2026-12-07", "2026-12-20", [BOT], C, rp)
    pa = por(sl, "a")
    nm = sum(1 for s in pa if s["turno"] == "manha")
    alvo_m = len(pa) * 70 // 100
    cf = conf(sl, av, [BOT], rp)
    chk("percentual de turno arredondado para baixo (ou quebra justificada)", nm >= alvo_m or justificada(cf["Preferência / percentual de turno"]), (nm, len(pa), alvo_m))
    chk("percentual no relatório de conformidade", justificada(cf["Preferência / percentual de turno"]), cf["Preferência / percentual de turno"])
    sl, av = g.gerar(*SEM, [b2], corr(1), [])
    va = [a for a in av if a["tipo"] == "vaga_aberta"]
    chk("vagas abertas para preenchimento manual quando faltam corretores", bool(va) and conf(sl, av, [b2])["Quantidade de vagas configurada preenchida"]["status"] == "QUEBRADA", va[:1])
    sl, _ = g.gerar(*SEM, [BOT, GAR], C, [{"corretor_id": "a", "tipo": "fixo", "dia_semana": 2, "local_id": "L1", "periodo_id": "m"}])
    chk("plantão fixo respeitado", any(s["corretor_id"] == "a" and s["data"] == "2026-12-08" and s["periodo_id"] == "m" and s["origem"] == "fixo" for s in sl))
    # Etapa 11 – local com 2 períodos e 1 corretor no dia: o mesmo faz manhã e tarde
    um = {**BOT, "id": "L11", "qtd_corretores_dia": 1}
    sl, av = g.gerar(*SEM, [um], C, [{"corretor_id": "b", "tipo": "indisponivel", "data_inicio": "2026-12-09", "periodo_id": "t"}])
    dias_ = {}
    for x in sl:
        dias_.setdefault(x["data"], {})[x["periodo_id"]] = x["corretor_id"]
    chk("1 corretor no dia: manhã e tarde com o MESMO corretor em todos os dias", len(dias_) == 7 and all(v.get("m") and v.get("m") == v.get("t") for v in dias_.values()), dias_)
    chk("1 corretor no dia: indisponível só à tarde não faz o dia inteiro", dias_.get("2026-12-09", {}).get("m") != "b", dias_.get("2026-12-09"))
    cont = {}
    for v in dias_.values():
        cont[v["m"]] = cont.get(v["m"], 0) + 1
    chk("1 corretor no dia: equilíbrio contando o dia inteiro como 1 plantão", max(cont.values()) - min(cont.values()) <= 1 and sum(cont.values()) == 7, cont)
    cu = conf(sl, av, [um])
    chk("1 corretor no dia: conformidade sem quebra de vagas nem de dois plantões", cu["Quantidade de vagas configurada preenchida"]["status"] != "QUEBRADA", cu["Quantidade de vagas configurada preenchida"])
    sl, _ = g.gerar(*SEM, [{**um, "qtd": {"2": {"t": 0}}}], C, [])
    from datetime import date as _d, timedelta as _td
    alvo_d = next((_d(2026, 12, 7) + _td(days=i)).isoformat() for i in range(7) if g.wd(_d(2026, 12, 7) + _td(days=i)) == 2)
    chk("1 corretor no dia: 'sem plantão' na tarde → sem plantão no dia inteiro", not [x for x in sl if x["data"] == alvo_d] and len({x["data"] for x in sl}) == 6, (alvo_d, sorted({x["data"] for x in sl})))
    import random as _rd
    rnd0 = _rd.Random
    _rd.Random = lambda *x: rnd0(11)  # mesmo sorteio nas duas montagens
    try:
        s2a, _ = g.gerar(*SEM, [{**BOT, "qtd_corretores_dia": 2}], C, [])
        s2b, _ = g.gerar(*SEM, [BOT], C, [])
    finally:
        _rd.Random = rnd0
    chk("2 ou mais corretores no dia: comportamento atual sem mudança", [(x["data"], x["periodo_id"], x["corretor_id"]) for x in s2a] == [(x["data"], x["periodo_id"], x["corretor_id"]) for x in s2b])

"""Montagem automática da escala de plantões (função pura, sem banco)."""
from datetime import date, timedelta

PERIODO_IDX = {"manha": 0, "tarde": 1}
def pct_val(v):
    """Percentual do período: inteiro 1–100; vazio/inválido = 100%."""
    try:
        return max(1, min(100, int(float(v)))) if v not in (None, "") else 100
    except (TypeError, ValueError, OverflowError):
        return 100


DIAS_N = ["Segunda", "Terça", "Quarta", "Quinta", "Sexta", "Sábado", "Domingo"]


def dias(inicio, fim):
    d = date.fromisoformat(inicio)
    f = date.fromisoformat(fim)
    while d <= f:
        yield d
        d += timedelta(days=1)


def wd(d):
    return (d.weekday() + 1) % 7  # 0 = domingo


def semana(d):
    return "%d-%02d" % d.isocalendar()[:2]


def turno_de(p):
    """Manhã / Tarde (integral e noite ficam fora do cálculo de preferência)."""
    if p.get("turno") in ("manha", "tarde", "outro"):
        return p["turno"]
    if p["inicio"] < "12:00" and p["fim"] <= "14:00":
        return "manha"
    if "12:00" <= p["inicio"] < "18:00" and p["fim"] <= "19:00":
        return "tarde"
    return "outro"


def num(v, padrao):
    """Leitura tolerante de dado antigo/importado: inteiro válido (ex.: 2, "2", 2.0) ou o padrão."""
    if isinstance(v, bool):
        return padrao
    if isinstance(v, int):
        return v
    if isinstance(v, float) and v.is_integer():
        return int(v)
    if isinstance(v, str) and v.strip().isdigit():
        return int(v.strip())
    return padrao


def prio_de(lc):
    return num(lc.get("prioridade"), 99) or 99


def qtd_padrao(lc, data, p, excecoes=None):
    """Quantidade do dia/turno: exceção (a maior; "TODOS" vence) ou grade do local (padrão = vagas do período). Retorna (qtd, motivo)."""
    d = date.fromisoformat(data)
    grade = lc.get("qtd") if isinstance(lc.get("qtd"), dict) else {}
    dia = grade.get(str(wd(d))) if isinstance(grade.get(str(wd(d))), dict) else {}
    base = dia.get(p["id"])
    base = base if base == "TODOS" or (isinstance(base, int) and not isinstance(base, bool)) else (num(base, None) if base not in (None, "") else None)
    base = base if base is not None else num(p.get("vagas"), 1) or 1
    vals = []
    for x in excecoes or []:
        if x.get("exclusao"):  # data/período de exclusão do local: sem plantão (vence qualquer quantidade)
            if x["local_id"] == lc["id"] and x["inicio"] <= data <= x["fim"] and (not x.get("datas") or data in x["datas"]) \
                    and (not x.get("dias") or wd(d) in x["dias"]) and x.get("turno", "dia") in ("dia", turno_de(p)):
                return 0, f"Sem plantão – {x.get('motivo') or 'exclusão do local'}"
            continue
        if x["local_id"] == lc["id"] and x["inicio"] <= data <= x["fim"] and (not x.get("dias") or wd(d) in x["dias"]) \
                and (x.get("turnos") in (None, "", "ambos") or x["turnos"] == turno_de(p)):
            vals.append(x)
    if not vals:
        return base, None
    top = max(vals, key=lambda x: 10 ** 9 if x["qtd"] == "TODOS" else int(x["qtd"]))
    return top["qtd"], top.get("motivo") or "Exceção de quantidade"


def origem_qtd(lc, data, p, excecoes=None):
    """De onde vem a quantidade do dia/turno (somente leitura, para o diagnóstico): (qtd, origem)."""
    q, mot = qtd_padrao(lc, data, p, excecoes)
    if mot and str(mot).startswith("Sem plantão"):
        return q, mot
    if mot:
        return q, f"exceção de quantidade ({mot})"
    dia = (lc.get("qtd") or {}).get(str(wd(date.fromisoformat(data)))) if isinstance(lc.get("qtd"), dict) else None
    if isinstance(dia, dict) and dia.get(p["id"]) not in (None, ""):
        v = dia[p["id"]]
        if v != "TODOS" and num(v, None) is None:
            return q, f"vagas do período (valor da grade inválido: {v!r})"
        return q, "grade do local (Quantidade de corretores por plantão)"
    return q, "vagas do período"


def montar_slots(inicio, fim, locais, excecoes_qtd=None, faltando=None):
    slots = []
    for d in dias(inicio, fim):
        for lc in locais:
            if wd(d) not in lc.get("dias", []):
                continue
            for pi, p in enumerate(lc.get("periodos", [])):
                q, motivo = qtd_padrao(lc, d.isoformat(), p, excecoes_qtd)
                if faltando is not None:  # regerar: só o que falta para completar
                    q = faltando(lc, d.isoformat(), p, q)
                base = {"data": d.isoformat(), "local_id": lc["id"], "local_nome": lc["nome"], "periodo_id": p["id"], "periodo_nome": p["nome"],
                        "periodo_idx": pi, "inicio": p["inicio"], "fim": p["fim"], "corretor_id": None, "origem": None, "npers": len(lc["periodos"]),
                        "turno": turno_de(p), "necessario": q, **({"excecao_motivo": motivo} if motivo else {})}
                if q == "TODOS":
                    slots.append({**base, "vaga": 0, "todos": True})
                    continue
                for v in range(int(q)):
                    slots.append({**base, "vaga": v})
    return slots


def pref_de(prefs, c, lid):
    x = (prefs.get(c) or {})
    return x.get(lid) or x.get(None)


def atende(corretor, local):
    prod = corretor.get("produto") or {}
    emp = local.get("empreendimento_id")
    return not emp or prod.get("modo") != "focado" or emp in (prod.get("itens") or [])


def _recorre(d, r, inicio):
    if wd(d) != int(r["dia_semana"]):
        return False
    freq = r.get("frequencia") or "semanal"
    if freq == "semanal":
        return True
    ref = date.fromisoformat(r.get("data_ref") or inicio)
    while wd(ref) != int(r["dia_semana"]):
        ref += timedelta(days=1)
    if freq == "quinzenal":
        return ((d - ref).days // 7) % 2 == 0
    return (d.day - 1) // 7 == (ref.day - 1) // 7  # mensal: mesma semana do mês


def _indisp(regras, d, slot):
    for r in regras:
        if r["tipo"] == "indisponivel" and r.get("data_inicio", "") <= d <= (r.get("data_fim") or r.get("data_inicio", "")) \
                and (not r.get("periodo_id") or r["periodo_id"] == slot["periodo_id"]):
            return True
    return False


def _gerar_base(inicio, fim, locais, corretores, regras, modo="igualitario", pesos=None, quantidades=None, excecoes=None, externos=None, restricoes=None, regras_on=None,
          prefs=None, excecoes_qtd=None, ocupados=None, faltando=None, vizinhos=None, diag=None, existentes=None):
    """corretores: {id: {name, produto}}; regras: lista com corretor_id e tipo
    (fixo, recorrente, adicional, periodo, indisponivel, limite). Retorna (slots, avisos)."""
    pesos, quantidades, excecoes = pesos or {}, quantidades or {}, set(excecoes or [])
    externos, restricoes, regras_on = externos or [], restricoes or {}, {"dupla": True, "consecutivo": True, **(regras_on or {})}
    from escala_regras import restrito
    loc = {lc["id"]: lc for lc in locais}
    prio = {lc["id"]: prio_de(lc) for lc in locais}
    # escalas de maior prioridade primeiro (corretor não fica em duas escalas no mesmo dia)
    prefs = prefs or {}
    slots = sorted(montar_slots(inicio, fim, locais, excecoes_qtd, faltando), key=lambda s: (prio[s["local_id"]], s["data"], s["periodo_idx"], s["vaga"]))
    dia_local = {}  # (corretor, data) -> local_id (inclui escalas já existentes)
    dl_pen = {}  # só plantões normais ("Todos" não conta para dias consecutivos)
    for c, d, lid in externos:
        dia_local.setdefault((c, d), set()).add(lid)
        dl_pen[(c, d)] = True
    tm = {c: 0 for c in corretores}
    tt = {c: 0 for c in corretores}
    extras = []
    faltas = {}
    por = {c: [r for r in regras if r.get("corretor_id") == c] for c in corretores}
    cnt = {c: 0 for c in corretores}
    sem = {c: {} for c in corretores}
    auto = {c: {} for c in corretores}
    ocupado = list(ocupados or [])
    avisos = []
    import random
    rnd = random.Random()
    sorteio = {c: rnd.random() for c in corretores}  # desempate aleatório (cada "Gerar" pode variar, sempre dentro das regras)
    uso_par = {}
    ctx = [dict(x) for x in existentes or [] if x.get("corretor_id")]  # plantões já gravados (Completar / regerar por exceção)

    def par_score(c, s):
        """Quantas vezes c já fez dupla com quem está no plantão ou no outro turno do mesmo dia/local (preferir colegas diferentes)."""
        viz = {x["corretor_id"] for x in slots + extras + ctx if x["corretor_id"] and x["corretor_id"] != c and x["local_id"] == s["local_id"] and x["data"] == s["data"]}
        return sum(uso_par.get(frozenset((c, x)), 0) for x in viz)

    def pscore(c, s):
        p = penal(c, s)
        return (int("Mesmo corretor nos dois turnos do dia" in p), len(p))

    def obrig_bloq(c, s):
        pf = pref_de(prefs, c, s["local_id"])
        if not pf or not pf.get("obrigatoria") or s["turno"] not in ("manha", "tarde"):
            return False
        m = int(pf.get("manha", 50))
        return (m == 100 and s["turno"] == "tarde") or (m == 0 and s["turno"] == "manha")

    def pct_de(c):
        """Preferência de período com percentual (1–100; sem percentual = 100%)."""
        r = next((r for r in por[c] if r["tipo"] == "periodo" and r.get("periodo") in PERIODO_IDX), None)
        return (r["periodo"], pct_val(r.get("percentual"))) if r else (None, 100)

    def dev(c, s):
        if s["turno"] not in ("manha", "tarde"):
            return 0
        pp, pc = pct_de(c)
        pf = pref_de(prefs, c, s["local_id"])
        m = (pc if pp == "manha" else 100 - pc) if pp else (int(pf.get("manha", 50)) if pf else 50)
        return abs((tm[c] + (s["turno"] == "manha")) / (tm[c] + tt[c] + 1) - m / 100)

    def um_por_dia(s):
        return bool(loc.get(s["local_id"], {}).get("um_plantao_por_dia")) and s.get("npers", 1) > 1

    def dois(c, s):
        return um_por_dia(s) and any(x["corretor_id"] == c and x["local_id"] == s["local_id"] and x["data"] == s["data"] and x["periodo_id"] != s["periodo_id"] for x in slots + extras + ctx)

    def mot_todos(c, s):
        if not pode_local(c, s["local_id"]):
            return "não atende o produto"
        if any(lid != s["local_id"] for lid in dia_local.get((c, s["data"]), ())):
            return "em escala de maior prioridade no dia"
        if restrito(restricoes.get(c), s["data"], s["local_id"], s.get("turno")):
            return "indisponível"
        if _indisp(por[c], s["data"], s):
            return "folga/férias/indisponível"
        if obrig_bloq(c, s) or not periodo_ok(c, s):
            return "preferência obrigatória de turno"
        if dois(c, s):
            return "já está no outro plantão do dia"
        if not livre(c, s):
            return "já escalado neste horário"
        return None

    def livre(c, s):
        if dois(c, s):
            return False
        if any(lid != s["local_id"] for lid in dia_local.get((c, s["data"]), ())):
            return False
        if restrito(restricoes.get(c), s["data"], s["local_id"], s.get("turno")):
            return False
        return not any(o[0] == c and o[1] == s["data"] and o[2] < s["fim"] and s["inicio"] < o[3] for o in ocupado)

    def penal(c, s):
        """Regras de EVITAR: dupla repetida no plantão seguinte do local e dias consecutivos (inclui escalas já existentes)."""
        out = []
        d = date.fromisoformat(s["data"])
        if s.get("npers", 1) > 1 and any(x["corretor_id"] == c and x["local_id"] == s["local_id"] and x["data"] == s["data"] and x["periodo_id"] != s["periodo_id"] for x in slots + extras + ctx):
            out.append("Mesmo corretor nos dois turnos do dia")
        if regras_on["consecutivo"]:
            viz = {(d - timedelta(days=1)).isoformat(), (d + timedelta(days=1)).isoformat()}
            if any((c, v) in dl_pen for v in viz):
                out.append("Dias consecutivos")
        if regras_on["dupla"]:
            parc = {x["corretor_id"] for x in slots if x is not s and x["corretor_id"] and x["local_id"] == s["local_id"] and x["data"] == s["data"] and x["periodo_id"] == s["periodo_id"]}
            ant = [x for x in slots if x["corretor_id"] and x["local_id"] == s["local_id"] and (x["data"], x["periodo_idx"]) < (s["data"], s["periodo_idx"])]
            if parc and ant:
                ult = max((x["data"], x["periodo_idx"]) for x in ant)
                grupo = {x["corretor_id"] for x in ant if (x["data"], x["periodo_idx"]) == ult}
                if c in grupo and parc & grupo:
                    out.append("Dupla repetida")
        return out

    def pode_local(c, lid):
        return atende(corretores[c], loc[lid]) or f"{c}|{lid}" in excecoes

    def limite_ok(c, s):
        d = date.fromisoformat(s["data"])
        for r in por[c]:
            if r["tipo"] == "limite":
                if r.get("max_periodo") and cnt[c] >= int(r["max_periodo"]):
                    return False
                if r.get("max_semana") and sem[c].get(semana(d), 0) >= int(r["max_semana"]):
                    return False
        return True

    def periodo_ok(c, s):
        pp, pc = pct_de(c)
        return not (pp and pc >= 100 and s["npers"] > 1 and PERIODO_IDX[pp] != s["periodo_idx"])

    def mot_vaga(c, s):
        """Motivo de o corretor não entrar numa vaga automática (mesmas regras do preenchimento; só o texto)."""
        m = mot_todos(c, s)
        if m or s.get("todos"):
            return m
        d = date.fromisoformat(s["data"])
        if not limite_ok(c, s):
            return "limite de plantões (máx. por semana/período) atingido"
        if adic[c]:
            return "cota de plantões adicionais da semana atingida" if auto[c].get(semana(d), 0) >= adic[c] else None
        if modo == "personalizado" and quantidades.get(c) not in (None, ""):
            return f"cota do Personalizado atingida ({quantidades[c]})" if cnt[c] >= int(quantidades[c]) else None
        if any(r["tipo"] in ("fixo", "recorrente") for r in por[c]):
            return "tem plantão fixo/recorrente (entra só nos fixos)"
        return None

    def motivo_slot(s):
        exc = [(corretores[c]["name"], m) for c in corretores for m in [mot_vaga(c, s)] if m and m != "já escalado neste horário"]
        disp = len(corretores) - len(exc)
        det = "; ".join(f"{n} {m}" for n, m in exc[:6]) + (f"; +{len(exc) - 6}" if len(exc) > 6 else "")
        return f"só {disp} corretor(es) disponível(is) nesse turno" + (f" ({det})" if det else "")

    def quebra(s, regra, quem, motivo, extra=None):
        s.setdefault("quebras", []).append({"regra": regra, "motivo": motivo, "origem": "gerador"})
        onde = f"{DIAS_N[date.fromisoformat(s['data']).weekday()]} {date.fromisoformat(s['data']).strftime('%d/%m')} – {s['periodo_nome']} – {s['local_nome']}"
        avisos.append({"tipo": "regra_quebrada", "regra": regra, "onde": onde, "quem": quem, "motivo": motivo, "data": s["data"], "local_id": s["local_id"],
                       "periodo_id": s["periodo_id"], "mensagem": f"{regra}: {onde} – {quem}. Motivo: {motivo}", **(extra or {})})

    def por_(c, s, origem):
        d = date.fromisoformat(s["data"])
        for x in slots + extras + ctx:
            if x["corretor_id"] and x["corretor_id"] != c and x["local_id"] == s["local_id"] and x["data"] == s["data"]:
                k_ = frozenset((c, x["corretor_id"]))
                uso_par[k_] = uso_par.get(k_, 0) + 1
        s["corretor_id"], s["corretor_nome"], s["origem"] = c, corretores[c]["name"], origem
        ocupado.append((c, s["data"], s["inicio"], s["fim"]))
        dia_local.setdefault((c, s["data"]), set()).add(s["local_id"])
        if origem == "todos":  # "Todos" não conta para equilíbrio, percentuais nem dias consecutivos
            return
        cnt[c] += 1
        sem[c][semana(d)] = sem[c].get(semana(d), 0) + 1
        dl_pen[(c, s["data"])] = True
        if s["turno"] == "manha":
            tm[c] += 1
        elif s["turno"] == "tarde":
            tt[c] += 1
        if origem == "auto":
            auto[c][semana(d)] = auto[c].get(semana(d), 0) + 1

    for c in corretores:
        for lid in {s["local_id"] for s in slots}:
            if not atende(corretores[c], loc[lid]) and f"{c}|{lid}" not in excecoes:
                avisos.append({"tipo": "focado", "corretor_id": c, "local_id": lid,
                               "mensagem": f"{corretores[c]['name']} é Focado e não atende {loc[lid]['nome']} — não será escalado lá (confirme a exceção para permitir)."})
    # 1) fixos e recorrentes
    for c in corretores:
        for r in por[c]:
            if r["tipo"] not in ("fixo", "recorrente"):
                continue
            for s in slots:
                d = date.fromisoformat(s["data"])
                if s.get("todos") or s["local_id"] != r.get("local_id") or (r.get("periodo_id") and s["periodo_id"] != r["periodo_id"]) or s["corretor_id"]:
                    continue
                if not r.get("periodo_id") and s["periodo_idx"] != 0:
                    continue
                if (r["tipo"] == "fixo" and wd(d) != int(r["dia_semana"])) or (r["tipo"] == "recorrente" and not _recorre(d, r, inicio)):
                    continue
                if not livre(c, s) or obrig_bloq(c, s):
                    continue
                if _indisp(por[c], s["data"], s):
                    avisos.append({"tipo": "fixo_indisponivel", "corretor_id": c, "mensagem": f"{corretores[c]['name']}: plantão {r['tipo']} de {d.strftime('%d/%m')} não escalado (indisponível)."})
                    continue
                por_(c, s, r["tipo"])
    # 2) vagas restantes
    adic = {c: sum(int(r.get("qtd") or 0) for r in por[c] if r["tipo"] == "adicional") for c in corretores}
    for s in slots:
        if s["corretor_id"]:
            continue
        d = date.fromisoformat(s["data"])
        if s.get("todos"):
            inc, exc = [], []
            for c in corretores:
                mot = mot_todos(c, s)
                (exc.append({"nome": corretores[c]["name"], "motivo": mot}) if mot else inc.append(c))
            sib = [x for x in slots if x is not s and x.get("todos") and not x["corretor_id"] and not x.get("_drop") and x["data"] == s["data"]
                   and x["local_id"] == s["local_id"] and x["periodo_id"] != s["periodo_id"]] if um_por_dia(s) else []
            if sib:  # um plantão por dia: distribui os aptos entre os turnos "Todos" do dia (preferência de turno primeiro)
                flex = [c for c in inc if any(not mot_todos(c, y) for y in sib)]
                fixos = [c for c in inc if c not in flex]
                outros = {c for y in sib for c in corretores if not mot_todos(c, y)} - set(fixos)
                alvo = max(0, -(-len(set(inc) | outros) // (len(sib) + 1)) - len(fixos))
                flex.sort(key=lambda c: dev(c, s) - min(dev(c, y) for y in sib))
                inc = fixos + flex[:alvo]
            for i, c in enumerate(inc):
                x = {**s, "vaga": i}
                por_(c, x, "todos")
                extras.append(x)
            s["_drop"] = bool(inc)
            msg = f"TODOS — {s['local_nome']} {d.strftime('%d/%m')} {s['periodo_nome']}: {len(inc)} incluído(s)" + (f"; excluídos: {', '.join(e['nome'] + ' (' + e['motivo'] + ')' for e in exc)}" if exc else "")
            avisos.append({"tipo": "todos", "mensagem": msg, "data": s["data"], "local_id": s["local_id"], "periodo_id": s["periodo_id"],
                           "incluidos": [corretores[c]["name"] for c in inc], "excluidos": exc})
            if not inc:
                faltas[(s["data"], s["local_id"], s["periodo_id"])] = [s, "todas", motivo_slot(s)]
            continue
        if diag is not None:
            diag.append({"data": s["data"], "local_id": s["local_id"], "periodo_id": s["periodo_id"], "vaga": s["vaga"],
                         "descartados": [{"nome": corretores[c]["name"], "motivo": m} for c in corretores for m in [mot_vaga(c, s)] if m and m != "já escalado neste horário"]})
        cands = [c for c in corretores if pode_local(c, s["local_id"]) and livre(c, s) and not obrig_bloq(c, s)
                 and not _indisp(por[c], s["data"], s) and periodo_ok(c, s) and limite_ok(c, s)]
        com_cota, livres = [], []
        for c in cands:
            if adic[c]:
                if auto[c].get(semana(d), 0) < adic[c]:
                    com_cota.append(c)
            elif modo == "personalizado" and quantidades.get(c) not in (None, ""):
                if cnt[c] < int(quantidades[c]):
                    com_cota.append(c)
            elif not any(r["tipo"] in ("fixo", "recorrente") for r in por[c]):
                livres.append(c)
        if com_cota:
            c = min(com_cota, key=lambda c: (pscore(c, s), auto[c].get(semana(d), 0) - adic[c] if adic[c] else cnt[c] - int(quantidades[c]), cnt[c], par_score(c, s), sorteio[c]))
        elif livres:
            peso = (lambda c: float(pesos.get(c) or 1)) if modo == "personalizado" else (lambda c: 1.0)
            pens = {c: pscore(c, s) for c in livres}
            g = [c for c in livres if pens[c] == min(pens.values())]
            me = min(cnt[c] / peso(c) for c in g)
            g = [c for c in g if cnt[c] / peso(c) <= me + 1]  # equilíbrio (tolerância de 1) e, dentro dele, a preferência de turno
            c = min(g, key=lambda c: (round(dev(c, s), 3), par_score(c, s), cnt[c] / peso(c), cnt[c], sorteio[c]))
        else:
            kf = (s["data"], s["local_id"], s["periodo_id"])
            faltas.setdefault(kf, [s, 0, motivo_slot(s)])[1] += 1
            continue
        exc = penal(c, s)
        if exc:
            s["excecoes_regra"] = exc
            mot = motivo_slot(s)
            for x in exc:
                quebra(s, x[0].upper() + x[1:], corretores[c]["name"], mot, {"corretor_id": c})
        por_(c, s, "auto")
    todos_sl = [x for x in slots if not x.get("_drop")] + extras
    _pos_ajustes(todos_sl, corretores, por, pct_de, troca_ok_f(pode_local, restricoes, por, obrig_bloq, periodo_ok, _indisp), quebra, vizinhos)
    dp = duplas(todos_sl, corretores)
    if dp["contagem"]:
        ndias = len({(x["local_id"], x["data"]) for x in todos_sl if x.get("corretor_id")})
        npar = len(corretores) * (len(corretores) - 1) // 2
        lim = max(1, -(-sum(dp["contagem"].values()) // max(1, npar)))  # o mínimo inevitável por dupla (distribuição perfeita)
        exc_ = [(k, v) for k, v in dp["contagem"].items() if v > lim + 1]
        avisos.append({"tipo": "duplas", "diferentes": dp["diferentes"], "top": dp["top"],
                       "mensagem": f"Variação de duplas: {dp['diferentes']} dupla(s) diferente(s) em {ndias} dia(s)/local" + (f" · mais repetidas: {', '.join(t['par'] + ': ' + str(t['vezes']) + ' vezes' for t in dp['top'][:3])}" if dp["top"] else "")})
        for (a, b), v in exc_:
            ref = next(x for x in todos_sl if x.get("corretor_id") == a)
            avisos.append({"tipo": "regra_quebrada", "regra": "Dupla repetida no período", "onde": f"{ref['local_nome']} – período da escala", "quem": f"{corretores[a]['name']} + {corretores[b]['name']}",
                           "motivo": f"{v} vezes (o esperado seria até {lim + 1}): poucos corretores aptos nos mesmos dias/turnos", "data": ref["data"], "local_id": ref["local_id"], "periodo_id": ref["periodo_id"],
                           "mensagem": f"Dupla repetida no período: {corretores[a]['name']} + {corretores[b]['name']} – {v} vezes. Motivo: poucos corretores aptos nos mesmos dias/turnos"})
    for (dt, lid, pid), (s0, n, mot) in sorted(faltas.items(), key=lambda x: (x[0][0], x[1][0]["local_nome"], x[1][0]["inicio"])):
        tot = sum(1 for x in slots if x["data"] == dt and x["local_id"] == lid and x["periodo_id"] == pid and not x.get("todos"))
        ab = "todas as vagas" if n == "todas" else f"{n} de {tot}"
        dd = date.fromisoformat(dt)
        avisos.append({"tipo": "vaga_aberta", "data": dt, "local_id": lid, "periodo_id": pid, "local_nome": s0["local_nome"], "periodo_nome": s0["periodo_nome"],
                       "abertas": ab, "motivo": mot, "mensagem": f"{DIAS_N[dd.weekday()]} {dd.strftime('%d/%m')} – {s0['periodo_nome']} – {s0['local_nome']}: {ab} em aberto. Motivo: {mot}"})
    tm = {c: 0 for c in corretores}
    tt = {c: 0 for c in corretores}
    for x in todos_sl:
        if x.get("corretor_id") in tm and x["turno"] in ("manha", "tarde"):
            (tm if x["turno"] == "manha" else tt)[x["corretor_id"]] += 1
    for c in corretores:
        tot = tm[c] + tt[c]
        if pct_de(c)[0]:
            continue
        pfs = [v for v in [(prefs.get(c) or {}).get(None)] + list((prefs.get(c) or {}).values()) if v]
        if tot >= 2 and pfs:
            m = int(pfs[0].get("manha", 50))
            obt = round(100 * tm[c] / tot)
            if abs(obt - m) > 10:
                avisos.append({"tipo": "preferencia", "corretor_id": c, "mensagem": f"Preferência de turno não atendida integralmente: {corretores[c]['name']} – desejado {m}% manhã / obtido {obt}% manhã"})
    slots = [s for s in slots if not s.get("_drop")] + extras
    for s in slots:
        s.pop("_drop", None)
    slots.sort(key=lambda s: (s["data"], s["local_nome"], s["inicio"], s["vaga"]))
    for s in slots:
        s.pop("npers", None)
        s.pop("periodo_idx", None)
    return slots, avisos


def troca_ok_f(pode_local, restricoes, por, obrig_bloq, periodo_ok, _indisp):
    from escala_regras import restrito

    def ok(c, s):
        return pode_local(c, s["local_id"]) and not restrito(restricoes.get(c), s["data"], s["local_id"], s.get("turno")) \
            and not _indisp(por[c], s["data"], s) and not obrig_bloq(c, s) and periodo_ok(c, s)
    return ok


def _seq_alvo(n, alvo):
    """Sequência uniforme: posições (0..n-1) do turno preferido; o outro turno fica espaçado (sem blocos)."""
    q = n - alvo
    return [not ((k + 1) * q // n > k * q // n) for k in range(n)] if n else []


def _pos_ajustes(sl, corretores, por, pct_de, troca_ok, quebra, vizinhos=None):
    """1) inversão manhã/tarde quando a mesma turma se repete em dias seguidos (inclui o dia anterior de outra escala / dias mantidos);
    2) percentual de período: quantidade e distribuição uniforme, por troca no mesmo dia, sem desfazer inversão;
    3) verificação final da inversão; o que não der vira regra quebrada com motivo."""
    from datetime import timedelta
    cel = {}
    for x in sl:
        if x.get("npers") == 2 and x["periodo_idx"] in (0, 1) and not x.get("todos"):
            cel.setdefault((x["local_id"], x["data"], x["periodo_idx"]), []).append(x)
    fixos = set()
    for v in vizinhos or []:  # dias que não são gerados agora: valem só como referência
        k = (v["local_id"], v["data"], v["periodo_idx"])
        if k not in fixos:
            fixos.add(k)
            cel[k] = []
        cel[k].append({"corretor_id": v["corretor_id"], "_fixo": True})

    def ids(k):
        return sorted(x["corretor_id"] for x in cel.get(k, []) if x.get("corretor_id"))

    def setc(x, c):
        x["corretor_id"], x["corretor_nome"] = c, corretores[c]["name"]

    def nxt(d):
        return (date.fromisoformat(d) + timedelta(days=1)).isoformat()

    def repetido(lid, d):  # d e d+1 com a mesma turma sem inverter
        m1, t1 = ids((lid, d, 0)), ids((lid, d, 1))
        return bool(m1 and t1 and m1 == ids((lid, nxt(d), 0)) and t1 == ids((lid, nxt(d), 1)))

    def n_rep(lid, d):
        ant = (date.fromisoformat(d) - timedelta(days=1)).isoformat()
        return repetido(lid, ant) + repetido(lid, d)

    def inverter(lid, d, registrar):
        d2 = nxt(d)
        if not repetido(lid, d) or ((lid, d, 0) in fixos and (lid, d2, 0) in fixos):
            return True
        alvo_d = d if (lid, d2, 0) in fixos else d2  # dia seguinte mantido/fixo: inverte o dia gerado (d)
        ms = [x for x in cel[(lid, alvo_d, 0)] if x.get("corretor_id")]
        ts = [x for x in cel[(lid, alvo_d, 1)] if x.get("corretor_id")]
        m1, t1 = ids((lid, d, 0)), ids((lid, d, 1))
        if len(ms) == len(ts) == len(m1) == len(t1):
            falha = [corretores[c]["name"] + " (manhã)" for c in t1 if not troca_ok(c, ms[0])] + [corretores[c]["name"] + " (tarde)" for c in m1 if not troca_ok(c, ts[0])]
        else:
            falha = ["quantidade diferente de corretores na manhã e na tarde"]
        if falha:
            if registrar:
                quebra(ms[0], "Inversão manhã/tarde", " e ".join(corretores[c]["name"] for c in m1 + t1 if c in corretores),
                       f"mesmos corretores de {date.fromisoformat(d).strftime('%d/%m')} sem inversão: indisponível/preferência obrigatória para {', '.join(falha)}")
            return False
        for x, c in zip(ms, t1):
            setc(x, c)
        for x, c in zip(ts, m1):
            setc(x, c)
        return True

    def todas_inversoes(registrar):
        for (lid, d, i) in sorted(k for k in list(cel) if k[2] == 0):
            inverter(lid, d, registrar)

    def trocar(s, o):  # troca os corretores de dois plantões do mesmo dia/local, sem criar repetição sem inversão
        a, b = s["corretor_id"], o["corretor_id"]
        antes = n_rep(s["local_id"], s["data"])
        setc(s, b)
        setc(o, a)
        if n_rep(s["local_id"], s["data"]) > antes:
            setc(s, a)
            setc(o, b)
            return False
        return True

    def parceiro(c, s, livre_pct):
        for o in cel.get((s["local_id"], s["data"], 1 - s["periodo_idx"]), []):
            x = o.get("corretor_id")
            if x and x != c and not o.get("_fixo") and (livre_pct or not pct_de(x)[0]) and troca_ok(c, o) and troca_ok(x, s):
                return o
        return None

    todas_inversoes(False)
    for c in corretores:
        pp, pc = pct_de(c)
        if not pp or pc >= 100:
            continue
        ai = PERIODO_IDX[pp]
        meus = lambda: sorted([x for x in sl if x.get("corretor_id") == c and x.get("npers", 1) > 1 and x["periodo_idx"] in (0, 1) and not x.get("todos")], key=lambda x: x["data"])
        n = len(meus())
        alvo = n * pc // 100
        for _ in range(n):  # quantidade
            cur = sum(1 for x in meus() if x["periodo_idx"] == ai)
            if cur == alvo:
                break
            de_i = 1 - ai if cur < alvo else ai
            if not any((o := parceiro(c, s, False)) and trocar(s, o) for s in meus() if s["periodo_idx"] == de_i):
                break
        for _ in range(n):  # distribuição uniforme: troca um par de posições fora da sequência (mantém a quantidade)
            seq, ms = _seq_alvo(n, alvo), meus()
            err = [(k, x) for k, x in enumerate(ms) if (x["periodo_idx"] == ai) != seq[k]]
            feito = False
            for _, s1 in [e for e in err if e[1]["periodo_idx"] != ai]:
                for _, s2 in [e for e in err if e[1]["periodo_idx"] == ai]:
                    o1, o2 = parceiro(c, s1, False), parceiro(c, s2, False)
                    if o1 and o2 and o2 is not s1 and o1 is not s2:
                        a1 = o1["corretor_id"]
                        if trocar(s1, o1):
                            if trocar(s2, o2):
                                feito = True
                                break
                            setc(s1, c)
                            setc(o1, a1)
                if feito:
                    break
            if not feito:
                break
        cur = sum(1 for x in meus() if x["periodo_idx"] == ai)

        def run_max(v):
            r = m = 0
            for i, x in enumerate(v):
                r = r + 1 if i and x == v[i - 1] else 1
                m = max(m, r)
            return m
        if n and cur == alvo and run_max([x["periodo_idx"] == ai for x in meus()]) > run_max(_seq_alvo(n, alvo)) + 1:
            quebra(meus()[0], "Distribuição uniforme do percentual", corretores[c]["name"], "turnos agrupados em sequência: sem troca possível no mesmo dia sem desfazer inversão, indisponibilidade ou preferência obrigatória")
        if n and cur != alvo:
            nm = "manhã" if pp == "manha" else "tarde"
            quebra(meus()[0], "Percentual de período", corretores[c]["name"], f"previsto {nm} {alvo}/{n}, realizado {cur}/{n}: sem troca possível no mesmo dia sem quebrar inversão, indisponibilidade ou preferência obrigatória")
    todas_inversoes(True)


def duplas(sl, corretores):
    """Variação de duplas: quem divide o plantão ou se reveza no mesmo dia (manhã/tarde) no mesmo local."""
    from collections import Counter
    dia = {}
    for x in sl:
        if x.get("corretor_id") and not x.get("todos"):
            dia.setdefault((x["local_id"], x["data"]), set()).add(x["corretor_id"])
    cnt = Counter()
    for g in dia.values():
        g = sorted(g)
        for i in range(len(g)):
            for j in range(i + 1, len(g)):
                cnt[(g[i], g[j])] += 1
    nm = lambda c: corretores[c]["name"] if c in corretores else c
    return {"diferentes": len(cnt), "top": [{"par": f"{nm(a)} + {nm(b)}", "vezes": v} for (a, b), v in cnt.most_common(5)], "contagem": cnt}


def _conformidade_base(slots, avisos, locais, regras_on, regras, modo="igualitario"):
    """Relatório de conformidade: para cada regra, CUMPRIDA / QUEBRADA (onde, quem, motivo) / NÃO SE APLICA."""
    rq = [a for a in avisos if a.get("tipo") == "regra_quebrada"]
    oc = lambda nomes: [{"onde": a.get("onde"), "quem": a.get("quem"), "motivo": a.get("motivo")} for a in rq if a.get("regra") in nomes]
    loc = {lc["id"]: lc for lc in locais}
    dois_t = any(len(lc.get("periodos") or []) > 1 for lc in locais)
    out = []

    def item(regra, aplica, ocs, tipo="preferência"):
        out.append({"regra": regra, "tipo": tipo, "status": "NÃO SE APLICA" if not aplica else ("QUEBRADA" if ocs else "CUMPRIDA"), "ocorrencias": ocs if aplica else []})
    va = [a for a in avisos if a.get("tipo") == "vaga_aberta"]
    item("Quantidade de vagas configurada preenchida", True, [{"onde": f"{DIAS_N[date.fromisoformat(a['data']).weekday()]} {date.fromisoformat(a['data']).strftime('%d/%m')} – {a['periodo_nome']} – {a['local_nome']}",
                                                               "quem": a["abertas"], "motivo": a["motivo"]} for a in va], "obrigatória")
    um = [lc for lc in locais if lc.get("um_plantao_por_dia") and len(lc.get("periodos") or []) > 1]
    viol, vistos = [], {}
    for x in slots:
        if x.get("corretor_id") and not x.get("todos") and loc.get(x["local_id"], {}).get("um_plantao_por_dia"):
            k = (x["corretor_id"], x["local_id"], x["data"])
            vistos.setdefault(k, set()).add(x["periodo_id"])
    for (c, lid, d), ps in vistos.items():
        if len(ps) > 1:
            nm = next((x.get("corretor_nome") for x in slots if x.get("corretor_id") == c), c)
            viol.append({"onde": f"{date.fromisoformat(d).strftime('%d/%m')} – {loc[lid]['nome']}", "quem": nm, "motivo": "mesmo corretor na manhã e na tarde"})
    item("Não permitir o mesmo corretor nos dois plantões do mesmo dia", bool(um), viol, "obrigatória")
    item("Evitar o mesmo corretor nos dois turnos do dia", dois_t and not um, oc({"Mesmo corretor nos dois turnos do dia"}))
    item("Evitar dupla repetida", dois_t and regras_on.get("dupla", True), oc({"Dupla repetida"}))
    item("Evitar dias consecutivos", regras_on.get("consecutivo", True), oc({"Dias consecutivos"}))
    item("Inversão manhã/tarde", any(len(lc.get("periodos") or []) == 2 for lc in locais), oc({"Inversão manhã/tarde"}))
    tem_pct = any(r.get("tipo") == "periodo" for r in regras or [])
    item("Preferência / percentual de turno", tem_pct or any(a.get("tipo") == "preferencia" for a in avisos),
         oc({"Percentual de período", "Distribuição uniforme do percentual"}) + [{"onde": "período da escala", "quem": a["mensagem"].split(": ", 1)[-1].split(" – ")[0], "motivo": a["mensagem"]} for a in avisos if a.get("tipo") == "preferencia"])
    item("Variação de duplas", dois_t or any(num(p.get("vagas"), 1) > 1 for lc in locais for p in lc.get("periodos") or []), oc({"Dupla repetida no período"}))
    cnt = {}
    for x in slots:
        if x.get("corretor_id") and x.get("origem") == "auto":
            cnt[x["corretor_id"]] = cnt.get(x["corretor_id"], 0) + 1
    dif = (max(cnt.values()) - min(cnt.values())) if len(cnt) > 1 else 0
    item("Equilíbrio de plantões", modo != "personalizado" and len(cnt) > 1,
         [{"onde": "período da escala", "quem": f"diferença de {dif} plantões entre corretores", "motivo": "indisponibilidades, regras obrigatórias ou poucos aptos em alguns dias"}] if dif > 1 else [])
    return out


# ---------- Etapa 11: local com 2 períodos e 1 corretor no dia (o mesmo faz manhã e tarde) ----------
def dia_inteiro(lc):
    return len((lc or {}).get("periodos") or []) == 2 and num((lc or {}).get("qtd_corretores_dia"), 0) == 1


def _virtual(lc):
    """O local vira 1 período "dia inteiro" (manhã.início → tarde.fim), 1 vaga, para o gerador tratar o dia como 1 plantão."""
    p0, p1 = lc["periodos"]
    qtd = {}
    for d, cols in (lc.get("qtd") or {}).items():
        vs = [v for v in (cols or {}).values() if v not in (None, "")]
        if vs:  # sem plantão em qualquer período → sem plantão no dia; senão 1
            qtd[d] = {p0["id"]: 0 if any(num(v, 1) == 0 and v != "TODOS" for v in vs) else 1}
    return {**lc, "periodos": [{**p0, "nome": "Dia inteiro", "inicio": p0["inicio"], "fim": p1["fim"], "vagas": 1, "turno": "outro"}], "qtd": qtd, "um_plantao_por_dia": False}


def _mapear(lista, alvo):
    """periodo_id da tarde → manhã nos locais de dia inteiro (sem duplicar o mesmo corretor/dia)."""
    out, vistos = [], set()
    tarde = {ps[1]["id"]: ps[0]["id"] for ps in alvo.values()}
    for x in lista or []:
        if not isinstance(x, dict):
            out.append(x)
            continue
        lid = x.get("local_id")
        if x.get("periodo_id") in tarde and (not lid or lid in alvo):
            x = {**x, "periodo_id": tarde[x["periodo_id"]]}
        k = (lid, x.get("periodo_id"), x.get("data"), x.get("corretor_id"), x.get("tipo"))
        if lid in alvo and k in vistos:
            continue
        vistos.add(k)
        out.append(x)
    return out


def _restr(restricoes, alvo):
    """Indisponível em QUALQUER período (manhã ou tarde) impede o dia inteiro nesses locais."""
    out = {}
    for c, rs in (restricoes or {}).items():
        extra = []
        for r in rs or []:
            if (r.get("turno") or "dia") in ("manha", "tarde"):
                ls = [lid for lid in alvo if not r.get("locais") or lid in r["locais"]]
                if ls:
                    extra.append({**r, "turno": "dia", "locais": ls})
        out[c] = list(rs or []) + extra
    return out


def _dividir(slots, alvo):
    out = []
    for s in slots:
        if s.get("local_id") not in alvo:
            out.append(s)
            continue
        for i, p in enumerate(alvo[s["local_id"]]):
            out.append({**s, "periodo_id": p["id"], "periodo_nome": p["nome"], "periodo_idx": i, "inicio": p["inicio"], "fim": p["fim"], "turno": turno_de(p), "dia_inteiro": True})
    return out


def _juntar(slots, alvo):
    out = []
    for s in slots:
        if s.get("local_id") in alvo:
            p0, p1 = alvo[s["local_id"]]
            if s.get("periodo_id") == p1["id"]:
                continue
            s = {**s, "periodo_id": p0["id"], "periodo_nome": "Dia inteiro", "periodo_idx": 0, "inicio": p0["inicio"], "fim": p1["fim"], "turno": "outro"}
        out.append(s)
    return out


def gerar(inicio, fim, locais, corretores, regras, *a, **k):
    alvo = {lc["id"]: lc["periodos"] for lc in locais if dia_inteiro(lc)}
    if not alvo:
        return _gerar_base(inicio, fim, locais, corretores, regras, *a, **k)
    ls = [_virtual(lc) if lc["id"] in alvo else lc for lc in locais]
    nomes = ["modo", "pesos", "quantidades", "excecoes", "externos", "restricoes", "regras_on", "prefs", "excecoes_qtd", "ocupados", "faltando", "vizinhos", "diag", "existentes"]
    k = {**dict(zip(nomes, a)), **k}
    k["restricoes"] = _restr(k.get("restricoes"), alvo)
    if isinstance(k.get("excecoes_qtd"), list):  # exclusão de um turno vale para o dia inteiro; quantidade fixa em 1
        k["excecoes_qtd"] = [({**x, "turno": "dia"} if x.get("exclusao") else {**x, "turnos": "ambos", "qtd": 1}) if x.get("local_id") in alvo else x for x in k["excecoes_qtd"]]
    for n in ("externos", "ocupados", "vizinhos", "existentes"):
        if isinstance(k.get(n), list):
            k[n] = _mapear(k[n], alvo)
    slots, avisos = _gerar_base(inicio, fim, ls, corretores, _mapear(regras, alvo), **k)
    return _dividir(slots, alvo), avisos


def conformidade(slots, avisos, locais, *a, **k):
    alvo = {lc["id"]: lc["periodos"] for lc in locais if dia_inteiro(lc)}
    if not alvo:
        return _conformidade_base(slots, avisos, locais, *a, **k)
    return _conformidade_base(_juntar(slots, alvo), avisos, [_virtual(lc) if lc["id"] in alvo else lc for lc in locais], *a, **k)

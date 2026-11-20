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


def qtd_padrao(lc, data, p, excecoes=None):
    """Quantidade do dia/turno: exceção (a maior; "TODOS" vence) ou grade do local (padrão = vagas do período). Retorna (qtd, motivo)."""
    d = date.fromisoformat(data)
    base = ((lc.get("qtd") or {}).get(str(wd(d))) or {}).get(p["id"])
    base = base if base not in (None, "") else int(p.get("vagas") or 1)
    vals = []
    for x in excecoes or []:
        if x["local_id"] == lc["id"] and x["inicio"] <= data <= x["fim"] and (not x.get("dias") or wd(d) in x["dias"]) \
                and (x.get("turnos") in (None, "", "ambos") or x["turnos"] == turno_de(p)):
            vals.append(x)
    if not vals:
        return base, None
    top = max(vals, key=lambda x: 10 ** 9 if x["qtd"] == "TODOS" else int(x["qtd"]))
    return top["qtd"], top.get("motivo") or "Exceção de quantidade"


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


def gerar(inicio, fim, locais, corretores, regras, modo="igualitario", pesos=None, quantidades=None, excecoes=None, externos=None, restricoes=None, regras_on=None,
          prefs=None, excecoes_qtd=None, ocupados=None, faltando=None):
    """corretores: {id: {name, produto}}; regras: lista com corretor_id e tipo
    (fixo, recorrente, adicional, periodo, indisponivel, limite). Retorna (slots, avisos)."""
    pesos, quantidades, excecoes = pesos or {}, quantidades or {}, set(excecoes or [])
    externos, restricoes, regras_on = externos or [], restricoes or {}, {"dupla": True, "consecutivo": True, **(regras_on or {})}
    from escala_regras import restrito
    loc = {lc["id"]: lc for lc in locais}
    prio = {lc["id"]: int(lc.get("prioridade") or 99) for lc in locais}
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
        return um_por_dia(s) and any(x["corretor_id"] == c and x["local_id"] == s["local_id"] and x["data"] == s["data"] and x["periodo_id"] != s["periodo_id"] for x in slots + extras)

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
        if s.get("npers", 1) > 1 and any(x["corretor_id"] == c and x["local_id"] == s["local_id"] and x["data"] == s["data"] and x["periodo_id"] != s["periodo_id"] for x in slots + extras):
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

    def motivo_slot(s):
        exc = [(corretores[c]["name"], m) for c in corretores for m in [mot_todos(c, s)] if m and m != "já escalado neste horário"]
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
            c = min(com_cota, key=lambda c: (len(penal(c, s)), auto[c].get(semana(d), 0) - adic[c] if adic[c] else cnt[c] - int(quantidades[c]), cnt[c], corretores[c]["name"]))
        elif livres:
            peso = (lambda c: float(pesos.get(c) or 1)) if modo == "personalizado" else (lambda c: 1.0)
            pens = {c: len(penal(c, s)) for c in livres}
            g = [c for c in livres if pens[c] == min(pens.values())]
            me = min(cnt[c] / peso(c) for c in g)
            g = [c for c in g if cnt[c] / peso(c) <= me + 1]  # equilíbrio (tolerância de 1) e, dentro dele, a preferência de turno
            c = min(g, key=lambda c: (round(dev(c, s), 3), cnt[c] / peso(c), cnt[c], corretores[c]["name"]))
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
    _pos_ajustes(todos_sl, corretores, por, pct_de, troca_ok_f(pode_local, restricoes, por, obrig_bloq, periodo_ok, _indisp), quebra)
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


def _pos_ajustes(sl, corretores, por, pct_de, troca_ok, quebra):
    """Inversão manhã/tarde quando a mesma turma se repete em dias seguidos; depois fecha o percentual de período por troca no mesmo dia."""
    from datetime import timedelta
    cel = {}
    for x in sl:
        if x.get("npers") == 2 and x["periodo_idx"] in (0, 1) and not x.get("todos"):
            cel.setdefault((x["local_id"], x["data"], x["periodo_idx"]), []).append(x)

    def ids(k):
        return sorted(x["corretor_id"] for x in cel.get(k, []) if x.get("corretor_id"))

    def setc(x, c):
        x["corretor_id"], x["corretor_nome"] = c, corretores[c]["name"]

    for (lid, d, idx) in sorted(k for k in cel if k[2] == 0):
        d2 = (date.fromisoformat(d) + timedelta(days=1)).isoformat()
        m1, t1, m2, t2 = ids((lid, d, 0)), ids((lid, d, 1)), ids((lid, d2, 0)), ids((lid, d2, 1))
        if not (m1 and t1 and m1 == m2 and t1 == t2 and len(m1) == len(t1)):
            continue
        ms = [x for x in cel[(lid, d2, 0)] if x.get("corretor_id")]
        ts = [x for x in cel[(lid, d2, 1)] if x.get("corretor_id")]
        falha = [corretores[c]["name"] + " (manhã)" for c in t1 if not troca_ok(c, ms[0])] + [corretores[c]["name"] + " (tarde)" for c in m1 if not troca_ok(c, ts[0])]
        if falha:
            quebra(ms[0], "Inversão manhã/tarde", " e ".join(corretores[c]["name"] for c in m1 + t1), f"turma repetida de {date.fromisoformat(d).strftime('%d/%m')} sem inversão: indisponível/preferência obrigatória para {', '.join(falha)}")
            continue
        for x, c in zip(ms, t1):
            setc(x, c)
        for x, c in zip(ts, m1):
            setc(x, c)
    for c in corretores:
        pp, pc = pct_de(c)
        if not pp or pc >= 100:
            continue
        alvo_i = PERIODO_IDX[pp]
        meus = lambda: [x for x in sl if x.get("corretor_id") == c and x.get("npers", 1) > 1 and x["periodo_idx"] in (0, 1)]
        n = len(meus())
        alvo = n * pc // 100
        for _ in range(n):
            cur = sum(1 for x in meus() if x["periodo_idx"] == alvo_i)
            if cur == alvo:
                break
            de_i = 1 - alvo_i if cur < alvo else alvo_i
            feito = False
            for s in [x for x in meus() if x["periodo_idx"] == de_i]:
                for o in cel.get((s["local_id"], s["data"], 1 - de_i), []):
                    x = o.get("corretor_id")
                    if x and x != c and not pct_de(x)[0] and troca_ok(c, o) and troca_ok(x, s):
                        setc(o, c)
                        setc(s, x)
                        feito = True
                        break
                if feito:
                    break
            if not feito:
                break
        cur = sum(1 for x in meus() if x["periodo_idx"] == alvo_i)
        if n and cur != alvo:
            nm = "manhã" if pp == "manha" else "tarde"
            ref = next(iter(meus()))
            quebra(ref, "Percentual de período", corretores[c]["name"], f"previsto {nm} {alvo}/{n}, realizado {cur}/{n}: sem troca possível no mesmo dia (colegas do outro turno indisponíveis, com preferência obrigatória ou com percentual próprio)",
                   {"corretor_id": c})

"""Montagem automática da escala de plantões (função pura, sem banco)."""
from datetime import date, timedelta

PERIODO_IDX = {"manha": 0, "tarde": 1}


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


def montar_slots(inicio, fim, locais):
    slots = []
    for d in dias(inicio, fim):
        for lc in locais:
            if wd(d) not in lc.get("dias", []):
                continue
            for pi, p in enumerate(lc.get("periodos", [])):
                for v in range(int(p.get("vagas") or 1)):
                    slots.append({"data": d.isoformat(), "local_id": lc["id"], "local_nome": lc["nome"], "periodo_id": p["id"],
                                  "periodo_nome": p["nome"], "periodo_idx": pi, "inicio": p["inicio"], "fim": p["fim"], "vaga": v,
                                  "corretor_id": None, "origem": None, "npers": len(lc["periodos"])})
    return slots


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


def gerar(inicio, fim, locais, corretores, regras, modo="igualitario", pesos=None, quantidades=None, excecoes=None):
    """corretores: {id: {name, produto}}; regras: lista com corretor_id e tipo
    (fixo, recorrente, adicional, periodo, indisponivel, limite). Retorna (slots, avisos)."""
    pesos, quantidades, excecoes = pesos or {}, quantidades or {}, set(excecoes or [])
    loc = {lc["id"]: lc for lc in locais}
    slots = montar_slots(inicio, fim, locais)
    por = {c: [r for r in regras if r.get("corretor_id") == c] for c in corretores}
    cnt = {c: 0 for c in corretores}
    sem = {c: {} for c in corretores}
    auto = {c: {} for c in corretores}
    ocupado = []
    avisos = []

    def livre(c, s):
        return not any(o[0] == c and o[1] == s["data"] and o[2] < s["fim"] and s["inicio"] < o[3] for o in ocupado)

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
        for r in por[c]:
            if r["tipo"] == "periodo" and r.get("periodo") in PERIODO_IDX and s["npers"] > 1 and PERIODO_IDX[r["periodo"]] != s["periodo_idx"]:
                return False
        return True

    def por_(c, s, origem):
        d = date.fromisoformat(s["data"])
        s["corretor_id"], s["corretor_nome"], s["origem"] = c, corretores[c]["name"], origem
        cnt[c] += 1
        sem[c][semana(d)] = sem[c].get(semana(d), 0) + 1
        if origem == "auto":
            auto[c][semana(d)] = auto[c].get(semana(d), 0) + 1
        ocupado.append((c, s["data"], s["inicio"], s["fim"]))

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
                if s["local_id"] != r.get("local_id") or (r.get("periodo_id") and s["periodo_id"] != r["periodo_id"]) or s["corretor_id"]:
                    continue
                if not r.get("periodo_id") and s["periodo_idx"] != 0:
                    continue
                if (r["tipo"] == "fixo" and wd(d) != int(r["dia_semana"])) or (r["tipo"] == "recorrente" and not _recorre(d, r, inicio)):
                    continue
                if not livre(c, s):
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
        cands = [c for c in corretores if pode_local(c, s["local_id"]) and livre(c, s)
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
            c = min(com_cota, key=lambda c: (auto[c].get(semana(d), 0) - adic[c] if adic[c] else cnt[c] - int(quantidades[c]), cnt[c], corretores[c]["name"]))
        elif livres:
            peso = (lambda c: float(pesos.get(c) or 1)) if modo == "personalizado" else (lambda c: 1.0)
            c = min(livres, key=lambda c: (cnt[c] / peso(c), cnt[c], corretores[c]["name"]))
        else:
            continue
        por_(c, s, "auto")
    for s in slots:
        s.pop("npers", None)
        s.pop("periodo_idx", None)
    return slots, avisos

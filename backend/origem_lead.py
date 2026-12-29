"""Redistribuição de lead sem expor a origem (pedido do Marcone, 29/12/2026).

Quando um lead que já está com um corretor vai para outro (atribuição direta, transferência, roleta, prazo vencido ou novo interesse):
- o corretor anterior NÃO é avisado de que perdeu o lead;
- o corretor que recebe NÃO vê com quem o lead estava.
SDR, supervisor, gerência e a auditoria continuam vendo tudo: nada é apagado do banco, só escondido na resposta ao corretor."""
import re

ANTERIOR = "Atendimento anterior"
# campos do lead que dizem por quem ele passou
CAMPOS = ("historico_superior", "transferencias", "timer_eventos", "passagens", "saidas", "descarte", "distribuicao")
# feed de Atividades: avisos que contam a movimentação do lead entre corretores
EVENTOS = ("lead.transferido", "lead.transferencia_pendente", "lead.vencido", "lead.atribuido", "lead.duplicado", "roleta.alerta", "roleta.oferta")
MOVIMENTO = re.compile(r"^(Transferi|Transferência|Reatribuído|Atribuído|Enviado para a roleta|Roleta .*ofertado|Não atendido por|Aceitou o lead|Recusou o lead|"
                       r"Lead vencido|Recebido por|Decisão da transferência|Observação sobre a transferência|Primeiro atendimento|Descarte |Encerrado)")
SEMPRE = re.compile(r"^(Transferido de |Transferência: corretor anterior )")


def oculta(user):
    return user["role"] == "CORRETOR"


def _anteriores(ld, user):
    """(até quando o lead esteve com outro corretor, nomes por quem passou). (None, set()) = nunca foi de outro."""
    uid, eu = user["id"], user["name"]
    datas, nomes = [ld.get("anterior_ate")], set()

    def add(cid, nome, em, conta=True):
        if (cid or nome) and cid != uid and nome != eu:
            nomes.add(nome)
            if conta:
                datas.append(em)
    for t in (ld.get("transferencias") or []) + (ld.get("historico_superior") or []):
        add(t.get("de_id"), t.get("de"), t.get("em"))
    for e in ld.get("timer_eventos") or []:
        add(e.get("corretor_id"), e.get("nome"), e.get("em"))
    for s in ld.get("saidas") or []:
        if isinstance(s, dict):
            add(s.get("corretor_id"), s.get("corretor_nome"), s.get("em"))
    for p in ld.get("passagens") or []:  # só ofertado (não aceitou) não conta como dono anterior
        add(p.get("corretor_id"), p.get("nome"), p.get("resolvido_em"), p.get("resultado") == "aceito")
    for h in ld.get("historico") or []:
        m = re.match(r"Transferência: corretor anterior (.+?) · ", h.get("descricao") or "")
        if m and m.group(1) != "-":
            add(None, m.group(1), h.get("data"))
    datas = [d for d in datas if d]
    return (max(datas), nomes - {None, ""}) if datas else (None, set())


def _sem_nomes(txt, nomes, manter):
    """Troca os nomes dos corretores anteriores, sem mexer no nome do próprio corretor nem no do lead."""
    manter = [m for m in manter if m]
    for i, m in enumerate(manter):
        txt = txt.replace(m, f"\x00{i}\x00")
    for n in sorted(nomes, key=len, reverse=True):
        txt = re.sub(rf"(?<!\w){re.escape(n)}(?!\w)", ANTERIOR, txt)
    for i, m in enumerate(manter):
        txt = txt.replace(f"\x00{i}\x00", m)
    return txt


def _historico(hs, lim, nomes, eu, lead_nome):
    out = []
    for h in hs:
        d, quem, antes = h.get("descricao") or "", h.get("usuario"), (h.get("data") or "") < lim
        m = re.match(rf"(?:Reatribuído de .+? para|Transferido para) {re.escape(eu)}(?!\w)(.*)", d, re.S)
        if m and not antes:  # a chegada ao corretor atual aparece como uma atribuição comum
            d = f"Atribuído a {eu}{m.group(1)}"
        elif SEMPRE.match(d) or (MOVIMENTO.match(d) and ((antes and quem != eu) or quem in nomes or _sem_nomes(d, nomes, [eu, lead_nome]) != d)):
            continue
        out.append({**h, "descricao": _sem_nomes(d, nomes, [eu, lead_nome]), "usuario": ANTERIOR if quem != eu and (antes or quem in nomes) else quem})
    return out


def _autores(rows, lim, nomes, user, data="em", autor="por"):
    """Anotações/contatos feitos antes de o lead chegar: o conteúdo fica, o autor vira "Atendimento anterior"."""
    out = []
    for r in rows or []:
        if isinstance(r, dict) and r.get(autor) and r[autor] != user["name"] and ((r.get(data) or "") < lim or r[autor] in nomes):
            r = {**r, autor: ANTERIOR, **{k: None for k in (autor + "_id", "corretor_id") if k in r}, **({"corretor_nome": ANTERIOR} if r.get("corretor_nome") else {})}
        out.append(r)
    return out


def mascarar_itens(rows, ld, user, data="em", autor="por"):
    """Listas ligadas ao lead (contatos, objeções) devolvidas por outras rotas. `ld` precisa vir completo do banco."""
    lim, nomes = _anteriores(ld, user) if oculta(user) else (None, set())
    return _autores(rows, lim, nomes, user, data, autor) if lim else rows


def mascarar_agenda(rows, user):
    """Agendamentos feitos pelo corretor anterior."""
    if not oculta(user):
        return rows
    return [a if a.get("corretor_id") == user["id"] else
            {**a, "corretor_id": None, "corretor_nome": ANTERIOR, "status_por": None, "historico": [{**h, "usuario": ANTERIOR} for h in a.get("historico") or []]} for a in rows]


def mascarar(ld, user):
    if not oculta(user):
        return ld
    lim, nomes = _anteriores(ld, user)
    ld.pop("historico_superior", None)
    if (ld.get("selo") or "").startswith("Lead transferido"):
        ld["selo"] = ld["selo"].replace("Lead transferido – novo interesse", "Interesse")
    if not lim:
        return ld
    for k in CAMPOS:
        ld.pop(k, None)
    if "historico" in ld:
        ld["historico"] = _historico(ld["historico"] or [], lim, nomes, user["name"], ld.get("nome"))
    if "observacoes" in ld:
        ld["observacoes"] = _autores(ld["observacoes"], lim, nomes, user, "data", "autor")
    for k in ("contatos", "objecoes", "termometro_hist"):
        if k in ld:
            ld[k] = _autores(ld[k], lim, nomes, user)
    if isinstance(ld.get("termometro"), dict):
        ld["termometro"] = _autores([ld["termometro"]], lim, nomes, user)[0]
    if "agendamentos" in ld:
        ld["agendamentos"] = mascarar_agenda(ld["agendamentos"], user)
    ld["atendimento_anterior"] = True
    return ld

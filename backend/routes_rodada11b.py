# Rodada 11 ajustes — PARTE B: proprietário rápido, divisão da comissão, país/telefone, cobrança de versão e sessão única
import re
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel

from core import (db, iso, new_id, now, get_current_user, require, audit, notify, only_digits, valid_cpf, valid_cnpj,
                  sessao_unica_cfg, aparelho_label, ROLES, ROLE_LABEL)

router = APIRouter()

# ---------- 2. divisão da comissão ----------
PARTES = [("captador", "Captador"), ("vendedor", "Vendedor"), ("imobiliaria", "Imobiliária"), ("supervisor", "Supervisor"), ("gerente", "Gerente"), ("diretor", "Diretor")]


async def divisao_cfg():
    d = await db.settings.find_one({"id": "divisao_comissao"}, {"_id": 0})
    if not d:
        g = await db.settings.find_one({"id": "general"}, {"_id": 0}) or {}
        d = {"padrao": {"captador": g.get("comissao_captador_pct", 30), "vendedor": g.get("comissao_vendedor_pct", 40), "imobiliaria": g.get("comissao_imobiliaria_pct", 30)}, "por_tipo": {}}
    from routes_imoveis import num
    pad = d.get("padrao") if isinstance(d.get("padrao"), dict) else {}
    pt = d.get("por_tipo") if isinstance(d.get("por_tipo"), dict) else {}
    return {"padrao": {k: num(v) for k, v in pad.items()}, "por_tipo": {t: {k: num(v) for k, v in (p or {}).items()} for t, p in pt.items()}}


def _soma(p):
    return round(sum(float(p.get(k) or 0) for k, _ in PARTES), 4)


def divisao_do(i, cfg):
    c = i.get("comissao") if isinstance(i.get("comissao"), dict) else {}
    if c.get("personalizada") and isinstance(c.get("divisao"), dict) and c["divisao"]:
        return c["divisao"], True
    return (cfg["por_tipo"].get(i.get("tipo") or "") or cfg["padrao"]), False


class DivisaoIn(BaseModel):
    padrao: dict
    por_tipo: dict = {}


@router.get("/config/divisao-comissao")
async def get_div(user=Depends(get_current_user)):
    return {**await divisao_cfg(), "partes": [{"key": k, "label": l} for k, l in PARTES]}


@router.put("/config/divisao-comissao")
async def put_div(body: DivisaoIn, user=Depends(require("config.gerenciar"))):
    limpa = lambda p: {k: float(p.get(k) or 0) for k, _ in PARTES if float(p.get(k) or 0)}  # noqa: E731
    padrao = limpa(body.padrao)
    if abs(_soma(padrao) - 100) > 0.01:
        raise HTTPException(400, f"A divisão padrão soma {_soma(padrao):g}% – deve ser exatamente 100%")
    por_tipo = {}
    for t, p in (body.por_tipo or {}).items():
        p = limpa(p or {})
        if not p:
            continue
        if abs(_soma(p) - 100) > 0.01:
            raise HTTPException(400, f"A divisão de {t} soma {_soma(p):g}% – deve ser exatamente 100%")
        por_tipo[t] = p
    antes = await divisao_cfg()
    await db.settings.update_one({"id": "divisao_comissao"}, {"$set": {"padrao": padrao, "por_tipo": por_tipo}}, upsert=True)
    await audit(user, "config.divisao_comissao", "settings", "divisao_comissao", {"antes": antes, "depois": {"padrao": padrao, "por_tipo": por_tipo}})
    return {"ok": True}


class DivImovelIn(BaseModel):
    modo: str = "pct"
    partes: dict


@router.put("/imoveis/{iid}/divisao")
async def div_imovel(iid: str, body: DivImovelIn, user=Depends(require("imoveis.editar"))):
    from routes_imoveis import _get, _comissao
    if user["role"] not in ("ADMIN", "GERENTE"):
        raise HTTPException(403, "Somente o gerente e o gerente master podem personalizar a divisão")
    i = await _get(iid, user)
    cfg = await divisao_cfg()
    total = _comissao(i, cfg)["total"]
    p = {k: float(body.partes.get(k) or 0) for k, _ in PARTES if float(body.partes.get(k) or 0)}
    if body.modo == "valor":
        if not total:
            raise HTTPException(400, "Informe a comissão inicial do imóvel antes de dividir em valores")
        if abs(sum(p.values()) - total) > 0.01:
            raise HTTPException(400, f"A soma dos valores (R$ {sum(p.values()):.2f}) deve ser igual à comissão total (R$ {total:.2f})")
        p = {k: round(v * 100 / total, 6) for k, v in p.items()}
    elif abs(_soma(p) - 100) > 0.01:
        raise HTTPException(400, f"A divisão soma {_soma(p):g}% – deve ser exatamente 100%")
    antes, _ = divisao_do(i, cfg)
    h = {"data": iso(), "descricao": "Divisão da comissão personalizada", "de": antes, "para": p, "usuario": user["name"]}
    await db.imoveis.update_one({"id": iid}, {"$set": {"comissao.personalizada": True, "comissao.divisao": p}, "$push": {"historico": h}})
    await audit(user, "imovel.divisao_personalizada", "imovel", iid, {"de": antes, "para": p})
    await notify("imovel.divisao", "Divisão da comissão alterada", f"{user['name']} personalizou a divisão da comissão de {i['titulo']}", None,
                 extra_users=[i["captador_id"]], link=f"/imoveis/{iid}", admins=False)
    return {"ok": True}


@router.delete("/imoveis/{iid}/divisao")
async def div_padrao(iid: str, user=Depends(require("imoveis.editar"))):
    from routes_imoveis import _get
    if user["role"] not in ("ADMIN", "GERENTE"):
        raise HTTPException(403, "Somente o gerente e o gerente master podem alterar a divisão")
    i = await _get(iid, user)
    cfg = await divisao_cfg()
    antes, _ = divisao_do(i, cfg)
    novo = cfg["por_tipo"].get(i.get("tipo") or "") or cfg["padrao"]
    h = {"data": iso(), "descricao": "Divisão voltou ao padrão das Configurações", "de": antes, "para": novo, "usuario": user["name"]}
    await db.imoveis.update_one({"id": iid}, {"$set": {"comissao.personalizada": False}, "$unset": {"comissao.divisao": ""}, "$push": {"historico": h}})
    await audit(user, "imovel.divisao_padrao", "imovel", iid, {"de": antes})
    await notify("imovel.divisao", "Divisão da comissão restaurada", f"{user['name']} voltou a divisão de {i['titulo']} ao padrão", None,
                 extra_users=[i["captador_id"]], link=f"/imoveis/{iid}", admins=False)
    return {"ok": True}


# ---------- 1. cadastro rápido de proprietário ----------
class PropRapidoIn(BaseModel):
    nome: str
    telefone: str
    doc_numero: str = ""
    email: str = ""
    observacao: str = ""
    usar_id: Optional[str] = None


@router.post("/proprietarios/rapido")
async def prop_rapido(body: PropRapidoIn, user=Depends(require("pessoas.editar"))):
    if body.usar_id:
        p = await db.people.find_one({"id": body.usar_id}, {"_id": 0, "id": 1, "nome": 1, "tipos": 1, "cadastro_incompleto": 1})
        if not p:
            raise HTTPException(404, "Cadastro não encontrado")
        await db.people.update_one({"id": p["id"]}, {"$addToSet": {"tipos": "proprietario"},
                                                     "$push": {"historico": {"data": iso(), "tipo": "cadastro", "descricao": "Papel de proprietário ativado pela captação de imóvel", "usuario": user["name"]}}})
        return {"id": p["id"], "nome": p["nome"], "cadastro_incompleto": bool(p.get("cadastro_incompleto")), "existente": True}
    nome = body.nome.strip().upper()
    tel = only_digits(body.telefone)
    doc = only_digits(body.doc_numero)
    email = body.email.strip().lower()
    if len(nome.split()) < 2:
        raise HTTPException(400, "Informe o nome completo do proprietário")
    if len(tel.lstrip("+")) < 10:
        raise HTTPException(400, "Informe o telefone/WhatsApp com DDD")
    if doc and not ((len(doc) == 11 and valid_cpf(doc)) or (len(doc) == 14 and valid_cnpj(doc))):
        raise HTTPException(400, "CPF/CNPJ inválido")
    ors = [{"whatsapp": tel}, {"telefone": tel}] + ([{"doc_numero": doc}] if doc else []) + ([{"email": email}] if email else [])
    ex = await db.people.find_one({"$or": ors}, {"_id": 0, "id": 1, "nome": 1, "tipos": 1, "doc_numero": 1, "whatsapp": 1, "telefone": 1, "email": 1})
    if ex:
        por = "CPF/CNPJ" if doc and ex.get("doc_numero") == doc else ("e-mail" if email and ex.get("email") == email else "telefone")
        raise HTTPException(409, {"code": "pessoa_existente", "id": ex["id"], "nome": ex["nome"], "tipos": ex.get("tipos") or [], "por": por,
                                  "message": f"Já existe no cadastro único ({por}): {ex['nome']}. Deseja usar o cadastro existente?"})
    d = {"id": new_id(), "nome": nome, "doc_numero": doc, "whatsapp": tel, "email": email, "tipos": ["proprietario"], "cadastro_incompleto": True,
         "observacoes": body.observacao.strip(), "owner_id": user["id"], "created_by": user["id"], "created_at": iso(), "documentos": [], "funil": "Novo",
         "estado_civil": "", "origem_cadastro": "captacao_rapida",
         "historico": [{"data": iso(), "tipo": "cadastro", "descricao": "Cadastro rápido de proprietário na captação de imóvel", "usuario": user["name"]}]}
    await db.people.insert_one(dict(d))
    await audit(user, "pessoa.proprietario_rapido", "person", d["id"], {"nome": nome})
    return {"id": d["id"], "nome": nome, "cadastro_incompleto": True, "existente": False}


# ---------- 4. regional / país e telefone ----------
PAISES_PADRAO = [
    {"ddi": "55", "nome": "Brasil", "iso": "BR", "mascara_cel": "(00) 00000-0000", "mascara_fixo": "(00) 0000-0000"},
    {"ddi": "351", "nome": "Portugal", "iso": "PT", "mascara_cel": "000 000 000", "mascara_fixo": "000 000 000"},
    {"ddi": "1", "nome": "Estados Unidos/Canadá", "iso": "US", "mascara_cel": "(000) 000-0000", "mascara_fixo": "(000) 000-0000"},
    {"ddi": "595", "nome": "Paraguai", "iso": "PY", "mascara_cel": "000 000 000", "mascara_fixo": "00 000 000"},
    {"ddi": "54", "nome": "Argentina", "iso": "AR", "mascara_cel": "00 0000-0000", "mascara_fixo": "00 0000-0000"},
    {"ddi": "598", "nome": "Uruguai", "iso": "UY", "mascara_cel": "00 000 000", "mascara_fixo": "0000 0000"},
    {"ddi": "56", "nome": "Chile", "iso": "CL", "mascara_cel": "0 0000 0000", "mascara_fixo": "0 0000 0000"},
    {"ddi": "57", "nome": "Colômbia", "iso": "CO", "mascara_cel": "000 000 0000", "mascara_fixo": "000 0000"},
    {"ddi": "51", "nome": "Peru", "iso": "PE", "mascara_cel": "000 000 000", "mascara_fixo": "00 000 0000"},
    {"ddi": "591", "nome": "Bolívia", "iso": "BO", "mascara_cel": "00000000", "mascara_fixo": "0 000 0000"},
    {"ddi": "34", "nome": "Espanha", "iso": "ES", "mascara_cel": "000 00 00 00", "mascara_fixo": "000 00 00 00"},
    {"ddi": "39", "nome": "Itália", "iso": "IT", "mascara_cel": "000 000 0000", "mascara_fixo": "00 0000 0000"},
    {"ddi": "44", "nome": "Reino Unido", "iso": "GB", "mascara_cel": "0000 000000", "mascara_fixo": "000 0000 0000"},
    {"ddi": "49", "nome": "Alemanha", "iso": "DE", "mascara_cel": "000 00000000", "mascara_fixo": "000 0000000"},
    {"ddi": "33", "nome": "França", "iso": "FR", "mascara_cel": "0 00 00 00 00", "mascara_fixo": "0 00 00 00 00"},
    {"ddi": "353", "nome": "Irlanda", "iso": "IE", "mascara_cel": "00 000 0000", "mascara_fixo": "0 000 0000"},
    {"ddi": "41", "nome": "Suíça", "iso": "CH", "mascara_cel": "00 000 00 00", "mascara_fixo": "00 000 00 00"},
    {"ddi": "81", "nome": "Japão", "iso": "JP", "mascara_cel": "00 0000 0000", "mascara_fixo": "0 0000 0000"},
]


async def regional_cfg():
    d = await db.settings.find_one({"id": "regional"}, {"_id": 0}) or {}
    return {"pais_padrao": d.get("pais_padrao") or "55", "exigir_ddd": d.get("exigir_ddd", True), "paises": d.get("paises") or PAISES_PADRAO}


class RegionalIn(BaseModel):
    pais_padrao: str
    exigir_ddd: bool = True
    paises: list


@router.get("/config/regional")
async def get_regional():
    return await regional_cfg()


@router.put("/config/regional")
async def put_regional(body: RegionalIn, user=Depends(require("config.gerenciar"))):
    ps = []
    for p in body.paises:
        ddi = re.sub(r"\D", "", str(p.get("ddi") or ""))
        if not ddi or not (p.get("nome") or "").strip():
            raise HTTPException(400, "Cada país precisa de nome e código (DDI)")
        if not re.search(r"0", p.get("mascara_cel") or ""):
            raise HTTPException(400, f"Informe a máscara de celular de {p['nome']} (use 0 para cada dígito)")
        ps.append({"ddi": ddi, "nome": p["nome"].strip(), "iso": (p.get("iso") or "").upper()[:2], "mascara_cel": p["mascara_cel"], "mascara_fixo": p.get("mascara_fixo") or p["mascara_cel"]})
    if len({p["ddi"] for p in ps}) != len(ps):
        raise HTTPException(400, "Há países com o mesmo código (DDI)")
    pd = re.sub(r"\D", "", body.pais_padrao)
    if pd not in {p["ddi"] for p in ps}:
        raise HTTPException(400, "O país padrão precisa estar na lista")
    v = {"pais_padrao": pd, "exigir_ddd": body.exigir_ddd, "paises": ps}
    await db.settings.update_one({"id": "regional"}, {"$set": v}, upsert=True)
    await audit(user, "config.regional", "settings", "regional", {"pais_padrao": pd, "paises": len(ps), "exigir_ddd": body.exigir_ddd})
    return v


# ---------- 6. cobrança da versão ----------
class VersaoEvtIn(BaseModel):
    tipo: str
    numero: str = ""
    plataforma: str = ""
    versao_instalada: str = ""


@router.post("/app/versao-evento")
async def versao_evento(body: VersaoEvtIn, user=Depends(get_current_user)):
    if body.tipo not in ("exibido", "adiado", "atualizar", "bloqueio_exibido"):
        raise HTTPException(400, "Evento inválido")
    await db.versao_eventos.insert_one({"id": new_id(), "user_id": user["id"], "tipo": body.tipo, "numero": body.numero, "plataforma": body.plataforma,
                                        "versao_instalada": body.versao_instalada, "em": iso()})
    av = user.get("versao_aviso") or {}
    if av.get("numero") != body.numero:
        av = {"numero": body.numero, "primeiro_aviso_em": iso(), "adiamentos": 0, "exibicoes": 0}
    if body.tipo in ("exibido", "bloqueio_exibido"):
        av["exibicoes"] = av.get("exibicoes", 0) + 1
        av["ultimo_aviso_em"] = iso()
    if body.tipo == "adiado":
        av["adiamentos"] = av.get("adiamentos", 0) + 1
    if body.tipo == "atualizar":
        av["clicou_atualizar_em"] = iso()
    await db.users.update_one({"id": user["id"]}, {"$set": {"versao_aviso": av}})
    return {"ok": True, "adiamentos": av.get("adiamentos", 0)}


@router.get("/app-versoes/relatorio-usuarios")
async def rel_usuarios(user=Depends(require("versoes.gerenciar"))):
    from routes_app import versao_para, plat_versao, vkey
    vs = await db.app_versoes.find({"status": "publicada"}, {"_id": 0}).to_list(500)
    us = await db.users.find({"active": True, "pending": {"$ne": True}}, {"_id": 0, "id": 1, "name": 1, "role": 1, "perfil": 1, "app_versao": 1, "app_plataforma": 1,
                                                                          "app_visto_em": 1, "versao_aviso": 1, "instalacao": 1}).sort("name", 1).to_list(2000)
    out = []
    for u in us:
        role = u.get("perfil") or u["role"]
        ult = versao_para(vs, role, plat_versao(u.get("app_plataforma") or "web"))
        av = u.get("versao_aviso") or {}
        desk = u.get("app_plataforma") == "desktop"
        atual = desk or bool(ult and u.get("app_versao") and vkey(u["app_versao"]) >= vkey(ult["numero"]))
        out.append({"id": u["id"], "nome": u["name"], "perfil": ROLE_LABEL.get(role, role), "plataforma": "Web – sempre atualizado" if desk else (u.get("app_plataforma") or ""), "versao": u.get("app_versao") or "",
                    "ultimo_acesso": u.get("app_visto_em"), "ultima_versao": ult["numero"] if ult else None, "atualizado": atual,
                    "aviso_exibido": bool(av.get("exibicoes")) and av.get("numero") == (ult or {}).get("numero"), "exibicoes": av.get("exibicoes", 0),
                    "adiamentos": av.get("adiamentos", 0) if av.get("numero") == (ult or {}).get("numero") else 0, "clicou_atualizar": bool(av.get("clicou_atualizar_em")),
                    "instalado": (u.get("instalacao") or {}).get("app_instalado", False)})
    return out


# ---------- 7. sessão única ----------
class SessaoUnicaIn(BaseModel):
    ativo: bool = True
    excecoes: list = []


@router.get("/settings/sessao-unica")
async def get_su(user=Depends(require("config.gerenciar"))):
    return {**await sessao_unica_cfg(), "perfis": [{"value": r, "label": ROLE_LABEL.get(r, r)} for r in ROLES]}


@router.put("/settings/sessao-unica")
async def put_su(body: SessaoUnicaIn, user=Depends(require("config.gerenciar"))):
    exc = [r for r in body.excecoes if r in ROLES]
    await db.settings.update_one({"id": "sessao_unica"}, {"$set": {"ativo": body.ativo, "excecoes": exc}}, upsert=True)
    await audit(user, "config.sessao_unica", "settings", "sessao_unica", {"ativo": body.ativo, "excecoes": exc})
    return {"ativo": body.ativo, "excecoes": exc}


def _sess_out(s, nomes=None):
    return {"id": s["id"], "user_id": s["user_id"], "usuario": (nomes or {}).get(s["user_id"], {}).get("name"), "perfil": ROLE_LABEL.get((nomes or {}).get(s["user_id"], {}).get("role")),
            "aparelho": s.get("aparelho") or aparelho_label(s.get("user_agent")), "plataforma": "App" if (s.get("aparelho") or "").startswith("App") else "Navegador",
            "local": s.get("local") or "", "login_em": s["created_at"], "ultimo_acesso": s.get("last_used"), "via": s.get("via")}


@router.get("/sessoes-ativas")
async def sessoes_ativas(user=Depends(require("config.gerenciar"))):
    ss = await db.sessions.find({"revoked": False, "expires_at": {"$gt": iso()}}, {"_id": 0, "refresh_hash": 0, "prev_hashes": 0}).sort("last_used", -1).to_list(2000)
    nomes = {u["id"]: u async for u in db.users.find({"id": {"$in": list({s["user_id"] for s in ss})}}, {"_id": 0, "id": 1, "name": 1, "role": 1})}
    return [_sess_out(s, nomes) for s in ss]


@router.post("/sessoes/{sid}/encerrar")
async def encerrar_sessao(sid: str, user=Depends(require("config.gerenciar"))):
    s = await db.sessions.find_one({"id": sid, "revoked": False}, {"_id": 0})
    if not s:
        raise HTTPException(404, "Sessão não encontrada ou já encerrada")
    await db.sessions.update_one({"id": sid}, {"$set": {"revoked": True, "revoked_at": iso(), "motivo": "admin_encerrou", "encerrada_por": user["name"]}})
    await db.sessoes_hist.insert_one({"id": new_id(), "user_id": s["user_id"], "evento": "encerrada_admin", "sessao_id": sid, "aparelho": s.get("aparelho") or aparelho_label(s.get("user_agent")),
                                      "encerrada_por": user["name"], "em": iso()})
    await audit(user, "sessao.encerrada_admin", "user", s["user_id"], {"sessao": sid})
    return {"ok": True}


@router.get("/me/sessoes")
async def minhas_sessoes(request: Request, request_user=Depends(get_current_user)):
    ss = await db.sessions.find({"user_id": request_user["id"], "revoked": False, "expires_at": {"$gt": iso()}}, {"_id": 0, "refresh_hash": 0, "prev_hashes": 0}).sort("last_used", -1).to_list(20)
    hist = await db.sessoes_hist.find({"user_id": request_user["id"]}, {"_id": 0}).sort("em", -1).to_list(15)
    cur = getattr(request.state, "sid", None)
    return {"ativas": [{**_sess_out(s), "atual": s["id"] == cur} for s in ss], "historico": hist, "agora": iso(now())}

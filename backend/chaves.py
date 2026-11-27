"""Controle de empréstimo de chaves: kits, retiradas com selfie e confirmação por link, devoluções, cobranças e histórico."""
import base64
import hashlib
import json
import os
import re
from datetime import datetime, timedelta
from typing import Optional
from urllib.parse import quote
from zoneinfo import ZoneInfo

from cryptography.fernet import Fernet
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel

from routes_leads import require_any

from core import db, iso, new_id, notify, audit, require, manager_of, only_digits, store_file, read_file, purge_file, nome_marca, logger

router = APIRouter()
TZ = ZoneInfo("America/Sao_Paulo")
SIT = {"aguardando": "Aguardando confirmação", "confirmada": "Retirada confirmada", "atrasada": "Atrasada", "devolvida": "Devolvida", "devolvida_pendencia": "Devolvida com pendência"}
ABERTAS = ["aguardando", "confirmada", "atrasada"]
MOTIVOS = ["visita", "vistoria", "avaliação", "manutenção", "outro"]
MODELOS = {
    "confirmacao": "Olá, [nome]! Você retirou as chaves do imóvel [imóvel] na [nome da imobiliária].\nItens: [itens]\nDevolução até: [prazo]\nConfirme a retirada no link: [link de confirmação]",
    "senhas": "Olá, [nome]! Senhas de acesso do imóvel [imóvel]:\n[senhas]\nNão compartilhe. Devolução até [prazo].",
    "lembrete": "Olá, [nome]! Lembrete: as chaves do imóvel [imóvel] devem ser devolvidas até [prazo] na [nome da imobiliária].",
    "cobranca": "Olá, [nome]! O prazo para devolver as chaves do imóvel [imóvel] venceu em [prazo]. Por favor, devolva o quanto antes na [nome da imobiliária]. Obrigado!",
    "devolucao": "Olá, [nome]! Devolução registrada das chaves do imóvel [imóvel]. Itens recebidos: [itens]. Obrigado! – [nome da imobiliária]",
}
CFG_PADRAO = {"prazo_padrao_h": 24, "prazo_max_h": 72, "cargos": ["SDR"], "lembrete_antes_h": 2, "cobranca_intervalo_h": 4, "cobrancas_max_dia": 3,
              "horario_ini": "08:00", "horario_fim": "20:00", "escalonar_apos": 3, "confirmacao_min": 30, "selfie_meses": 12, "modelos": MODELOS}


# ---------------- envio de mensagens (provedor plugável) ----------------
async def provedor_enviar(numero_e164, texto):
    """Ponto único de envio. Hoje não há integração automática de WhatsApp: devolve False e a mensagem
    fica pronta ("Enviar pelo WhatsApp") para o responsável disparar. Uma integração futura entra só aqui."""
    return False


def wa_link(numero_e164, texto):
    num = re.sub(r"\D", "", numero_e164 or "")
    return f"https://wa.me/{num}?text={quote(texto)}"


def _fernet():
    k = hashlib.sha256(("chaves-senhas|" + os.environ["JWT_SECRET"]).encode()).digest()
    return Fernet(base64.urlsafe_b64encode(k))


def cifrar(s):
    return _fernet().encrypt(s.encode()).decode()


def decifrar(s):
    return _fernet().decrypt(s.encode()).decode()


async def cfg():
    d = await db.settings.find_one({"id": "chaves_cfg"}, {"_id": 0}) or {}
    out = {**CFG_PADRAO, **{k: v for k, v in d.items() if k in CFG_PADRAO}}
    out["modelos"] = {**MODELOS, **(d.get("modelos") or {})}
    return out


async def responsavel(user):
    return user["role"] in ("ADMIN", "GERENTE_ADM", "GERENTE") or (user["role"] in (await cfg())["cargos"] and "chaves.controle" in user["permissions"])


async def _so_resp(user):
    if not await responsavel(user):
        raise HTTPException(403, "Somente os responsáveis pelo controle de chaves")


async def _resp_ids():
    c = await cfg()
    return [u["id"] async for u in db.users.find({"active": True, "role": {"$in": c["cargos"]}}, {"_id": 0, "id": 1})]


def _br(dt_iso):
    return datetime.fromisoformat(dt_iso).astimezone(TZ).strftime("%d/%m/%Y %H:%M")


def _itens_txt(it):
    p = [f"{it.get('chaves', 0)} chave(s)"] if it.get("chaves") or not (it.get("tags") or it.get("controles")) else []
    if it.get("tags"):
        p.append(f"{it['tags']} tag(s)")
    if it.get("controles"):
        p.append(f"{it['controles']} controle(s) de portão")
    return ", ".join(p)


async def _render(modelo, r, extra=None):
    marca = await nome_marca()
    ctx = {"[nome de quem retirou]": r["retirante_nome"], "[nome]": r["retirante_nome"], "[imóvel/endereço]": r["imovel_nome"], "[imóvel]": r["imovel_nome"],
           "[endereço]": r["imovel_nome"], "[itens]": _itens_txt(r["itens"]), "[prazo]": _br(r["prazo"]), "[link de confirmação]": r.get("link") or "",
           "[nome da imobiliária]": marca, **(extra or {})}
    for k, v in ctx.items():
        modelo = modelo.replace(k, v)
    return modelo


async def enviar(r, tipo, extra=None, por=None):
    """Monta a mensagem pelo modelo, tenta o provedor automático e, se não houver, deixa pronta para envio manual."""
    modelo = (await cfg())["modelos"][tipo]
    if tipo == "cobranca" and r.get("situacao") == "devolvida_pendencia" and "[itens]" not in modelo:
        modelo += "\nItens pendentes: [itens]"
    texto = await _render(modelo, r, extra)
    auto = await provedor_enviar(r["telefone_e164"], texto)
    m = {"id": new_id(), "tipo": tipo, "criada_em": iso(), "para": r["telefone_e164"], "provedor": "automatico" if auto else "manual",
         "enviada_em": iso() if auto else None, "enviada_por": "Sistema" if auto else None, "por": por}
    # o texto das senhas não fica gravado em claro: guarda cifrado e só o responsável abre
    m["texto_cifrado" if tipo == "senhas" else "texto"] = cifrar(texto) if tipo == "senhas" else texto
    await db.chaves_retiradas.update_one({"id": r["id"]}, {"$push": {"mensagens": m}})
    if not auto:
        rot = {"confirmacao": "confirmação de retirada", "senhas": "senhas de acesso", "lembrete": "lembrete", "cobranca": "cobrança", "devolucao": "devolução registrada"}[tipo]
        alvo = [r["registrado_por_id"]] if tipo in ("confirmacao", "senhas") else []
        await notify("chaves.mensagem", f"Chaves: enviar {rot} pelo WhatsApp", f"{r['retirante_nome']} – {r['imovel_nome']}: mensagem de {rot} pronta para enviar.",
                     None, extra_users=list(set(alvo + await _resp_ids())), link=f"/chaves?retirada={r['id']}", admins=False)
    return m


# ---------------- configuração ----------------
@router.get("/chaves/config")
async def get_cfg(user=Depends(require_any("chaves.retirar", "chaves.controle", "chaves.config"))):
    from routes_sdr import estrutura
    return {**await cfg(), "controlador_criado": bool((await estrutura()).get("usa_controlador_chaves")), "responsavel": await responsavel(user)}


@router.put("/chaves/config")
async def put_cfg(body: dict, user=Depends(require("chaves.config"))):
    c = await cfg()
    d = {k: body.get(k, c[k]) for k in CFG_PADRAO}
    try:
        for k in ("prazo_padrao_h", "prazo_max_h", "lembrete_antes_h", "cobranca_intervalo_h", "cobrancas_max_dia", "escalonar_apos", "confirmacao_min", "selfie_meses"):
            d[k] = float(d[k]) if k in ("prazo_padrao_h", "prazo_max_h", "lembrete_antes_h", "cobranca_intervalo_h") else int(d[k])
    except (TypeError, ValueError):
        raise HTTPException(400, "Valores inválidos")
    if not (0 < d["prazo_padrao_h"] <= d["prazo_max_h"]):
        raise HTTPException(400, "O prazo padrão deve ser maior que zero e até o prazo máximo")
    if not re.match(r"^\d{2}:\d{2}$", d["horario_ini"]) or not re.match(r"^\d{2}:\d{2}$", d["horario_fim"]) or d["horario_ini"] >= d["horario_fim"]:
        raise HTTPException(400, "Horário de envio inválido")
    if not d["cargos"]:
        raise HTTPException(400, "Escolha ao menos um cargo responsável")
    d["modelos"] = {k: (str((d["modelos"] or {}).get(k) or MODELOS[k]))[:2000] for k in MODELOS}
    await db.settings.update_one({"id": "chaves_cfg"}, {"$set": {**d, "atualizado_por": user["name"], "atualizado_em": iso()}}, upsert=True)
    await audit(user, "config.chaves", "settings", "chaves_cfg", {k: v for k, v in d.items() if k != "modelos"})
    return d


@router.post("/chaves/criar-cargo")
async def criar_cargo(user=Depends(require("chaves.config"))):
    """Ativa o cargo "Controlador de chaves" na estrutura de cargos (perfil CONTROLADOR_CHAVES)."""
    await db.settings.update_one({"id": "estrutura"}, {"$set": {"usa_controlador_chaves": True}}, upsert=True)
    await audit(user, "config.estrutura", "settings", "estrutura", {"usa_controlador_chaves": True})
    return {"ok": True, "role": "CONTROLADOR_CHAVES", "label": "Controlador de chaves"}


# ---------------- kits ----------------
class SenhaIn(BaseModel):
    id: Optional[str] = None
    descricao: str
    senha: Optional[str] = None


class KitIn(BaseModel):
    imovel_id: str
    codigo: str
    local_guarda: str = ""
    qtd_chaves: int = 1
    tem_tag: bool = False
    qtd_tag: int = 0
    tem_controle: bool = False
    qtd_controle: int = 0
    tem_senhas: bool = False
    senhas: list[SenhaIn] = []
    foto_id: Optional[str] = None
    observacoes: str = ""


def _imovel_nome(i):
    e = i.get("endereco") or {}
    end = ", ".join(x for x in [e.get("logradouro") or e.get("rua"), e.get("numero"), e.get("bairro"), e.get("cidade")] if x)
    return f"{i.get('titulo') or 'Imóvel'}{' – ' + end if end else ''}"


def _kit_out(k, sit=None):
    out = {x: y for x, y in k.items() if x != "senhas"}
    out["senhas"] = [{"id": s["id"], "descricao": s["descricao"], "senha": "••••"} for s in k.get("senhas") or []]
    if sit is not None:
        out["situacao"] = sit
    return out


async def _situacao_kits(ids):
    out = {}
    async for r in db.chaves_retiradas.find({"kit_id": {"$in": ids}, "situacao": {"$in": ABERTAS}}, {"_id": 0, "kit_id": 1, "situacao": 1}):
        out[r["kit_id"]] = "retirado" if r["situacao"] != "aguardando" else "aguardando"
    return out


@router.get("/chaves/kits")
async def listar_kits(q: str = "", disponiveis: bool = False, user=Depends(require_any("chaves.retirar", "chaves.controle"))):
    ks = await db.chaves_kits.find({}, {"_id": 0}).sort("imovel_nome", 1).to_list(5000)
    sit = await _situacao_kits([k["id"] for k in ks])
    n = q.strip().lower()
    out = []
    for k in ks:
        s = sit.get(k["id"], "disponivel")
        if disponiveis and s != "disponivel":
            continue
        if n and not any(n in str(x or "").lower() for x in (k["imovel_nome"], k["codigo"], k.get("imovel_codigo"), k.get("proprietario"))):
            continue
        out.append(_kit_out(k, s))
    return out


@router.get("/chaves/corretores")
async def corretores(user=Depends(require("chaves.controle"))):
    await _so_resp(user)
    return await db.users.find({"active": True, "pending": {"$ne": True}, "role": {"$in": ["CORRETOR", "SUPERVISOR", "GERENTE"]}}, {"_id": 0, "id": 1, "name": 1}).sort("name", 1).to_list(1000)


@router.get("/chaves/imoveis")
async def imoveis(user=Depends(require("chaves.controle"))):
    await _so_resp(user)
    com = {k["imovel_id"] for k in await db.chaves_kits.find({}, {"_id": 0, "imovel_id": 1}).to_list(5000)}
    return [{"id": i["id"], "nome": _imovel_nome(i), "codigo": i.get("codigo"), "tem_kit": i["id"] in com}
            async for i in db.imoveis.find({}, {"_id": 0, "id": 1, "titulo": 1, "endereco": 1, "codigo": 1}).sort("titulo", 1)]


async def _salvar_kit(body, user, atual=None):
    await _so_resp(user)
    i = await db.imoveis.find_one({"id": body.imovel_id}, {"_id": 0})
    if not i:
        raise HTTPException(400, "Imóvel não encontrado")
    if not body.codigo.strip():
        raise HTTPException(400, "Informe a identificação do molho/kit")
    dup = await db.chaves_kits.find_one({"imovel_id": body.imovel_id, "id": {"$ne": (atual or {}).get("id")}}, {"_id": 0, "id": 1})
    if dup:
        raise HTTPException(400, "Este imóvel já tem um kit cadastrado")
    velhas = {s["id"]: s for s in (atual or {}).get("senhas") or []}
    senhas = []
    if body.tem_senhas:
        for s in body.senhas:
            if not s.descricao.strip():
                continue
            if s.id in velhas and not s.senha:
                senhas.append({**velhas[s.id], "descricao": s.descricao.strip()})
            elif s.senha:
                senhas.append({"id": s.id if s.id in velhas else new_id(), "descricao": s.descricao.strip(), "cifra": cifrar(s.senha)})
    props = ", ".join(p.get("nome", "") for p in i.get("proprietarios") or [] if isinstance(p, dict))
    d = {"imovel_id": i["id"], "imovel_nome": _imovel_nome(i), "imovel_codigo": i.get("codigo"), "proprietario": props, "codigo": body.codigo.strip(),
         "local_guarda": body.local_guarda.strip(), "qtd_chaves": max(0, body.qtd_chaves), "tem_tag": body.tem_tag, "qtd_tag": body.qtd_tag if body.tem_tag else 0,
         "tem_controle": body.tem_controle, "qtd_controle": body.qtd_controle if body.tem_controle else 0, "tem_senhas": bool(senhas), "senhas": senhas,
         "foto_id": body.foto_id, "observacoes": body.observacoes.strip()[:2000], "atualizado_em": iso(), "atualizado_por": user["name"]}
    return d


@router.post("/chaves/kits")
async def criar_kit(body: KitIn, user=Depends(require("chaves.controle"))):
    d = {**await _salvar_kit(body, user), "id": new_id(), "criado_em": iso()}
    await db.chaves_kits.insert_one(dict(d))
    await audit(user, "chaves.kit_criado", "chaves_kit", d["id"], {"imovel": d["imovel_nome"]})
    return _kit_out(d, "disponivel")


@router.put("/chaves/kits/{kid}")
async def editar_kit(kid: str, body: KitIn, user=Depends(require("chaves.controle"))):
    k = await db.chaves_kits.find_one({"id": kid}, {"_id": 0})
    if not k:
        raise HTTPException(404, "Kit não encontrado")
    d = await _salvar_kit(body, user, k)
    await db.chaves_kits.update_one({"id": kid}, {"$set": d})
    if k.get("foto_id") and k["foto_id"] != d["foto_id"]:
        await purge_file(k["foto_id"], "foto_kit_substituida")
    await audit(user, "chaves.kit_editado", "chaves_kit", kid, {"imovel": d["imovel_nome"]})
    return _kit_out({**k, **d})


@router.delete("/chaves/kits/{kid}")
async def excluir_kit(kid: str, user=Depends(require("chaves.controle"))):
    await _so_resp(user)
    if await db.chaves_retiradas.find_one({"kit_id": kid, "situacao": {"$in": ABERTAS}}, {"_id": 1}):
        raise HTTPException(400, "Kit retirado: registre a devolução antes de excluir")
    k = await db.chaves_kits.find_one_and_delete({"id": kid}, {"_id": 0, "foto_id": 1})
    await purge_file((k or {}).get("foto_id"), "kit_excluido")
    await audit(user, "chaves.kit_excluido", "chaves_kit", kid, {})
    return {"ok": True}


@router.post("/chaves/kits/{kid}/senhas/{sid}/revelar")
async def revelar(kid: str, sid: str, user=Depends(require("chaves.controle"))):
    if not (await responsavel(user) or user["role"] == "ADMIN"):
        raise HTTPException(403, "Somente os responsáveis pelo controle de chaves e o Administrador")
    k = await db.chaves_kits.find_one({"id": kid}, {"_id": 0})
    s = next((x for x in (k or {}).get("senhas") or [] if x["id"] == sid), None)
    if not s:
        raise HTTPException(404, "Senha não encontrada")
    v = {"id": new_id(), "kit_id": kid, "senha_id": sid, "descricao": s["descricao"], "por_id": user["id"], "por": user["name"], "em": iso()}
    await db.chaves_visualizacoes.insert_one(dict(v))
    await audit(user, "chaves.senha_visualizada", "chaves_kit", kid, {"senha": s["descricao"]})
    from lgpd_backup import registrar_acesso
    await registrar_acesso(user, "visualizou", "senha_chaves", kid, f"senha de chaves: {s['descricao']}")
    return {"senha": decifrar(s["cifra"]), "registro": {k2: v[k2] for k2 in ("por", "em")}}


@router.get("/chaves/kits/{kid}/visualizacoes")
async def visualizacoes(kid: str, user=Depends(require("chaves.controle"))):
    await _so_resp(user)
    return await db.chaves_visualizacoes.find({"kit_id": kid}, {"_id": 0}).sort("em", -1).to_list(500)


@router.post("/chaves/fotos")
async def foto_kit(file: UploadFile = File(...), user=Depends(require_any("chaves.retirar", "chaves.controle"))):
    data = await file.read()
    if len(data) > 8 * 1024 * 1024 or not (file.content_type or "").startswith("image/"):
        raise HTTPException(400, "Envie uma imagem de até 8MB")
    rec = await store_file(data, file.filename or "foto.jpg", file.content_type, "chaves", user["id"])
    return {"id": rec["id"]}


@router.get("/chaves/fotos/{fid}")
async def ver_foto(fid: str, user=Depends(require_any("chaves.retirar", "chaves.controle"))):
    rec, data, ct = await read_file(fid)
    if rec.get("folder") != "chaves" or (rec.get("meta") or {}).get("selfie"):
        raise HTTPException(404, "Foto não encontrada")
    return Response(content=data, media_type=ct)


# ---------------- retiradas ----------------
def _e164(v):
    d = re.sub(r"\D", "", str(v or ""))  # only_digits() strips "+55" → would produce "+61..." (wrong country)
    if str(v or "").strip().startswith("+"):
        return f"+{d}" if 8 <= len(d) <= 15 else None
    if d.startswith("55") and len(d) in (12, 13):
        d = d[2:]
    return f"+55{d}" if len(d) in (10, 11) else None


async def _pode_ver(r, user):
    if await responsavel(user) or user["role"] == "ADMIN":
        return True
    return user["id"] in (r.get("corretor_id"), r.get("registrado_por_id"))


def _ret_out(r, completo=False):
    out = {k: v for k, v in r.items() if k not in ("token", "mensagens") and (completo or k != "selfie_id")}
    out["situacao_rotulo"] = SIT[r["situacao"]]
    out["mensagens"] = [{k: v for k, v in m.items() if k != "texto_cifrado"} for m in r.get("mensagens") or []] if completo else None
    out["tem_selfie"] = bool(r.get("selfie_id"))
    return out


@router.post("/chaves/retiradas")
async def retirar(dados: str = Form(...), selfie: UploadFile = File(...), user=Depends(require("chaves.retirar"))):
    try:
        b = json.loads(dados)
    except ValueError:
        raise HTTPException(400, "Dados inválidos")
    c = await cfg()
    k = await db.chaves_kits.find_one({"id": b.get("kit_id")}, {"_id": 0})
    if not k:
        raise HTTPException(400, "Escolha um imóvel com kit cadastrado")
    if await db.chaves_retiradas.find_one({"kit_id": k["id"], "situacao": {"$in": ABERTAS}}, {"_id": 1}):
        raise HTTPException(409, "Este kit já está retirado: só pode sair de novo depois da devolução")
    if b.get("selfie_origem") != "camera":
        raise HTTPException(400, "A selfie deve ser tirada pela câmera no momento da retirada")
    img = await selfie.read()
    if not img or len(img) > 8 * 1024 * 1024 or not (selfie.content_type or "").startswith("image/"):
        raise HTTPException(400, "Selfie obrigatória (imagem de até 8MB)")
    resp = await responsavel(user)
    cid = b.get("corretor_id") or user["id"]
    if cid != user["id"] and not resp:
        raise HTTPException(403, "Só o responsável pelo controle escolhe outro corretor")
    cor = await db.users.find_one({"id": cid, "active": True}, {"_id": 0})
    if not cor:
        raise HTTPException(400, "Corretor inválido")
    tipo = b.get("tipo") or "corretor"
    if tipo == "cliente":
        cl = b.get("cliente") or {}
        nome, tel = str(cl.get("nome") or "").strip().upper(), _e164(cl.get("telefone"))
        if not nome or not tel:
            raise HTTPException(400, "Informe o nome e um telefone/WhatsApp válido do cliente")
        cliente = {"nome": nome, "cpf": only_digits(cl.get("cpf")) or None, "telefone": tel}
    else:
        tel = _e164(cor.get("phone"))
        if not tel:
            raise HTTPException(400, f"{cor['name']} não tem WhatsApp válido no cadastro")
        nome, cliente = cor["name"], None
    it = b.get("itens") or {}
    itens = {"chaves": int(it.get("chaves", k["qtd_chaves"]) or 0), "tags": int(it.get("tags", k["qtd_tag"]) or 0),
             "controles": int(it.get("controles", k["qtd_controle"]) or 0), "enviar_senhas": bool(it.get("enviar_senhas")) and k.get("tem_senhas", False)}
    if itens["chaves"] > k["qtd_chaves"] or itens["tags"] > k["qtd_tag"] or itens["controles"] > k["qtd_controle"]:
        raise HTTPException(400, "Itens acima do que existe no kit")
    horas = float(b.get("prazo_h") or c["prazo_padrao_h"])
    if horas <= 0 or horas > c["prazo_max_h"]:
        raise HTTPException(400, f"Prazo de devolução deve ser até {c['prazo_max_h']:g} horas")
    motivo = b.get("motivo") if b.get("motivo") in MOTIVOS else "outro"
    rid, tok = new_id(), new_id().replace("-", "")
    rec = await store_file(img, "selfie.jpg", selfie.content_type, "chaves", user["id"], meta={"selfie": True, "retirada_id": rid})
    from routes_rodada2 import link_com_previa
    agora = datetime.fromisoformat(iso())
    r = {"id": rid, "kit_id": k["id"], "kit_codigo": k["codigo"], "imovel_id": k["imovel_id"], "imovel_nome": k["imovel_nome"], "tipo": tipo,
         "corretor_id": cor["id"], "corretor_nome": cor["name"], "cliente": cliente, "retirante_nome": nome, "telefone_e164": tel, "itens": itens,
         "motivo": motivo, "motivo_obs": str(b.get("motivo_obs") or "")[:300], "lead_id": b.get("lead_id") or None, "prazo": (agora + timedelta(hours=horas)).isoformat(),
         "prazo_h": horas, "selfie_id": rec["id"], "situacao": "aguardando", "token": tok, "link": link_com_previa(f"/chave/{tok}", "Confirme a retirada das chaves"),
         "registrado_por_id": user["id"], "registrado_por": user["name"], "retirada_em": iso(), "confirmada_em": None, "reenviada_em": None,
         "mensagens": [], "cobrancas": [], "devolucao": None, "pendencias": None, "lembrete_em": None}
    await db.chaves_retiradas.insert_one(dict(r))
    await audit(user, "chaves.retirada", "chaves_retirada", rid, {"imovel": k["imovel_nome"], "retirante": nome})
    await enviar(r, "confirmacao", por=user["name"])
    return _ret_out(await db.chaves_retiradas.find_one({"id": rid}, {"_id": 0}), True)


@router.get("/chaves/retiradas")
async def listar(situacao: str = "", q: str = "", de: str = "", ate: str = "", abertas: bool = False, user=Depends(require_any("chaves.retirar", "chaves.controle"))):
    f = {}
    if not (await responsavel(user) or user["role"] == "ADMIN"):
        f["$or"] = [{"corretor_id": user["id"]}, {"registrado_por_id": user["id"]}]
    if abertas:
        f["situacao"] = {"$in": ABERTAS + ["devolvida_pendencia"]}
    elif situacao:
        f["situacao"] = situacao
    if de:
        f.setdefault("retirada_em", {})["$gte"] = de
    if ate:
        f.setdefault("retirada_em", {})["$lte"] = ate + "T99"
    out = []
    n = q.strip().lower()
    async for r in db.chaves_retiradas.find(f, {"_id": 0}).sort("retirada_em", -1).limit(2000):
        if n and not any(n in str(x or "").lower() for x in (r["imovel_nome"], r["retirante_nome"], r["corretor_nome"], r["kit_codigo"])):
            continue
        out.append(_ret_out(r))
    return out


@router.get("/chaves/retiradas/{rid}")
async def detalhe(rid: str, user=Depends(require_any("chaves.retirar", "chaves.controle"))):
    r = await db.chaves_retiradas.find_one({"id": rid}, {"_id": 0})
    if not r or not await _pode_ver(r, user):
        raise HTTPException(404, "Retirada não encontrada")
    out = _ret_out(r, True)
    if await responsavel(user) or user["role"] == "ADMIN":
        out["visualizacoes"] = await db.chaves_visualizacoes.find({"kit_id": r["kit_id"], "em": {"$gte": r["retirada_em"]}}, {"_id": 0}).to_list(200)
    return out


@router.get("/chaves/retiradas/{rid}/selfie")
async def selfie(rid: str, user=Depends(require_any("chaves.retirar", "chaves.controle"))):
    r = await db.chaves_retiradas.find_one({"id": rid}, {"_id": 0})
    if not r or not r.get("selfie_id") or not await _pode_ver(r, user):
        raise HTTPException(404, "Selfie não encontrada")
    await audit(user, "chaves.selfie_visualizada", "chaves_retirada", rid, {})
    from lgpd_backup import registrar_acesso
    await registrar_acesso(user, "visualizou", "selfie", rid, "selfie de retirada de chaves")
    _, data, ct = await read_file(r["selfie_id"])
    return Response(content=data, media_type=ct, headers={"Cache-Control": "no-store"})


@router.post("/chaves/retiradas/{rid}/mensagens/{mid}/abrir")
async def abrir_msg(rid: str, mid: str, user=Depends(require_any("chaves.retirar", "chaves.controle"))):
    """Devolve o link wa.me da mensagem pronta e registra quem disparou (envio manual)."""
    r = await db.chaves_retiradas.find_one({"id": rid}, {"_id": 0})
    if not r or not await _pode_ver(r, user):
        raise HTTPException(404, "Retirada não encontrada")
    m = next((x for x in r.get("mensagens") or [] if x["id"] == mid), None)
    if not m:
        raise HTTPException(404, "Mensagem não encontrada")
    if m["tipo"] == "senhas" and not (await responsavel(user) or user["id"] == r["registrado_por_id"]):
        raise HTTPException(403, "Somente o responsável pelo controle envia as senhas")
    texto = decifrar(m["texto_cifrado"]) if m["tipo"] == "senhas" else m["texto"]
    await db.chaves_retiradas.update_one({"id": rid, "mensagens.id": mid}, {"$set": {"mensagens.$.enviada_em": iso(), "mensagens.$.enviada_por": user["name"]}})
    if m["tipo"] == "senhas":
        await audit(user, "chaves.senhas_enviadas", "chaves_retirada", rid, {"para": r["telefone_e164"]})
    return {"url": wa_link(r["telefone_e164"], texto)}


@router.post("/chaves/retiradas/{rid}/cobrar")
async def cobrar_agora(rid: str, user=Depends(require("chaves.controle"))):
    await _so_resp(user)
    r = await db.chaves_retiradas.find_one({"id": rid}, {"_id": 0})
    if not r or r["situacao"] not in ABERTAS + ["devolvida_pendencia"]:
        raise HTTPException(400, "Retirada sem devolução pendente")
    m = await enviar(r, "cobranca", _pend_extra(r), por=user["name"])
    await db.chaves_retiradas.update_one({"id": rid}, {"$push": {"cobrancas": {"em": iso(), "por": user["name"], "manual": True}}})
    return m


def _pend_extra(r):
    if r["situacao"] != "devolvida_pendencia":
        return None
    return {"[itens]": _itens_txt(r["pendencias"])}


class DevolverIn(BaseModel):
    chaves: int
    tags: int = 0
    controles: int = 0
    foto_id: Optional[str] = None
    observacao: str = ""


@router.post("/chaves/retiradas/{rid}/devolver")
async def devolver(rid: str, body: DevolverIn, user=Depends(require("chaves.controle"))):
    await _so_resp(user)
    r = await db.chaves_retiradas.find_one({"id": rid}, {"_id": 0})
    if not r or r["situacao"] not in ABERTAS + ["devolvida_pendencia"]:
        raise HTTPException(400, "Retirada sem devolução pendente")
    base = r["pendencias"] if r["situacao"] == "devolvida_pendencia" else r["itens"]
    rec = {"chaves": max(0, body.chaves), "tags": max(0, body.tags), "controles": max(0, body.controles)}
    falta = {k: max(0, int(base.get(k) or 0) - rec[k]) for k in ("chaves", "tags", "controles")}
    agora = datetime.fromisoformat(iso())
    atraso = max(0, int((agora - datetime.fromisoformat(r["prazo"])).total_seconds() // 60))
    dev = {"em": iso(), "por": user["name"], "por_id": user["id"], "itens": rec, "foto_id": body.foto_id, "observacao": body.observacao.strip()[:1000], "atraso_min": atraso}
    sit = "devolvida_pendencia" if any(falta.values()) else "devolvida"
    await db.chaves_retiradas.update_one({"id": rid}, {"$set": {"situacao": sit, "pendencias": falta if sit != "devolvida" else None, "devolucao": dev},
                                                       "$push": {"devolucoes": dev}})
    r = {**r, "situacao": sit}
    await enviar(r, "devolucao", {"[itens]": _itens_txt(rec)}, por=user["name"])
    await audit(user, "chaves.devolucao", "chaves_retirada", rid, {"situacao": sit, "falta": falta, "atraso_min": atraso})
    k = await db.chaves_kits.find_one({"id": r["kit_id"]}, {"_id": 0, "tem_senhas": 1})
    return {"situacao": sit, "situacao_rotulo": SIT[sit], "pendencias": falta if sit != "devolvida" else None, "atraso_min": atraso,
            "alerta_senhas": "Considere trocar as senhas temporárias do imóvel" if (k or {}).get("tem_senhas") else None}


@router.get("/chaves/painel")
async def painel(user=Depends(require_any("chaves.retirar", "chaves.controle"))):
    ks = await db.chaves_kits.find({}, {"_id": 0, "id": 1}).to_list(5000)
    tot = {"disponiveis": 0, "retirados": 0, "aguardando": 0, "atrasados": 0, "pendencia": 0}
    abertas = await listar(abertas=True, situacao="", q="", de="", ate="", user=user)
    for r in abertas:
        tot["aguardando" if r["situacao"] == "aguardando" else "atrasados" if r["situacao"] == "atrasada" else "pendencia" if r["situacao"] == "devolvida_pendencia" else "retirados"] += 1
    ocup = {r["kit_id"] async for r in db.chaves_retiradas.find({"situacao": {"$in": ABERTAS}}, {"_id": 0, "kit_id": 1})}
    tot["disponiveis"] = len([k for k in ks if k["id"] not in ocup])
    return {"totais": tot, "abertas": abertas, "agora": iso()}


@router.get("/chaves/imovel/{iid}")
async def por_imovel(iid: str, user=Depends(require_any("chaves.retirar", "chaves.controle", "imoveis.ver"))):
    k = await db.chaves_kits.find_one({"imovel_id": iid}, {"_id": 0})
    if not k:
        return {"kit": None, "historico": []}
    sit = (await _situacao_kits([k["id"]])).get(k["id"], "disponivel")
    hs = [_ret_out(r) async for r in db.chaves_retiradas.find({"kit_id": k["id"]}, {"_id": 0}).sort("retirada_em", -1).limit(100)]
    return {"kit": _kit_out(k, sit), "historico": hs}


# ---------------- página pública de confirmação ----------------
@router.get("/public/chaves/{tok}")
async def pub_get(tok: str):
    r = await db.chaves_retiradas.find_one({"token": tok}, {"_id": 0})
    if not r:
        raise HTTPException(404, "Link inválido")
    return {"imovel": r["imovel_nome"], "retirante": r["retirante_nome"], "itens": _itens_txt(r["itens"]), "prazo": r["prazo"], "retirada_em": r["retirada_em"],
            "situacao": r["situacao"], "situacao_rotulo": SIT[r["situacao"]], "confirmada_em": r.get("confirmada_em"), "imobiliaria": await nome_marca()}


@router.get("/public/chaves/{tok}/selfie")
async def pub_selfie(tok: str):
    r = await db.chaves_retiradas.find_one({"token": tok}, {"_id": 0, "selfie_id": 1, "situacao": 1})
    if not r or not r.get("selfie_id") or r["situacao"] != "aguardando":
        raise HTTPException(404, "Selfie indisponível")
    _, data, ct = await read_file(r["selfie_id"])
    return Response(content=data, media_type=ct, headers={"Cache-Control": "no-store"})


@router.post("/public/chaves/{tok}/confirmar")
async def pub_confirmar(tok: str):
    r = await db.chaves_retiradas.find_one({"token": tok}, {"_id": 0})
    if not r:
        raise HTTPException(404, "Link inválido")
    if r["situacao"] != "aguardando":
        return {"situacao": r["situacao"], "situacao_rotulo": SIT[r["situacao"]], "confirmada_em": r.get("confirmada_em")}
    await db.chaves_retiradas.update_one({"id": r["id"], "situacao": "aguardando"}, {"$set": {"situacao": "confirmada", "confirmada_em": iso()}})
    if r["itens"].get("enviar_senhas"):
        k = await db.chaves_kits.find_one({"id": r["kit_id"]}, {"_id": 0})
        txt = "\n".join(f"{s['descricao']}: {decifrar(s['cifra'])}" for s in (k or {}).get("senhas") or [])
        if txt:
            await enviar(r, "senhas", {"[senhas]": txt}, por="Sistema")
    return {"situacao": "confirmada", "situacao_rotulo": SIT["confirmada"], "confirmada_em": iso()}


# ---------------- rotina: reenvio, lembrete, atraso, cobrança, escalonamento, LGPD ----------------
def _no_horario(c, agora):
    h = agora.astimezone(TZ).strftime("%H:%M")
    return c["horario_ini"] <= h < c["horario_fim"]


async def chaves_tick(agora=None):
    c = await cfg()
    agora = agora or datetime.fromisoformat(iso())
    hoje = agora.astimezone(TZ).date().isoformat()
    async for r in db.chaves_retiradas.find({"situacao": {"$in": ABERTAS + ["devolvida_pendencia"]}}, {"_id": 0}):
        try:
            if r["situacao"] == "aguardando" and not r.get("reenviada_em") and agora - datetime.fromisoformat(r["retirada_em"]) >= timedelta(minutes=c["confirmacao_min"]):
                await db.chaves_retiradas.update_one({"id": r["id"]}, {"$set": {"reenviada_em": agora.isoformat()}})
                await enviar(r, "confirmacao", por="Sistema (reenvio)")
                await notify("chaves.sem_confirmacao", "Chaves: retirada sem confirmação", f"{r['retirante_nome']} não confirmou a retirada das chaves de {r['imovel_nome']} em {c['confirmacao_min']} min. O link foi reenviado.",
                             None, extra_users=await _resp_ids(), link=f"/chaves?retirada={r['id']}", admins=False)
            prazo = datetime.fromisoformat(r["prazo"])
            if r["situacao"] in ("aguardando", "confirmada") and not r.get("lembrete_em") and prazo - timedelta(hours=c["lembrete_antes_h"]) <= agora < prazo and _no_horario(c, agora):
                await db.chaves_retiradas.update_one({"id": r["id"]}, {"$set": {"lembrete_em": agora.isoformat()}})
                await enviar(r, "lembrete", por="Sistema")
            if r["situacao"] in ("aguardando", "confirmada") and agora >= prazo:
                await db.chaves_retiradas.update_one({"id": r["id"]}, {"$set": {"situacao": "atrasada", "atrasada_em": agora.isoformat()}})
                r["situacao"] = "atrasada"
                await notify("chaves.atraso", "Chaves em atraso", f"{r['retirante_nome']} – {r['imovel_nome']} – {_itens_txt(r['itens'])}: prazo venceu em {_br(r['prazo'])}.",
                             None, extra_users=await _resp_ids(), link=f"/chaves?retirada={r['id']}", admins=False)
            if r["situacao"] in ("atrasada", "devolvida_pendencia") and _no_horario(c, agora):
                auto = [x for x in r.get("cobrancas") or [] if not x.get("manual")]
                do_dia = [x for x in auto if datetime.fromisoformat(x["em"]).astimezone(TZ).date().isoformat() == hoje]
                ult = max((datetime.fromisoformat(x["em"]) for x in auto), default=None)
                if len(do_dia) < c["cobrancas_max_dia"] and (ult is None or agora - ult >= timedelta(hours=c["cobranca_intervalo_h"])):
                    await enviar(r, "cobranca", _pend_extra(r), por="Sistema")
                    await db.chaves_retiradas.update_one({"id": r["id"]}, {"$push": {"cobrancas": {"em": agora.isoformat(), "por": "Sistema", "manual": False}}})
                    if len(auto) + 1 == c["escalonar_apos"]:
                        g = await manager_of(r["corretor_id"])
                        await notify("chaves.escalonamento", "Chaves sem devolução: escalonamento", f"{r['retirante_nome']} (corretor {r['corretor_nome']}) não devolveu as chaves de {r['imovel_nome']} após {len(auto) + 1} cobranças.",
                                     None, extra_users=[g["id"]] if g else None, link=f"/chaves?retirada={r['id']}", admins=not g)
                        await db.chaves_retiradas.update_one({"id": r["id"]}, {"$set": {"escalonada_em": agora.isoformat()}})
        except Exception as e:
            logger.error(f"chaves_tick {r.get('id')}: {e}")
    lim = (agora - timedelta(days=30 * c["selfie_meses"])).isoformat()
    async for r in db.chaves_retiradas.find({"situacao": "devolvida", "devolucao.em": {"$lt": lim}, "selfie_id": {"$ne": None}}, {"_id": 0, "id": 1, "selfie_id": 1}):
        await purge_file(r["selfie_id"], "lgpd_retencao")
        await db.chaves_retiradas.update_one({"id": r["id"]}, {"$set": {"selfie_id": None, "selfie_apagada_em": iso()}})

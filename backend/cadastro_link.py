"""LINK DE CADASTRO: campos marcáveis por envio, MODELOS da empresa, validade em horas e tratamento da base temporária (Cadastros recebidos)."""
import asyncio
import logging
from datetime import timedelta
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from core import db, iso, now, new_id, get_current_user, notify, audit, manager_of

router = APIRouter()
logger = logging.getLogger("central")
FIXOS = ("nome", "whatsapp")
CAMPOS = [("nome", "Nome completo"), ("whatsapp", "Telefone / WhatsApp"), ("doc_numero", "CPF"), ("rg", "RG/CNH (número, órgão e UF)"), ("data_nascimento", "Data de nascimento"),
          ("sexo", "Sexo"), ("nacionalidade", "Nacionalidade"), ("naturalidade", "Naturalidade"), ("estado_civil", "Estado civil"), ("conjuge", "Dados do cônjuge / 2º proponente"),
          ("profissao", "Profissão"), ("renda", "Renda mensal"), ("email", "E-mail"), ("recado1_numero", "Telefone de recado"), ("endereco", "Endereço"),
          ("doc_rg", "Documento: RG/CNH"), ("doc_cpf", "Documento: CPF"), ("doc_endereco", "Documento: comprovante de residência"), ("doc_renda", "Documento: comprovante de renda"),
          ("doc_casamento", "Documento: certidão de casamento")]
OBRIG_PADRAO = {"nome", "whatsapp", "doc_numero", "data_nascimento", "estado_civil"}
PADRAO = {k: ("obrigatorio" if k in OBRIG_PADRAO else "opcional") for k, _ in CAMPOS}
GESTORES = ("GERENTE", "GERENTE_ADM", "DIRETOR", "ADMIN")
DOCS = {"doc_rg": "Documento de identificação (RG/CNH)", "doc_cpf": "CPF", "doc_endereco": "Comprovante de endereço", "doc_renda": "Comprovante de renda", "doc_casamento": "Certidão de casamento"}
MSG_EXPIRADO = "Este link expirou. Solicite um novo link ao seu corretor."


def normalizar(campos):
    c = {k: v for k, v in (campos or {}).items() if k in PADRAO and v in ("obrigatorio", "opcional")}
    for k in FIXOS:
        c[k] = "obrigatorio"
    return c


async def campos_do_envio(campos, modelo_id, tipo, produto_id):
    if campos:
        return normalizar(campos), modelo_id
    m = await db.cadastro_modelos.find_one({"id": modelo_id}, {"_id": 0}) if modelo_id else None
    if not m and produto_id:
        m = await db.cadastro_modelos.find_one({"padrao_produtos": produto_id}, {"_id": 0})
    if not m:
        m = await db.cadastro_modelos.find_one({"padrao_tipos": tipo}, {"_id": 0})
    return normalizar(m["campos"] if m else PADRAO), (m or {}).get("id")


SUB = {"rg": ("rg", "orgao_expedidor", "doc_tipo", "rg_uf", "rg_emissao"), "naturalidade": ("naturalidade_cidade", "naturalidade_uf"), "recado1_numero": ("recado1_numero", "recado1_nome"),
       "estado_civil": ("estado_civil", "regime_casamento")}


def permitido(k, campos):
    """Só grava o que foi pedido no link (campos desmarcados são ignorados)."""
    return k in ("nome", "whatsapp") or k in campos or any(k in v and c in campos for c, v in SUB.items())


def faltando(dados, campos):
    rot = dict(CAMPOS)
    out = []
    for k, v in campos.items():
        if v != "obrigatorio" or k.startswith("doc_"):
            continue
        if k == "conjuge":
            if dados.get("estado_civil") in ("Casado(a)", "União estável") and not (dados.get("conjuge_nome") or (dados.get("conjuge") or {}).get("nome")):
                out.append(rot[k])
            continue
        if k == "estado_civil" and dados.get("estado_civil") in ("Casado(a)", "União estável") and not dados.get("regime_casamento"):
            out.append("Regime de bens")
        val = dados.get(k) if k not in ("naturalidade", "endereco") else (dados.get("naturalidade_cidade") if k == "naturalidade" else (dados.get("endereco") or {}).get("logradouro"))
        if not val:
            out.append(rot[k])
    return out


@router.get("/cadastro-link/campos")
async def catalogo(user=Depends(get_current_user)):
    return {"campos": [{"key": k, "label": l, "fixo": k in FIXOS} for k, l in CAMPOS], "padrao": PADRAO,
            "modelos": await db.cadastro_modelos.find({}, {"_id": 0}).sort("nome", 1).to_list(200)}


class ModeloIn(BaseModel):
    nome: str
    campos: dict
    padrao_tipos: list[str] = []
    padrao_produtos: list[str] = []


def _gestor(user):
    if user["role"] not in GESTORES:
        raise HTTPException(403, "Modelos da empresa: somente Gerente, Gerente Administrativo/Diretor e Administrador")


@router.post("/cadastro-link/modelos")
async def criar_modelo(body: ModeloIn, user=Depends(get_current_user)):
    _gestor(user)
    if not body.nome.strip():
        raise HTTPException(400, "Informe o nome do modelo")
    m = {"id": new_id(), "nome": body.nome.strip(), "campos": normalizar(body.campos), "padrao_tipos": body.padrao_tipos, "padrao_produtos": body.padrao_produtos, "criado_por": user["name"], "created_at": iso()}
    await _unico_padrao(m)
    await db.cadastro_modelos.insert_one(dict(m))
    m.pop("_id", None)
    return m


async def _unico_padrao(m):
    for t in m["padrao_tipos"]:
        await db.cadastro_modelos.update_many({"id": {"$ne": m["id"]}}, {"$pull": {"padrao_tipos": t}})
    for p in m["padrao_produtos"]:
        await db.cadastro_modelos.update_many({"id": {"$ne": m["id"]}}, {"$pull": {"padrao_produtos": p}})


@router.put("/cadastro-link/modelos/{mid}")
async def editar_modelo(mid: str, body: ModeloIn, user=Depends(get_current_user)):
    _gestor(user)
    m = {"id": mid, "nome": body.nome.strip(), "campos": normalizar(body.campos), "padrao_tipos": body.padrao_tipos, "padrao_produtos": body.padrao_produtos}
    await _unico_padrao(m)
    await db.cadastro_modelos.update_one({"id": mid}, {"$set": m})
    return m


@router.delete("/cadastro-link/modelos/{mid}")
async def excluir_modelo(mid: str, user=Depends(get_current_user)):
    _gestor(user)
    await db.cadastro_modelos.delete_one({"id": mid})
    return {"ok": True}


class DescartarIn(BaseModel):
    motivo: str = ""


async def apagar_temporario(a, motivo, por, status):
    """Apaga dados e arquivos da base temporária; no histórico fica só o resumo."""
    from core import purge_file
    for d in a.get("documentos") or []:
        if status == "descartado":
            try:
                await purge_file(d["id"], motivo)
            except Exception:  # noqa: BLE001
                pass
    await db.autocadastros.update_one({"id": a["id"]}, {"$set": {"status": status, "dados": None, "documentos": [], "prefill": {"nome": (a.get("prefill") or {}).get("nome")}, "tratado_em": iso(), "tratado_por": por},
                                                       "$push": {"historico": {"data": iso(), "descricao": f"{'Descartado' if status == 'descartado' else 'Apagado automaticamente'} – dados e arquivos apagados da base temporária" + (f" – motivo: {motivo}" if motivo else ""), "usuario": por}}})
    h = {"data": iso(), "descricao": f"Cadastro pelo link {status} em {iso()[:10]} por {por}" + (f" – motivo: {motivo}" if motivo else ""), "usuario": por}
    if a.get("lead_id"):
        await db.leads.update_one({"id": a["lead_id"]}, {"$push": {"historico": h}})
    if a.get("pessoa_id"):
        await db.people.update_one({"id": a["pessoa_id"]}, {"$push": {"historico": h}})


@router.post("/autocadastros/{aid}/descartar")
async def descartar(aid: str, body: DescartarIn, user=Depends(get_current_user)):
    from routes_rodada2 import _auto
    a = await _auto(aid, user)
    if a["status"] != "recebido":
        raise HTTPException(400, "Só cadastros recebidos podem ser descartados")
    if not body.motivo.strip():
        raise HTTPException(400, "Informe o motivo do descarte")
    await apagar_temporario(a, body.motivo.strip(), user["name"], "descartado")
    await audit(user, "autocadastro.descartado", "autocadastro", aid, {"motivo": body.motivo})
    return {"ok": True}


async def cfg_prazos():
    from routes_rodada2 import auto_cfg
    c = await auto_cfg()
    return int(c.get("validade_horas") or 48), int(c.get("prazo_base_dias") or 30)


async def tick():
    """6h antes de expirar sem retorno; recebidos sem tratamento: 2 dias (corretor), 5 dias (gerente), aviso prévio 7 dias antes e exclusão no prazo (padrão 30)."""
    _, dias = await cfg_prazos()
    agora = now()
    async for a in db.autocadastros.find({"status": {"$in": ["enviado", "devolvido"]}, "expires_at": {"$gt": iso(agora), "$lte": iso(agora + timedelta(hours=6))}, "aviso_6h": {"$exists": False}}, {"_id": 0}):
        nome = (a.get("prefill") or {}).get("nome")
        await notify("autocadastro.expirando", f"Link de cadastro de {nome} expira em menos de 6h", "O cliente ainda não enviou. Gere um novo link se precisar.", None, extra_users=[a["corretor_id"]], admins=False, link="/autocadastros")
        await db.autocadastros.update_one({"id": a["id"]}, {"$set": {"aviso_6h": iso()}})
    async for a in db.autocadastros.find({"status": "recebido"}, {"_id": 0}):
        idade = (agora - __import__("datetime").datetime.fromisoformat(a["recebido_em"])).days
        nome = (a.get("dados") or {}).get("nome") or (a.get("prefill") or {}).get("nome")
        link = f"/autocadastro/{a['id']}"
        ger = await manager_of(a["corretor_id"])
        marcas = a.get("avisos_tratamento") or []
        if idade >= dias:
            await apagar_temporario(a, f"sem tratamento há {dias} dias (proteção de dados)", "Sistema", "apagado_prazo")
            continue
        for k, lim, alvo, tit in (("2d", 2, [a["corretor_id"]], f"Cadastro de {nome} aguarda tratamento há 2 dias"), ("5d", 5, [ger["id"]] if ger else [], f"Cadastro de {nome} sem tratamento há 5 dias"),
                                  ("previo", dias - 7, [a["corretor_id"]] + ([ger["id"]] if ger else []), f"Cadastro de {nome} será apagado em 7 dias sem tratamento")):
            if idade >= lim and k not in marcas and alvo:
                await notify("autocadastro.tratamento", tit, "Converta em cliente ou descarte em Cadastros recebidos.", None, extra_users=alvo, admins=False, link=link)
                await db.autocadastros.update_one({"id": a["id"]}, {"$addToSet": {"avisos_tratamento": k}})


async def job():
    while True:
        await asyncio.sleep(900)
        try:
            await tick()
        except Exception as e:  # noqa: BLE001
            logger.exception(f"cadastro_link.job: {e}")

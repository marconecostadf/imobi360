"""Etapa 9 – NOVIDADES DA VERSÃO: texto simples por perfil, janela "O QUE MUDOU NESTA VERSÃO" uma vez por usuário, "Ver depois", histórico em Sobre."""
from typing import List

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from core import db, iso, new_id, require, get_current_user, audit, ROLES, ROLE_LABEL

router = APIRouter()
GEST = ["ADMIN", "GERENTE_ADM", "DIRETOR", "GERENTE"]
VENDAS = ["ADMIN", "GERENTE_ADM", "DIRETOR", "GERENTE", "SUPERVISOR", "CORRETOR"]
TODOS = [r for r in ROLES]

# novidades das Etapas 1 a 9 (entram na próxima versão publicada)
ETAPAS = [
    ("Verificação automática antes de publicar", "Antes de cada versão nova, o sistema roda sozinho 136 testes. Se algum falhar, a publicação é bloqueada.", ["ADMIN"]),
    ("Dados de teste separados", "Registros de teste ficam marcados como TESTE e não aparecem nem avisam usuários reais. Veja em Dados de teste.", ["ADMIN"]),
    ("Enviar link do autocadastro", "Na tela Autocadastros, toque em \"Enviar link do autocadastro\": a mensagem já vem pronta. Acompanhe se o link foi enviado, aberto e preenchido.", VENDAS + ["SDR"]),
    ("Ficha de avaliação do imóvel", "Na avaliação, preencha a ficha do imóvel com fotos da fachada e dos cômodos. Funciona sem internet e envia quando a conexão volta. Gera PDF com o logo da imobiliária.", VENDAS),
    ("Preço a estudar", "Se o preço do imóvel precisar ser estudado, abre-se um ticket. O gestor decide: virar captação ou descartar. Você acompanha pelas pendências.", VENDAS),
    ("Imóveis de terceiros", "Cada imóvel tem código. Autorização de venda com PDF, exclusividade com contagem de dias, imóvel de parceiro e publicar no site. Ao liberar um imóvel, todos são avisados. Use \"Tenho cliente\" para avisar o captador.", VENDAS),
    ("Central de notificações", "As notificações agora são Urgentes, Normais ou Informativas. Em Meu perfil → Notificações escolha quais recebe por push. As urgentes sempre chegam.", TODOS),
    ("Resumo diário da equipe", "Todo dia às 8h chega um resumo da sua equipe: leads sem contato, follow-ups vencidos, agenda, plantões, tickets, exclusividades e mais. Toque para abrir os detalhes.", ["GERENTE", "GERENTE_ADM", "DIRETOR"]),
    ("Proteção de dados (LGPD)", "Ao cadastrar um cliente, marque o aceite LGPD (obrigatório). Nas listas, o CPF aparece mascarado; ao abrir o cadastro, o acesso fica registrado.", VENDAS + ["SDR"]),
    ("LGPD e backup (Administrador)", "Novas telas: LGPD – acessos a dados (filtros e CSV, exportar/excluir dados do titular) e Backup (diário automático, \"Fazer backup agora\", teste de restauração).", ["ADMIN"]),
    ("Novidades da versão", "A cada atualização, aparece uma vez a janela \"O que mudou\" só com o que vale para o seu perfil. O histórico fica em Sobre.", TODOS),
]


def _mk(t, x, p):
    return {"id": new_id(), "titulo": t, "texto": x, "perfis": p}


async def seed():
    """Guarda as novidades das etapas para a PRÓXIMA versão publicada (não mexe em versão já publicada)."""
    await db.settings.update_one({"id": "novidades_proxima"}, {"$setOnInsert": {"id": "novidades_proxima", "itens": [_mk(*e) for e in ETAPAS], "origem": "Etapas 1 a 9", "created_at": iso()}}, upsert=True)


async def anexar_ao_publicar(vid):
    """Chamado ao publicar: se a versão não tem novidades, recebe as pendentes (uma única vez)."""
    v = await db.app_versoes.find_one({"id": vid}, {"_id": 0, "novidades": 1})
    p = await db.settings.find_one({"id": "novidades_proxima", "usada_em": {"$exists": False}}, {"_id": 0})
    if v is not None and not v.get("novidades") and p and p.get("itens"):
        await db.app_versoes.update_one({"id": vid}, {"$set": {"novidades": p["itens"]}})
        await db.settings.update_one({"id": "novidades_proxima"}, {"$set": {"usada_em": vid, "usada_quando": iso()}})


def _visiveis(user):
    q = {"status": "publicada"}
    if not user.get("teste"):
        q["versao_teste"] = {"$ne": True}  # versão de TESTE só para usuários TESTE
    return q


def _do_perfil(v, role):
    return [n for n in v.get("novidades") or [] if role in (n.get("perfis") or [])]


def _vk(n):
    try:
        return tuple(int(x) for x in n.split("."))
    except ValueError:
        return (0,)


@router.get("/novidades/pendente")
async def pendente(user=Depends(get_current_user)):
    vs = await db.app_versoes.find(_visiveis(user), {"_id": 0, "id": 1, "numero": 1, "novidades": 1, "publicada_em": 1}).to_list(200)
    if not vs:
        return {}
    v = max(vs, key=lambda x: _vk(x["numero"]))
    itens = _do_perfil(v, user["role"])
    if not itens or await db.novidades_vistas.find_one({"user_id": user["id"], "versao_id": v["id"], "status": "entendi"}, {"_id": 1}):
        return {}
    return {"versao_id": v["id"], "numero": v["numero"], "itens": itens}


class LidoIn(BaseModel):
    acao: str  # entendi | ver_depois


@router.post("/novidades/{vid}/lido")
async def lido(vid: str, body: LidoIn, user=Depends(get_current_user)):
    if body.acao not in ("entendi", "ver_depois"):
        raise HTTPException(400, "Ação inválida")
    if body.acao == "entendi":
        await db.novidades_vistas.update_one({"user_id": user["id"], "versao_id": vid}, {"$set": {"status": "entendi", "em": iso()}, "$setOnInsert": {"id": new_id()}}, upsert=True)
    else:  # volta no próximo acesso
        await db.novidades_vistas.update_one({"user_id": user["id"], "versao_id": vid, "status": {"$ne": "entendi"}}, {"$set": {"status": "ver_depois", "em": iso()}, "$inc": {"adiamentos": 1}, "$setOnInsert": {"id": new_id()}}, upsert=True)
    return {"ok": True}


@router.get("/novidades/historico")
async def historico(user=Depends(get_current_user)):
    vs = await db.app_versoes.find(_visiveis(user), {"_id": 0, "id": 1, "numero": 1, "novidades": 1, "publicada_em": 1, "notas": 1}).to_list(200)
    vs.sort(key=lambda x: _vk(x["numero"]), reverse=True)
    adm = user["role"] == "ADMIN"
    out = []
    for v in vs:
        it = v.get("novidades") or [] if adm else _do_perfil(v, user["role"])
        out.append({"numero": v["numero"], "publicada_em": v.get("publicada_em"), "notas": v.get("notas"),
                    "itens": [{**n, "perfis_label": [ROLE_LABEL.get(p, p) for p in n.get("perfis") or []]} if adm else {k: n[k] for k in ("id", "titulo", "texto")} for n in it]})
    return out


class NovIn(BaseModel):
    titulo: str
    texto: str
    perfis: List[str]


class NovListIn(BaseModel):
    itens: List[NovIn]


def _valida(itens):
    for n in itens:
        if not n.titulo.strip() or not n.texto.strip():
            raise HTTPException(400, "Cada novidade precisa de título e texto")
        if not n.perfis or any(p not in ROLES for p in n.perfis):
            raise HTTPException(400, f"Perfis inválidos em \"{n.titulo}\"")


@router.put("/app-versoes/{vid}/novidades")
async def editar(vid: str, body: NovListIn, user=Depends(require("versoes.gerenciar"))):
    if user["role"] != "ADMIN":
        raise HTTPException(403, "Somente o Administrador edita as novidades")
    if not await db.app_versoes.find_one({"id": vid}, {"_id": 1}):
        raise HTTPException(404, "Versão não encontrada")
    _valida(body.itens)
    await db.app_versoes.update_one({"id": vid}, {"$set": {"novidades": [{"id": new_id(), **n.model_dump()} for n in body.itens], "novidades_editadas_em": iso(), "novidades_editadas_por": user["name"]}})
    await audit(user, "versao.novidades", "app_versao", vid, {"n": len(body.itens)})
    return {"ok": True}


@router.get("/novidades/proxima")
async def proxima(user=Depends(require("versoes.gerenciar"))):
    return await db.settings.find_one({"id": "novidades_proxima"}, {"_id": 0}) or {}


@router.put("/novidades/proxima")
async def editar_proxima(body: NovListIn, user=Depends(require("versoes.gerenciar"))):
    if user["role"] != "ADMIN":
        raise HTTPException(403, "Somente o Administrador edita as novidades")
    _valida(body.itens)
    await db.settings.update_one({"id": "novidades_proxima"}, {"$set": {"itens": [{"id": new_id(), **n.model_dump()} for n in body.itens]}, "$unset": {"usada_em": ""}}, upsert=True)
    return {"ok": True}


@router.get("/novidades/perfis")
async def perfis(user=Depends(get_current_user)):
    return [{"value": r, "label": ROLE_LABEL.get(r, r)} for r in ROLES]

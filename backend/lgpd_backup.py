"""Etapa 8 – LGPD (aceite com data/hora/IP, registro de acesso a dados sensíveis, CPF mascarado, exportar/excluir titular) e BACKUP
(diário do banco + cópia dos arquivos no Object Storage do Emergent em área separada, retenção, restauração de teste em banco separado)."""
import asyncio
import csv
import gzip
import hashlib
import io
import os
from datetime import datetime, timedelta
from typing import Optional
from zoneinfo import ZoneInfo

from bson import json_util
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel

from core import db, iso, now, new_id, require, get_current_user, notify, audit, _ip, _put, _get, STORAGE_PREFIX, client

router = APIRouter()
TZ = ZoneInfo("America/Sao_Paulo")
TEXTO0 = "Autorizo o uso dos meus dados para fins de cadastro, negociação e contrato com a [nome da imobiliária], conforme a LGPD."
BK_PREFIX = f"{STORAGE_PREFIX}-backups"
BK0 = {"hora": "03:00", "retencao_dias": 30, "ativo": True}


def admin(user):
    if user["role"] != "ADMIN":
        raise HTTPException(403, "Somente o Administrador")


def admin_ou_diretor(user):
    """Parâmetros (texto do aceite, horário/retenção do backup): Administrador, Gerente Adm. e Diretor."""
    if user["role"] not in ("ADMIN", "GERENTE_ADM", "DIRETOR"):
        raise HTTPException(403, "Somente Administrador, Gerente Administrativo ou Diretor")


# ---------- LGPD: texto e aceite ----------
async def texto_aceite():
    s = await db.settings.find_one({"id": "lgpd"}, {"_id": 0}) or {}
    c = await db.settings.find_one({"id": "company"}, {"_id": 0}) or {}
    nome = c.get("nome_fantasia") or c.get("razao_social") or "imobiliária"
    return (s.get("texto_aceite") or TEXTO0).replace("[nome da imobiliária]", nome), s.get("texto_aceite") or TEXTO0


def aceite(request, texto, por=None):
    return {"em": iso(), "ip": _ip(request), "texto": texto, **({"registrado_por": por} if por else {})}


class TextoIn(BaseModel):
    texto_aceite: str


@router.get("/lgpd/texto")
async def ver_texto(user=Depends(get_current_user)):
    t, cru = await texto_aceite()
    return {"texto": t, "modelo": cru}


@router.put("/lgpd/texto")
async def salvar_texto(body: TextoIn, user=Depends(get_current_user)):
    admin_ou_diretor(user)
    if len(body.texto_aceite.strip()) < 20:
        raise HTTPException(400, "Texto do aceite muito curto")
    await db.settings.update_one({"id": "lgpd"}, {"$set": {"texto_aceite": body.texto_aceite.strip()}}, upsert=True)
    await audit(user, "lgpd.texto_alterado", "settings", "lgpd", {})
    return {"ok": True}


# ---------- registro de acesso a dados sensíveis ----------
async def registrar_acesso(user, acao, registro_tipo, registro_id, dado, request=None):
    await db.acessos_sensiveis.insert_one({"id": new_id(), "user_id": user["id"], "user_nome": user.get("name"), "role": user.get("role"), "acao": acao,
                                           "registro_tipo": registro_tipo, "registro_id": registro_id, "dado": dado, "ip": _ip(request), "em": iso()})


def _filtro(usuario, acao, registro_id, de, ate):
    f = {}
    if usuario:
        f["user_id"] = usuario
    if acao:
        f["acao"] = acao
    if registro_id:
        f["registro_id"] = registro_id
    if de or ate:
        f["em"] = {**({"$gte": de} if de else {}), **({"$lt": (datetime.fromisoformat(ate) + timedelta(days=1)).date().isoformat()} if ate else {})}
    return f


@router.get("/lgpd/acessos")
async def acessos(usuario: str = "", acao: str = "", registro_id: str = "", de: str = "", ate: str = "", user=Depends(get_current_user)):
    admin(user)
    f = _filtro(usuario, acao, registro_id, de, ate)
    return {"items": await db.acessos_sensiveis.find(f, {"_id": 0}).sort("em", -1).to_list(1000), "total": await db.acessos_sensiveis.count_documents(f)}


@router.get("/lgpd/acessos.csv")
async def acessos_csv(usuario: str = "", acao: str = "", registro_id: str = "", de: str = "", ate: str = "", user=Depends(get_current_user)):
    admin(user)
    buf = io.StringIO()
    w = csv.writer(buf, delimiter=";")
    w.writerow(["Data/hora", "Usuário", "Perfil", "Ação", "Registro", "ID do registro", "Dado", "IP"])
    async for a in db.acessos_sensiveis.find(_filtro(usuario, acao, registro_id, de, ate), {"_id": 0}).sort("em", -1):
        w.writerow([datetime.fromisoformat(a["em"]).astimezone(TZ).strftime("%d/%m/%Y %H:%M:%S"), a.get("user_nome"), a.get("role"), a["acao"], a["registro_tipo"], a["registro_id"], a["dado"], a.get("ip")])
    return Response(content="\ufeff" + buf.getvalue(), media_type="text/csv; charset=utf-8", headers={"Content-Disposition": 'attachment; filename="acessos-dados-sensiveis.csv"'})


# ---------- titular: exportar / excluir ----------
VINCULOS = (("propostas", "cliente_id"), ("contratos", "cliente_id"), ("vendas", "cliente_id"), ("reservas", "cliente_id"))


async def _vinculos(pid):
    out = []
    for col, campo in VINCULOS:
        n = await db[col].count_documents({"$or": [{campo: pid}, {"proponentes.pessoa_id": pid}]})
        if n:
            out.append(f"{n} {col}")
    n = await db.imoveis.count_documents({"proprietarios.pessoa_id": pid})
    if n:
        out.append(f"{n} imóvel(is) como proprietário")
    return out


@router.get("/lgpd/titular/{pid}/exportar")
async def exportar(pid: str, request: Request, user=Depends(get_current_user)):
    admin(user)
    p = await db.people.find_one({"id": pid}, {"_id": 0})
    if not p:
        raise HTTPException(404, "Titular não encontrado")
    out = {"gerado_em": iso(), "titular": p,
           "autocadastros": await db.autocadastros.find({"$or": [{"pessoa_id": pid}, {"dados.doc_numero": p.get("doc_numero")}]}, {"_id": 0, "token": 0}).to_list(50) if p.get("doc_numero") else [],
           "arquivos": await db.files.find({"folder": f"pessoas/{pid}", "is_deleted": False}, {"_id": 0, "id": 1, "filename": 1, "created_at": 1}).to_list(200),
           "vinculos": await _vinculos(pid), "acessos_registrados": await db.acessos_sensiveis.find({"registro_id": pid}, {"_id": 0}).to_list(1000)}
    await registrar_acesso(user, "exportou", "pessoa", pid, "dados completos do titular (pedido LGPD)", request)
    return Response(content=json_util.dumps(out, ensure_ascii=False, indent=1), media_type="application/json",
                    headers={"Content-Disposition": f'attachment; filename="titular-{pid}.json"'})


class ExcluirIn(BaseModel):
    motivo: str
    confirmar: bool = False


@router.post("/lgpd/titular/{pid}/excluir")
async def excluir(pid: str, body: ExcluirIn, request: Request, user=Depends(get_current_user)):
    admin(user)
    p = await db.people.find_one({"id": pid}, {"_id": 0})
    if not p:
        raise HTTPException(404, "Titular não encontrado")
    if len(body.motivo.strip()) < 5:
        raise HTTPException(400, "Informe o motivo do pedido")
    v = await _vinculos(pid)
    if v:  # obrigações legais/contratuais: mantém os dados
        await db.lgpd_pedidos.insert_one({"id": new_id(), "pessoa_id": pid, "tipo": "exclusao", "status": "negado_obrigacao_legal", "vinculos": v, "motivo": body.motivo, "por": user["name"], "em": iso()})
        raise HTTPException(409, f"Exclusão não permitida: o titular tem {', '.join(v)} (obrigação contratual/legal). O pedido foi registrado.")
    if not body.confirmar:
        return {"pode_excluir": True, "nome": p.get("nome")}
    from core import purge_file
    for f in await db.files.find({"folder": f"pessoas/{pid}", "is_deleted": False}, {"_id": 0, "id": 1, "storage_path": 1}).to_list(500):
        await purge_file(f["id"], "lgpd")
        for c in await _banco().backup_arquivos.find({"storage_path": f["storage_path"]}, {"_id": 0, "copia": 1}).to_list(5):
            await asyncio.to_thread(_put, c["copia"], b"", "application/octet-stream")  # apaga também a cópia do backup
        await _banco().backup_arquivos.update_many({"storage_path": f["storage_path"]}, {"$set": {"apagado_lgpd_em": iso(), "sha": hashlib.sha256(b"").hexdigest(), "tamanho": 0}})
    anon = {k: None for k in ("doc_numero", "rg", "email", "whatsapp", "telefone", "telefone_fixo", "recado1_numero", "recado2_numero", "data_nascimento", "endereco",
                              "conjuge", "bancario", "pix", "profissao", "renda", "nome_mae", "nome_pai")}
    await db.people.update_one({"id": pid}, {"$set": {**anon, "nome": "TITULAR EXCLUÍDO (LGPD)", "documentos": [], "historico": [], "lgpd_excluido_em": iso(), "ativo": False}})
    await db.lgpd_pedidos.insert_one({"id": new_id(), "pessoa_id": pid, "tipo": "exclusao", "status": "excluido", "motivo": body.motivo, "por": user["name"], "em": iso()})
    await registrar_acesso(user, "excluiu", "pessoa", pid, "dados pessoais anonimizados e documentos apagados (pedido LGPD)", request)
    return {"ok": True}


@router.get("/lgpd/pedidos")
async def pedidos(user=Depends(get_current_user)):
    admin(user)
    return await db.lgpd_pedidos.find({}, {"_id": 0}).sort("em", -1).to_list(500)


# ---------- BACKUP ----------
async def bk_cfg():
    return {**BK0, **(await db.bruto.settings.find_one({"id": "backup_cfg"}, {"_id": 0}) or {})}


def _banco():
    return client[os.environ["DB_NAME"]]


async def _dump():
    """Todas as coleções em JSON estendido (preserva tipos), compactado."""
    b, buf, contagem = _banco(), io.BytesIO(), {}
    with gzip.GzipFile(fileobj=buf, mode="wb") as gz:
        for col in sorted(await b.list_collection_names()):
            if col.startswith("system."):
                continue
            n = 0
            async for d in b[col].find({}):
                gz.write((json_util.dumps({"c": col, "d": d}) + "\n").encode())
                n += 1
            contagem[col] = n
    return buf.getvalue(), contagem


async def _copiar_arquivos():
    """Cópia incremental de cada arquivo (fotos, documentos, PDFs) para a área de backup."""
    b = _banco()
    novos, falhas = 0, []
    async for f in b.files.find({"is_deleted": False, "backup_copiado": {"$ne": True}}, {"_id": 0, "id": 1, "storage_path": 1, "content_type": 1}):
        if await b.backup_arquivos.find_one({"storage_path": f["storage_path"]}, {"_id": 1}):
            await b.files.update_one({"id": f["id"]}, {"$set": {"backup_copiado": True}})
            continue
        try:
            data, ct = await asyncio.to_thread(_get, f["storage_path"])
            res = await asyncio.to_thread(_put, f"{BK_PREFIX}/files/{f['storage_path']}", data, f.get("content_type") or ct)
            await b.backup_arquivos.insert_one({"storage_path": f["storage_path"], "copia": res["path"], "file_id": f["id"], "sha": hashlib.sha256(data).hexdigest(), "tamanho": len(data), "em": iso()})
            await b.files.update_one({"id": f["id"]}, {"$set": {"backup_copiado": True}})
            novos += 1
        except Exception as e:  # noqa: BLE001
            falhas.append(f"{f['id']}: {type(e).__name__}")
    return novos, falhas, await b.backup_arquivos.count_documents({})


async def fazer_backup(origem="automatico", por=None, _falhar=False):
    b = _banco()
    rec = {"id": new_id(), "em": iso(), "origem": origem, "por": por, "status": "executando"}
    await b.backups.insert_one(dict(rec))
    t0 = now()
    try:
        if _falhar:
            raise RuntimeError("falha simulada (teste)")
        data, contagem = await _dump()
        path = f"{BK_PREFIX}/db/{os.environ['DB_NAME']}/{now().astimezone(TZ).strftime('%Y-%m-%d_%H%M%S')}.jsonl.gz"
        res = await asyncio.to_thread(_put, path, data, "application/gzip")
        novos, falhas, total = await _copiar_arquivos()
        upd = {"status": "sucesso" if not falhas else "sucesso_parcial", "caminho": res["path"], "tamanho": len(data), "sha": hashlib.sha256(data).hexdigest(), "colecoes": contagem,
               "documentos": sum(contagem.values()), "arquivos_novos": novos, "arquivos_total": total, "arquivos_falhas": falhas[:20], "duracao_s": round((now() - t0).total_seconds(), 1)}
        await b.backups.update_one({"id": rec["id"]}, {"$set": upd})
        await _retencao()
        if falhas:
            await _avisar_falha(f"{len(falhas)} arquivo(s) não copiados no backup")
        return {**rec, **upd}
    except Exception as e:  # noqa: BLE001
        await b.backups.update_one({"id": rec["id"]}, {"$set": {"status": "falha", "erro": f"{type(e).__name__}: {str(e)[:200]}", "duracao_s": round((now() - t0).total_seconds(), 1)}})
        await _avisar_falha(f"{type(e).__name__}: {str(e)[:120]}")
        return {**rec, "status": "falha", "erro": str(e)}


async def _avisar_falha(msg):
    import tenant
    ids = [u["id"] for u in await db.users.find({"role": "ADMIN", "active": True, **({"teste": True} if tenant.modo_teste.get() else {})}, {"_id": 0, "id": 1}).to_list(20)]
    await notify("backup.falhou", "FALHA NO BACKUP", f"O backup não foi concluído: {msg}", extra_users=ids, admins=False, link="/backup", critico=True, chave=f"backup|{iso()[:16]}")


async def _retencao():
    """Guarda os últimos N dias; o Object Storage não tem exclusão, então o conteúdo antigo é zerado."""
    b, c = _banco(), await bk_cfg()
    lim = iso(now() - timedelta(days=int(c["retencao_dias"])))
    for r in await b.backups.find({"em": {"$lt": lim}, "caminho": {"$exists": True}, "expirado": {"$ne": True}}, {"_id": 0, "id": 1, "caminho": 1}).to_list(500):
        await asyncio.to_thread(_put, r["caminho"], b"", "application/octet-stream")
        await b.backups.update_one({"id": r["id"]}, {"$set": {"expirado": True, "expirado_em": iso()}})


async def restaurar_teste(origem="automatico", por=None):
    """Restaura o último backup num BANCO SEPARADO (<DB>_restauracao_teste), confere contagens e arquivos, e apaga o banco de teste."""
    b = _banco()
    ult = await b.backups.find_one({"status": {"$in": ["sucesso", "sucesso_parcial"]}, "expirado": {"$ne": True}}, {"_id": 0}, sort=[("em", -1)])
    if not ult:
        raise HTTPException(400, "Nenhum backup disponível para restaurar")
    alvo_nome = os.environ["DB_NAME"] + "_restauracao_teste"
    alvo = client[alvo_nome]
    rep = {"id": new_id(), "em": iso(), "origem": origem, "por": por, "backup_id": ult["id"], "backup_em": ult["em"], "banco": alvo_nome}
    try:
        await client.drop_database(alvo_nome)
        data, _ = await asyncio.to_thread(_get, ult["caminho"])
        if hashlib.sha256(data).hexdigest() != ult["sha"]:
            raise RuntimeError("arquivo do backup corrompido (sha diferente)")
        lote = {}
        for ln in gzip.decompress(data).splitlines():
            x = json_util.loads(ln)
            lote.setdefault(x["c"], []).append(x["d"])
        for col, docs in lote.items():
            for i in range(0, len(docs), 1000):
                await alvo[col].insert_many(docs[i:i + 1000])
        cont = {c: await alvo[c].count_documents({}) for c in ult["colecoes"]}
        dif = {c: (ult["colecoes"][c], cont.get(c)) for c in ult["colecoes"] if cont.get(c) != ult["colecoes"][c]}
        amostra = await alvo.backup_arquivos.find({}, {"_id": 0}).sort("em", -1).to_list(5)
        fotos = []
        for a in amostra:
            d, _ = await asyncio.to_thread(_get, a["copia"])
            fotos.append({"arquivo": a["file_id"], "ok": hashlib.sha256(d).hexdigest() == a["sha"], "tamanho": len(d)})
        rep.update(status="sucesso" if not dif and all(f["ok"] for f in fotos) else "falha", colecoes=len(cont), documentos=sum(cont.values()), divergencias=dif, arquivos_conferidos=fotos,
                   amostra_dados={"pessoas": cont.get("people", 0), "leads": cont.get("leads", 0), "imoveis": cont.get("imoveis", 0), "usuarios": cont.get("users", 0)})
    except HTTPException:
        raise
    except Exception as e:  # noqa: BLE001
        rep.update(status="falha", erro=f"{type(e).__name__}: {str(e)[:200]}")
    finally:
        await client.drop_database(alvo_nome)
    await b.backup_restauracoes.insert_one(dict(rep))
    if rep["status"] != "sucesso":
        await _avisar_falha(f"teste de restauração falhou ({rep.get('erro') or 'divergências'})")
    rep.pop("_id", None)
    return rep


async def backup_tick(agora=None):
    agora = (agora or now()).astimezone(TZ)
    c = await bk_cfg()
    if not c["ativo"] or agora.strftime("%H:%M") < c["hora"]:
        return None
    b = _banco()
    presos = (await b.backups.update_many({"status": "executando", "em": {"$lt": iso(now() - timedelta(minutes=30))}}, {"$set": {"status": "falha", "erro": "interrompido (servidor reiniciado durante o backup)"}})).modified_count
    if presos:
        await _avisar_falha(f"{presos} backup(s) interrompido(s) (servidor reiniciado durante o backup)")
    ini = datetime(agora.year, agora.month, agora.day, tzinfo=TZ)
    hoje = {"origem": "automatico", "em": {"$gte": iso(ini)}}
    if await b.backups.find_one({**hoje, "status": {"$in": ["sucesso", "sucesso_parcial", "executando"]}}, {"_id": 0, "id": 1}):
        return None
    if await b.backups.count_documents({**hoje, "status": "falha"}) >= 3:  # tenta de novo no mesmo dia, até 3 vezes
        return None
    ult_f = await b.backups.find_one({**hoje, "status": "falha"}, {"_id": 0, "em": 1}, sort=[("em", -1)])
    if ult_f and ult_f["em"] > iso(now() - timedelta(minutes=30)):
        return None
    r = await fazer_backup("automatico")
    ult = await b.backup_restauracoes.find_one({}, {"_id": 0, "em": 1}, sort=[("em", -1)])
    if r["status"] != "falha" and (not ult or ult["em"] < iso(now() - timedelta(days=30))):
        await restaurar_teste("automatico_mensal")
    return r


@router.get("/backup/config")
async def ver_cfg(user=Depends(get_current_user)):
    admin_ou_diretor(user)
    return await bk_cfg()


@router.get("/backup")
async def listar(user=Depends(get_current_user)):
    admin(user)
    b = _banco()
    return {"backups": await b.backups.find({}, {"_id": 0, "colecoes": 0}).sort("em", -1).to_list(60), "restauracoes": await b.backup_restauracoes.find({}, {"_id": 0}).sort("em", -1).to_list(24),
            "config": await bk_cfg(), "local": f"Object Storage do Emergent – área separada \"{BK_PREFIX}/\" (banco em db/, arquivos em files/)"}


@router.post("/backup/agora")
async def agora(user=Depends(get_current_user)):
    admin(user)
    if await _banco().backups.find_one({"status": "executando", "em": {"$gte": iso(now() - timedelta(minutes=10))}}):
        raise HTTPException(409, "Já existe um backup em andamento")
    return await fazer_backup("manual", user["name"])


@router.post("/backup/restaurar-teste")
async def restaurar(user=Depends(get_current_user)):
    admin(user)
    return await restaurar_teste("manual", user["name"])


class BkCfgIn(BaseModel):
    hora: str
    retencao_dias: int
    ativo: bool = True


@router.put("/backup/config")
async def salvar_cfg(body: BkCfgIn, user=Depends(get_current_user)):
    admin_ou_diretor(user)
    import re
    if not re.match(r"^([01]\d|2[0-3]):[0-5]\d$", body.hora) or not (1 <= body.retencao_dias <= 365):
        raise HTTPException(400, "Horário (HH:MM) ou retenção (1 a 365 dias) inválidos")
    await db.bruto.settings.update_one({"id": "backup_cfg"}, {"$set": body.model_dump()}, upsert=True)
    return {"ok": True}

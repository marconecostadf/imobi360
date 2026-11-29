"""Versões do App (.apk no Drive), Sobre, Identidade visual, Aprovações de usuários (primeiro acesso)."""
import asyncio
import io
import os
import re
from datetime import date, datetime, timedelta
from typing import Optional

import httpx
from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, Response, UploadFile
from pydantic import BaseModel

from core import (nome_marca, now, db, iso, new_id, get_current_user, require, audit, notify, send_push, send_email, email_template, store_file, read_file,
                  subordinate_ids, ROLE_LABEL, logger, cadastro_faltando, minimos_faltando, admin_principal_id)

router = APIRouter()
PERFIS_VERSAO = ["ADMIN", "GERENTE_ADM", "DIRETOR", "GERENTE", "SUPERVISOR", "CORRETOR", "SDR"]


# ---------- Google Drive ----------
def drive_id(link):
    for rx in (r"/file/d/([\w-]{10,})", r"[?&]id=([\w-]{10,})", r"/d/([\w-]{10,})"):
        m = re.search(rx, link or "")
        if m:
            return m.group(1)
    return None


def pasta_id(link):
    m = re.search(r"/folders/([\w-]{10,})", link or "")
    return m.group(1) if m else None


def drive_direto(fid):
    return f"https://drive.usercontent.google.com/download?id={fid}&export=download&confirm=t"


PASTA_PADRAO = "https://drive.google.com/drive/folders/1ZZSgz0uU4NrYQKv3s3WOpmv3iVraxUTC?usp=drive_link"
_cache_pasta = {}


async def arquivo_pasta(link, fresco=False):
    """Lê a pasta pública do Drive (sem chave) e devolve o ÚNICO .apk dela."""
    pid = pasta_id(link)
    if not pid:
        return {"status": "invalido", "label": "Link da pasta inválido"}
    c = _cache_pasta.get(pid)
    if c and not fresco and (now() - c[0]).total_seconds() < 300:
        return c[1]
    try:
        async with httpx.AsyncClient(follow_redirects=False, timeout=20) as cl:
            r = await cl.get(f"https://drive.google.com/embeddedfolderview?id={pid}")
    except Exception as e:
        return {"status": "erro", "label": f"Não foi possível acessar a pasta: {type(e).__name__}"}
    if r.status_code in (401, 403) or r.is_redirect:
        out = {"status": "nao_compartilhado", "label": "Pasta não compartilhada publicamente (Compartilhar › Qualquer pessoa com o link › Leitor)"}
    elif r.status_code == 404:
        out = {"status": "nao_encontrado", "label": "Pasta não encontrada"}
    elif r.status_code != 200:
        out = {"status": "erro", "label": f"Resposta inesperada do Drive ({r.status_code})"}
    else:
        itens = re.findall(r'id="entry-([\w-]{10,})".*?/file/d/[\w-]+.*?flip-entry-title">([^<]*)<', r.text, re.S)
        apks = [(i, n.strip()) for i, n in itens if n.strip().lower().endswith(".apk")] or (itens if len(itens) == 1 else [])
        if len(apks) == 1:
            out = {"status": "ativo", "label": "Arquivo encontrado na pasta", "file_id": apks[0][0], "arquivo": apks[0][1]}
        elif not apks:
            out = {"status": "vazia", "label": "Nenhum arquivo .apk na pasta"}
        else:
            out = {"status": "varios", "label": f"A pasta tem {len(apks)} arquivos .apk — deixe só um", "arquivos": [n for _, n in apks]}
    _cache_pasta[pid] = (now(), out)
    return out


async def pasta_link():
    return ((await db.settings.find_one({"id": "pasta_apk"}, {"_id": 0})) or {}).get("link") or ""


async def link_efetivo(v):
    """Download do app: o único APK da pasta fixa; se a pasta falhar, o link próprio da versão."""
    pl = await pasta_link()
    if pl:
        a = await arquivo_pasta(pl)
        if a["status"] == "ativo":
            return drive_direto(a["file_id"])
    return v.get("link_download") or ""


async def testar_versao(v):
    if "android" not in (v.get("plataformas") or ["android"]) and not v.get("link"):
        return {"status": "ativo", "label": "Versão web/PWA (sem arquivo para testar)", "origem": "web"}
    pl = await pasta_link()
    if pl:
        a = await arquivo_pasta(pl, fresco=True)
        if a["status"] == "ativo":
            t = await testar_drive(f"https://drive.google.com/file/d/{a['file_id']}/view")
            return {**t, "arquivo": a["arquivo"], "origem": "pasta", "label": f"{t['label']} (pasta: {a['arquivo']})" if t["status"] == "ativo" else f"Arquivo da pasta: {t['label']}"}
        if not v.get("link"):
            return {**a, "origem": "pasta", "label": f"Pasta: {a['label']}"}
    if not v.get("link"):
        return {"status": "invalido", "label": "Sem link: informe a pasta fixa ou o link do arquivo"}
    return {**await testar_drive(v["link"]), "origem": "versao"}


async def pasta_seed():
    await db.settings.update_one({"id": "pasta_apk"}, {"$setOnInsert": {"id": "pasta_apk", "link": PASTA_PADRAO, "atualizado_em": iso(), "atualizado_por": "Sistema"}}, upsert=True)


async def testar_drive(link):
    fid = drive_id(link)
    if not fid:
        return {"status": "invalido", "label": "Link do Drive inválido (não foi possível achar o ID do arquivo)"}
    try:
        async with httpx.AsyncClient(follow_redirects=True, timeout=30) as c:
            async with c.stream("GET", drive_direto(fid)) as r:
                ct = r.headers.get("content-type", "")
                cd = r.headers.get("content-disposition", "")
                head = b""
                async for chunk in r.aiter_bytes():
                    head += chunk
                    if len(head) > 4096:
                        break
                final = str(r.url)
    except Exception as e:
        return {"status": "erro", "label": f"Não foi possível acessar o link: {type(e).__name__}"}
    if r.status_code == 200 and ("attachment" in cd or "html" not in ct):
        nome = re.search(r'filename="?([^";]+)', cd)
        return {"status": "ativo", "label": "Link ativo", "arquivo": nome.group(1) if nome else None, "tamanho": r.headers.get("content-length")}
    if r.status_code == 404:
        return {"status": "nao_encontrado", "label": "Arquivo não encontrado"}
    if r.status_code in (401, 403) or "accounts.google.com" in final or b"ServiceLogin" in head or "html" in ct:
        return {"status": "nao_compartilhado", "label": "Arquivo não compartilhado publicamente"}
    return {"status": "erro", "label": f"Resposta inesperada do Drive ({r.status_code})"}


# ---------- versão real do APK da pasta (versionName/versionCode lidos do próprio arquivo) ----------
_lendo_apk = set()


async def _ler_apk(fid):
    import tempfile
    from pyaxmlparser import APK
    try:
        with tempfile.NamedTemporaryFile(suffix=".apk") as tmp:
            async with httpx.AsyncClient(follow_redirects=True, timeout=300) as c:
                async with c.stream("GET", drive_direto(fid)) as r:
                    async for chunk in r.aiter_bytes():
                        tmp.write(chunk)
            tmp.flush()
            a = await asyncio.to_thread(APK, tmp.name)
            info = {"status": "ok", "versao": a.version_name, "codigo": str(a.version_code), "pacote": a.package}
    except Exception as e:
        info = {"status": "erro", "label": f"Não foi possível ler o APK: {type(e).__name__}"}
    await db.settings.update_one({"id": "apk_info"}, {"$set": {**info, "file_id": fid, "lido_em": iso()}}, upsert=True)
    _lendo_apk.discard(fid)


async def apk_info():
    """Versão do APK que está na pasta fixa (único .apk). Lida uma vez por arquivo, em segundo plano."""
    pl = await pasta_link()
    a = await arquivo_pasta(pl) if pl else {"status": "sem_pasta"}
    if a.get("status") != "ativo":
        return {"status": "sem_arquivo", "label": a.get("label") or "Sem pasta do APK"}
    c = await db.settings.find_one({"id": "apk_info"}, {"_id": 0}) or {}
    if c.get("file_id") == a["file_id"] and c.get("status") == "ok":
        return {**c, "arquivo": a["arquivo"]}
    if a["file_id"] not in _lendo_apk:
        _lendo_apk.add(a["file_id"])
        asyncio.create_task(_ler_apk(a["file_id"]))
    return {"status": "lendo", "arquivo": a["arquivo"], "label": "Lendo a versão do APK…"}


# ---------- Versões ----------
def q_publicadas(user):
    """Versão de TESTE (Etapa 9) só para usuários TESTE."""
    return {"status": "publicada", **({} if (user or {}).get("teste") else {"versao_teste": {"$ne": True}})}


def vkey(v):
    try:
        return tuple(int(x) for x in str(v).strip().split("."))
    except ValueError:
        return (0,)


class VersaoIn(BaseModel):
    numero: str
    notas: str = ""
    link: str = ""
    tipo: str = "opcional"
    versao_minima: str = ""
    versao_apk: str = ""  # versionName do APK do link (Android)
    perfis: list = PERFIS_VERSAO
    plataformas: list = ["pwa", "web"]


def _check_versao(b):
    if not re.fullmatch(r"\d+\.\d+\.\d+", b.numero.strip()):
        raise HTTPException(400, "Número da versão no formato 1.0.0")
    if b.versao_minima and not re.fullmatch(r"\d+\.\d+\.\d+", b.versao_minima.strip()):
        raise HTTPException(400, "Versão mínima no formato 1.0.0")
    if b.versao_minima and vkey(b.versao_minima) > vkey(b.numero):
        raise HTTPException(400, "A versão mínima não pode ser maior que a própria versão")
    if "android" in b.plataformas and b.versao_apk.strip() and vkey(b.versao_apk) != vkey(b.numero):
        raise HTTPException(400, f"O APK do link é a versão {b.versao_apk.strip()}: não é possível cobrar a versão {b.numero.strip()} no Android")
    if b.tipo not in ("opcional", "obrigatoria"):
        raise HTTPException(400, "Tipo inválido")
    if not b.perfis or any(p not in PERFIS_VERSAO for p in b.perfis):
        raise HTTPException(400, "Escolha os perfis liberados")
    if "android" in b.plataformas:
        raise HTTPException(400, "O APK foi encerrado: a publicação é só web/PWA (app instalado e navegador)")
    if not b.plataformas or any(p not in ("pwa", "web") for p in b.plataformas):
        raise HTTPException(400, "Escolha as plataformas (PWA instalado, navegador)")
    if pasta_id(b.link):
        raise HTTPException(400, "Esse é o link da PASTA (ela já fica salva acima). Deixe este campo vazio para usar o APK da pasta, ou cole o link do ARQUIVO .apk")
    if not b.link.strip():
        return None
    fid = drive_id(b.link)
    if not fid:
        raise HTTPException(400, "Cole o link de compartilhamento do Google Drive (drive.google.com/file/d/…)")
    return fid


class PastaIn(BaseModel):
    link: str = ""


@router.get("/app-versoes/pasta")
async def pasta_get(user=Depends(require("versoes.gerenciar"))):
    d = await db.settings.find_one({"id": "pasta_apk"}, {"_id": 0}) or {"id": "pasta_apk", "link": ""}
    return {**d, "arquivo": await arquivo_pasta(d["link"]) if d.get("link") else None}


@router.post("/app-versoes/pasta/testar")
async def pasta_testar(user=Depends(require("versoes.gerenciar"))):
    pl = await pasta_link()
    if not pl:
        raise HTTPException(400, "Informe o link da pasta")
    return await arquivo_pasta(pl, fresco=True)


async def _sem_link(fid):
    if not fid and not await pasta_link():
        raise HTTPException(400, "Informe a pasta fixa do Drive ou cole o link do arquivo .apk")


@router.put("/app-versoes/pasta")
async def pasta_put(body: PastaIn, user=Depends(require("versoes.gerenciar"))):
    link = body.link.strip()
    if link and not pasta_id(link):
        raise HTTPException(400, "Cole o link da PASTA do Google Drive (drive.google.com/drive/folders/…)")
    d = {"id": "pasta_apk", "link": link, "atualizado_em": iso(), "atualizado_por": user["name"]}
    await db.settings.update_one({"id": "pasta_apk"}, {"$set": d}, upsert=True)
    await audit(user, "versao.pasta", "settings", "pasta_apk", {"link": link})
    return {**d, "arquivo": await arquivo_pasta(link, fresco=True) if link else None}


@router.get("/app-versoes")
async def listar(user=Depends(require("versoes.gerenciar"))):
    vs = await db.app_versoes.find({}, {"_id": 0}).to_list(500)
    vs.sort(key=lambda v: vkey(v["numero"]), reverse=True)
    return vs


async def _numero_do_build(body, request):
    bw = await build_web_real(request)
    apk = await db.settings.find_one({"id": "apk_info", "status": "ok"}, {"_id": 0}) or {}
    so_android = body.plataformas == ["android"] and apk.get("versao") == body.numero.strip()
    if bw and body.numero.strip() != bw and not so_android:
        raise HTTPException(400, f"A versão é definida pelo build implantado ({bw}) e não pode ser digitada")


@router.post("/app-versoes")
async def criar(body: VersaoIn, request: Request, user=Depends(require("versoes.gerenciar"))):
    await _numero_do_build(body, request)
    fid = _check_versao(body)
    await _sem_link(fid)
    if await db.app_versoes.find_one({"numero": body.numero.strip()}):
        raise HTTPException(400, "Já existe essa versão")
    v = {"id": new_id(), **body.model_dump(), "numero": body.numero.strip(), "drive_id": fid, "link_download": drive_direto(fid) if fid else "", "status": "rascunho",
         "teste": None, "publicada_em": None, "downloads": 0, "avisos": [], "created_at": iso(), "criado_por": user["name"]}
    await db.app_versoes.insert_one(dict(v))
    await audit(user, "versao.criada", "app_versao", v["id"], {"numero": v["numero"]})
    return {"id": v["id"], "link_download": v["link_download"]}


async def _v(vid):
    v = await db.app_versoes.find_one({"id": vid}, {"_id": 0})
    if not v:
        raise HTTPException(404, "Versão não encontrada")
    return v


@router.put("/app-versoes/{vid}")
async def editar(vid: str, body: VersaoIn, request: Request, user=Depends(require("versoes.gerenciar"))):
    v = await _v(vid)
    if body.numero.strip() != v["numero"]:
        await _numero_do_build(body, request)
    fid = _check_versao(body)
    await _sem_link(fid)
    s = {**body.model_dump(), "numero": body.numero.strip(), "drive_id": fid, "link_download": drive_direto(fid) if fid else ""}
    if fid != v.get("drive_id"):
        s["teste"] = None
    await db.app_versoes.update_one({"id": vid}, {"$set": s})
    return {"ok": True, "link_download": s["link_download"]}


@router.post("/app-versoes/{vid}/testar-link")
async def testar(vid: str, user=Depends(require("versoes.gerenciar"))):
    v = await _v(vid)
    t = {**await testar_versao(v), "em": iso()}
    await db.app_versoes.update_one({"id": vid}, {"$set": {"teste": t}})
    return t


class FaltamIn(BaseModel):
    plataformas: list


@router.post("/app-versoes/{vid}/publicar-faltantes")
async def publicar_faltantes(vid: str, body: FaltamIn, request: Request, user=Depends(require("versoes.gerenciar"))):
    """Versão já publicada em alguma plataforma: publica a MESMA versão nas plataformas que faltam."""
    v = await _v(vid)
    novas = [p for p in body.plataformas if p in PLATS_VERSAO and p != "android" and p not in (v.get("plataformas") or [])]
    if v["status"] != "publicada" or not novas:
        raise HTTPException(400, f"A versão {v['numero']} já foi publicada em todas as plataformas. Faça um novo Deploy para gerar uma nova versão." if v["status"] == "publicada" else "Publique a versão primeiro")
    if set(novas) & {"pwa", "web"}:
        bw = await build_web_real(request)
        if bw and vkey(v["numero"]) > vkey(bw):
            raise HTTPException(400, f"Site/PWA desatualizado: o build implantado é {bw}. Faça o Deploy no Emergent antes de publicar {v['numero']} para PWA/navegador.")
    if "android" in novas:
        apk = await db.settings.find_one({"id": "apk_info", "status": "ok"}, {"_id": 0}) or {}
        if apk.get("versao") and vkey(apk["versao"]) != vkey(v["numero"]):
            raise HTTPException(400, f"APK desatualizado: o APK da pasta é {apk['versao']}. Gere o APK {v['numero']} antes de publicar no Android.")
    from regressao_api import exigir_antes_de_publicar
    await exigir_antes_de_publicar(user, request, v["numero"])
    if "android" in novas:
        if vkey(v.get("versao_apk") or "0") != vkey(v["numero"]):
            await db.app_versoes.update_one({"id": vid}, {"$set": {"versao_apk": v["numero"]}})
    await db.app_versoes.update_one({"id": vid}, {"$set": {"plataformas": (v.get("plataformas") or []) + novas}})
    await audit(user, "versao.publicada_plataformas", "app_versao", vid, {"numero": v["numero"], "plataformas": novas})
    return {"ok": True, "plataformas": (v.get("plataformas") or []) + novas}


@router.post("/app-versoes/{vid}/publicar")
async def publicar(vid: str, request: Request, user=Depends(require("versoes.gerenciar"))):
    v = await _v(vid)
    if ("android" in (v.get("plataformas") or []) or v.get("link")) and (v.get("teste") or {}).get("status") != "ativo":  # só versões antigas com APK
        raise HTTPException(400, "Teste o link antes de publicar: ele precisa estar \"Link ativo\"")
    if "android" in (v.get("plataformas") or []) and vkey(v.get("versao_apk") or "0") != vkey(v["numero"]):
        raise HTTPException(400, "Informe a versão (versionName) do APK do link: ela precisa ser igual à versão publicada no Android")
    apk = await db.settings.find_one({"id": "apk_info", "status": "ok"}, {"_id": 0}) or {}
    a = await arquivo_pasta(await pasta_link()) if "android" in (v.get("plataformas") or []) and not v.get("link") else {}
    if a.get("file_id") and apk.get("file_id") == a["file_id"] and vkey(apk["versao"]) != vkey(v["numero"]):
        raise HTTPException(400, f"O APK da pasta é a versão {apk['versao']} (código {apk['codigo']}): não é possível publicar {v['numero']} no Android")
    bw = await build_web_real(request)
    if set(v.get("plataformas") or []) & {"pwa", "web"} and bw and vkey(v["numero"]) > vkey(bw):
        raise HTTPException(400, f"A versão do build web/PWA implantado é {bw}: não é possível publicar {v['numero']} para PWA/navegador antes do build. "
                                 f"Para publicar só no Android, edite a versão e desmarque \"PWA instalado\" e \"Navegador\".")
    from regressao_api import exigir_antes_de_publicar
    reg = await exigir_antes_de_publicar(user, request, v["numero"])
    await db.app_versoes.update_one({"id": vid}, {"$set": {"status": "publicada", "publicada_em": v.get("publicada_em") or iso(), "publicada_por": user["name"], "regressao_id": reg["id"]}})
    await audit(user, "versao.publicada", "app_versao", vid, {"numero": v["numero"]})
    from novidades import anexar_ao_publicar
    await anexar_ao_publicar(vid)
    return {"ok": True}


@router.post("/app-versoes/{vid}/suspender")
async def suspender(vid: str, user=Depends(require("versoes.gerenciar"))):
    await _v(vid)
    await db.app_versoes.update_one({"id": vid}, {"$set": {"status": "suspensa"}})
    return {"ok": True}


@router.delete("/app-versoes/{vid}")
async def excluir(vid: str, user=Depends(require("versoes.gerenciar"))):
    v = await _v(vid)
    if v["status"] != "rascunho":
        raise HTTPException(400, "Só rascunhos podem ser excluídos (suspenda a versão publicada)")
    await db.app_versoes.delete_one({"id": vid})
    return {"ok": True}


def _br(s):
    return f"{s[8:10]}/{s[5:7]}/{s[:4]}" if s else ""


async def _alvos(v, pendentes=False):
    q = {"active": True, "pending": {"$ne": True}, "role": {"$in": v["perfis"]}}
    us = await db.users.find(q, {"_id": 0, "id": 1, "name": 1, "email": 1, "phone": 1, "role": 1, "app_versao": 1, "app_plataforma": 1}).to_list(2000)
    us = [u for u in us if u.get("app_plataforma") != "desktop"]  # aviso só para quem usa no celular; computador está sempre atualizado
    if pendentes:
        us = [u for u in us if vkey(u.get("app_versao") or "0") < vkey(v["numero"])]
    return us


class AvisarIn(BaseModel):
    pendentes: bool = False
    email: bool = False


@router.post("/app-versoes/{vid}/avisar")
async def avisar(vid: str, body: AvisarIn, user=Depends(require("versoes.gerenciar"))):
    v = await _v(vid)
    if v["status"] != "publicada":
        raise HTTPException(400, "Publique a versão antes de avisar")
    us = await _alvos(v, body.pendentes)
    v["link_download"] = await link_efetivo(v)
    tit = f"Nova versão {v['numero']} disponível – publicada em {_br(v['publicada_em'])}"
    for u in us:
        await db.notifications.insert_one({"id": new_id(), "user_id": u["id"], "event": "app.versao_obrigatoria" if v["tipo"] == "obrigatoria" else "app.versao", "tipo": "sistema",
                                           "critico": v["tipo"] == "obrigatoria", "title": tit, "message": v["notas"] or "Atualize o app.",
                                           "link": "/sobre", "download": v["link_download"], "versao_id": vid, "read": False, "created_at": iso()})
    asyncio.create_task(send_push([u["id"] for u in us], tit, (v["notas"] or "Toque para baixar")[:120], "/sobre"))
    if body.email:
        for u in us:
            if u.get("email"):
                asyncio.create_task(send_email(to=u["email"], subject=tit, html=email_template(tit, [v["notas"] or ""], "Baixar", v["link_download"])))
    av = {"em": iso(), "por": user["name"], "qtd": len(us), "pendentes": body.pendentes, "email": body.email}
    await db.app_versoes.update_one({"id": vid}, {"$push": {"avisos": av}})
    return {"avisados": len(us), "whatsapp": [{"nome": u["name"], "telefone": u.get("phone"), "perfil": ROLE_LABEL.get(u["role"]),
                                               "texto": f"{tit}\n{v['notas'] or ''}\nBaixar: {v['link_download']}"} for u in us]}


@router.get("/app-versoes/painel")
async def painel(request: Request, perfil: str = "", user=Depends(require("versoes.gerenciar"))):
    vs = [v for v in await db.app_versoes.find({}, {"_id": 0}).to_list(500)]
    pub = sorted([v for v in vs if v["status"] == "publicada"], key=lambda v: vkey(v["numero"]))
    us = await db.users.find({"active": True, "pending": {"$ne": True}, **({"role": perfil} if perfil else {})},
                             {"_id": 0, "id": 1, "name": 1, "role": 1, "app_versao": 1, "app_plataforma": 1, "app_visto_em": 1}).sort("name", 1).to_list(2000)
    por = []
    for v in pub:
        alvo = [u for u in us if u["role"] in v["perfis"] and u.get("app_plataforma") != "desktop"]
        at = sum(1 for u in alvo if vkey(u.get("app_versao") or "0") >= vkey(v["numero"]))
        por.append({"numero": v["numero"], "publicada_em": v["publicada_em"], "liberados": len(alvo), "atualizados": at, "pendentes": len(alvo) - at,
                    "pct": round(100 * at / len(alvo), 1) if alvo else 0, "downloads": v.get("downloads", 0),
                    "web_sempre_atualizado": sum(1 for u in us if u["role"] in v["perfis"] and u.get("app_plataforma") == "desktop")})
    em_uso = {}
    for u in us:
        em_uso.setdefault("Web – sempre atualizado" if u.get("app_plataforma") == "desktop" else (u.get("app_versao") or "não informado"), []).append({"nome": u["name"], "perfil": ROLE_LABEL.get(u["role"]), "plataforma": u.get("app_plataforma"), "visto_em": u.get("app_visto_em")})
    bw, apk = await build_web_real(request), {}  # APK encerrado: não lê mais a pasta do Drive
    vale = {p: (versao_para(pub, perfil or "CORRETOR", p) or {}).get("numero") for p in PLATS_VERSAO}
    av = None
    if False:
        av = (f"O APK da pasta é a versão {apk['versao']} e o build web/PWA implantado é {bw}. "
              + (f"Publique {apk['versao']} só para o Android, ou faça o deploy do build web {apk['versao']} para publicar nas duas plataformas." if vkey(apk["versao"]) > vkey(bw)
                 else f"Gere um APK {bw} para alinhar o Android ao web."))
    from version_build import atual, pendente, version_code
    b = await atual(request)
    feitas = sorted({p for v in pub if v["numero"] == bw for p in (v.get("plataformas") or PLATS_VERSAO)})
    if False:
        av = (f"APK desatualizado: o APK da pasta é {apk['versao']} e o site/PWA implantado é {bw}. Gere o APK com versionName {bw} (versionCode {version_code(bw)} ou maior) e troque o arquivo da pasta."
              if vkey(apk["versao"]) < vkey(bw) else
              f"Site/PWA desatualizado: o APK da pasta é {apk['versao']} e o build web implantado é {bw}. Faça o Deploy no Emergent para o site chegar à {apk['versao']}, ou publique {bw} só para PWA/navegador.")
    return {"atual": pub[-1] if pub else None, "total_publicadas": len(pub), "por_versao": list(reversed(por)), "em_uso": em_uso,
            "build_web": bw, "apk": apk, "version_code": version_code(bw) if bw else None, "alteracoes_nao_implantadas": pendente(b),
            "publicada_em_plataformas": feitas, "faltam": [p for p in PLATS_VERSAO if p not in feitas],
            "registro_build": next((v for v in vs if v["numero"] == bw), None),
            "registro_apk": next((v for v in vs if apk.get("status") == "ok" and v["numero"] == apk.get("versao")), None), "apk_link": apk.get("versao") or (pub[-1] if pub else {}).get("versao_apk"), "vale": vale, "alerta_versoes": av}


async def build_web_real(request):
    """Versão do build web/PWA implantado = número atribuído ao build do /version.json (fonte única /api/version)."""
    from version_build import atual
    b = await atual(request)
    if b:
        await db.settings.update_one({"id": "build_web"}, {"$set": {"versao": b["versao"], "visto_em": iso()}}, upsert=True)
        return b["versao"]
    return (await db.settings.find_one({"id": "build_web"}, {"_id": 0}) or {}).get("versao")


def plat_versao(p):
    return "android" if p == "android" else ("pwa" if p in ("pwa", "ios_pwa") else "web")


PLATS_VERSAO = ["pwa", "web"]  # APK encerrado (Etapa 4 da migração para PWA)
SUBSTITUIDO = "Este aplicativo foi substituído. Toque para instalar o Imobi360"


def versao_para(vs, role, plat=None):
    pub = [v for v in vs if v["status"] == "publicada" and role in v["perfis"] and (not plat or plat in (v.get("plataformas") or PLATS_VERSAO))]
    return max(pub, key=lambda v: vkey(v["numero"]), default=None)


@router.get("/app/versao")
async def minha_versao(response: Response, versao: str = "", plataforma: str = "web", build: str = "", versao_code: str = "", user=Depends(get_current_user)):
    """Recebe a versão EMBUTIDA no build (app/web) + plataforma, registra e devolve o aviso para o perfil e a plataforma do usuário."""
    response.headers["Cache-Control"] = "no-store"
    if plataforma in ("android", "ios"):  # APK antigo: só a tela de substituição (o botão abre o PWA)
        await db.users.update_one({"id": user["id"]}, {"$set": {"apk_aberto_em": iso()}})
        return {"versao": versao, "plataforma": plataforma, "atual": None, "bloqueado": True, "substituido": True, "motivo_bloqueio": SUBSTITUIDO, "intervalo_min": 30,
                "nova": {"id": "pwa", "numero": "Imobi360", "publicada_em": iso(), "notas": f"{SUBSTITUIDO}. Ele abre no navegador: toque em INSTALAR APLICATIVO (ou no menu ⋮ → Instalar app) e depois desinstale este app antigo."}}
    role = user.get("perfil") or user["role"]
    vs = await db.app_versoes.find(q_publicadas(user), {"_id": 0}).to_list(500)
    if build and re.fullmatch(r"\d+\.\d+\.\d+", build):
        if plat_versao(plataforma) != "android":  # PWA/navegador: só cobra o que já está implantado no build web
            vs = [v for v in vs if vkey(v["numero"]) <= vkey(build)]
    if versao_code:
        await db.users.update_one({"id": user["id"]}, {"$set": {"app_versao_code": versao_code}})
    ult = versao_para(vs, role, plat_versao(plataforma))
    if versao and re.fullmatch(r"\d+(\.\d+){0,3}", versao):
        await db.users.update_one({"id": user["id"]}, {"$set": {"app_versao": versao, "app_plataforma": plataforma, "app_visto_em": iso()}})
    else:
        versao = ""
    cfg = await db.settings.find_one({"id": "versoes_cfg"}, {"_id": 0}) or {}
    atual = next((v for v in vs if v["numero"] == versao), None)
    out = {"versao": versao, "plataforma": plataforma, "atual": atual, "nova": None, "bloqueado": False, "intervalo_min": int(cfg.get("intervalo_min") or 30)}
    if plataforma == "desktop":  # computador: sem aviso, sem cobrança e sem bloqueio (atualiza sozinho)
        return {**out, "sempre_atualizado": True}
    if ult and versao and vkey(versao) < vkey(ult["numero"]):
        out["nova"] = ult
        obrig = any(v.get("tipo") == "obrigatoria" and vkey(v["numero"]) > vkey(versao) for v in vs
                    if role in v["perfis"] and plat_versao(plataforma) in (v.get("plataformas") or PLATS_VERSAO))
        out["bloqueado"] = obrig or (bool(ult.get("versao_minima")) and vkey(versao) < vkey(ult["versao_minima"]))
        av = user.get("versao_aviso") or {}
        if not out["bloqueado"] and av.get("numero") == ult["numero"]:
            lim_n, lim_d = int(cfg.get("adiamentos_max") or 3), int(cfg.get("adiamentos_dias") or 7)
            dias = (now() - datetime.fromisoformat(av["primeiro_aviso_em"])).days if av.get("primeiro_aviso_em") else 0
            if av.get("adiamentos", 0) >= lim_n or dias >= lim_d:
                out["bloqueado"], out["motivo_bloqueio"] = True, f"Limite de adiamentos atingido ({av.get('adiamentos', 0)} de {lim_n} vezes ou {dias} de {lim_d} dias)"
        out["adiamentos"], out["adiamentos_max"] = av.get("adiamentos", 0) if av.get("numero") == ult["numero"] else 0, int(cfg.get("adiamentos_max") or 3)
    elif versao and (user.get("versao_aviso") or {}).get("numero") and vkey(versao) >= vkey(user["versao_aviso"]["numero"]) and not user["versao_aviso"].get("instalada_em"):
        await db.users.update_one({"id": user["id"]}, {"$set": {"versao_aviso.instalada_em": iso()}})
        await db.versao_eventos.insert_one({"id": new_id(), "user_id": user["id"], "tipo": "instalada", "numero": versao, "plataforma": plataforma, "em": iso()})
    return out


class VersaoCfgIn(BaseModel):
    intervalo_min: int = 30
    adiamentos_max: int = 3
    adiamentos_dias: int = 7


@router.put("/app-versoes-config")
async def versoes_cfg(body: VersaoCfgIn, user=Depends(require("versoes.gerenciar"))):
    if not 5 <= body.intervalo_min <= 720:
        raise HTTPException(400, "Intervalo entre 5 e 720 minutos")
    if not 1 <= body.adiamentos_max <= 50 or not 1 <= body.adiamentos_dias <= 90:
        raise HTTPException(400, "Limite de adiamentos: 1 a 50 vezes e 1 a 90 dias")
    await db.settings.update_one({"id": "versoes_cfg"}, {"$set": body.model_dump()}, upsert=True)
    return {"ok": True}


@router.post("/app/versao/{vid}/download")
async def download(vid: str, user=Depends(get_current_user)):
    if vid == "pwa":  # APK antigo → abre o PWA (endereço público deste ambiente)
        return {"link": os.environ["APP_PUBLIC_URL"].rstrip("/") + "/?origem=apk"}
    v = await _v(vid)
    await db.app_versoes.update_one({"id": vid}, {"$inc": {"downloads": 1}})
    await db.app_downloads.insert_one({"id": new_id(), "versao_id": vid, "numero": v["numero"], "user_id": user["id"], "em": iso()})
    link = await link_efetivo(v)
    if not link:
        raise HTTPException(400, "Download indisponível no momento. Avise o administrador.")
    return {"link": f"{link}&nocache={int(now().timestamp())}"}


async def versoes_job():
    while True:
        await asyncio.sleep(3600)
        try:
            flag = await db.settings.find_one({"id": "versoes_job"}, {"_id": 0}) or {}
            if flag.get("dia") == date.today().isoformat():
                continue
            await db.settings.update_one({"id": "versoes_job"}, {"$set": {"dia": date.today().isoformat()}}, upsert=True)
            for v in await db.app_versoes.find({"status": "publicada", "versao_teste": {"$ne": True}}, {"_id": 0}).to_list(100):
                if "android" not in (v.get("plataformas") or []) and not v.get("link"):
                    continue  # versão web/PWA: não há link de APK para testar
                t = {**await testar_versao(v), "em": iso()}
                await db.app_versoes.update_one({"id": v["id"]}, {"$set": {"teste": t}})
                if t["status"] != "ativo":
                    await notify("versao.link", "Link do app fora do ar", f"O link da versão {v['numero']} deixou de funcionar: {t['label']}", link="/versoes-app")
        except Exception as e:
            logger.exception(f"versoes_job: {e}")


# ---------- Sobre ----------
SOBRE_PADRAO = {"suporte_whatsapp": "", "suporte_email": "", "termos_url": "", "privacidade_url": "", "termos_texto": "", "privacidade_texto": ""}


async def sobre_cfg():
    d = await db.settings.find_one({"id": "sobre"}, {"_id": 0}) or {}
    if not (d.get("termos_texto") and d.get("privacidade_texto") and d.get("termos_versao")):
        import termos_padrao
        await termos_padrao.garantir()
        d = await db.settings.find_one({"id": "sobre"}, {"_id": 0}) or {}
    return {**SOBRE_PADRAO, **{k: v for k, v in d.items() if k != "id"}}


@router.get("/public/identidade")
async def identidade():
    c = await db.settings.find_one({"id": "company"}, {"_id": 0}) or {}
    s = await sobre_cfg()
    return {"versao": "-".join(str(c.get(k) or "") for k in ("logo_id", "logo_escuro_id", "icone_id", "icone_auto_id"))[-60:],
            "logo_id": c.get("logo_id"), "logo_escuro_id": c.get("logo_escuro_id") or c.get("logo_id"), "icone_id": c.get("icone_id") or c.get("icone_auto_id"),
            "termos_url": s["termos_url"], "privacidade_url": s["privacidade_url"], "termos_texto": s["termos_texto"], "privacidade_texto": s["privacidade_texto"],
            "termos_atualizado_em": s.get("termos_atualizado_em"), "privacidade_atualizado_em": s.get("privacidade_atualizado_em"), "termos_versao": s.get("termos_versao"),
            "nome": await nome_marca()}


@router.get("/sobre")
async def sobre(versao: str = "", plataforma: str = "web", user=Depends(get_current_user)):
    c = await db.settings.find_one({"id": "company"}, {"_id": 0}) or {}
    v = await minha_versao(Response(), versao=versao, plataforma=plataforma, user=user)
    return {"app": "Imobi360 – LUH Imóveis", **await identidade(), **(await sobre_cfg()), "versao": v,
            "empresa": {**{k: c.get(k) for k in ("razao_social", "nome_fantasia", "cnpj", "creci", "endereco", "endereco_obj", "telefone", "whatsapp", "email", "site")}, "nome": c.get("nome") or c.get("nome_fantasia") or c.get("razao_social")},
            "usuario": {"nome": user["name"], "perfil": ROLE_LABEL.get(user.get("perfil") or user["role"])}}


class SobreIn(BaseModel):
    suporte_whatsapp: str = ""
    suporte_email: str = ""
    termos_url: str = ""
    privacidade_url: str = ""
    termos_texto: str = ""
    privacidade_texto: str = ""


@router.put("/config/sobre")
async def put_sobre(body: SobreIn, user=Depends(require("config.gerenciar"))):
    import termos_padrao
    old, agora, extra = await sobre_cfg(), iso(), {}
    for k in ("termos", "privacidade"):
        if (getattr(body, f"{k}_texto") or "").strip() != (old.get(f"{k}_texto") or "").strip() or getattr(body, f"{k}_url") != old.get(f"{k}_url"):
            extra[f"{k}_atualizado_em"] = extra["termos_versao"] = agora  # nova versão: todos aceitam de novo no próximo acesso
    await db.settings.update_one({"id": "sobre"}, {"$set": {**body.model_dump(), **extra}}, upsert=True)
    termos_padrao.limpar_cache()
    await audit(user, "config.sobre", "settings", "sobre")
    if extra:
        await db.users.update_one({"id": user["id"]}, {"$set": {"termos_aceitos_em": agora, "termos_versao_aceita": agora}})
    return {"ok": True, "nova_versao": bool(extra)}


@router.post("/termos/aceitar")
async def aceitar_termos(user=Depends(get_current_user)):
    """'Li e aceito': registra data/hora e a versão aceita (vale como aceite dos Termos do cadastro)."""
    import termos_padrao
    v = await termos_padrao.versao_atual()
    agora = iso()
    await db.users.update_one({"id": user["id"]}, {"$set": {"termos_aceitos_em": agora, "termos_versao_aceita": v},
                                                    "$push": {"termos_aceites": {"em": agora, "versao": v}}})
    return {"ok": True, "termos_aceitos_em": agora, "termos_versao_aceita": v}


# ---------- Identidade visual ----------
CAMPO = {"principal": "logo_id", "escuro": "logo_escuro_id", "icone": "icone_id"}


def _normalizar(data, ct, tipo, recortar):
    if ct == "image/svg+xml" or data[:200].lstrip().startswith((b"<svg", b"<?xml")):
        return data, "image/svg+xml", "logo.svg"
    from PIL import Image as PILImage
    im = PILImage.open(io.BytesIO(data))
    im.load()
    im = im.convert("RGBA")
    if recortar and im.getbbox():
        im = im.crop(im.getchannel("A").getbbox() or im.getbbox())
    if tipo == "icone":
        lado = max(im.size)
        q = PILImage.new("RGBA", (lado, lado), (0, 0, 0, 0))
        q.paste(im, ((lado - im.width) // 2, (lado - im.height) // 2))
        im = q.resize((512, 512))
    else:
        im.thumbnail((1600, 1600))
    b = io.BytesIO()
    im.save(b, "PNG")
    return b.getvalue(), "image/png", f"{tipo}.png"


async def _icone_auto(data, user):
    try:
        d, ct, nome = _normalizar(data, "image/png", "icone", True)
        if ct == "image/png":
            return (await store_file(d, "icone_auto.png", ct, "empresa", user["id"], {"public": True}))["id"]
    except Exception:
        return None


@router.post("/settings/identidade/{tipo}")
async def enviar_logo(tipo: str, file: UploadFile = File(...), recortar: bool = Form(True), user=Depends(require("config.gerenciar"))):
    if tipo not in CAMPO:
        raise HTTPException(400, "Tipo inválido")
    data = await file.read()
    if len(data) > 5 * 1024 * 1024:
        raise HTTPException(400, "Arquivo muito grande (máximo 5 MB)")
    try:
        d, ct, nome = _normalizar(data, file.content_type, tipo, recortar)
    except Exception:
        raise HTTPException(400, "Envie PNG, JPG ou SVG")
    rec = await store_file(d, nome, ct, "empresa", user["id"], {"public": True})
    c = await db.settings.find_one({"id": "company"}, {"_id": 0}) or {}
    s = {CAMPO[tipo]: rec["id"]}
    if tipo == "principal" and ct == "image/png":
        s["icone_auto_id"] = await _icone_auto(d, user)
    h = {"tipo": tipo, "file_id": rec["id"], "anterior_id": c.get(CAMPO[tipo]), "em": iso(), "por": user["name"]}
    await db.settings.update_one({"id": "company"}, {"$set": s, "$push": {"logo_historico": h}}, upsert=True)
    await audit(user, "config.identidade", "settings", "company", h)
    return {"file_id": rec["id"]}


class RestaurarIn(BaseModel):
    tipo: str
    file_id: Optional[str] = None


@router.post("/settings/identidade-restaurar")
async def restaurar(body: RestaurarIn, user=Depends(require("config.gerenciar"))):
    if body.tipo not in CAMPO:
        raise HTTPException(400, "Tipo inválido")
    c = await db.settings.find_one({"id": "company"}, {"_id": 0}) or {}
    hist = c.get("logo_historico", [])
    # pilha: desfaz o último envio ainda não desfeito deste tipo
    idx = next((i for i in range(len(hist) - 1, -1, -1) if hist[i]["tipo"] == body.tipo and not hist[i].get("restaurada") and not hist[i].get("desfeita")), None)
    if body.file_id:
        alvo = body.file_id
    elif idx is None:
        raise HTTPException(400, "Não há logo anterior")
    else:
        alvo = hist[idx]["anterior_id"]
        hist[idx]["desfeita"] = True
    hist.append({"tipo": body.tipo, "file_id": alvo, "anterior_id": c.get(CAMPO[body.tipo]), "em": iso(), "por": user["name"], "restaurada": True})
    s = {CAMPO[body.tipo]: alvo, "logo_historico": hist}
    if body.tipo == "principal":
        s["icone_auto_id"] = None
        if alvo:
            data = (await read_file(alvo))[1]
            s["icone_auto_id"] = await _icone_auto(data, user) if not data[:200].lstrip().startswith((b"<svg", b"<?xml")) else None
    await db.settings.update_one({"id": "company"}, {"$set": s})
    return {"ok": True}


@router.get("/settings/identidade")
async def get_identidade(user=Depends(require("config.gerenciar"))):
    c = await db.settings.find_one({"id": "company"}, {"_id": 0}) or {}
    return {**{k: c.get(v) for k, v in CAMPO.items()}, "icone_auto_id": c.get("icone_auto_id"), "historico": list(reversed(c.get("logo_historico", [])))}


# ---------- Aprovações de usuários ----------
async def _pode_aprovar(user, u):
    if user["role"] == "ADMIN":
        return True
    return "usuarios.aprovar" in user["permissions"] and u["id"] in await subordinate_ids(user["id"])


@router.get("/usuarios/aprovacoes")
async def aprovacoes(user=Depends(require("usuarios.aprovar"))):
    us = await db.users.find({"$or": [{"pending": True}, {"cadastro_status": "devolvido"}], "recusado": {"$ne": True}},
                             {"_id": 0, "password_hash": 0, "temp_password_hash": 0}).sort("created_at", -1).to_list(500)
    out = [u for u in us if await _pode_aprovar(user, u)]
    for u in out:
        u["faltando"] = cadastro_faltando({**u, "role": u.get("role") or "CORRETOR"})
        u["minimos"] = minimos_faltando(u)
        u.pop("cadastro_rascunho", None)
    hist = await db.audit.find({"action": {"$in": ["usuario.autocadastro_aprovado", "usuario.devolvido", "usuario.autocadastro_recusado", "usuario.cadastro_concluido"]}}, {"_id": 0}).sort("created_at", -1).to_list(200) \
        if True else []
    return {"pendentes": out, "historico": hist}


class PrazoIn(BaseModel):
    dias: int


@router.get("/settings/cadastro-incompleto")
async def get_prazo(user=Depends(require("usuarios.aprovar"))):
    return {"dias": int((await db.settings.find_one({"id": "general"}, {"_id": 0}) or {}).get("dias_cadastro_incompleto") or 3)}


@router.put("/settings/cadastro-incompleto")
async def put_prazo(body: PrazoIn, user=Depends(require("usuarios.aprovar"))):
    if not 1 <= body.dias <= 60:
        raise HTTPException(400, "Prazo entre 1 e 60 dias")
    await db.settings.update_one({"id": "general"}, {"$set": {"dias_cadastro_incompleto": body.dias}}, upsert=True)
    await audit(user, "config.cadastro_incompleto", "settings", "general", {"dias": body.dias})
    return {"dias": body.dias}


class DevolverIn(BaseModel):
    motivo: str


@router.post("/users/{uid}/devolver")
async def devolver(uid: str, body: DevolverIn, user=Depends(require("usuarios.aprovar"))):
    u = await db.users.find_one({"id": uid, "pending": True}, {"_id": 0})
    if not u or not await _pode_aprovar(user, u):
        raise HTTPException(404, "Pedido não encontrado")
    if not body.motivo.strip():
        raise HTTPException(400, "Informe o motivo")
    await db.users.update_one({"id": uid}, {"$set": {"cadastro_status": "devolvido", "devolvido_motivo": body.motivo.strip(), "cadastro_completo": False}})
    await notify("usuario.devolvido", "Cadastro devolvido para correção", body.motivo.strip(), None, extra_users=[uid], admins=False)
    if u.get("email"):
        await send_email(to=u["email"], subject="Cadastro devolvido para correção - Imobi360", html=email_template("Corrija seu cadastro", [body.motivo.strip()], "Entrar",
                                                                                                                          f"{os.environ['APP_PUBLIC_URL'].rstrip('/')}/login"))
    await audit(user, "usuario.devolvido", "user", uid, {"motivo": body.motivo, "nome": u["name"]})
    return {"ok": True}


@router.get("/me/cadastro-opcoes")
async def opcoes(user=Depends(get_current_user)):
    from routes_meucrm import TIPOS_IMOVEL
    sup = await db.users.find_one({"id": user.get("superior_id")}, {"_id": 0, "name": 1, "phone": 1, "email": 1}) if user.get("superior_id") else None
    rasc = (await db.users.find_one({"id": user["id"]}, {"_id": 0, "cadastro_rascunho": 1}) or {}).get("cadastro_rascunho")
    return {"tipos_imovel": ["Todos"] + TIPOS_IMOVEL, "faltando": cadastro_faltando(user), "rascunho": rasc, "incompleto_aprovado": bool(user.get("incompleto_aprovado")), "gerente": sup, "motivo": user.get("devolvido_motivo"), "admin_principal": user["id"] == await admin_principal_id()}


@router.get("/app/apk-atual")
async def apk_atual(user=Depends(get_current_user)):
    return {}  # APK encerrado: o sistema não oferece mais download de APK


class InstEvIn(BaseModel):
    evento: str
    plataforma: str = ""
    tipo: str = ""


@router.post("/app/instalacao-evento")
async def instalacao_evento(body: InstEvIn, user=Depends(get_current_user)):
    if body.evento not in ("oferta_exibida", "agora_nao", "clicou_instalar", "acesso_app"):
        raise HTTPException(400, "Evento inválido")
    inc = {"oferta_exibida": "instalacao.ofertas", "agora_nao": "instalacao.agora_nao", "clicou_instalar": "instalacao.cliques"}.get(body.evento)
    await db.users.update_one({"id": user["id"]}, {"$set": {"instalacao.ultimo_evento": body.evento, "instalacao.plataforma": body.plataforma or user.get("app_plataforma"), "instalacao.em": iso(),
                                                            **({"instalacao.usa_app": True} if body.evento == "acesso_app" else {})}, **({"$inc": {inc: 1}} if inc else {})})
    return {"ok": True}


@router.get("/app/instalacao-relatorio")
async def instalacao_relatorio(user=Depends(require("versoes.gerenciar"))):
    us = await db.users.find({"active": True}, {"_id": 0, "name": 1, "app_plataforma": 1, "instalacao": 1}).to_list(5000)
    app = sum(1 for u in us if u.get("app_plataforma") in ("android", "pwa", "ios_pwa") or (u.get("instalacao") or {}).get("usa_app"))
    return {"app_instalado": app, "navegador": len(us) - app, "ofertas_exibidas": sum((u.get("instalacao") or {}).get("ofertas", 0) for u in us),
            "cliques_instalar": sum((u.get("instalacao") or {}).get("cliques", 0) for u in us)}


@router.get("/app-versoes-config")
async def get_versoes_cfg(user=Depends(require("versoes.gerenciar"))):
    c = await db.settings.find_one({"id": "versoes_cfg"}, {"_id": 0}) or {}
    return {"intervalo_min": int(c.get("intervalo_min") or 30), "adiamentos_max": int(c.get("adiamentos_max") or 3), "adiamentos_dias": int(c.get("adiamentos_dias") or 7)}

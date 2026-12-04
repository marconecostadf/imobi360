"""Importação de leads por planilha (corretor/gestores) e Termômetro do cliente."""
import csv
import io
from datetime import date, datetime, timedelta
from typing import Optional

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from core import db, iso, new_id, notify, audit, get_current_user, require, manager_of, subordinate_ids, logger
from routes_leads import hist, produtos
from core import only_digits

router = APIRouter()
ORIGEM = "Importação de planilha"
CFG_PADRAO = {"max_linhas": 1000, "fu_por_dia": 20, "termometro_dias": 3}
TERMO = {"frio": "Frio", "morno": "Morno", "quente": "Quente", "nao_avaliado": "Não avaliado"}
CAMPOS = ["nome", "telefone", "data", "anotacao", "termometro", "interesse"]
SUGESTAO = {"nome": ["nome", "cliente", "lead", "contato"], "telefone": ["telefone", "celular", "whatsapp", "whats", "fone", "tel", "cel"],
            "data": ["data", "cadastro", "dt"], "anotacao": ["obs", "observa", "anota", "nota", "coment"], "termometro": ["termometro", "temperatura", "temp", "calor"], "interesse": ["interesse"]}


def _norm(s):
    import unicodedata
    return "".join(c for c in unicodedata.normalize("NFD", str(s or "").lower()) if unicodedata.category(c) != "Mn").strip()


async def imp_cfg():
    d = await db.settings.find_one({"id": "importacao_cfg"}, {"_id": 0}) or {}
    return {k: int(d.get(k) or v) for k, v in CFG_PADRAO.items()}


@router.get("/importacao/config")
async def get_cfg(user=Depends(get_current_user)):
    from tel_import import ddd_padrao
    return {**(await imp_cfg()), "ddd_padrao": await ddd_padrao()}


@router.put("/importacao/config")
async def put_cfg(body: dict, user=Depends(require("importacao.config"))):
    try:
        d = {k: int(body.get(k, v)) for k, v in (await imp_cfg()).items()}
    except (TypeError, ValueError):
        raise HTTPException(400, "Valores inválidos")
    if not (1 <= d["max_linhas"] <= 5000 and 1 <= d["fu_por_dia"] <= 500 and 1 <= d["termometro_dias"] <= 60):
        raise HTTPException(400, "Limites: linhas 1–5000, follow-ups/dia 1–500, termômetro 1–60 dias")
    from tel_import import DDDS
    ddd = only_digits(str(body.get("ddd_padrao") or ""))
    if ddd and (len(ddd) != 2 or int(ddd) not in DDDS):
        raise HTTPException(400, "DDD padrão inválido")
    await db.settings.update_one({"id": "importacao_cfg"}, {"$set": {**d, "ddd_padrao": ddd or None, "atualizado_por": user["name"], "atualizado_em": iso()}}, upsert=True)
    await audit(user, "config.importacao", "settings", "importacao_cfg", d)
    return d


# ---------------- leitura da planilha ----------------
def _ler(nome, dados):
    ext = nome.lower().rsplit(".", 1)[-1]
    if ext == "csv":
        txt = dados.decode("utf-8-sig", errors="replace")
        sep = ";" if txt.count(";") > txt.count(",") else ","
        return {"Planilha": [list(r) for r in csv.reader(io.StringIO(txt), delimiter=sep)]}
    if ext == "xlsx":
        from openpyxl import load_workbook
        wb = load_workbook(io.BytesIO(dados), read_only=True, data_only=True)
        return {ws.title: [list(r) for r in ws.iter_rows(values_only=True)] for ws in wb.worksheets}
    if ext == "xls":
        import xlrd
        wb = xlrd.open_workbook(file_contents=dados)
        out = {}
        for sh in wb.sheets():
            rows = []
            for i in range(sh.nrows):
                row = []
                for c in sh.row(i):
                    row.append(xlrd.xldate_as_datetime(c.value, wb.datemode) if c.ctype == xlrd.XL_CELL_DATE else c.value)
                rows.append(row)
            out[sh.name] = rows
        return out
    raise HTTPException(400, "Formato não aceito: use .xlsx, .xls ou .csv")


def _cab(rows):
    for i, r in enumerate(rows[:10]):
        if sum(1 for c in r if isinstance(c, str) and c.strip()) >= 2:
            return i
    return 0


def _txt(v):
    if v is None:
        return ""
    if isinstance(v, float) and v.is_integer():
        v = int(v)
    return str(v).strip()


@router.post("/importacao/ler")
async def ler(arquivo: UploadFile = File(...), user=Depends(require("leads.importar"))):
    dados = await arquivo.read()
    if len(dados) > 10 * 1024 * 1024:
        raise HTTPException(400, "Arquivo acima de 10 MB")
    try:
        abas = _ler(arquivo.filename or "", dados)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(400, f"Não foi possível ler a planilha: {e}")
    tid = new_id()
    doc = {"id": tid, "arquivo": arquivo.filename, "por_id": user["id"], "em": iso(), "abas": {}}
    for nome, rows in abas.items():
        rows = [r for r in rows if any(_txt(c) for c in r)]
        h = _cab(rows)
        cols = [_txt(c) or f"Coluna {j + 1}" for j, c in enumerate(rows[h] if rows else [])]
        linhas = [[(c.isoformat() if isinstance(c, (datetime, date)) else c) for c in r] for r in rows[h + 1:]]
        doc["abas"][nome] = {"colunas": cols, "linhas": linhas, "cabecalho_linha": h + 1}
    await db.import_tmp.insert_one(dict(doc))
    return {"tmp_id": tid, "arquivo": arquivo.filename, "abas": [{"nome": n, "colunas": a["colunas"], "cabecalho_linha": a["cabecalho_linha"], "total": len(a["linhas"]),
                                                                    "previa": [[_txt(c) for c in r] for r in a["linhas"][:10]], "sugestao": _sugerir(a["colunas"])} for n, a in doc["abas"].items()]}


def _sugerir(cols):
    out, usados = {}, set()
    for campo in CAMPOS:
        for j, c in enumerate(cols):
            if j not in usados and any(k in _norm(c) for k in SUGESTAO[campo]):
                out[campo] = j
                usados.add(j)
                break
    return out


# ---------------- validação ----------------
def _data(v):
    if v in (None, ""):
        return None, False
    if isinstance(v, (int, float)) and 20000 < float(v) < 80000:
        return (datetime(1899, 12, 30) + timedelta(days=float(v))).date(), False
    s = _txt(v)
    for f in ("%d/%m/%Y", "%d/%m/%y", "%Y-%m-%d", "%d-%m-%Y", "%d.%m.%Y", "%Y-%m-%dT%H:%M:%S", "%d/%m/%Y %H:%M", "%d/%m/%Y %H:%M:%S"):
        try:
            return datetime.strptime(s[:19] if "T" in s else s, f).date(), False
        except ValueError:
            pass
    return None, True


def _termo(v):
    n = _norm(v)
    for k in ("frio", "morno", "quente"):
        if n.startswith(k):
            return k
    return "nao_avaliado"


class ImportIn(BaseModel):
    tmp_id: str
    aba: str
    mapa: dict
    produto_id: str
    corretor_id: Optional[str] = None
    pais: str = "55"
    ddd: str = ""
    nove: bool = True
    edicoes: dict = {}
    ignoradas: list = []


async def _destino(body, user):
    cid = body.corretor_id or user["id"]
    if cid != user["id"]:
        if "leads.importar_equipe" not in user["permissions"]:
            raise HTTPException(403, "Sem permissão para importar para outro corretor")
        if user["role"] != "ADMIN" and user["role"] != "GERENTE_ADM" and cid not in await subordinate_ids(user["id"]):
            raise HTTPException(403, "Corretor fora da sua equipe")
    c = await db.users.find_one({"id": cid, "active": True}, {"_id": 0})
    if not c:
        raise HTTPException(400, "Corretor inválido")
    return c


async def _produtos_de(c):
    prod = c.get("produto") or {}
    return [p for p in await produtos() if prod.get("modo") != "focado" or p["id"] in (prod.get("itens") or [])]


@router.get("/importacao/produtos")
async def prods(corretor_id: Optional[str] = None, user=Depends(require("leads.importar"))):
    c = await _destino(ImportIn(tmp_id="", aba="", mapa={}, produto_id="", corretor_id=corretor_id), user)
    return [{"id": p["id"], "nome": p["nome"]} for p in await _produtos_de(c)]


@router.get("/importacao/corretores")
async def corretores(user=Depends(require("leads.importar_equipe"))):
    q = {"active": True, "pending": {"$ne": True}, "role": {"$in": ["CORRETOR", "SUPERVISOR"]}}
    if user["role"] not in ("ADMIN", "GERENTE_ADM"):
        q["id"] = {"$in": list(await subordinate_ids(user["id"]) | {user["id"]})}
    return await db.users.find(q, {"_id": 0, "id": 1, "name": 1}).sort("name", 1).to_list(1000)


def _termo_ok(v):
    t = _norm(v)
    return not t or t.startswith(("frio", "morno", "quente", "nao")) or t in ("-", "n/a")


async def _cfg_tel(body):
    from tel_import import ddd_padrao
    return {"pais": body.pais or "55", "ddd": body.ddd or await ddd_padrao(), "nove": body.nove}


async def _processar(brutos, body, cfg, c):
    """Aplica as edições da crítica, corrige o telefone e classifica cada linha (duplicidade pelo telefone CORRIGIDO)."""
    from tel_import import corrigir, achar_tel
    hoje = date.today()
    out, vistos = [], set()
    for b in brutos:
        ed = {k: v for k, v in ((body.edicoes or {}).get(str(b["linha"])) or {}).items() if k in CAMPOS}
        v = {**b, **ed}
        nome = _txt(v.get("nome")).upper()
        r = corrigir(v.get("telefone"), cfg)
        d, inval = _data(v.get("data"))
        x = {"linha": b["linha"], "nome": nome, "telefone": r["telefone"] or _txt(v.get("telefone")), "telefone_original": _txt(b.get("telefone")),
             "telefone_e164": r["e164"], "telefone_exibir": r["exibir"], "ajustes": r["ajustes"], "data": (d or hoje).isoformat(), "data_original": _txt(v.get("data")),
             "anotacao": _txt(v.get("anotacao"))[:5000], "termometro": _termo(v.get("termometro")), "avisos": [], "erros": [], "editados": sorted(ed), "bruto": b, "_ed": ed}
        if not nome:
            x["erros"].append({"campo": "nome", "msg": "Nome em branco"})
        if not r["ok"]:
            x["erros"].append({"campo": "telefone", "msg": r["erro"]})
        if inval:
            x["erros"].append({"campo": "data", "msg": "Data inválida"})
        if not _termo_ok(v.get("termometro")):
            x["erros"].append({"campo": "termometro", "msg": "Termômetro inválido (use Frio, Morno ou Quente)"})
        from interesses import achar_por_nome, selo
        x["interesse_txt"] = _txt(v.get("interesse"))
        if x["interesse_txt"]:
            it = await achar_por_nome(x["interesse_txt"])
            x["interesse"] = selo(it)
            if not it:
                x["erros"].append({"campo": "interesse", "msg": f"Interesse não reconhecido: {x['interesse_txt']}"})
        if b["linha"] in (body.ignoradas or []):
            x.update(status="ignorada", motivo="Ignorada na crítica")
        elif x["erros"]:
            x.update(status="rejeitada", motivo="; ".join(e["msg"] for e in x["erros"]))
        elif r["e164"] in vistos:
            x.update(status="rejeitada", motivo="linha repetida na planilha (importada uma só vez)", erros=[{"campo": "telefone", "msg": "Telefone repetido na planilha"}])
        else:
            vistos.add(r["e164"])
            ex = await achar_tel(r)
            if ex and ex.get("corretor_id") == c["id"]:
                x.update(status="existente", motivo="Já existente", lead_id=ex["id"])
            elif ex:
                x.update(status="outro", motivo="Lead já cadastrado no sistema", _lead=ex["id"], _dono=ex.get("corretor_id"))
            else:
                x.update(status="novo", motivo="")
        out.append(x)
    return out


def _resumo(out):
    st = lambda *k: sum(1 for x in out if x["status"] in k)  # noqa: E731
    return {"novos": st("novo"), "existentes": st("existente"), "erros": st("rejeitada", "outro"), "prontas": st("novo", "existente"), "com_erro": st("rejeitada"),
            "outros": st("outro"), "ignoradas": st("ignorada"), "rejeitadas": st("rejeitada"),
            "tel_corrigidos": sum(1 for x in out if x["status"] in ("novo", "existente", "outro") and set(x.get("ajustes") or []) - {"código do país incluído"}),
            "tel_ajustados": sum(1 for x in out if x["status"] in ("novo", "existente") and x.get("ajustes")),
            "editados": sum(len(x.get("editados") or []) for x in out)}


def _log_edicoes(out, user):
    """Histórico da crítica: valor original × valor corrigido e quem corrigiu."""
    return [{"linha": x["linha"], "campo": k, "original": _txt(x["bruto"].get(k)), "corrigido": _txt(x["_ed"][k]) + (f" → {x['telefone_exibir']}" if k == "telefone" and x.get("telefone_exibir") else ""),
             "por": user["name"], "por_id": user["id"], "em": iso()} for x in out for k in x.get("editados") or []]


async def _analisar(body, user):
    t = await db.import_tmp.find_one({"id": body.tmp_id, "por_id": user["id"]}, {"_id": 0})
    if not t or body.aba not in t["abas"]:
        raise HTTPException(404, "Planilha não encontrada: envie o arquivo de novo")
    if body.mapa.get("nome") in (None, "") or body.mapa.get("telefone") in (None, ""):
        raise HTTPException(400, "Associe as colunas de NOME e TELEFONE (obrigatórias)")
    c = await _destino(body, user)
    prod = next((p for p in await _produtos_de(c) if p["id"] == body.produto_id), None)
    if not prod:
        raise HTTPException(400, "Escolha um produto que o corretor vende")
    aba = t["abas"][body.aba]
    cfg = await imp_cfg()
    if len(aba["linhas"]) > cfg["max_linhas"]:
        raise HTTPException(400, f"A planilha tem {len(aba['linhas'])} linhas: o limite por importação é {cfg['max_linhas']}")
    col = lambda r, k: r[int(body.mapa[k])] if body.mapa.get(k) not in (None, "") and int(body.mapa[k]) < len(r) else None  # noqa: E731
    brutos = [{"linha": aba["cabecalho_linha"] + 1 + i, **{k: col(r, k) for k in CAMPOS}} for i, r in enumerate(aba["linhas"])]
    for b in brutos:
        for k in CAMPOS:
            b[k] = b[k] if isinstance(b[k], (int, float)) and k == "data" else _txt(b[k])
    ct = await _cfg_tel(body)
    out = await _processar(brutos, body, ct, c)
    return t, c, prod, out, _resumo(out), ct


def _msg(res):
    return (f"{res['prontas']} prontas, {res['com_erro']} com erro, {res['ignoradas']} ignoradas · {res['novos']} leads novos serão importados, "
            f"{res['existentes']} já existentes" + (f", {res['outros']} já cadastrados com outro corretor" if res["outros"] else "")
            + (f" · {res['tel_ajustados']} telefone(s) ajustado(s) automaticamente (país, DDD ou 9): não é erro, entram já corrigidos" if res.get("tel_ajustados") else ""))


def _publico(x):
    return {k: v for k, v in x.items() if not k.startswith("_")}


@router.post("/importacao/validar")
async def validar(body: ImportIn, user=Depends(require("leads.importar"))):
    t, c, prod, out, res, ct = await _analisar(body, user)
    return {"resumo": res, "mensagem": _msg(res), "corretor": c["name"], "produto": prod["nome"], "telefone_cfg": ct, "linhas": [_publico(x) for x in out]}


def _dia_util(d, n):
    k = 0
    while k < n:
        d += timedelta(days=1)
        if d.weekday() < 5:
            k += 1
    return d


async def _criar(out, arquivo, c, prod, user, iid):
    """Cria os leads das linhas prontas e registra a nova entrada dos já existentes; avisa o gestor dos leads de outro corretor."""
    from routes_origens import garantir_origem
    from rodada_crm import _agendar, _seq_do_lead, fu_cfg
    origem = await garantir_origem(ORIGEM)
    primeira = "novo"
    try:
        from routes_meucrm import crm_cfg
        primeira = ((await crm_cfg())["colunas"] or [{"id": "novo"}])[0]["id"]
    except Exception:
        pass
    cfg = await imp_cfg()
    fcfg = await fu_cfg()
    criados, n_fu = [], 0
    selo_prod = None
    for x in out:
        if x["status"] == "novo":
            if selo_prod is None:
                from interesses import interesse_do_produto, selo, sincronizar
                await sincronizar()
                selo_prod = selo(await interesse_do_produto(prod["id"]))
            lid = new_id()
            criado = f"{x['data']}T12:00:00+00:00"
            obs = [{"id": new_id(), "data": iso(), "autor_id": user["id"], "autor": user["name"], "texto": x["anotacao"]}] if x["anotacao"] else []
            termo = {"valor": x["termometro"], "em": iso(), "por": user["name"]}
            h = [hist(user, f"Lead importado por planilha ({arquivo}) por {user['name']} para {c['name']} – produto {prod['nome']}")]
            if x.get("ajustes") or x.get("editados"):
                h.append(hist(user, f"Telefone da planilha: {x['telefone_original'] or '-'} → {x['telefone_exibir']}" + (f" ({', '.join(x['ajustes'])})" if x.get("ajustes") else "")
                              + (f" · campos corrigidos na crítica: {', '.join(x['editados'])}" if x.get("editados") else "")))
            d = {"id": lid, "nome": x["nome"], "email": "", "telefone": x["telefone"], "telefone_e164": x["telefone_e164"],
                 "produto": {"id": prod["id"], "nome": prod["nome"], "imovel_id": None, "imovel_nome": None}, "origem": origem, "status": "atribuido",
                 "corretor_id": c["id"], "corretor_nome": c["name"], "proprio": True, "plantao": None, "crm_etapa": primeira, "encerrado": None,
                 "created_by": user["id"], "created_at": criado, "importado_em": iso(), "importacao_id": iid, "observacoes": obs,
                 "termometro": termo, "termometro_hist": [{**termo, "de": None, "para": x["termometro"], "obs": "Importação de planilha"}] if x["termometro"] != "nao_avaliado" else [],
                 "fu_padrao": None, "historico": h, "interesse": x.get("interesse") or selo_prod}
            await db.leads.insert_one(dict(d))
            seq = _seq_do_lead(fcfg, d)
            if seq:  # início da sequência distribuído: no máximo N por dia útil
                base = date.today() if date.today().weekday() < 5 else _dia_util(date.today(), 1)
                ini = _dia_util(base, n_fu // cfg["fu_por_dia"])
                try:
                    await _agendar(d, {"inicio": ini.isoformat(), "idx": 0, "base_dias": 0, "iniciado_em": iso(), "importacao": iid}, seq)
                except Exception as e:
                    logger.error(f"importacao fu {lid}: {e}")
                n_fu += 1
            x["lead_id"] = lid
            criados.append(lid)
        elif x["status"] == "existente":
            await db.leads.update_one({"id": x["lead_id"]}, {"$push": {"historico": hist(user, f"Nova entrada – {ORIGEM} ({arquivo}) – produto {prod['nome']}"),
                                                                     "entradas": {"em": iso(), "origem": ORIGEM, "produto": prod["nome"]}}})
    outros = [x for x in out if x["status"] == "outro"]
    if outros:
        g = await manager_of(c["id"])
        nomes = {u["id"]: u["name"] async for u in db.users.find({"id": {"$in": [x["_dono"] for x in outros if x.get("_dono")]}}, {"_id": 0, "id": 1, "name": 1})}
        lista = "; ".join(f"{x['nome']} ({x['telefone_exibir'] or x['telefone']}) – com {nomes.get(x.get('_dono'), 'sem corretor')}" for x in outros[:20])
        await notify("lead.duplicado", "Importação: leads já cadastrados com outro corretor",
                     f"{user['name']} importou para {c['name']} {len(outros)} lead(s) que já existem no sistema: {lista}{'…' if len(outros) > 20 else ''}",
                     None, extra_users=[g["id"]] if g else None, link="/leads", admins=not g)
    return criados


@router.post("/importacao/confirmar")
async def confirmar(body: ImportIn, user=Depends(require("leads.importar"))):
    t, c, prod, out, res, ct = await _analisar(body, user)
    iid = new_id()
    criados = await _criar(out, t["arquivo"], c, prod, user, iid)
    rel = {"id": iid, "arquivo": t["arquivo"], "aba": body.aba, "por_id": user["id"], "por": user["name"], "corretor_id": c["id"], "corretor_nome": c["name"],
           "produto": prod["nome"], "produto_id": prod["id"], "telefone_cfg": ct, "em": iso(), "resumo": res, "leads": criados, "linhas": [_publico(x) for x in out],
           "edicoes_log": _log_edicoes(out, user), "desfeita": None}
    await db.importacoes.insert_one(dict(rel))
    await db.import_tmp.delete_one({"id": body.tmp_id})
    await audit(user, "lead.importacao", "importacao", iid, {"arquivo": t["arquivo"], "corretor": c["name"], "produto": prod["nome"], **res})
    return {k: v for k, v in rel.items() if k != "_id"}


class RejeitadasIn(BaseModel):
    edicoes: dict = {}
    ignoradas: list = []
    confirmar: bool = False


@router.post("/importacoes/{iid}/rejeitadas")
async def rejeitadas(iid: str, body: RejeitadasIn, user=Depends(require("leads.importar"))):
    """Corrigir e importar as rejeitadas: reprocessa as linhas rejeitadas guardadas, sem subir a planilha de novo."""
    r = await _imp(iid, user)
    if r.get("desfeita"):
        raise HTTPException(400, "Importação desfeita")
    alvo = [x for x in r["linhas"] if x["status"] == "rejeitada" and x.get("bruto")]
    if not alvo:
        raise HTTPException(400, "Não há linhas rejeitadas para corrigir")
    c = await db.users.find_one({"id": r["corretor_id"]}, {"_id": 0})
    prod = next((p for p in await produtos() if p["id"] == r.get("produto_id")), None) or {"id": r.get("produto_id"), "nome": r["produto"]}
    b = ImportIn(tmp_id="", aba="", mapa={}, produto_id=prod["id"] or "", edicoes=body.edicoes, ignoradas=body.ignoradas, **{k: (r.get("telefone_cfg") or {}).get(k) for k in ("pais", "ddd", "nove") if (r.get("telefone_cfg") or {}).get(k) is not None})
    out = await _processar([x["bruto"] for x in alvo], b, r.get("telefone_cfg") or await _cfg_tel(b), c)
    res = _resumo(out)
    if not body.confirmar:
        return {"resumo": res, "mensagem": _msg(res), "linhas": [_publico(x) for x in out]}
    criados = await _criar(out, r["arquivo"], c, prod, user, iid)
    novas = {x["linha"]: _publico(x) for x in out}
    linhas = [novas.get(x["linha"], x) if x["status"] == "rejeitada" else x for x in r["linhas"]]
    tot = _resumo(linhas)
    await db.importacoes.update_one({"id": iid}, {"$set": {"linhas": linhas, "resumo": tot}, "$push": {"leads": {"$each": criados}, "edicoes_log": {"$each": _log_edicoes(out, user)},
                                                  "reimportacoes": {"em": iso(), "por": user["name"], "importados": res["novos"], "existentes": res["existentes"], "ainda_com_erro": res["com_erro"]}}})
    await audit(user, "lead.importacao_rejeitadas", "importacao", iid, res)
    return {**(await db.importacoes.find_one({"id": iid}, {"_id": 0})), "reimportadas": res}


@router.get("/importacoes")
async def listar(user=Depends(require("leads.importar"))):
    q = {} if user["role"] in ("ADMIN", "GERENTE_ADM") else {"$or": [{"por_id": user["id"]}, {"corretor_id": {"$in": list(await subordinate_ids(user["id"]) | {user["id"]})}}]}
    return await db.importacoes.find(q, {"_id": 0, "linhas": 0}).sort("em", -1).to_list(100)


async def _imp(iid, user):
    r = await db.importacoes.find_one({"id": iid}, {"_id": 0})
    if not r:
        raise HTTPException(404, "Importação não encontrada")
    if user["role"] not in ("ADMIN", "GERENTE_ADM") and user["id"] not in (r["por_id"], r["corretor_id"]) and r["corretor_id"] not in await subordinate_ids(user["id"]):
        raise HTTPException(403, "Sem acesso a esta importação")
    return r


@router.get("/importacoes/{iid}/relatorio")
async def relatorio(iid: str, user=Depends(require("leads.importar"))):
    from openpyxl import Workbook
    r = await _imp(iid, user)
    wb = Workbook()
    ws = wb.active
    ws.title = "Relatório"
    ws.append(["Linha", "Nome", "Telefone original", "Telefone corrigido", "Ajustes", "Data", "Anotação", "Termômetro", "Situação", "Motivo / aviso", "Campos editados"])
    sit = {"novo": "Importada", "existente": "Já existente", "outro": "Não importada", "rejeitada": "Rejeitada", "ignorada": "Ignorada"}
    for x in sorted(r["linhas"], key=lambda x: x["status"] == "novo"):
        ws.append([x["linha"], x["nome"], x.get("telefone_original", x["telefone"]), x.get("telefone_exibir") or x["telefone"], ", ".join(x.get("ajustes") or []), x["data"], x["anotacao"],
                   TERMO.get(x["termometro"]), sit.get(x["status"], x["status"]), "; ".join([m for m in [x.get("motivo")] + x.get("avisos", []) if m]), ", ".join(x.get("editados") or [])])
    rs = r.get("resumo") or {}
    w2 = wb.create_sheet("Resumo")
    for k, l in (("novos", "Importados"), ("existentes", "Já existentes"), ("tel_corrigidos", "Telefones corrigidos automaticamente"), ("editados", "Campos editados na crítica"),
                 ("ignoradas", "Linhas ignoradas"), ("rejeitadas", "Linhas rejeitadas"), ("outros", "Já cadastrados com outro corretor")):
        w2.append([l, rs.get(k, 0)])
    w3 = wb.create_sheet("Correções")
    w3.append(["Linha", "Campo", "Valor original", "Valor corrigido", "Corrigido por", "Em"])
    for e in r.get("edicoes_log") or []:
        w3.append([e["linha"], e["campo"], e["original"], e["corrigido"], e["por"], e["em"]])
    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    return StreamingResponse(buf, media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                             headers={"Content-Disposition": f'attachment; filename="relatorio-importacao-{iid[:8]}.xlsx"'})


def _movimentado(ld):
    if ld.get("encerrado") or ld.get("status") != "atribuido" or len(ld.get("observacoes") or []) > 1:
        return True
    return any(h.get("usuario") not in ("Sistema", None) for h in (ld.get("historico") or [])[1:])


@router.post("/importacoes/{iid}/desfazer")
async def desfazer(iid: str, user=Depends(require("leads.importar"))):
    r = await _imp(iid, user)
    if r.get("desfeita"):
        raise HTTPException(400, "Importação já desfeita")
    if user["id"] not in (r["por_id"], r["corretor_id"]) and user["role"] not in ("GERENTE", "GERENTE_ADM", "ADMIN", "DIRETOR", "SUPERVISOR"):
        raise HTTPException(403, "Somente quem importou, o corretor ou o Gerente podem desfazer")
    if datetime.fromisoformat(r["em"]) < datetime.fromisoformat(iso()) - timedelta(hours=24):
        raise HTTPException(400, "Prazo de 24 horas para desfazer encerrado")
    from routes_meucrm import crm_cfg
    primeira = ((await crm_cfg())["colunas"] or [{"id": "novo"}])[0]["id"]
    rem, mantidos = [], []
    async for ld in db.leads.find({"id": {"$in": r["leads"]}, "importacao_id": iid}, {"_id": 0}):
        com_agenda = await db.agenda.find_one({"lead_id": ld["id"], "origem": {"$ne": "fu_padrao"}}, {"_id": 1})
        if _movimentado(ld) or ld.get("crm_etapa") != primeira or com_agenda:
            mantidos.append(ld["nome"])
        else:
            rem.append(ld["id"])
    await db.agenda.delete_many({"lead_id": {"$in": rem}, "origem": "fu_padrao"})
    await db.fu_eventos.delete_many({"lead_id": {"$in": rem}})
    await db.leads.delete_many({"id": {"$in": rem}})
    await db.importacoes.update_one({"id": iid}, {"$set": {"desfeita": {"por": user["name"], "em": iso(), "removidos": len(rem), "mantidos": mantidos}}})
    await audit(user, "lead.importacao_desfeita", "importacao", iid, {"removidos": len(rem), "mantidos": len(mantidos)})
    return {"removidos": len(rem), "mantidos": mantidos}


# ---------------- TERMÔMETRO ----------------
class TermoIn(BaseModel):
    valor: str
    obs: str = ""


async def _pode_termo(ld, user):
    if "leads.termometro" not in user["permissions"]:
        return False
    if ld.get("corretor_id") == user["id"] or user["role"] in ("ADMIN", "GERENTE_ADM"):
        return True
    return user["role"] in ("SUPERVISOR", "GERENTE", "DIRETOR") and ld.get("corretor_id") in await subordinate_ids(user["id"])


@router.put("/leads/{lid}/termometro")
async def set_termo(lid: str, body: TermoIn, user=Depends(get_current_user)):
    if body.valor not in TERMO:
        raise HTTPException(400, "Termômetro inválido")
    ld = await db.leads.find_one({"id": lid}, {"_id": 0, "id": 1, "corretor_id": 1, "termometro": 1})
    if not ld:
        raise HTTPException(404, "Lead não encontrado")
    if not await _pode_termo(ld, user):
        raise HTTPException(403, "Somente o corretor responsável e a cadeia superior alteram o termômetro")
    de = (ld.get("termometro") or {}).get("valor") or "nao_avaliado"
    t = {"valor": body.valor, "em": iso(), "por": user["name"]}
    await db.leads.update_one({"id": lid}, {"$set": {"termometro": t, "termometro_lembrete": None},
                                            "$push": {"termometro_hist": {**t, "de": de, "para": body.valor, "obs": body.obs.strip()[:500]},
                                                      "historico": hist(user, f"Termômetro: {TERMO[de]} → {TERMO[body.valor]}" + (f" – {body.obs.strip()[:500]}" if body.obs.strip() else ""))}})
    from fu_efetividade import termometro_mudou
    await termometro_mudou(lid, de, body.valor)
    return t


@router.get("/termometro/relatorio")
async def termo_rel(de: Optional[str] = None, ate: Optional[str] = None, user=Depends(require("leads.ver"))):
    from routes_leads import lead_scope
    f = {**(await lead_scope(user)), "encerrado": None, "corretor_id": {"$ne": None}}
    if user["role"] in ("CORRETOR", "SDR"):
        f["corretor_id"] = user["id"]
    tot, por_c, por_p, evol = {k: 0 for k in TERMO}, {}, {}, {}
    de, ate = de or (date.today() - timedelta(days=30)).isoformat(), (ate or date.today().isoformat()) + "T99"
    async for ld in db.leads.find(f, {"_id": 0, "termometro": 1, "termometro_hist": 1, "corretor_nome": 1, "produto": 1}):
        v = (ld.get("termometro") or {}).get("valor") or "nao_avaliado"
        tot[v] += 1
        por_c.setdefault(ld.get("corretor_nome") or "-", {k: 0 for k in TERMO})[v] += 1
        por_p.setdefault((ld.get("produto") or {}).get("nome") or "-", {k: 0 for k in TERMO})[v] += 1
        for h in ld.get("termometro_hist") or []:
            if de <= (h.get("em") or "") <= ate and h.get("de") != h.get("para"):
                k = f"{TERMO.get(h.get('de') or 'nao_avaliado')} → {TERMO.get(h['para'])}"
                evol[k] = evol.get(k, 0) + 1
    return {"total": tot, "por_corretor": por_c, "por_produto": por_p, "evolucao": dict(sorted(evol.items(), key=lambda x: -x[1])), "de": de, "ate": ate[:10]}


async def termometro_tick():
    """Lembrete diário único ao corretor com os leads sem atualização do termômetro há X dias."""
    hoje = date.today().isoformat()
    if (await db.settings.find_one({"id": "termometro_tick"}, {"_id": 0}) or {}).get("dia") == hoje:
        return
    await db.settings.update_one({"id": "termometro_tick"}, {"$set": {"dia": hoje}}, upsert=True)
    lim = (datetime.fromisoformat(iso()) - timedelta(days=(await imp_cfg())["termometro_dias"])).isoformat()
    por = {}
    async for ld in db.leads.find({"encerrado": None, "corretor_id": {"$ne": None}, "status": {"$nin": ["perdido", "convertido"]},
                                   "$or": [{"termometro.em": {"$lt": lim}}, {"termometro": None, "created_at": {"$lt": lim}}, {"termometro": {"$exists": False}, "created_at": {"$lt": lim}}]},
                                  {"_id": 0, "nome": 1, "corretor_id": 1}):
        por.setdefault(ld["corretor_id"], []).append(ld["nome"])
    for uid, ns in por.items():
        await notify("lead.termometro", "Atualizar termômetro dos leads", f"{len(ns)} lead(s) sem atualização do termômetro: {', '.join(ns[:10])}{'…' if len(ns) > 10 else ''}",
                     None, extra_users=[uid], link="/meu-crm", admins=False, chave=f"termometro|{uid}|{hoje}")

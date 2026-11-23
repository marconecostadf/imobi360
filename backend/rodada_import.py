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
CAMPOS = ["nome", "telefone", "data", "anotacao", "termometro"]
SUGESTAO = {"nome": ["nome", "cliente", "lead", "contato"], "telefone": ["telefone", "celular", "whatsapp", "whats", "fone", "tel", "cel"],
            "data": ["data", "cadastro", "dt"], "anotacao": ["obs", "observa", "anota", "nota", "coment"], "termometro": ["termometro", "temperatura", "temp", "calor"]}


def _norm(s):
    import unicodedata
    return "".join(c for c in unicodedata.normalize("NFD", str(s or "").lower()) if unicodedata.category(c) != "Mn").strip()


async def imp_cfg():
    d = await db.settings.find_one({"id": "importacao_cfg"}, {"_id": 0}) or {}
    return {k: int(d.get(k) or v) for k, v in CFG_PADRAO.items()}


@router.get("/importacao/config")
async def get_cfg(user=Depends(get_current_user)):
    return await imp_cfg()


@router.put("/importacao/config")
async def put_cfg(body: dict, user=Depends(require("importacao.config"))):
    try:
        d = {k: int(body.get(k, v)) for k, v in (await imp_cfg()).items()}
    except (TypeError, ValueError):
        raise HTTPException(400, "Valores inválidos")
    if not (1 <= d["max_linhas"] <= 5000 and 1 <= d["fu_por_dia"] <= 500 and 1 <= d["termometro_dias"] <= 60):
        raise HTTPException(400, "Limites: linhas 1–5000, follow-ups/dia 1–500, termômetro 1–60 dias")
    await db.settings.update_one({"id": "importacao_cfg"}, {"$set": {**d, "atualizado_por": user["name"], "atualizado_em": iso()}}, upsert=True)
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
def _tel(v):
    d = only_digits(_txt(v))
    if d.startswith("00"):
        d = d[2:]
    if d.startswith("55") and len(d) in (12, 13):
        d = d[2:]
    if d.startswith("0") and len(d) in (11, 12):
        d = d[1:]
    if len(d) not in (10, 11) or d[:2] in ("00", "01", "02", "03", "04", "05", "06", "07", "08", "09", "10") or (len(d) == 11 and d[2] != "9"):
        return None
    return d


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
    col = lambda r, k: r[int(body.mapa[k])] if body.mapa.get(k) not in (None, "") and int(body.mapa[k]) < len(r) else None
    hoje = date.today()
    out, vistos = [], set()
    from lead_reentrada import achar
    for i, r in enumerate(aba["linhas"]):
        n = aba["cabecalho_linha"] + 1 + i
        nome = _txt(col(r, "nome")).upper()
        tel = _tel(col(r, "telefone"))
        d, inval = _data(col(r, "data"))
        x = {"linha": n, "nome": nome, "telefone": tel or _txt(col(r, "telefone")), "telefone_e164": f"+55{tel}" if tel else None,
             "data": (d or hoje).isoformat(), "anotacao": _txt(col(r, "anotacao"))[:5000], "termometro": _termo(col(r, "termometro")), "avisos": []}
        if inval:
            x["avisos"].append("data inválida: usada a data da importação")
        if not nome:
            x.update(status="rejeitada", motivo="nome vazio")
        elif not tel:
            x.update(status="rejeitada", motivo="telefone inválido")
        elif tel in vistos:
            x.update(status="rejeitada", motivo="linha repetida na planilha (importada uma só vez)")
        else:
            vistos.add(tel)
            ex = await achar(tel, "")
            if ex and ex.get("corretor_id") == c["id"]:
                x.update(status="existente", motivo="Já existente", lead_id=ex["id"])
            elif ex:
                x.update(status="outro", motivo="Lead já cadastrado no sistema", _lead=ex["id"], _dono=ex.get("corretor_id"))
            else:
                x.update(status="novo", motivo="")
        out.append(x)
    res = {"novos": sum(1 for x in out if x["status"] == "novo"), "existentes": sum(1 for x in out if x["status"] == "existente"),
           "erros": sum(1 for x in out if x["status"] in ("rejeitada", "outro"))}
    return t, c, prod, out, res


def _publico(x):
    return {k: v for k, v in x.items() if not k.startswith("_")}


@router.post("/importacao/validar")
async def validar(body: ImportIn, user=Depends(require("leads.importar"))):
    t, c, prod, out, res = await _analisar(body, user)
    return {"resumo": res, "mensagem": f"{res['novos']} leads novos serão importados, {res['existentes']} já existentes, {res['erros']} com erro",
            "corretor": c["name"], "produto": prod["nome"], "linhas": [_publico(x) for x in out]}


def _dia_util(d, n):
    k = 0
    while k < n:
        d += timedelta(days=1)
        if d.weekday() < 5:
            k += 1
    return d


@router.post("/importacao/confirmar")
async def confirmar(body: ImportIn, user=Depends(require("leads.importar"))):
    t, c, prod, out, res = await _analisar(body, user)
    from routes_origens import garantir_origem
    from rodada_crm import _agendar, _seq_do_lead, fu_cfg
    origem = await garantir_origem(ORIGEM)
    iid = new_id()
    primeira = "novo"
    try:
        from routes_meucrm import crm_cfg
        primeira = ((await crm_cfg())["colunas"] or [{"id": "novo"}])[0]["id"]
    except Exception:
        pass
    cfg = await imp_cfg()
    fcfg = await fu_cfg()
    criados, n_fu = [], 0
    for x in out:
        if x["status"] == "novo":
            lid = new_id()
            criado = f"{x['data']}T12:00:00+00:00"
            obs = [{"id": new_id(), "data": iso(), "autor_id": user["id"], "autor": user["name"], "texto": x["anotacao"]}] if x["anotacao"] else []
            termo = {"valor": x["termometro"], "em": iso(), "por": user["name"]}
            d = {"id": lid, "nome": x["nome"], "email": "", "telefone": x["telefone"], "telefone_e164": x["telefone_e164"],
                 "produto": {"id": prod["id"], "nome": prod["nome"], "imovel_id": None, "imovel_nome": None}, "origem": origem, "status": "atribuido",
                 "corretor_id": c["id"], "corretor_nome": c["name"], "proprio": True, "plantao": None, "crm_etapa": primeira, "encerrado": None,
                 "created_by": user["id"], "created_at": criado, "importado_em": iso(), "importacao_id": iid, "observacoes": obs,
                 "termometro": termo, "termometro_hist": [{**termo, "de": None, "para": x["termometro"], "obs": "Importação de planilha"}] if x["termometro"] != "nao_avaliado" else [],
                 "fu_padrao": None, "historico": [hist(user, f"Lead importado por planilha ({t['arquivo']}) por {user['name']} para {c['name']} – produto {prod['nome']}")]}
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
            await db.leads.update_one({"id": x["lead_id"]}, {"$push": {"historico": hist(user, f"Nova entrada – {ORIGEM} ({t['arquivo']}) – produto {prod['nome']}"),
                                                                     "entradas": {"em": iso(), "origem": ORIGEM, "produto": prod["nome"]}}})
    outros = [x for x in out if x["status"] == "outro"]
    if outros:
        g = await manager_of(c["id"])
        nomes = {u["id"]: u["name"] async for u in db.users.find({"id": {"$in": [x["_dono"] for x in outros if x.get("_dono")]}}, {"_id": 0, "id": 1, "name": 1})}
        lista = "; ".join(f"{x['nome']} ({x['telefone']}) – com {nomes.get(x.get('_dono'), 'sem corretor')}" for x in outros[:20])
        await notify("lead.duplicado", "Importação: leads já cadastrados com outro corretor",
                     f"{user['name']} importou para {c['name']} {len(outros)} lead(s) que já existem no sistema: {lista}{'…' if len(outros) > 20 else ''}",
                     None, extra_users=[g["id"]] if g else None, link="/leads", admins=not g)
    rel = {"id": iid, "arquivo": t["arquivo"], "aba": body.aba, "por_id": user["id"], "por": user["name"], "corretor_id": c["id"], "corretor_nome": c["name"],
           "produto": prod["nome"], "em": iso(), "resumo": res, "leads": criados, "linhas": [_publico(x) for x in out], "desfeita": None}
    await db.importacoes.insert_one(dict(rel))
    await db.import_tmp.delete_one({"id": body.tmp_id})
    await audit(user, "lead.importacao", "importacao", iid, {"arquivo": t["arquivo"], "corretor": c["name"], "produto": prod["nome"], **res})
    return {k: v for k, v in rel.items() if k != "_id"}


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
    ws.append(["Linha", "Nome", "Telefone", "Data", "Anotação", "Termômetro", "Situação", "Motivo / aviso"])
    sit = {"novo": "Importada", "existente": "Já existente", "outro": "Não importada", "rejeitada": "Rejeitada"}
    for x in sorted(r["linhas"], key=lambda x: x["status"] == "novo"):
        ws.append([x["linha"], x["nome"], x["telefone"], x["data"], x["anotacao"], TERMO.get(x["termometro"]), sit[x["status"]], "; ".join([m for m in [x.get("motivo")] + x.get("avisos", []) if m])])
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

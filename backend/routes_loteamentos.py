import io
import os
import csv
import asyncio
import re
import logging
from typing import List, Optional
from html import escape

from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form, Response
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, ConfigDict

from core import db, iso, new_id, get_current_user, require, require_any, audit, notify, store_file, read_file, ai_extract_json, remetente, purge_file
from calc import calcular, brl, r2, DEFAULT_RULES
from routes_people import ai_read
import tabelas_pdf
import tabelas_vale_sol

PT = {"locale": "pt", "strength": 1}
OPCIONAIS_NUM = ("entrada_imobiliaria_pct",)  # número ou vazio (= não configurado); guardado como texto


def natkey(s):
    """Ordem natural: 1, 2, 10; 92A, 92B, 92D."""
    return [(0, int(t), "") if t.isdigit() else (1, 0, t.upper()) for t in re.findall(r"\d+|\D+", str(s or ""))]

router = APIRouter()


async def get_lot(lid):
    l = await db.loteamentos.find_one({"id": lid}, {"_id": 0})
    if not l:
        raise HTTPException(404, "Loteamento não encontrado")
    return l


# Lote que saiu da tabela publicada: fica guardado (fora_tabela) e some do espelho; as vendas registradas continuam nas reservas.
VISIVEL = {"fora_tabela": {"$ne": True}}
CONTA = {"$or": [VISIVEL, {"status": "vendido"}]}  # nos totais, o vendido que saiu da tabela continua contando como vendido


async def arquivar_saidos(lid):
    """Tira do espelho os lotes que saíram da tabela, menos os reservados (saem quando a reserva acabar)."""
    q = {"loteamento_id": lid, "saiu_tabela": True, **VISIVEL}
    await db.lots.update_many({**q, "status": "vendido"}, {"$set": {"fora_tabela": True, "updated_at": iso()}})
    await db.lots.update_many({**q, "status": {"$nin": ["reservado", "vendido"]}}, {"$set": {"fora_tabela": True, "status": "indisponivel", "updated_at": iso()}})


async def stats_for(lid):
    await arquivar_saidos(lid)
    pipe = [{"$match": {"loteamento_id": lid, **CONTA}}, {"$group": {"_id": "$status", "n": {"$sum": 1}}}]
    out = {"disponivel": 0, "reservado": 0, "vendido": 0, "indisponivel": 0, "bloqueado": 0}
    async for g in db.lots.aggregate(pipe):
        out[g["_id"]] = g["n"]
    return out


async def minimos(l):
    lot = await db.lots.find_one({"loteamento_id": l["id"], "status": "disponivel", **VISIVEL}, {"_id": 0}, sort=[("valor_final", 1)])
    if not lot:
        return None
    res = calcular(l["motor"], lot, l["regras"], {})
    parcelas = [s["valor"] for p in res["planos"] for s in p["series"][:1] if s["valor"]]
    return {"a_partir_de": lot["valor_final"], "entrada_minima": res["entrada"]["total"],
            "parcela_minima": min(parcelas) if parcelas else None}


def espelho_ligado(l, tem_lotes):
    """Produto aparece no Espelho? Vale a marcação "Usa espelho de vendas" do cadastro do produto.
    Produto antigo, que ainda não tem a marcação, segue como estava: ligado se já tem lotes ou tabela."""
    v = l.get("usa_espelho")
    return bool(tem_lotes) if v is None else bool(v)


async def _tem_lotes(lid):
    return bool(await db.lots.count_documents({"loteamento_id": lid}, limit=1) or await db.price_tables.count_documents({"loteamento_id": lid}, limit=1))


@router.get("/espelho/ativo")
async def espelho_ativo(user=Depends(get_current_user)):
    """Algum produto ativo usa o espelho? Se nenhum usa, o menu Espelho não aparece."""
    items = await db.loteamentos.find({"desativado": {"$in": [None, False]}}, {"_id": 0, "id": 1, "parent_id": 1, "usa_espelho": 1}).to_list(500)
    pais = {l.get("parent_id") for l in items if l.get("parent_id")}
    for l in items:
        if l["id"] in pais:
            continue  # produto principal com subdivisões: o espelho é de cada subdivisão
        if l.get("usa_espelho") is True or (l.get("usa_espelho") is None and await _tem_lotes(l["id"])):
            return {"ativo": True}
    return {"ativo": False}


@router.get("/loteamentos")
async def list_loteamentos(desativados: bool = False, user=Depends(require("loteamentos.ver"))):
    items = await db.loteamentos.find({"desativado": {"$nin": [None, False]}} if desativados else {"desativado": {"$in": [None, False]}}, {"_id": 0}).collation(PT).sort("nome", 1).to_list(500)
    tab = {t["loteamento_id"]: t for t in await db.price_tables.find({"status": "publicada"}, {"_id": 0, "items": 0, "diff": 0}).to_list(500)}
    for l in items:
        l["stats"] = await stats_for(l["id"])
        l["tabela_vigente"] = tab.get(l["id"])
        l["minimos"] = await minimos(l) if l["tabela_vigente"] else None
        l["espelho_ligado"] = espelho_ligado(l, l["tabela_vigente"] or any(l["stats"].values()) or (l.get("usa_espelho") is None and await _tem_lotes(l["id"])))
    return items


@router.get("/loteamentos/{lid}")
async def get_loteamento(lid: str, user=Depends(require("loteamentos.ver"))):
    await sincronizar_ponto_plantao(lid)
    l = await get_lot(lid)
    l["stats"] = await stats_for(lid)
    l["minimos"] = await minimos(l)
    l["subdivisoes"] = await db.loteamentos.find({"parent_id": lid}, {"_id": 0, "id": 1, "nome": 1, "proprietaria": 1, "motor": 1, "desativado": 1}).collation(PT).sort("nome", 1).to_list(50)
    l["principal"] = await db.loteamentos.find_one({"id": l["parent_id"]}, {"_id": 0, "id": 1, "nome": 1}) if l.get("parent_id") else None
    l["tem_lotes"] = await _tem_lotes(lid)
    l["espelho_ligado"] = espelho_ligado(l, l["tem_lotes"])
    return l


class LoteamentoIn(BaseModel):
    model_config = ConfigDict(extra="allow")
    nome: str
    motor: str = "padrao"
    organizacao: str = "Quadra"
    parent_id: Optional[str] = None


# Subdivisões (ex.: Reserva do Vale › Mirante, Brisas; Unique › One, Two): um nível só.
# O produto principal agrupa; tabela, lotes e regras ficam em cada subdivisão.
HERDA_DO_PRINCIPAL = ("cidade", "uf", "loteadora", "coligada", "proprietaria", "endereco", "lat", "lng", "contatos")


async def _valida_principal(parent_id, filho_id=None):
    """Confere se `parent_id` pode receber subdivisões (e se `filho_id` pode ir para baixo dele)."""
    pai = await db.loteamentos.find_one({"id": parent_id}, {"_id": 0})
    if not pai:
        raise HTTPException(400, "Produto principal não encontrado")
    if filho_id and filho_id == parent_id:
        raise HTTPException(400, "O produto não pode ser subdivisão dele mesmo")
    if pai.get("parent_id"):
        raise HTTPException(400, f"{pai['nome']} já é subdivisão de outro produto. Escolha o produto principal.")
    if await db.lots.count_documents({"loteamento_id": parent_id}, limit=1) or await db.price_tables.count_documents({"loteamento_id": parent_id}, limit=1):
        raise HTTPException(400, f"{pai['nome']} já tem tabela/lotes cadastrados, então não pode virar produto principal. "
                                 f"Crie um produto principal (ex.: só \"Unique\") e coloque {pai['nome']} e as outras partes como subdivisões dele.")
    if filho_id and await db.loteamentos.find_one({"parent_id": filho_id}, {"_id": 0, "id": 1}):
        raise HTTPException(400, "Este produto já tem subdivisões, por isso não pode virar subdivisão de outro.")
    return pai


@router.post("/loteamentos")
async def create_loteamento(body: LoteamentoIn, user=Depends(require("loteamentos.gerenciar"))):
    from seed import _lot
    if not body.nome.strip():
        raise HTTPException(400, "Informe o nome")
    pai = await _valida_principal(body.parent_id) if body.parent_id else None
    d = _lot(body.nome.strip(), body.motor, body.organizacao, parent_id=body.parent_id or None)
    if pai:  # a subdivisão nasce com os dados do principal (dá para mudar depois)
        d.update({k: pai.get(k) for k in HERDA_DO_PRINCIPAL if pai.get(k) not in (None, "")})
    extra = body.model_dump()
    for k in ("nome", "motor", "organizacao", "parent_id", "regras", "id"):
        extra.pop(k, None)
    d.update(extra)
    await db.loteamentos.insert_one(dict(d))
    await audit(user, "loteamento.criado", "loteamento", d["id"], {"nome": d["nome"]})
    return {"id": d["id"]}


@router.put("/loteamentos/{lid}")
async def update_loteamento(lid: str, body: LoteamentoIn, user=Depends(require("loteamentos.gerenciar"))):
    cur = await get_lot(lid)
    d = body.model_dump()
    for k in ("id", "regras", "arquivos", "stats", "minimos", "subdivisoes", "tabela_vigente", "created_at", "historico_localizacao", "localizacao_em", "localizacao_por", "localizacao_precisao_m",
              "localizacoes", "parent_id", "principal", "tem_lotes", "espelho_ligado", "lat", "lng"):  # lat/lng: só pelas Localizações (ponto do plantão)  # parent_id muda só por PUT /loteamentos/{lid}/principal
        d.pop(k, None)
    if d.get("motor") != cur["motor"]:
        regras = dict(cur["regras"])
        for k, v in DEFAULT_RULES.get(d["motor"], {}).items():
            regras.setdefault(k, v)
        d["regras"] = regras
    await db.loteamentos.update_one({"id": lid}, {"$set": d})
    await audit(user, "loteamento.atualizado", "loteamento", lid)
    return {"ok": True}


class PrincipalIn(BaseModel):
    parent_id: Optional[str] = None  # vazio = volta a ser produto principal (sai da subdivisão)
    migrar: bool = False  # confirma levar as ligações (leads, roletas, plantão, links...) para o produto principal


async def ligacoes_produto(lid):
    """Onde o produto é usado como produto de lista (só produto principal aparece nessas listas)."""
    return {
        "leads": await db.leads.count_documents({"produto.id": lid}),
        "roletas": await db.roletas.count_documents({"produto_id": lid}),
        "locais": await db.plantao_locais.count_documents({"empreendimento_id": lid}),
        "corretores": await db.users.count_documents({"produto.itens": lid}),
        "links": await db.links_contato.count_documents({"produto_id": lid}),
        "mapeamentos": await db.origem_mapeamentos.count_documents({"produto_id": lid}),
        "modelos": await db.cadastro_modelos.count_documents({"padrao_produtos": lid}),
    }


ROTULOS_LIGACAO = {"leads": "lead(s)", "roletas": "roleta(s)", "locais": "local(is) de plantão", "corretores": "corretor(es) com foco nele",
                   "links": "link(s) de captação", "mapeamentos": "mapeamento(s) de origem", "modelos": "modelo(s) de cadastro"}


async def detalhes_ligacoes(lid, pai=None):
    """Lista (com nomes) do que será levado para o principal — mostrada antes de confirmar."""
    nomes = lambda c, f, campo="nome": db[c].find(f, {"_id": 0, campo: 1}).to_list(50)
    filho = await db.loteamentos.find_one({"id": lid}, {"_id": 0, "lat": 1, "lng": 1}) or {}
    ponto = None
    if filho.get("lat") is not None and await db.plantao_locais.count_documents({"empreendimento_id": lid, "ponto_proprio": {"$ne": True}}):
        tem_pai = pai and pai.get("lat") is not None
        ponto = (f"Os plantões passam a usar a localização de {pai['nome']} ({pai['lat']}, {pai['lng']})." if tem_pai
                 else f"{pai['nome'] if pai else 'O principal'} ainda não tem localização: recebe a deste produto ({filho['lat']}, {filho['lng']}) para o GPS do plantão continuar igual.")
    return {"roletas": [x.get("nome") for x in await nomes("roletas", {"produto_id": lid})],
            "locais": [x.get("nome") for x in await nomes("plantao_locais", {"empreendimento_id": lid})],
            "links": [x.get("nome") or x.get("titulo") or x.get("codigo") for x in await db.links_contato.find({"produto_id": lid}, {"_id": 0}).to_list(50)],
            "mapeamentos": [f"{x.get('canal') or ''} {x.get('chave') or x.get('valor') or ''}".strip() for x in await db.origem_mapeamentos.find({"produto_id": lid}, {"_id": 0}).to_list(50)],
            "corretores": [x.get("name") for x in await nomes("users", {"produto.itens": lid}, "name")],
            "ponto": ponto}


def resumo_ligacoes(c):
    return ", ".join(f"{n} {ROTULOS_LIGACAO[k]}" for k, n in c.items() if n)


async def migrar_para_principal(filho, pai):
    """Leva tudo que aponta para o produto (agora subdivisão) para o produto principal, sem perder nada.
    O lead guarda de qual subdivisão veio (produto.subdivisao_id/nome). Grava o que mudou para poder conferir/desfazer."""
    fid, pid = filho["id"], pai["id"]
    ids = {}
    ids["leads"] = [x["id"] async for x in db.leads.find({"produto.id": fid}, {"_id": 0, "id": 1})]
    if ids["leads"]:
        await db.leads.update_many({"produto.id": fid}, {"$set": {"produto.id": pid, "produto.nome": pai["nome"], "produto.subdivisao_id": fid, "produto.subdivisao_nome": filho["nome"]}})
    ids["roletas"] = [x["id"] async for x in db.roletas.find({"produto_id": fid}, {"_id": 0, "id": 1})]
    await db.roletas.update_many({"produto_id": fid}, {"$set": {"produto_id": pid, "produto_nome": pai["nome"]}})
    ids["locais"] = [x["id"] async for x in db.plantao_locais.find({"empreendimento_id": fid}, {"_id": 0, "id": 1})]
    await db.plantao_locais.update_many({"empreendimento_id": fid}, {"$set": {"empreendimento_id": pid}})
    ids["corretores"] = [x["id"] async for x in db.users.find({"produto.itens": fid}, {"_id": 0, "id": 1})]
    if ids["corretores"]:
        await db.users.update_many({"produto.itens": fid}, {"$addToSet": {"produto.itens": pid}})
        await db.users.update_many({"produto.itens": fid}, {"$pull": {"produto.itens": fid}})
    ids["links"] = [x["id"] async for x in db.links_contato.find({"produto_id": fid}, {"_id": 0, "id": 1})]
    await db.links_contato.update_many({"produto_id": fid}, {"$set": {"produto_id": pid, "produto_nome": pai["nome"]}})
    ids["mapeamentos"] = [x["id"] async for x in db.origem_mapeamentos.find({"produto_id": fid}, {"_id": 0, "id": 1})]
    await db.origem_mapeamentos.update_many({"produto_id": fid}, {"$set": {"produto_id": pid, "produto_nome": pai["nome"]}})
    ids["modelos"] = [x["id"] async for x in db.cadastro_modelos.find({"padrao_produtos": fid}, {"_id": 0, "id": 1})]
    if ids["modelos"]:
        await db.cadastro_modelos.update_many({"padrao_produtos": fid}, {"$addToSet": {"padrao_produtos": pid}})
        await db.cadastro_modelos.update_many({"padrao_produtos": fid}, {"$pull": {"padrao_produtos": fid}})
    # Interesse (selo do lead): o do produto passa a ser o do principal
    ci = await db.interesses.find_one({"produto_id": fid}, {"_id": 0})
    pi = await db.interesses.find_one({"produto_id": pid}, {"_id": 0})
    if ci and not pi:
        await db.interesses.update_one({"id": ci["id"]}, {"$set": {"produto_id": pid, "nome": pai["nome"], "ativo": True}})
        await db.leads.update_many({"interesse.id": ci["id"]}, {"$set": {"interesse.produto_id": pid, "interesse.nome": pai["nome"]}})
    elif ci and pi:
        from interesses import selo
        await db.leads.update_many({"interesse.id": ci["id"]}, {"$set": {"interesse": selo(pi)}})
        await db.interesses.update_one({"id": ci["id"]}, {"$set": {"ativo": False}})
    ids["interesse"] = ci["id"] if ci else None
    if ids["locais"] and filho.get("lat") is not None and pai.get("lat") is None:
        await db.loteamentos.update_one({"id": pid}, {"$set": {"lat": filho["lat"], "lng": filho["lng"], "localizacao_em": iso(), "localizacao_por": f"herdada de {filho['nome']}"},
                                                      "$push": {"historico_localizacao": {"em": iso(), "por": "Sistema", "de": None, "para": [filho["lat"], filho["lng"]], "origem": f"herdada de {filho['nome']} (virou subdivisão)"}}})
        ids["ponto_herdado"] = [filho["lat"], filho["lng"]]
    plantao = await db.roletas.count_documents({"tipo": "plantao", "produto_id": pid})
    aviso = f"{pai['nome']} ficou com {plantao} roletas de plantão; deixe só uma ativa em Roletas." if plantao > 1 else None
    await db.subdivisao_migracoes.insert_one({"id": new_id(), "filho_id": fid, "filho_nome": filho["nome"], "pai_id": pid, "pai_nome": pai["nome"], "ids": ids, "em": iso()})
    return ids, aviso


@router.put("/loteamentos/{lid}/principal")
async def definir_principal(lid: str, body: PrincipalIn, user=Depends(require("loteamentos.gerenciar"))):
    """Coloca um produto já cadastrado como subdivisão de outro (ex.: Unique One e Unique Two dentro de Unique) ou tira dela.
    Se o produto já está em uso (leads, roleta, plantão, links...), pede confirmação e leva essas ligações para o principal."""
    cur = await get_lot(lid)
    novo = body.parent_id or None
    if novo == (cur.get("parent_id") or None):
        return {"ok": True}
    pai = await _valida_principal(novo, lid) if novo else None
    migrado, aviso = None, None
    if pai and not cur.get("parent_id"):
        c = await ligacoes_produto(lid)
        if any(c.values()) and not body.migrar:
            raise HTTPException(409, {"code": "produto_em_uso", "ligacoes": c, "detalhes": await detalhes_ligacoes(lid, pai),
                                      "message": f"{cur['nome']} já está em uso ({resumo_ligacoes(c)}). Ao virar subdivisão, tudo isso passa para {pai['nome']} "
                                                 f"(os leads guardam que vieram de {cur['nome']}). Confirma?"})
        if any(c.values()):
            migrado, aviso = await migrar_para_principal(cur, pai)
    await db.loteamentos.update_one({"id": lid}, {"$set": {"parent_id": novo}})
    antes = (await db.loteamentos.find_one({"id": cur["parent_id"]}, {"_id": 0, "nome": 1}) or {}).get("nome") if cur.get("parent_id") else None
    await audit(user, "loteamento.subdivisao", "loteamento", lid, {"nome": cur["nome"], "principal_antes": antes, "principal_agora": pai["nome"] if pai else None,
                                                                    "migrado": {k: (v[:500] if isinstance(v, list) and k != "ponto_herdado" else v) for k, v in migrado.items()} if migrado else None})
    cont = {k: (len(v) if k != "ponto_herdado" and isinstance(v, list) else v) for k, v in (migrado or {}).items()} if migrado else None
    return {"ok": True, "migrado": cont, "aviso": aviso}


GESTAO_LOCAL = ("GERENTE", "GERENTE_ADM", "DIRETOR", "ADMIN")


class LocalizacaoProdutoIn(BaseModel):
    lat: float
    lng: float
    precisao: Optional[float] = None  # precisão do GPS na coleta (metros)


@router.put("/loteamentos/{lid}/localizacao")
async def atualizar_localizacao_produto(lid: str, body: LocalizacaoProdutoIn, user=Depends(get_current_user)):
    """Gerente e acima gravam a localização do produto pelo GPS do celular (pode coletar de novo quantas vezes precisar)."""
    perms = set(user.get("permissions") or [])
    if user["role"] not in GESTAO_LOCAL and user.get("perfil") not in GESTAO_LOCAL and not perms & {"loteamentos.gerenciar", "escala.gerenciar"}:
        raise HTTPException(403, "Somente Gerente, Gerente Administrativo, Diretor ou ADMINISTRADOR atualiza a localização do produto")
    if not (-90 <= body.lat <= 90 and -180 <= body.lng <= 180):
        raise HTTPException(400, "Latitude/longitude inválidas")
    l = await db.loteamentos.find_one({"id": lid}, {"_id": 0, "id": 1, "nome": 1, "lat": 1, "lng": 1})
    if not l:
        raise HTTPException(404, "Loteamento não encontrado")
    prec = round(body.precisao) if body.precisao is not None else None
    st = {"lat": round(body.lat, 6), "lng": round(body.lng, 6), "localizacao_em": iso(), "localizacao_por": user["name"], "localizacao_precisao_m": prec}
    hist = {"data": st["localizacao_em"], "usuario": user["name"], "de": [l.get("lat"), l.get("lng")], "para": [st["lat"], st["lng"]], "precisao_m": prec}
    await db.loteamentos.update_one({"id": lid}, {"$set": st, "$push": {"historico_localizacao": {"$each": [hist], "$slice": -50}}})
    await audit(user, "loteamento.localizacao", "loteamento", lid, {"nome": l.get("nome"), "de": hist["de"], **st})
    await sincronizar_ponto_plantao(lid)
    return st


# Uma rotina só (pedido do Marcone, 16/12/2026): as localizações coletadas pelo gerente servem para a escala E para o cliente.
# O ponto do plantão (lat/lng do produto, usado no "Estou no plantão" e em Escala → Locais) é a localização marcada
# com plantao=True na lista de localizações do produto. Esta função mantém as duas coisas sempre iguais.
def _num(v):
    try:
        return None if v in (None, "") else float(v)
    except (TypeError, ValueError):
        return None


async def gravar_ponto_produto(lid, lat, lng, precisao, user_name, origem=None):
    """Grava o ponto do plantão no produto (lat/lng) com histórico, como a antiga coleta do produto fazia."""
    l = await db.loteamentos.find_one({"id": lid}, {"_id": 0, "lat": 1, "lng": 1})
    if l is None or (_num(l.get("lat")), _num(l.get("lng"))) == (lat, lng):
        return
    st = {"lat": lat, "lng": lng, "localizacao_em": iso(), "localizacao_por": user_name, "localizacao_precisao_m": precisao}
    hist = {"data": st["localizacao_em"], "usuario": user_name, "de": [l.get("lat"), l.get("lng")], "para": [lat, lng], "precisao_m": precisao}
    if origem:
        hist["origem"] = origem
    await db.loteamentos.update_one({"id": lid}, {"$set": st, "$push": {"historico_localizacao": {"$each": [hist], "$slice": -50}}})


async def sincronizar_ponto_plantao(lid):
    """Deixa o ponto do plantão do produto e a localização marcada como plantão iguais.
    - produto com ponto e nenhuma marcada: marca a localização de mesmo ponto ou cria "Stand <produto>" (produtos antigos);
    - marcada diferente do ponto do produto (ponto mudou por outro caminho, ex. gerente corrigiu pelo GPS do corretor): a marcada acompanha;
    - marcada e produto sem ponto: o produto recebe o ponto da marcada."""
    l = await db.loteamentos.find_one({"id": lid}, {"_id": 0, "id": 1, "nome": 1, "lat": 1, "lng": 1, "localizacoes": 1,
                                                    "localizacao_em": 1, "localizacao_por": 1, "localizacao_precisao_m": 1})
    if not l:
        return
    locs = list(l.get("localizacoes") or [])
    lat, lng = _num(l.get("lat")), _num(l.get("lng"))
    tem = lat is not None and lng is not None and not (lat == 0 and lng == 0)
    marcadas = [o for o in locs if o.get("plantao")]
    mudou = False
    if len(marcadas) > 1:  # só uma pode ser o ponto do plantão
        for o in marcadas[1:]:
            o["plantao"] = False
        marcadas, mudou = marcadas[:1], True
    m = marcadas[0] if marcadas else None
    if tem:
        lat, lng = round(lat, 6), round(lng, 6)
        if m is None:
            m = next((o for o in locs if (o.get("lat"), o.get("lng")) == (lat, lng)), None)
            if m:
                m["plantao"] = True
            else:
                nome = f"Stand {l.get('nome') or ''}".strip()[:60]
                if any((o.get("nome") or "").strip().lower() == nome.lower() for o in locs):
                    nome = f"Plantão {l.get('nome') or ''}".strip()[:60]
                m = {"id": new_id(), "nome": nome, "lat": lat, "lng": lng, "precisao_m": l.get("localizacao_precisao_m"), "obs": "",
                     "em": l.get("localizacao_em") or iso(), "por": l.get("localizacao_por") or "", "plantao": True}
                locs.insert(0, m)
            mudou = True
        elif (m.get("lat"), m.get("lng")) != (lat, lng):
            m.update({"lat": lat, "lng": lng, "precisao_m": l.get("localizacao_precisao_m"), "em": l.get("localizacao_em") or iso(), "por": l.get("localizacao_por") or ""})
            mudou = True
    elif m is not None:
        await gravar_ponto_produto(lid, m["lat"], m["lng"], m.get("precisao_m"), m.get("por") or "Sistema", "localização marcada como ponto do plantão")
    if mudou:
        await db.loteamentos.update_one({"id": lid}, {"$set": {"localizacoes": locs}})


# Localizações nomeadas do produto (ex.: "Stand Unique", "Obras Unique", "Condomínio Unique"): cada uma com o seu ponto,
# para o corretor compartilhar com o cliente pelo WhatsApp. Não mexem no ponto do plantão (lat/lng do produto).
class LocalNomeadoIn(BaseModel):
    nome: str
    lat: float
    lng: float
    precisao: Optional[float] = None
    obs: Optional[str] = None
    plantao: Optional[bool] = None  # é o ponto do plantão (escala e "Estou no plantão")


def pode_local(user):
    perms = set(user.get("permissions") or [])
    if user["role"] not in GESTAO_LOCAL and user.get("perfil") not in GESTAO_LOCAL and not perms & {"loteamentos.gerenciar", "escala.gerenciar"}:
        raise HTTPException(403, "Somente Gerente, Gerente Administrativo, Diretor ou ADMINISTRADOR cadastra localizações do produto")


def valida_local(body: LocalNomeadoIn, outros, ignora=None):
    nome = (body.nome or "").strip()
    if not nome:
        raise HTTPException(400, "Informe o nome da localização (ex.: Stand, Obras, Condomínio)")
    if len(nome) > 60:
        raise HTTPException(400, "Nome da localização muito longo (máximo 60 caracteres)")
    if not (-90 <= body.lat <= 90 and -180 <= body.lng <= 180) or (body.lat == 0 and body.lng == 0):
        raise HTTPException(400, "Latitude/longitude inválidas")
    if any(o["id"] != ignora and (o.get("nome") or "").strip().lower() == nome.lower() for o in outros):
        raise HTTPException(400, f"Já existe uma localização chamada \"{nome}\" neste produto")
    return nome


@router.post("/loteamentos/{lid}/localizacoes")
async def criar_local_nomeado(lid: str, body: LocalNomeadoIn, user=Depends(get_current_user)):
    pode_local(user)
    l = await db.loteamentos.find_one({"id": lid}, {"_id": 0, "id": 1, "nome": 1, "localizacoes": 1})
    if not l:
        raise HTTPException(404, "Loteamento não encontrado")
    atuais = l.get("localizacoes") or []
    if len(atuais) >= 30:
        raise HTTPException(400, "Limite de 30 localizações por produto")
    nome = valida_local(body, atuais)
    item = {"id": new_id(), "nome": nome, "lat": round(body.lat, 6), "lng": round(body.lng, 6),
            "precisao_m": round(body.precisao) if body.precisao is not None else None, "obs": (body.obs or "").strip()[:200],
            "em": iso(), "por": user["name"], "plantao": False}
    await db.loteamentos.update_one({"id": lid}, {"$push": {"localizacoes": item}})
    if body.plantao or not any(o.get("plantao") for o in atuais):  # a primeira localização já vira o ponto do plantão
        await marcar_plantao(lid, item, user)
        item["plantao"] = True
    await audit(user, "loteamento.local_nomeado.criado", "loteamento", lid, {"produto": l.get("nome"), **item})
    return item


async def marcar_plantao(lid, item, user):
    """Marca `item` como o ponto do plantão (desmarca as outras) e leva o ponto dele para o produto."""
    l = await db.loteamentos.find_one({"id": lid}, {"_id": 0, "localizacoes": 1})
    locs = [{**o, "plantao": o["id"] == item["id"]} for o in (l or {}).get("localizacoes") or []]
    await db.loteamentos.update_one({"id": lid}, {"$set": {"localizacoes": locs}})
    await gravar_ponto_produto(lid, item["lat"], item["lng"], item.get("precisao_m"), user["name"], f"localização \"{item['nome']}\"")


@router.put("/loteamentos/{lid}/localizacoes/{loc_id}")
async def editar_local_nomeado(lid: str, loc_id: str, body: LocalNomeadoIn, user=Depends(get_current_user)):
    pode_local(user)
    l = await db.loteamentos.find_one({"id": lid}, {"_id": 0, "id": 1, "nome": 1, "localizacoes": 1})
    if not l:
        raise HTTPException(404, "Loteamento não encontrado")
    atuais = l.get("localizacoes") or []
    cur = next((o for o in atuais if o["id"] == loc_id), None)
    if not cur:
        raise HTTPException(404, "Localização não encontrada")
    nome = valida_local(body, atuais, ignora=loc_id)
    novo = {**cur, "nome": nome, "lat": round(body.lat, 6), "lng": round(body.lng, 6), "obs": (body.obs if body.obs is not None else cur.get("obs") or "").strip()[:200]}
    if (novo["lat"], novo["lng"]) != (cur["lat"], cur["lng"]):
        novo.update({"precisao_m": round(body.precisao) if body.precisao is not None else None, "em": iso(), "por": user["name"]})
    if body.plantao is False and cur.get("plantao"):
        raise HTTPException(400, "Esta é a localização do plantão. Para trocar, marque outra localização como ponto do plantão.")
    await db.loteamentos.update_one({"id": lid, "localizacoes.id": loc_id}, {"$set": {"localizacoes.$": novo}})
    if body.plantao or cur.get("plantao"):
        await marcar_plantao(lid, novo, user)
        novo["plantao"] = True
    await audit(user, "loteamento.local_nomeado.editado", "loteamento", lid, {"produto": l.get("nome"), "antes": cur, "depois": novo})
    return novo


@router.delete("/loteamentos/{lid}/localizacoes/{loc_id}")
async def excluir_local_nomeado(lid: str, loc_id: str, user=Depends(get_current_user)):
    pode_local(user)
    l = await db.loteamentos.find_one({"id": lid}, {"_id": 0, "id": 1, "nome": 1, "localizacoes": 1})
    cur = next((o for o in (l or {}).get("localizacoes") or [] if o["id"] == loc_id), None)
    if not cur:
        raise HTTPException(404, "Localização não encontrada")
    if cur.get("plantao"):
        raise HTTPException(400, f"\"{cur['nome']}\" é o ponto do plantão (escala e \"Estou no plantão\"). Marque outra localização como ponto do plantão antes de excluir esta.")
    await db.loteamentos.update_one({"id": lid}, {"$pull": {"localizacoes": {"id": loc_id}}})
    await audit(user, "loteamento.local_nomeado.excluido", "loteamento", lid, {"produto": l.get("nome"), **cur})
    return {"ok": True}


@router.put("/loteamentos/{lid}/regras")
async def update_regras(lid: str, regras: dict, user=Depends(require("loteamentos.gerenciar"))):
    cur = await get_lot(lid)
    if regras.get("anual_base") not in (None, "valor_apurado", "saldo_apos_entrada"):
        raise HTTPException(400, "Base do % anual deve ser valor_apurado ou saldo_apos_entrada")
    for k in OPCIONAIS_NUM:
        if k in regras:
            v = regras[k]
            if v in (None, ""):
                regras[k] = ""
            else:
                try:
                    regras[k] = str(float(str(v).replace(",", ".")))
                except ValueError:
                    raise HTTPException(400, f"Valor inválido para {k}: informe um número ou deixe vazio")
    for k in ("prazo_reserva_sem_cliente_min", "prazo_reserva_com_cliente_min", "aviso_reserva_sem_cliente_min", "aviso_reserva_com_cliente_min"):
        if k in regras and (isinstance(regras[k], bool) or not isinstance(regras[k], (int, float)) or regras[k] <= 0):
            raise HTTPException(400, "Prazos e avisos de reserva devem ser maiores que zero (em minutos)")
    if "prazo_reserva_dias" in regras:
        v = regras["prazo_reserva_dias"]
        if isinstance(v, bool) or not isinstance(v, (int, float)) or v < 0:
            raise HTTPException(400, "Prazo da reserva em dias: informe um número de dias (0 = ilimitado)")
    if "datas_lancamento" in regras:
        import re as _re
        ds = regras["datas_lancamento"]
        if not isinstance(ds, list) or any(not isinstance(d, str) or not _re.fullmatch(r"\d{4}-\d{2}-\d{2}", d.strip()) for d in ds):
            raise HTTPException(400, "Dias de lançamento: informe datas no formato aaaa-mm-dd")
        regras["datas_lancamento"] = sorted({d.strip() for d in ds})
    for k, v in regras.items():
        old = cur["regras"].get(k)
        if k in OPCIONAIS_NUM:
            continue
        if (isinstance(old, (int, float)) and not isinstance(old, bool) and (isinstance(v, bool) or not isinstance(v, (int, float)))):
            raise HTTPException(400, f"Valor inválido para {k}: informe um número")
        if isinstance(old, list) and not isinstance(v, list):
            raise HTTPException(400, f"Valor inválido para {k}: informe uma lista")
    regras = {**cur["regras"], **regras, "regras_versao": cur["regras"].get("regras_versao", 2)}
    sets = {"regras": regras}
    if cur.get("motor") == "unique" and regras.get("entrada_urba_pct") not in (None, ""):
        sets["percentual_minimo_entrada"] = round(float(regras["entrada_urba_pct"]), 2)
    await db.loteamentos.update_one({"id": lid}, {"$set": sets})
    changed = {k: {"de": cur["regras"].get(k), "para": regras.get(k)} for k in set(regras) | set(cur["regras"]) if cur["regras"].get(k) != regras.get(k)}
    if changed:
        await db.regras_historico.insert_many([{"id": new_id(), "loteamento_id": lid, "campo": k, "de": v["de"], "para": v["para"], "usuario_id": user["id"],
                                                "usuario": user["name"], "em": iso()} for k, v in sorted(changed.items())])
    await audit(user, "loteamento.regras_alteradas", "loteamento", lid, changed)
    return {"ok": True}


@router.get("/loteamentos/{lid}/regras/historico")
async def historico_regras(lid: str, user=Depends(require("loteamentos.gerenciar"))):
    await get_lot(lid)
    return await db.regras_historico.find({"loteamento_id": lid}, {"_id": 0}).sort("em", -1).to_list(500)


PASTAS = ["Fotos e vídeos", "Mapa/implantação", "Tabelas de preços", "Modelos de proposta", "Formulários em branco", "Memorial", "Book de vendas", "Regulamento"]


@router.post("/loteamentos/{lid}/arquivos")
async def upload_arquivo(lid: str, pasta: str = Form(...), file: UploadFile = File(...), user=Depends(require_any("loteamentos.gerenciar", "loteamentos.arquivos"))):
    await get_lot(lid)
    if pasta not in PASTAS:
        raise HTTPException(400, "Pasta inválida")
    data = await file.read()
    if len(data) > 50 * 1024 * 1024:
        raise HTTPException(400, "Arquivo deve ter até 50MB")
    rec = await store_file(data, file.filename, file.content_type, f"loteamentos/{lid}", user["id"], {"pasta": pasta, "public": pasta in ("Fotos e vídeos", "Mapa/implantação")})
    item = {"id": rec["id"], "pasta": pasta, "filename": file.filename, "content_type": file.content_type, "uploaded_at": iso()}
    upd = {"$push": {"arquivos": item}}
    l = await get_lot(lid)
    if pasta == "Fotos e vídeos" and not l.get("foto_principal_id") and (file.content_type or "").startswith("image/"):
        upd["$set"] = {"foto_principal_id": rec["id"]}
    await db.loteamentos.update_one({"id": lid}, upd)
    return item


@router.delete("/loteamentos/{lid}/arquivos/{fid}")
async def del_arquivo(lid: str, fid: str, user=Depends(require_any("loteamentos.gerenciar", "loteamentos.arquivos"))):
    await db.loteamentos.update_one({"id": lid}, {"$pull": {"arquivos": {"id": fid}}})
    l = await get_lot(lid)
    if l.get("foto_principal_id") == fid:
        await db.loteamentos.update_one({"id": lid}, {"$set": {"foto_principal_id": None}})
    # arquivo de uma tabela de preços importada: sai só da aba Arquivos, a tabela continua com o original
    if not await db.price_tables.find_one({"$or": [{"arquivo_id": fid}, {"arquivos.id": fid}]}, {"_id": 1}):
        await db.files.update_one({"id": fid}, {"$set": {"is_deleted": True}})
    return {"ok": True}


@router.put("/loteamentos/{lid}/foto-principal/{fid}")
async def set_principal(lid: str, fid: str, user=Depends(require_any("loteamentos.gerenciar", "loteamentos.arquivos"))):
    await db.loteamentos.update_one({"id": lid}, {"$set": {"foto_principal_id": fid}})
    return {"ok": True}


def _public_link(lid, corretor_id):
    return f"{os.environ['APP_PUBLIC_URL'].rstrip('/')}/api/public/og/{lid}?c={corretor_id}"


@router.get("/loteamentos/{lid}/card")
async def card(lid: str, cliente_id: Optional[str] = None, user=Depends(require("card.enviar"))):
    l = await get_lot(lid)
    mins = await minimos(l)
    cli = await db.people.find_one({"id": cliente_id}, {"_id": 0, "nome": 1, "whatsapp": 1}) if cliente_id else None
    phone = user.get("phone") or ""
    tel = f"({phone[:2]}) {phone[2:7]}-{phone[7:]}" if len(phone) == 11 else phone
    vars_ = {"cliente": (cli or {}).get("nome", "").split(" ")[0] or "tudo bem", "corretor": user["name"], "telefone_corretor": tel,
             "loteamento": l["nome"], "a_partir_de": brl(mins["a_partir_de"]) if mins else "consulte",
             "entrada_minima": brl(mins["entrada_minima"]) if mins else "consulte",
             "parcela_minima": brl(mins["parcela_minima"]) if mins and mins["parcela_minima"] else "consulte",
             "link": _public_link(lid, user["id"])}
    msg = (l.get("mensagem_card") or "").replace("Aqui é {corretor}, da LUH IMÓVEIS.", "Sou {PRIMEIRO_NOME_USUARIO}, {CARGO_USUARIO} da LUH Imóveis.")
    for k, v in {**vars_, **remetente(user)}.items():
        msg = msg.replace("{" + k + "}", v)
    return {"mensagem": msg, "vars": vars_, "minimos": mins, "cliente": cli, "loteamento": {k: l.get(k) for k in ("id", "nome", "descricao_curta", "diferenciais", "foto_principal_id", "cidade", "uf")}}


class EnvioIn(BaseModel):
    cliente_id: Optional[str] = None
    canal: str


@router.post("/loteamentos/{lid}/card/envio")
async def card_envio(lid: str, body: EnvioIn, user=Depends(require("card.enviar"))):
    l = await get_lot(lid)
    if body.cliente_id:
        await db.people.update_one({"id": body.cliente_id}, {"$push": {"historico": {"data": iso(), "tipo": "card", "descricao": f"Card do {l['nome']} enviado via {body.canal}", "usuario": user["name"]}}})
    await db.card_envios.insert_one({"id": new_id(), "loteamento_id": lid, "cliente_id": body.cliente_id, "canal": body.canal, "user_id": user["id"], "created_at": iso()})
    return {"ok": True}


# -------- público --------
@router.get("/public/loteamentos/{lid}")
async def public_lot(lid: str, c: Optional[str] = None):
    l = await get_lot(lid)
    cor = await db.users.find_one({"id": c, "active": True}, {"_id": 0, "name": 1, "phone": 1, "creci": 1, "photo_id": 1}) if c else None
    fotos = [a for a in l.get("arquivos", []) if a["pasta"] in ("Fotos e vídeos", "Mapa/implantação")]
    return {"loteamento": {k: l.get(k) for k in ("id", "nome", "descricao", "descricao_curta", "diferenciais", "infraestrutura", "cidade", "uf", "endereco", "lat", "lng", "foto_principal_id", "previsao_entrega", "area_total")},
            "arquivos": fotos, "minimos": await minimos(l), "corretor": cor, "stats": await stats_for(lid)}


@router.get("/public/files/{fid}")
async def public_file(fid: str):
    rec, data, ct = await read_file(fid)
    if not rec.get("meta", {}).get("public"):
        raise HTTPException(404, "Arquivo não encontrado")
    return Response(content=data, media_type=ct, headers={"Cache-Control": "public, max-age=86400"})


@router.get("/public/og/{lid}", response_class=HTMLResponse)
async def og(lid: str, c: Optional[str] = None):
    l = await get_lot(lid)
    base = os.environ["APP_PUBLIC_URL"].rstrip("/")
    target = f"{base}/p/l/{lid}" + (f"?c={escape(c)}" if c else "")
    from core import nome_marca
    from routes_rodada2 import previa_html
    nome = await nome_marca()
    img = f"{base}/api/public/files/{l['foto_principal_id']}" if l.get("foto_principal_id") else None
    return previa_html(f"{nome} – {l['nome']}", l.get("descricao_curta") or "", nome, target, img=img)


# -------- tabelas de preços --------
COLS = ["quadra", "lote", "area", "valor_tabela", "desconto_tabela", "valor_final"]


@router.get("/tabelas/modelo")
async def modelo_planilha(user=Depends(require("tabelas.gerenciar"))):
    from openpyxl import Workbook
    wb = Workbook()
    ws = wb.active
    ws.title = "Tabela"
    ws.append(COLS + ["plano_60", "plano_190", "plano_228", "plano_anual"])
    ws.append(["01", "01", 250.0, 180000.0, 0, 180000.0, "", "", "", ""])
    buf = io.BytesIO()
    wb.save(buf)
    return Response(buf.getvalue(), media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    headers={"Content-Disposition": 'attachment; filename="modelo_tabela_precos.xlsx"'})


def _num(v):
    if v in (None, ""):
        return 0.0
    if isinstance(v, (int, float)):
        return float(v)
    s = str(v).replace("R$", "").replace(" ", "").strip()
    if "," in s:
        s = s.replace(".", "").replace(",", ".")
    try:
        return float(s)
    except ValueError:
        return 0.0


def _norm(s):
    s = str(s or "").strip()
    return s.zfill(2) if s.isdigit() else s.upper()


def _rows_from_sheet(data, filename):
    rows = []
    if filename.lower().endswith(".csv"):
        txt = data.decode("utf-8-sig", errors="ignore")
        dialect = csv.Sniffer().sniff(txt.splitlines()[0], delimiters=";,")
        rd = csv.reader(io.StringIO(txt), dialect)
        rows = list(rd)
    else:
        from openpyxl import load_workbook
        ws = load_workbook(io.BytesIO(data), data_only=True).active
        rows = [list(r) for r in ws.iter_rows(values_only=True)]
    head = [str(h or "").strip().lower() for h in rows[0]]
    items = []
    for r in rows[1:]:
        d = dict(zip(head, r))
        if not d.get("lote"):
            continue
        it = {"quadra": _norm(d.get("quadra") or d.get("conjunto")), "lote": _norm(d.get("lote")), "area": _num(d.get("area")),
              "valor_tabela": _num(d.get("valor_tabela")), "desconto_tabela": _num(d.get("desconto_tabela")), "valor_final": _num(d.get("valor_final"))}
        if not it["valor_final"]:
            it["valor_final"] = it["valor_tabela"] - it["desconto_tabela"]
        if not it["valor_tabela"]:
            it["valor_tabela"] = it["valor_final"] + it["desconto_tabela"]
        it["planos_impressos"] = {k[6:]: _num(v) for k, v in d.items() if k.startswith("plano_") and _num(v)}
        items.append(it)
    return items


AI_TABLE = ('Extraia TODOS os lotes desta tabela de preços em JSON: {"lotes":[{"quadra":"","lote":"","area":0,"valor_tabela":0,'
            '"desconto_tabela":0,"valor_final":0,"planos":{"<qtd parcelas ou nome do plano>":<valor da parcela>}}],'
            '"campanha":{"nome":"<nome do desconto/campanha impresso, ex. Black Friday, ou vazio>","valor":0,"pct":0,"validade":"aaaa-mm-dd ou vazio"}}. '
            'Use "quadra" também para conjunto. Números sem formatação (ponto decimal).')


async def _diff(l, items):
    cur = {f'{x["quadra"]}|{x["lote"]}': x for x in await db.lots.find({"loteamento_id": l["id"]}, {"_id": 0}).to_list(20000)}
    keys = set()
    mudou, novos, voltou, saiu, alertas, diverg, vendidos_ocultos = [], [], [], [], [], [], []
    for it in items:
        k = f'{it["quadra"]}|{it["lote"]}'
        keys.add(k)
        ex = cur.get(k)
        if not ex:
            novos.append(k)
        else:
            if ex["status"] == "indisponivel" or ex.get("fora_tabela"):
                voltou.append(k)
            if ex["status"] != "vendido" and abs((ex.get("valor_final") or 0) - it["valor_final"]) > 0.005:
                mudou.append({"lote": k, "de": ex.get("valor_final"), "para": it["valor_final"], "status": ex["status"]})
        if it.get("planos_impressos"):
            uq = l["motor"] == "unique"
            res = calcular(l["motor"], it, l["regras"], {"plano_facil": True, "urba_avista": False} if uq else {})
            if uq:
                nf = str(l["regras"].get("pf_parcelas_financiamento", 156))
                sem = calcular(l["motor"], it, l["regras"], {"plano_facil": False, "urba_avista": False})
                res = {**res, "planos": sem["planos"] + [{**x, "id": "plano_facil"} for x in res["planos"] if x["id"] == nf]}
            got, nomes = {"entrada": res["entrada"].get("ato") or res["entrada"]["total"], "ato": res["entrada"].get("ato"),
                          "valor_com_desconto": res.get("valor_final"), "a_parcelar": res.get("saldo"), "coordenacao": (res.get("coordenacao") or {}).get("valor")}, \
                {"entrada": "Entrada", "ato": "Ato", "valor_com_desconto": "Valor com desconto", "a_parcelar": "Valor a parcelar", "coordenacao": "Coordenação"}
            for pl in res["planos"]:
                if pl.get("valor_tabela") is not None:
                    continue
                ser = pl["series"]
                got[pl["id"]], nomes[pl["id"]] = ser[-1 if pl["id"] == "plano_facil" else 0]["valor"], pl["nome"]
                if len(ser) > 1:
                    got[pl["id"] + "_b"], nomes[pl["id"] + "_b"] = ser[1]["valor"], f'{pl["nome"]} ({ser[1]["descricao"]})'
                if pl["id"] == "plano_facil":
                    got["pf_24"], nomes["pf_24"] = ser[0]["valor"], f'{pl["nome"]} ({ser[0]["descricao"]})'
            for pk, v in it["planos_impressos"].items():
                if pk in got and got[pk] is not None and abs(got[pk] - v) > 0.011:
                    diverg.append({"lote": k, "plano": nomes.get(pk, pk), "tabela": v, "calculado": got[pk]})
    for k, ex in cur.items():
        if k in keys or ex.get("fora_tabela"):
            continue
        if ex["status"] == "reservado":
            alertas.append(f"Lote {k.replace('|', ' / ')} está reservado{' (' + ex.get('reserva_tipo', '') + ')' if ex.get('reserva_tipo') else ''} e saiu da tabela: "
                           "continua no espelho até a reserva acabar.")
        elif ex["status"] == "vendido":
            vendidos_ocultos.append(k)
        else:
            saiu.append(k)
    return {"mudou": mudou, "novos": novos, "voltou": voltou, "saiu": saiu, "alertas": alertas, "divergencias": diverg, "vendidos_ocultos": vendidos_ocultos,
            "resumo": {"total": len(items), "mudou": len(mudou), "novos": len(novos), "voltou": len(voltou), "saiu": len(saiu)}}


def _somar_anual(base_items, anuais):
    """Soma os planos anuais (tabela 'com anual') aos lotes da tabela sem anual da mesma etapa."""
    por = {f'{x["quadra"]}|{x["lote"]}': x for x in anuais}
    items = []
    for it in base_items:
        a = por.pop(f'{it["quadra"]}|{it["lote"]}', None)
        pi = {k: v for k, v in (it.get("planos_impressos") or {}).items() if not k.startswith("anual_")}
        if a:
            pi.update({k: v for k, v in a["planos_impressos"].items() if k.startswith("anual_")})
        items.append({**it, "planos_impressos": pi})
    if por:
        raise HTTPException(400, f"Lotes da tabela com anual que não estão na tabela da etapa: {', '.join(k.replace('|', ' / ') for k in por)}")
    return items


async def _mesclar_anual(lid, anuais):
    """Tabela 'com anual' cobre só parte dos lotes: soma os planos anuais à última tabela (publicada ou rascunho) sem anual."""
    base = await db.price_tables.find_one({"loteamento_id": lid, "status": {"$in": ["publicada", "rascunho"]}}, {"_id": 0, "items": 1},
                                          sort=[("versao", -1)])
    if not base:
        raise HTTPException(400, "Importe primeiro a tabela sem parcela anual desta etapa; a tabela com anual complementa os planos dos lotes já cadastrados.")
    return _somar_anual(base["items"], anuais)


_TIPOS_IA = {".pdf": "application/pdf", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png", ".webp": "image/webp"}


def _metodo_do_arquivo(filename, content_type, metodo=""):
    """Escolhe a leitura pelo tipo do arquivo: XLSX/CSV vão para a planilha; PDF e imagem, para a leitura do PDF (e IA se preciso)."""
    nome = (filename or "").lower()
    ext = nome[nome.rfind("."):] if "." in nome else ""
    ctype = (content_type or "").lower()
    if ext in (".xlsx", ".csv"):
        return "planilha", ctype
    if ext in _TIPOS_IA:
        return "ia", _TIPOS_IA[ext]
    if ctype == "application/pdf" or ctype.startswith("image/"):
        return "ia", ctype
    if metodo in ("planilha", "ia"):
        return metodo, ctype
    raise HTTPException(400, "Envie a tabela em PDF, imagem (JPG/PNG/WEBP) ou planilha (XLSX/CSV)")


async def _ler_tabela(data, filename, content_type, metodo=""):
    """Lê um arquivo de tabela (planilha, PDF ou imagem) sem gravar nada."""
    metodo, ctype = _metodo_do_arquivo(filename, content_type, metodo)
    r = {"nome": filename, "metodo": metodo, "items": [], "leitura": None, "vale_sol": False, "campanha": None}
    if metodo == "planilha":
        try:
            r["items"] = _rows_from_sheet(data, filename)
        except Exception:
            raise HTTPException(400, f"Planilha inválida ({filename}). Use o modelo para download.")
        return r
    if ctype == "application/pdf":
        try:
            leitura = await asyncio.to_thread(tabelas_vale_sol.ler, data)
            r["leitura"] = leitura
            if leitura and leitura["items"]:
                r["items"], r["vale_sol"] = leitura["items"], True
            else:
                r["items"] = (await asyncio.to_thread(tabelas_pdf.ler, data))[0]
        except Exception as e:
            logging.getLogger(__name__).warning("leitura direta do PDF falhou: %s", e)
    if r["items"]:
        return r
    out = await ai_read(data, ctype, AI_TABLE)
    for x in out.get("lotes", []):
        it = {"quadra": _norm(x.get("quadra")), "lote": _norm(x.get("lote")), "area": _num(x.get("area")),
              "valor_tabela": _num(x.get("valor_tabela")), "desconto_tabela": _num(x.get("desconto_tabela")), "valor_final": _num(x.get("valor_final"))}
        if not it["valor_final"]:
            it["valor_final"] = it["valor_tabela"] - it["desconto_tabela"]
        if not it["valor_tabela"]:
            it["valor_tabela"] = it["valor_final"] + it["desconto_tabela"]
        it["planos_impressos"] = {str(k).lower().replace("x", "").strip(): _num(v) for k, v in (x.get("planos") or {}).items() if _num(v)}
        r["items"].append(it)
    camp = out.get("campanha")
    if isinstance(camp, dict) and (camp.get("nome") or _num(camp.get("valor")) or _num(camp.get("pct"))):
        r["campanha"] = {"nome": camp.get("nome") or "", "valor": _num(camp.get("valor")), "pct": _num(camp.get("pct")), "validade": camp.get("validade") or ""}
    return r


def _anual(r):
    return bool(r["vale_sol"] and r["leitura"]["layout"]["anual"])


async def _manter_ultima(lid, tid, user):
    """Fica só a última tabela de cada produto: as outras versões são excluídas e os arquivos delas apagados.
    A tabela vigente nunca sai aqui: ela só deixa de existir quando a nova é publicada."""
    velhas = await db.price_tables.find({"loteamento_id": lid, "id": {"$ne": tid}, "status": {"$ne": "publicada"}},
                                        {"_id": 0, "id": 1, "versao": 1, "status": 1, "arquivo_id": 1, "arquivo_nome": 1, "arquivos": 1}).to_list(500)
    if not velhas:
        return 0
    await db.price_tables.delete_many({"id": {"$in": [t["id"] for t in velhas]}, "status": {"$ne": "publicada"}})
    for t in velhas:
        for a in t.get("arquivos") or ([{"id": t["arquivo_id"]}] if t.get("arquivo_id") else []):
            await purge_file(a["id"], "tabela_antiga")
    await audit(user, "tabela.versoes_antigas_excluidas", "loteamento", lid,
                {"mantida": tid, "excluidas": [{"versao": t.get("versao"), "status": t["status"], "arquivo": t.get("arquivo_nome")} for t in velhas]})
    return len(velhas)


async def _criar_rascunho(l, items, arquivos, metodo, vigencia, user, leitura=None, campanha=None, grupo=None):
    lid = l["id"]
    versao = ((await db.price_tables.find_one({"loteamento_id": lid}, {"_id": 0, "versao": 1}, sort=[("versao", -1)])) or {}).get("versao", 0) + 1
    doc = {"id": new_id(), "loteamento_id": lid, "versao": versao, "status": "rascunho", "metodo": metodo,
           "arquivo_id": arquivos[0]["id"], "arquivo_nome": arquivos[0]["nome"], "vigencia_inicio": vigencia or iso()[:10], "items": items,
           "diff": await _diff(l, items), "created_by": user["id"], "created_by_name": user["name"], "created_at": iso()}
    if len(arquivos) > 1:
        doc["arquivos"] = arquivos
    if grupo:
        doc["grupo"] = grupo
    if campanha:
        doc["campanha"] = campanha
    if leitura:
        doc["leitura"] = leitura
    await db.price_tables.insert_one(dict(doc))
    doc.pop("_id", None)
    await _manter_ultima(lid, doc["id"], user)
    return doc


async def _tabela_nos_arquivos(lot, rec, nome, ctype):
    """A tabela importada também aparece na aba Arquivos do produto (pasta Tabelas de preços), no produto principal."""
    alvo = lot.get("parent_id") or lot["id"]
    item = {"id": rec["id"], "pasta": "Tabelas de preços", "filename": nome, "content_type": ctype, "uploaded_at": iso(), "origem": "tabela"}
    await db.loteamentos.update_one({"id": alvo}, {"$push": {"arquivos": item}})


@router.post("/tabelas/importar")
async def importar(loteamento_id: str = Form(...), metodo: str = Form(""), vigencia: str = Form(""), file: UploadFile = File(...),
                   user=Depends(require("tabelas.gerenciar"))):
    l = await get_lot(loteamento_id)
    if await db.loteamentos.find_one({"parent_id": loteamento_id}):
        raise HTTPException(400, "Selecione a subdivisão (a tabela é por subdivisão)")
    data = await file.read()
    r = await _ler_tabela(data, file.filename, file.content_type, metodo)
    items = r["items"]
    if not items:
        raise HTTPException(400, "Nenhum lote encontrado no arquivo")
    if _anual(r):
        items = await _mesclar_anual(loteamento_id, items)
    rec = await store_file(data, file.filename, file.content_type, f"tabelas/{loteamento_id}", user["id"])
    await _tabela_nos_arquivos(l, rec, file.filename, file.content_type)
    leitura = {"layout": r["leitura"]["layout"], "pendentes": r["leitura"]["pendentes"]} if r["metodo"] != "planilha" and r["leitura"] else None
    return await _criar_rascunho(l, items, [{"id": rec["id"], "nome": file.filename}], r["metodo"], vigencia, user, leitura, r["campanha"])


def _etapa_do_nome(nome):
    m = re.search(r"etapa\s*0*(\d+)", nome or "", re.I)
    return m.group(1) if m else None


def _destino(l, subs, r):
    """Em qual subdivisão entra a tabela lida: pela etapa impressa no PDF (Vale do Sol) ou escrita no nome do arquivo."""
    etapa = (r["leitura"]["layout"].get("etapa") if r["vale_sol"] else None) or _etapa_do_nome(r["nome"])
    if not subs:
        alvo = _etapa_do_nome(l["nome"])
        if etapa and alvo and etapa != alvo:
            raise HTTPException(400, f"O arquivo {r['nome']} é da Etapa {etapa}, mas a subdivisão escolhida é {l['nome']}.")
        return l
    nomes = ", ".join(s["nome"] for s in subs)
    if not etapa:
        raise HTTPException(400, f"Não identifiquei a etapa do arquivo {r['nome']}. Coloque a etapa no nome do arquivo (ex.: Etapa 2) ou escolha a subdivisão ({nomes}) e envie esse arquivo separado.")
    achou = [s for s in subs if _etapa_do_nome(s["nome"]) == etapa]
    if len(achou) != 1:
        raise HTTPException(400, f"O arquivo {r['nome']} é da Etapa {etapa}, mas {l['nome']} não tem essa subdivisão ({nomes}).")
    return achou[0]


@router.post("/tabelas/importar-varios")
async def importar_varios(loteamento_id: str = Form(...), vigencia: str = Form(""), files: List[UploadFile] = File(...),
                          user=Depends(require("tabelas.gerenciar"))):
    """Vários arquivos do mesmo produto (ex.: uma tabela por etapa, com e sem anual) viram um só envio:
    cada arquivo vai para a sua subdivisão, as tabelas da mesma subdivisão são unificadas e os rascunhos ficam no mesmo grupo."""
    l = await get_lot(loteamento_id)
    if not files:
        raise HTTPException(400, "Envie ao menos um arquivo")
    if len(files) > 20:
        raise HTTPException(400, "Envie no máximo 20 arquivos por vez")
    subs = await db.loteamentos.find({"parent_id": loteamento_id}, {"_id": 0}).to_list(50)
    lidos = []
    for f in files:
        data = await f.read()
        r = await _ler_tabela(data, f.filename, f.content_type)
        if not r["items"]:
            raise HTTPException(400, f"Nenhum lote encontrado no arquivo {f.filename}")
        r["data"], r["ctype"], r["destino"] = data, f.content_type, _destino(l, subs, r)
        lidos.append(r)
    por_destino = {}
    for r in lidos:
        por_destino.setdefault(r["destino"]["id"], []).append(r)
    planos = []
    for lid, rs in por_destino.items():
        items, origem = [], {}
        for r in rs:
            if _anual(r):
                continue
            for it in r["items"]:
                k = f'{it["quadra"]}|{it["lote"]}'
                if k in origem:
                    raise HTTPException(400, f"O lote {k.replace('|', ' / ')} aparece em dois arquivos ({origem[k]} e {r['nome']}). Envie só uma tabela por etapa.")
                origem[k] = r["nome"]
                items.append(it)
        anuais = [it for r in rs if _anual(r) for it in r["items"]]
        if anuais:
            items = _somar_anual(items, anuais) if items else await _mesclar_anual(lid, anuais)
        planos.append((rs[0]["destino"], rs, items))
    grupo = new_id() if len(planos) > 1 or len(lidos) > 1 else None
    docs = []
    for dest, rs, items in planos:
        arquivos = []
        for r in rs:
            rec = await store_file(r["data"], r["nome"], r["ctype"], f"tabelas/{dest['id']}", user["id"])
            await _tabela_nos_arquivos(dest, rec, r["nome"], r["ctype"])
            arquivos.append({"id": rec["id"], "nome": r["nome"]})
        com_leitura = [r for r in rs if r["metodo"] != "planilha" and r["leitura"]]
        leitura = None
        if com_leitura:
            base = next((r for r in com_leitura if not _anual(r)), com_leitura[0])
            leitura = {"layout": base["leitura"]["layout"],
                       "pendentes": [{**p, "arquivo": r["nome"]} for r in com_leitura for p in r["leitura"]["pendentes"]]}
        metodo = "ia" if any(r["metodo"] == "ia" for r in rs) else "planilha"
        camp = next((r["campanha"] for r in rs if r["campanha"]), None)
        docs.append(await _criar_rascunho(dest, items, arquivos, metodo, vigencia, user, leitura, camp, grupo))
    await audit(user, "tabela.importada_varios", "loteamento", loteamento_id, {"arquivos": [r["nome"] for r in lidos], "tabelas": [d["id"] for d in docs]})
    return {"grupo": grupo, "tabelas": docs}


@router.get("/tabelas")
async def list_tabelas(loteamento_id: Optional[str] = None, grupo: Optional[str] = None, user=Depends(require("loteamentos.ver"))):
    q = {}
    if loteamento_id:
        subs = [x["id"] for x in await db.loteamentos.find({"parent_id": loteamento_id}, {"_id": 0, "id": 1}).to_list(50)]
        q["loteamento_id"] = {"$in": [loteamento_id, *subs]}
    if grupo:
        q["grupo"] = grupo
    return await db.price_tables.find(q, {"_id": 0, "items": 0}).sort("created_at", -1).to_list(500)


@router.get("/tabelas/{tid}")
async def get_tabela(tid: str, user=Depends(require("loteamentos.ver"))):
    t = await db.price_tables.find_one({"id": tid}, {"_id": 0})
    if not t:
        raise HTTPException(404, "Tabela não encontrada")
    return t


@router.delete("/tabelas/{tid}")
async def descartar(tid: str, user=Depends(require("tabelas.gerenciar"))):
    t = await db.price_tables.find_one({"id": tid, "status": "rascunho"}, {"_id": 0, "arquivo_id": 1, "arquivos": 1})
    r = await db.price_tables.delete_one({"id": tid, "status": "rascunho"})
    if not r.deleted_count:
        raise HTTPException(400, "Apenas rascunhos podem ser descartados")
    ids = list({x for x in [(t or {}).get("arquivo_id")] + [a.get("id") for a in (t or {}).get("arquivos") or []] if x})
    if ids:
        # rascunho descartado: o arquivo sai também da aba Arquivos do produto
        await db.files.update_many({"id": {"$in": ids}}, {"$set": {"is_deleted": True}})
        await db.loteamentos.update_many({"arquivos.id": {"$in": ids}}, {"$pull": {"arquivos": {"id": {"$in": ids}}}})
    return {"ok": True}


class PromocaoIn(BaseModel):
    ativa: bool = False
    nome: str = ""
    tipo: str = "valor"
    valor: float = 0
    inicio: str = ""
    fim: str = ""
    max_tipo: str = "pct"
    max_valor: float = 0


@router.put("/loteamentos/{lid}/promocao")
async def salvar_promocao(lid: str, body: PromocaoIn, user=Depends(get_current_user)):
    """Desconto promocional temporário + desconto máximo do corretor (ADMINISTRADOR e GERENTE)."""
    if user["role"] not in ("ADMIN", "GERENTE"):
        raise HTTPException(403, "Somente ADMINISTRADOR e GERENTE alteram a promoção")
    if body.tipo not in ("valor", "pct") or body.max_tipo not in ("valor", "pct"):
        raise HTTPException(400, "Tipo inválido")
    if body.ativa:
        if body.valor <= 0 or (body.tipo == "pct" and body.valor >= 100):
            raise HTTPException(400, "Informe o desconto promocional (R$ ou % entre 0 e 100)")
        if not body.inicio or not body.fim or body.fim < body.inicio:
            raise HTTPException(400, "Informe a data de início e a data de fim da promoção (fim depois do início)")
    if body.max_valor < 0 or (body.max_tipo == "pct" and body.max_valor >= 100):
        raise HTTPException(400, "Desconto máximo do corretor inválido")
    l = await db.loteamentos.find_one({"id": lid}, {"_id": 0, "id": 1})
    if not l:
        raise HTTPException(404, "Loteamento não encontrado")
    promo = {k: getattr(body, k) for k in ("ativa", "nome", "tipo", "valor", "inicio", "fim")} | {"por": user["name"], "em": iso()}
    mx = {"tipo": body.max_tipo, "valor": body.max_valor}
    await db.loteamentos.update_one({"id": lid}, {"$set": {"regras.promocao": promo, "regras.desconto_max_corretor": mx,
                                                           **({"regras.limite_desconto_corretor_pct": body.max_valor} if body.max_tipo == "pct" or not body.max_valor else {})}})
    await audit(user, "loteamento.promocao", "loteamento", lid, {"promocao": promo, "desconto_max_corretor": mx})
    return {"promocao": promo, "desconto_max_corretor": mx}


class CampanhaIn(BaseModel):
    nome: str = ""
    valor: float = 0
    pct: float = 0
    validade: str = ""


@router.put("/tabelas/{tid}/campanha")
async def editar_campanha(tid: str, body: CampanhaIn, user=Depends(require("tabelas.gerenciar"))):
    if user["role"] != "ADMIN":
        raise HTTPException(403, "Somente o ADMINISTRADOR edita a campanha da tabela")
    t = await db.price_tables.find_one({"id": tid}, {"_id": 0, "loteamento_id": 1, "status": 1})
    if not t:
        raise HTTPException(404, "Tabela não encontrada")
    camp = body.model_dump()
    await db.price_tables.update_one({"id": tid}, {"$set": {"campanha": camp}})
    if t["status"] == "publicada":
        await _aplicar_campanha(t["loteamento_id"], camp)
    await audit(user, "tabela.campanha", "price_table", tid, camp)
    return {"ok": True, "campanha": camp}


async def _aplicar_campanha(lid, camp):
    await db.loteamentos.update_one({"id": lid}, {"$set": {"regras.desconto_campanha_nome": camp.get("nome") or "", "regras.desconto_campanha_valor": camp.get("valor") or 0,
                                                            "regras.desconto_campanha_validade": camp.get("validade") or ""}})


@router.post("/tabelas/{tid}/publicar")
async def publicar(tid: str, user=Depends(require("tabelas.gerenciar"))):
    if user["role"] != "ADMIN":
        raise HTTPException(403, "Somente o ADMINISTRADOR publica tabelas")
    t = await db.price_tables.find_one({"id": tid, "status": "rascunho"}, {"_id": 0})
    if not t:
        raise HTTPException(404, "Rascunho não encontrado")
    l = await get_lot(t["loteamento_id"])
    lid = l["id"]
    t["diff"] = await _diff(l, t["items"])
    if t.get("campanha"):
        await _aplicar_campanha(lid, t["campanha"])
    await db.price_tables.update_one({"id": tid}, {"$set": {"diff": t["diff"]}})
    await db.price_tables.update_many({"loteamento_id": lid, "status": "publicada"}, {"$set": {"status": "substituida", "vigencia_fim": iso()[:10]}})
    cur = {f'{x["quadra"]}|{x["lote"]}': x for x in await db.lots.find({"loteamento_id": lid}, {"_id": 0}).to_list(20000)}
    keys = set()
    for it in t["items"]:
        k = f'{it["quadra"]}|{it["lote"]}'
        keys.add(k)
        indisp = (it.get("disponibilidade") or "Disponível").lower() not in ("disponível", "disponivel")
        vals = {"area": it["area"], "valor_tabela": it["valor_tabela"], "desconto_tabela": it["desconto_tabela"],
                "valor_final": it["valor_final"], "planos_impressos": it.get("planos_impressos") or {}, "tabela_id": tid, "updated_at": iso()}
        ex = cur.get(k)
        if ex and (ex.get("saiu_tabela") or ex.get("fora_tabela")):
            await db.lots.update_one({"id": ex["id"]}, {"$unset": {"saiu_tabela": "", "fora_tabela": ""}})
        if ex and ex["status"] == "vendido":
            continue
        if not ex:
            await db.lots.insert_one({"id": new_id(), "loteamento_id": lid, "quadra": it["quadra"], "lote": it["lote"], "status": "indisponivel" if indisp else "disponivel", **vals})
        else:
            if ex["status"] == "indisponivel" and not indisp:
                vals["status"] = "disponivel"
            elif ex["status"] == "disponivel" and indisp:
                vals["status"] = "indisponivel"
            await db.lots.update_one({"id": ex["id"]}, {"$set": vals})
            if abs((ex.get("valor_final") or 0) - it["valor_final"]) > 0.005:
                await db.lots.update_one({"id": ex["id"]}, {"$set": {"preco_anterior": ex.get("valor_final"), "preco_tabela_id": tid, "preco_alterado_em": iso()}})
                await audit(user, "lote.valor_alterado", "lot", ex["id"], {"de": ex.get("valor_final"), "para": it["valor_final"]})
    # A base fica igual à tabela: o que não veio nela sai do espelho (reservados ficam até a reserva acabar).
    fora = [ex["id"] for k, ex in cur.items() if k not in keys]
    if fora:
        await db.lots.update_many({"id": {"$in": fora}}, {"$set": {"saiu_tabela": True, "saiu_tabela_id": tid, "saiu_tabela_em": iso()}})
    await arquivar_saidos(lid)
    await db.price_tables.update_one({"id": tid}, {"$set": {"status": "publicada", "published_at": iso(), "published_by": user["name"]}})
    await _manter_ultima(lid, tid, user)
    await db.loteamentos.update_one({"id": lid}, {"$unset": {"regras.cri_operacoes": ""}})
    await audit(user, "tabela.publicada", "price_table", tid, {"loteamento": l["nome"], "versao": t["versao"], **t["diff"]["resumo"]})
    rs = t["diff"]["resumo"]
    partes = [f"{rs['mudou']} lote(s) mudaram de preço" if rs["mudou"] else "nenhum lote mudou de preço"]
    if rs["novos"]:
        partes.append(f"{rs['novos']} novo(s)")
    if rs["saiu"]:
        partes.append(f"{rs['saiu']} saíram da tabela")
    todos = [u["id"] for u in await db.users.find({"active": True}, {"_id": 0, "id": 1}).to_list(5000)]
    await notify("tabela.publicada", f"Nova tabela: {l['nome']}", f"Tabela v{t['versao']} em vigor: {', '.join(partes)}. Toque para ver.",
                 user["id"], extra_users=todos, link=f"/espelho?l={lid}&aviso=1")
    return {"ok": True}


@router.get("/avisos-tabela")
async def aviso_tabela(loteamento_id: str, user=Depends(require("espelho.ver"))):
    t = await db.price_tables.find_one({"loteamento_id": loteamento_id, "status": "publicada"}, {"_id": 0, "items": 0}, sort=[("published_at", -1)])
    if not t:
        return None
    return {"id": t["id"], "versao": t["versao"], "published_at": t.get("published_at"), "vigencia_inicio": t.get("vigencia_inicio"),
            "resumo": t["diff"]["resumo"], "mudou": t["diff"]["mudou"], "novos": t["diff"]["novos"], "saiu": t["diff"]["saiu"]}


# -------- espelho --------
@router.get("/lots")
async def list_lots(loteamento_id: str, user=Depends(require("espelho.ver"))):
    await arquivar_saidos(loteamento_id)
    lots = await db.lots.find({"loteamento_id": loteamento_id, **VISIVEL}, {"_id": 0}).to_list(20000)
    res_ids = [x["reserva_id"] for x in lots if x.get("reserva_id")]
    reservas = {r["id"]: r for r in await db.reservas.find({"id": {"$in": res_ids}}, {"_id": 0}).to_list(20000)}
    for x in lots:
        r = reservas.get(x.get("reserva_id"))
        if r:
            x["reserva"] = {k: r.get(k) for k in ("id", "tipo", "status", "expires_at", "response_deadline", "corretor_id", "corretor_name", "cliente_id", "cliente_nome", "com_cliente", "vinculado_em", "sold_at", "sold_by", "proposta_id")}
    lots.sort(key=lambda x: (natkey(x["quadra"]), natkey(x["lote"])))
    return lots


class LotStatusIn(BaseModel):
    status: str


@router.put("/lots/{lot_id}/status")
async def lot_status(lot_id: str, body: LotStatusIn, user=Depends(require("tabelas.gerenciar"))):
    lot = await db.lots.find_one({"id": lot_id}, {"_id": 0})
    if not lot:
        raise HTTPException(404, "Lote não encontrado")
    if body.status not in ("disponivel", "bloqueado", "indisponivel") or lot["status"] in ("reservado", "vendido") or lot.get("saiu_tabela"):
        raise HTTPException(400, "Alteração não permitida para este lote")
    await db.lots.update_one({"id": lot_id}, {"$set": {"status": body.status}})
    await audit(user, "lote.status", "lot", lot_id, {"de": lot["status"], "para": body.status})
    return {"ok": True}


class PctMinIn(BaseModel):
    percentual: Optional[float] = None


@router.put("/loteamentos/{lid}/percentual-minimo-entrada")
async def set_pct_min(lid: str, body: PctMinIn, user=Depends(get_current_user)):
    if user["role"] not in ("ADMIN", "GERENTE"):
        raise HTTPException(403, "Somente Gerente ou ADMINISTRADOR")
    l = await db.loteamentos.find_one({"id": lid}, {"_id": 0, "id": 1, "motor": 1, "nome": 1, "percentual_minimo_entrada": 1})
    if not l:
        raise HTTPException(404, "Loteamento não encontrado")
    v = None if body.percentual is None else round(float(body.percentual), 2)
    if v is not None and not (0 < v <= 100):
        raise HTTPException(400, "Percentual mínimo de entrada deve ser entre 0,01 e 100")
    sets = {"percentual_minimo_entrada": v}
    if l["motor"] == "unique":
        if v is None:
            raise HTTPException(400, "No Residencial Unique o percentual mínimo de entrada é obrigatório (é a referência do Ato Urba)")
        sets["regras.entrada_urba_pct"] = v
    await db.loteamentos.update_one({"id": lid}, {"$set": sets})
    await audit(user, "loteamento.percentual_minimo_entrada", "loteamento", lid, {"de": l.get("percentual_minimo_entrada"), "para": v})
    return {"ok": True, "percentual_minimo_entrada": v}

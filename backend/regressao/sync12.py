"""Regressão SINCRONIZAÇÃO 12: subdivisões no cadastro do produto (criar, colocar produto existente, tirar) sem mudar
roleta, escala, tabelas, espelho, localização do plantão e mapeamento de origem dos produtos já em uso (banco isolado)."""
import os, sys
sys.path.insert(0, "/app/backend")
from dotenv import dotenv_values
for k, v in dotenv_values("/app/backend/.env").items():
    os.environ.setdefault(k, v)
import server  # noqa: F401
import core, tenant, routes_loteamentos as RL, routes_leads as RLD, roleta_plantao as rpl
from fastapi import HTTPException

OK, FAIL = [], []
db = core.db
P = "TEST_SUB_"


def chk(nome, cond, info=""):
    (OK if cond else FAIL).append(nome + ("" if cond else f" → {info}"))


async def erro(coro):
    try:
        await coro
        return None
    except HTTPException as e:
        return e


async def main():
    tenant.definir(tenant.LUH)
    adm = await db.users.find_one({"email": os.environ["ADMIN_EMAIL"]}, {"_id": 0, "password_hash": 0})
    adm["permissions"] = await core.role_perms(adm["role"])
    criados = []
    try:
        antes = [x["id"] for x in await RLD.produtos()]
        roletas0 = await db.roletas.find({}, {"_id": 0}).to_list(200)
        locais0 = await db.plantao_locais.find({}, {"_id": 0}).to_list(200)
        maps0 = await db.origem_mapeamentos.find({}, {"_id": 0}).to_list(500)
        tabs0 = await db.price_tables.count_documents({})
        lots0 = await db.lots.count_documents({})

        async def novo(nome, parent_id=None, **extra):
            r = await RL.create_loteamento(RL.LoteamentoIn(nome=nome, motor="botanico", organizacao="quadra_lote", parent_id=parent_id, **extra), adm)
            criados.append(r["id"])
            return r["id"]
        pri = await novo(f"{P}Unique", cidade="Brasília", uf="DF", loteadora="TESTE Loteadora", lat=-15.7, lng=-47.8)
        sub1 = await novo(f"{P}Unique Two", pri)
        s1 = await db.loteamentos.find_one({"id": sub1}, {"_id": 0})
        chk("criar subdivisão: herda cidade, UF, loteadora e localização do principal", s1["parent_id"] == pri and s1["cidade"] == "Brasília" and s1["loteadora"] == "TESTE Loteadora" and s1["lat"] == -15.7, s1)
        e = await erro(novo(f"{P}Neto", sub1))
        chk("subdivisão de subdivisão: bloqueado (um nível só)", e and "já é subdivisão" in e.detail, e and e.detail)
        com_lotes = await novo(f"{P}Com lotes")
        await db.lots.insert_one({"id": f"{P}lot1", "loteamento_id": com_lotes, "quadra": "1", "lote": "1", "status": "disponivel", "area": 250, "valor_tabela": 100000.0, "desconto_tabela": 0, "valor_final": 100000.0})
        e = await erro(novo(f"{P}Filho", com_lotes))
        chk("principal com tabela/lotes não recebe subdivisão (explica criar um principal só)", e and "já tem tabela/lotes" in e.detail, e and e.detail)
        e = await erro(RL.create_loteamento(RL.LoteamentoIn(nome="  ", motor="botanico", organizacao="quadra_lote"), adm))
        chk("nome vazio: recusado", e and e.status_code == 400)
        # colocar produto existente (com lotes, sem uso em roleta/escala/origem) como subdivisão
        await RL.definir_principal(com_lotes, RL.PrincipalIn(parent_id=pri), adm)
        chk("produto existente com lotes vira subdivisão (lotes ficam nele)", (await db.loteamentos.find_one({"id": com_lotes}))["parent_id"] == pri and await db.lots.count_documents({"loteamento_id": com_lotes}) == 1)
        aud = await db.audit.find_one({"action": "loteamento.subdivisao", "entity_id": com_lotes}, {"_id": 0}) or await db.audit.find_one({"acao": "loteamento.subdivisao", "entity_id": com_lotes}, {"_id": 0})
        chk("mudança de principal fica na auditoria", bool(aud), aud)
        d = await RL.get_loteamento(pri, adm)
        chk("tela do principal lista as subdivisões; da subdivisão mostra o principal", {x["id"] for x in d["subdivisoes"]} == {sub1, com_lotes} and (await RL.get_loteamento(com_lotes, adm))["principal"]["id"] == pri
            and (await RL.get_loteamento(com_lotes, adm))["tem_lotes"], d["subdivisoes"])
        e = await erro(RL.definir_principal(pri, RL.PrincipalIn(parent_id=pri), adm))
        chk("produto não pode ser subdivisão dele mesmo", e and "dele mesmo" in e.detail, e and e.detail)
        outro = await novo(f"{P}Outro")
        e = await erro(RL.definir_principal(pri, RL.PrincipalIn(parent_id=outro), adm))
        chk("produto que já tem subdivisões não vira subdivisão", e and "já tem subdivisões" in e.detail, e and e.detail)
        # ajuste local: produto JÁ EM USO não vira subdivisão sem migrar as ligações
        usado = await novo(f"{P}Em uso")
        await db.roletas.insert_one({"id": f"{P}rol", "nome": f"{P}Roleta", "produto_id": usado, "status": "ativa"})
        await db.plantao_locais.insert_one({"id": f"{P}loc", "nome": f"{P}Stand", "tipo": "empreendimento", "empreendimento_id": usado})
        await db.origem_mapeamentos.insert_one({"id": f"{P}map", "canal": "qualquer", "tipo": "campanha", "chave": "teste", "produto_id": usado})
        e = await erro(RL.definir_principal(usado, RL.PrincipalIn(parent_id=pri), adm))
        chk("produto em uso (roleta, local de plantão, mapeamento de origem): pede confirmação (409) sem mudar nada", e and e.status_code == 409 and e.detail["ligacoes"]["roletas"] == 1
            and e.detail["ligacoes"]["locais"] == 1 and e.detail["ligacoes"]["mapeamentos"] == 1 and (await db.loteamentos.find_one({"id": usado}))["parent_id"] is None, e and e.detail)
        chk("produto em uso sem confirmar continua nas listas de produto", usado in [x["id"] for x in await RLD.produtos()])
        # editar o produto não muda o principal
        cur = await db.loteamentos.find_one({"id": com_lotes}, {"_id": 0})
        await RL.update_loteamento(com_lotes, RL.LoteamentoIn(**{**{k: v for k, v in cur.items() if k in RL.LoteamentoIn.model_fields}, "parent_id": None}), adm)
        chk("salvar o cadastro do produto não tira da subdivisão", (await db.loteamentos.find_one({"id": com_lotes}))["parent_id"] == pri)
        # tirar da subdivisão
        await RL.definir_principal(com_lotes, RL.PrincipalIn(parent_id=None), adm)
        chk("tirar da subdivisão: volta a ser produto principal", (await db.loteamentos.find_one({"id": com_lotes}))["parent_id"] is None and com_lotes in [x["id"] for x in await RLD.produtos()])
        # nada muda para os produtos existentes
        chk("listas de produto: os existentes continuam todos", set(antes) <= {x["id"] for x in await RLD.produtos()}, antes)
        chk("roletas, locais de plantão e mapeamentos existentes intocados", [r for r in await db.roletas.find({"id": {"$not": {"$regex": f"^{P}"}}}, {"_id": 0}).to_list(200)] == roletas0
            and [x for x in await db.plantao_locais.find({"id": {"$not": {"$regex": f"^{P}"}}}, {"_id": 0}).to_list(200)] == locais0
            and [x for x in await db.origem_mapeamentos.find({"id": {"$not": {"$regex": f"^{P}"}}}, {"_id": 0}).to_list(500)] == maps0)
        chk("tabelas e lotes existentes intocados", await db.price_tables.count_documents({}) == tabs0 and await db.lots.count_documents({"loteamento_id": {"$nin": criados}}) == lots0)
        alvo = await rpl.coords_local({"id": "x", "empreendimento_id": sub1, "lat": None, "lng": None})
        chk("localização do plantão numa subdivisão nova usa a herdada do principal", alvo == (-15.7, -47.8, "empreendimento"), alvo)
    finally:
        await db.loteamentos.delete_many({"id": {"$in": criados}})
        for c in ("lots", "roletas", "plantao_locais", "origem_mapeamentos"):
            await db[c].delete_many({"id": {"$regex": f"^{P}"}})
        await db.audit.delete_many({"entity_id": {"$in": criados}})
        await db.subdivisao_migracoes.delete_many({"filho_id": {"$in": criados}})
        print("OK", len(OK))
        print("FALHAS", FAIL)

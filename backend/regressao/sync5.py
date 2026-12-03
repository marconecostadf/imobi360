"""Regressão SINCRONIZAÇÃO 5: regime de bens no autocadastro, WhatsApp agendado no histórico do lead, corretor responsável
obrigatório para gestor (incluindo Gerente Administrativo) e troca do corretor da venda (reserva, lote, parcelas, comissões),
e localização do produto alimentando o GPS do plantão (banco isolado, avisos bloqueados)."""
import os, sys
sys.path.insert(0, "/app/backend")
from dotenv import dotenv_values
for k, v in dotenv_values("/app/backend/.env").items():
    os.environ.setdefault(k, v)
import server  # noqa: F401
import core, tenant, cadastro_link as CL, corretor_resp as CR, routes_crm as CRM, routes_loteamentos as RL, roleta_plantao as rpl
from fastapi import HTTPException

OK, FAIL = [], []


async def bloq(*a, **k):
    return None

for m in list(sys.modules.values()):
    if getattr(m, "__name__", "").startswith(("core", "routes", "corretor_resp", "cadastro_link")) and hasattr(m, "notify"):
        m.notify = bloq
db = core.db
P = "TEST_S5_"


def chk(nome, cond, info=""):
    (OK if cond else FAIL).append(nome + ("" if cond else f" → {info}"))


async def erro(coro):
    try:
        await coro
        return None
    except HTTPException as e:
        return e


def u(k, role, sup=None):
    return {"id": f"{P}{k}", "name": f"{P}{k}", "email": f"{P}{k}@example.invalid", "role": role, "active": True, "superior_id": sup, "imobiliaria_id": "luh",
            "permissions": core.DEFAULT_ROLE_PERMS.get(role, [])}


async def main():
    tenant.definir(tenant.LUH)
    adm = await db.users.find_one({"email": os.environ["ADMIN_EMAIL"]}, {"_id": 0}) or {"id": "TEST_REG_ADMIN", "name": "TEST Admin"}
    adm = {**adm, "role": "ADMIN", "permissions": core.DEFAULT_ROLE_PERMS["ADMIN"]}
    G1, G2, A, B = u("G1", "GERENTE"), u("G2", "GERENTE"), u("A", "CORRETOR", f"{P}G1"), u("B", "CORRETOR", f"{P}G2")
    GA = u("GA", "GERENTE_ADM")
    await db.users.insert_many([dict(x) for x in (G1, G2, A, B, GA)])
    try:
        # 1) autocadastro: regime de bens só para Casado/União estável
        cp = {"estado_civil": "obrigatorio"}
        chk("autocadastro: Casado(a) sem regime de bens → falta 'Regime de bens'", "Regime de bens" in CL.faltando({"estado_civil": "Casado(a)"}, cp))
        chk("autocadastro: União estável com regime → ok", CL.faltando({"estado_civil": "União estável", "regime_casamento": "Comunhão parcial de bens"}, cp) == [])
        chk("autocadastro: Solteiro(a) não pede regime", CL.faltando({"estado_civil": "Solteiro(a)"}, cp) == [])
        chk("autocadastro: campo opcional não exige regime", CL.faltando({"estado_civil": "Casado(a)"}, {"estado_civil": "opcional"}) == [])
        # 3) WhatsApp agendado → histórico do lead
        await db.leads.insert_one({"id": f"{P}lead", "nome": "TESTE Lead", "telefone": "+5561999990000", "corretor_id": adm["id"], "historico": [], "imobiliaria_id": "luh"})
        r = await CRM.whatsapp_agendado(f"{P}lead", CRM.WhatsAgendadoIn(quando="2027-01-05T14:30:00-03:00", texto="Olá, TESTE"), adm)
        ld = await db.leads.find_one({"id": f"{P}lead"}, {"_id": 0})
        chk("WhatsApp agendado registrado no histórico com data e texto", ld["historico"][-1]["descricao"] == 'Mensagem de WhatsApp agendada para 05/01/2027 às 14:30: "Olá, TESTE"', ld["historico"][-1])
        chk("WhatsApp agendado: data inválida recusada", (await erro(CRM.whatsapp_agendado(f"{P}lead", CRM.WhatsAgendadoIn(quando="amanhã"), adm))).status_code == 400)
        # 4) corretor responsável
        e = await erro(CR.resolver(G1, None))
        chk("gestor sem corretor responsável: bloqueia com a mensagem", e and e.detail == CR.MSG, e and e.detail)
        chk("gestor pode ficar com a venda (ele mesmo)", (await CR.resolver(G1, G1["id"]))["id"] == G1["id"])
        chk("corretor lança sempre em nome próprio", (await CR.resolver(A, B["id"]))["id"] == A["id"])
        chk("Gerente Administrativo também escolhe o corretor", CR.escolhe(GA) and (await CR.get_opcoes(GA))["obrigatorio"])
        chk("quem lançou fica registrado", CR.lancado_por(G1, A) == {"lancado_por_id": G1["id"], "lancado_por_nome": G1["name"]} and CR.lancado_por(A, A) == {})
        # troca do corretor da venda (aprovada pela loteadora)
        await db.lots.insert_one({"id": f"{P}lot", "loteamento_id": f"{P}lt", "quadra": "1", "lote": "1", "status": "reservado", "reserva_id": f"{P}res", "reserva_corretor_id": A["id"]})
        await db.reservas.insert_one({"id": f"{P}res", "lote_id": f"{P}lot", "corretor_id": A["id"], "corretor_name": A["name"], "status": "ativa", "historico": []})
        await db.propostas.insert_one({"id": f"{P}prop", "numero": 9901, "status": "aprovada_loteadora", "corretor_id": A["id"], "corretor": {"id": A["id"], "name": A["name"]},
                                       "reserva_id": f"{P}res", "lote": {"id": f"{P}lot"}, "historico": [], "assinaturas": [{"papel": "corretor", "nome": A["name"]}], "imobiliaria_id": "luh"})
        await db.fin_parcelas.insert_one({"id": f"{P}parc", "venda_id": f"{P}prop", "corretor_id": A["id"], "corretor_nome": A["name"]})
        await db.comissoes.insert_many([
            {"id": f"{P}c1", "venda_id": f"{P}prop", "funcao": "corretor", "status": "prevista", "pessoa_id": A["id"], "historico": []},
            {"id": f"{P}c2", "venda_id": f"{P}prop", "funcao": "gerente", "status": "paga", "pessoa_id": G1["id"], "historico": []}])
        e = await erro(CR.trocar_corretor(f"{P}prop", CR.TrocaIn(corretor_id=B["id"]), A))
        chk("corretor não troca o corretor da venda", e and e.status_code == 403)
        r = await CR.trocar_corretor(f"{P}prop", CR.TrocaIn(corretor_id=B["id"], motivo="TESTE troca"), adm)
        p = await db.propostas.find_one({"id": f"{P}prop"}, {"_id": 0})
        res = await db.reservas.find_one({"id": f"{P}res"}, {"_id": 0})
        lot = await db.lots.find_one({"id": f"{P}lot"}, {"_id": 0})
        par = await db.fin_parcelas.find_one({"id": f"{P}parc"}, {"_id": 0})
        c1, c2 = [await db.comissoes.find_one({"id": f"{P}{x}"}, {"_id": 0}) for x in ("c1", "c2")]
        chk("troca na aprovada pela loteadora: proposta com o novo corretor e histórico", p["corretor_id"] == B["id"] and p["historico"][-1]["acao"] == "corretor da venda alterado" and "TESTE troca" in p["historico"][-1]["obs"], p["historico"][-1:])
        chk("troca: assinatura pendente do corretor com o novo nome", p["assinaturas"][0]["nome"] == B["name"])
        chk("troca: reserva e lote passam para o novo corretor", res["corretor_id"] == B["id"] and lot["reserva_corretor_id"] == B["id"], (res["corretor_id"], lot.get("reserva_corretor_id")))
        chk("troca: parcelas passam para o novo corretor", par["corretor_id"] == B["id"])
        chk("troca: comissão prevista passa para o novo corretor", c1["pessoa_id"] == B["id"] and not c1.get("revisar"), c1)
        chk("troca: comissão já paga fica marcada para o financeiro revisar (não muda de pessoa)", c2["pessoa_id"] == G1["id"] and c2.get("revisar") == "corretor da venda alterado – revisar" and r["comissoes_revisar"] >= 1, (c2, r))
        await db.propostas.update_one({"id": f"{P}prop"}, {"$set": {"status": "cancelada"}})
        e = await erro(CR.trocar_corretor(f"{P}prop", CR.TrocaIn(corretor_id=A["id"]), adm))
        chk("proposta cancelada: não troca o corretor", e and e.status_code == 400)
        # 5) localização do produto (GPS) → alimenta o plantão
        await db.loteamentos.insert_one({"id": f"{P}lt", "nome": "TEST Produto GPS", "parent_id": None, "lat": None, "lng": None, "imobiliaria_id": "luh"})
        e = await erro(RL.atualizar_localizacao_produto(f"{P}lt", RL.LocalizacaoProdutoIn(lat=-15.5, lng=-47.5), A))
        chk("localização do produto: corretor não pode", e and e.status_code == 403)
        e = await erro(RL.atualizar_localizacao_produto(f"{P}lt", RL.LocalizacaoProdutoIn(lat=-95, lng=-47.5), G1))
        chk("localização do produto: coordenada inválida recusada", e and e.status_code == 400)
        st = await RL.atualizar_localizacao_produto(f"{P}lt", RL.LocalizacaoProdutoIn(lat=-15.1234567, lng=-47.7654321, precisao=12.6), G1)
        await RL.atualizar_localizacao_produto(f"{P}lt", RL.LocalizacaoProdutoIn(lat=-15.2, lng=-47.8), GA)
        lt = await db.loteamentos.find_one({"id": f"{P}lt"}, {"_id": 0})
        chk("localização do produto: Gerente grava (6 casas, precisão, quem)", st["lat"] == -15.123457 and st["localizacao_precisao_m"] == 13 and st["localizacao_por"] == G1["name"], st)
        chk("localização do produto: histórico de/para", len(lt["historico_localizacao"]) == 2 and lt["historico_localizacao"][1]["de"] == [-15.123457, -47.765432], lt.get("historico_localizacao"))
        sup = u("SUP", "SUPERVISOR")
        e = await erro(RL.atualizar_localizacao_produto(f"{P}lt", RL.LocalizacaoProdutoIn(lat=-15.2, lng=-47.8), sup))
        chk("localização do produto: Supervisor sem permissão de gerenciar não pode", e and e.status_code == 403)
        st2 = await RL.atualizar_localizacao_produto(f"{P}lt", RL.LocalizacaoProdutoIn(lat=-15.2, lng=-47.8), {**sup, "permissions": ["escala.gerenciar"]})
        chk("localização do produto: quem tem 'gerenciar escala' pode coletar", st2["lat"] == -15.2)
        alvo = await rpl.coords_local({"id": f"{P}loc", "empreendimento_id": f"{P}lt", "lat": None, "lng": None})
        chk("plantão sem coordenadas usa a localização coletada do produto", alvo == (-15.2, -47.8, "empreendimento"), alvo)
    finally:
        rx = {"$regex": f"^{P}"}
        for c in ("users", "leads", "lots", "reservas", "propostas", "fin_parcelas", "comissoes", "loteamentos"):
            await db[c].delete_many({"id": rx})
        print("OK", len(OK))
        print("FALHAS", FAIL)

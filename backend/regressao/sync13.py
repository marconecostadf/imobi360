"""Regressão SINCRONIZAÇÃO 13: produto EM USO vira subdivisão levando as ligações para o principal (pede confirmação,
mostra o que vai junto, audita) e a roleta/escala/presença do principal continuam funcionando com o que recebeu
(Etapa 0, escalas vinculadas, ponto do produto) – banco isolado, envios bloqueados, GPS com as regras exatas."""
import os, sys
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
sys.path.insert(0, "/app/backend")
from dotenv import dotenv_values
for k, v in dotenv_values("/app/backend/.env").items():
    os.environ.setdefault(k, v)
import server  # noqa: F401
import core, tenant, routes_loteamentos as RL, routes_leads as RLD, routes_sdr as sdr, roleta_plantao as rpl, roleta_escala as res, represados as rep, escala_vinculo as ev
from fastapi import HTTPException

TZ = ZoneInfo("America/Sao_Paulo")
ENV = []


async def bloq(*a, **k):
    ENV.append(a[0] if a else "")

for m in list(sys.modules.values()):
    if getattr(m, "__name__", "").startswith(("core", "routes", "roleta", "server", "escala", "notif", "fcm", "lead", "represados")):
        for n in ("notify", "send_email", "send_push", "entregar_push", "enfileirar_push"):
            if hasattr(m, n):
                setattr(m, n, bloq)
RELOGIO = {"t": None}
_now = core.now
for m in (core, rpl, res, sdr, rep):
    m.now = lambda: RELOGIO["t"] or _now()

db = core.db
HOJE = datetime.now(TZ).date()
DIA = HOJE.isoformat()
P = "TEST_MIG_"
U = {k: f"{P}u{k}" for k in "AB"}
LAT, LNG = -15.6, -47.6
OK, FAIL = [], []


def chk(nome, cond, info=""):
    (OK if cond else FAIL).append(nome + ("" if cond else f" → {info}"))


async def enviar(n, prod, rol):
    ld = {"id": f"{P}lead{n}", "nome": f"{P}LEAD {n}", "telefone": f"6192000{n:04d}", "produto": {"id": prod["id"], "nome": prod["nome"]}, "status": "novo", "corretor_id": None,
          "created_at": core.iso(), "historico": [], "passagens": []}
    await db.leads.insert_one(dict(ld))
    m = await sdr.enviar_para_roleta(ld, await db.roletas.find_one({"id": rol}, {"_id": 0}))
    return (m or {}).get("user_id"), await db.leads.find_one({"id": ld["id"]}, {"_id": 0})


async def main():
    tenant.definir(tenant.LUH)
    adm = await db.users.find_one({"email": os.environ["ADMIN_EMAIL"]}, {"_id": 0, "password_hash": 0})
    adm["permissions"] = await core.role_perms(adm["role"])
    criados = []
    RELOGIO["t"] = datetime.combine(HOJE, datetime.min.time()).replace(hour=10, tzinfo=TZ)
    try:
        async def novo(nome, **extra):
            r = await RL.create_loteamento(RL.LoteamentoIn(nome=nome, motor="botanico", organizacao="quadra_lote", **extra), adm)
            criados.append(r["id"])
            return await db.loteamentos.find_one({"id": r["id"]}, {"_id": 0})
        filho = await novo(f"{P}Unique One", lat=LAT, lng=LNG)
        pri = await novo(f"{P}Unique")
        # o produto em uso: plantões em 2 locais (escalas vinculadas), roleta ligada à escala, roleta do plantão, lead, corretor com foco, link, mapeamento
        per = [{"id": "pm", "nome": "manhã", "inicio": "08:00", "fim": "13:00", "vagas": 1}]
        for n in (1, 2):
            await db.plantao_locais.insert_one({"id": f"{P}L{n}", "nome": f"{P}Stand {n}", "tipo": "empreendimento", "empreendimento_id": filho["id"], "dias": list(range(7)), "ativo": True,
                                                "periodos": per, "raio_m": 200})
            await db.escalas.insert_one({"id": f"{P}E{n}", "nome": f"{P}Escala {n}", "status": "publicada", "inicio": (HOJE - timedelta(days=1)).isoformat(), "fim": (HOJE + timedelta(days=5)).isoformat(), "local_ids": [f"{P}L{n}"]})
        for n, k in ((1, "A"), (2, "B")):
            await db.users.insert_one({"id": U[k], "name": f"{P}{k}", "email": f"{U[k]}@example.invalid", "role": "CORRETOR", "active": True, "produto": {"modo": "escolher", "itens": [filho["id"]]}})
            await db.plantoes.insert_one({"id": f"{P}pl{k}", "escala_id": f"{P}E{n}", "data": DIA, "local_id": f"{P}L{n}", "local_nome": f"{P}Stand {n}", "periodo_id": "pm", "inicio": "08:00", "fim": "13:00",
                                          "vaga": 1, "corretor_id": U[k], "corretor_nome": f"{P}{k}", "status": "ok", "presenca": None})
        await ev.vincular(f"{P}E1", ev.VincularIn(outra_id=f"{P}E2"), adm)
        await db.roletas.insert_many([
            {"id": f"{P}rol", "nome": f"{P}Roleta", "produto_id": filho["id"], "produto_nome": filho["nome"], "tipo": "normal", "status": "ativa", "dias": list(range(7)), "hora_ini": "00:00", "hora_fim": "23:59",
             "membros": [{"user_id": U["A"], "nome": f"{P}A", "qtd": None, "ausente": False}], "qtd_padrao": 1, "forma": "sequencial", "fora_horario": "fila", "perde_vez": True, "pos": 0, "na_vez": 0,
             "volta": {}, "rodada": 1, "atual": None, "ultimo": None, "historico": [], "escala": {"ativo": True, "locais": [f"{P}L1"], "participantes": "todos"}},
            {"id": f"{P}rolp", "nome": f"{P}Roleta do Plantão", "produto_id": filho["id"], "produto_nome": filho["nome"], "tipo": "plantao", "status": "ativa"}])
        await db.leads.insert_one({"id": f"{P}antigo", "nome": f"{P}Lead antigo", "telefone": "61990000001", "produto": {"id": filho["id"], "nome": filho["nome"]}, "historico": []})
        await db.links_contato.insert_one({"id": f"{P}link", "nome": f"{P}Link Instagram", "produto_id": filho["id"], "produto_nome": filho["nome"]})
        await db.origem_mapeamentos.insert_one({"id": f"{P}map", "canal": "meta", "chave": "TESTE campanha", "produto_id": filho["id"], "produto_nome": filho["nome"]})

        # 1) sem confirmar: 409 com a lista do que vai junto (com nomes) e nada muda
        try:
            await RL.definir_principal(filho["id"], RL.PrincipalIn(parent_id=pri["id"]), adm)
            chk("produto em uso: pede confirmação antes de mover", False, "moveu")
        except HTTPException as e:
            d = e.detail
            chk("produto em uso: 409 com contagem das ligações", e.status_code == 409 and d["code"] == "produto_em_uso" and d["ligacoes"]["roletas"] == 2 and d["ligacoes"]["locais"] == 2
                and d["ligacoes"]["leads"] == 1 and d["ligacoes"]["corretores"] == 2 and d["ligacoes"]["links"] == 1 and d["ligacoes"]["mapeamentos"] == 1, d.get("ligacoes"))
            chk("lista mostra os nomes (roletas, locais, link, mapeamento, corretores)", set(d["detalhes"]["roletas"]) == {f"{P}Roleta", f"{P}Roleta do Plantão"} and set(d["detalhes"]["locais"]) == {f"{P}Stand 1", f"{P}Stand 2"}
                and d["detalhes"]["links"] == [f"{P}Link Instagram"] and d["detalhes"]["mapeamentos"] == ["meta TESTE campanha"] and len(d["detalhes"]["corretores"]) == 2, d.get("detalhes"))
            chk("lista avisa do ponto do plantão (principal sem localização recebe a do produto)", "ainda não tem localização" in (d["detalhes"]["ponto"] or ""), d["detalhes"].get("ponto"))
        chk("sem confirmar: nada mudou", (await db.loteamentos.find_one({"id": filho["id"]}))["parent_id"] is None and (await db.roletas.find_one({"id": f"{P}rol"}))["produto_id"] == filho["id"])
        # 2) confirmado: leva tudo
        r = await RL.definir_principal(filho["id"], RL.PrincipalIn(parent_id=pri["id"], migrar=True), adm)
        rol = await db.roletas.find_one({"id": f"{P}rol"}, {"_id": 0})
        ld = await db.leads.find_one({"id": f"{P}antigo"}, {"_id": 0})
        chk("confirmado: vira subdivisão e as roletas passam para o principal", (await db.loteamentos.find_one({"id": filho["id"]}))["parent_id"] == pri["id"] and rol["produto_id"] == pri["id"]
            and (await db.roletas.find_one({"id": f"{P}rolp"}))["produto_id"] == pri["id"], rol.get("produto_id"))
        chk("locais de plantão, link e mapeamento passam para o principal", await db.plantao_locais.count_documents({"empreendimento_id": pri["id"]}) == 2
            and (await db.links_contato.find_one({"id": f"{P}link"}))["produto_id"] == pri["id"] and (await db.origem_mapeamentos.find_one({"id": f"{P}map"}))["produto_id"] == pri["id"])
        chk("lead vai para o principal e guarda de qual subdivisão veio", ld["produto"]["id"] == pri["id"] and ld["produto"]["subdivisao_id"] == filho["id"] and ld["produto"]["subdivisao_nome"] == filho["nome"], ld["produto"])
        chk("corretores: foco passa do produto para o principal", [(await db.users.find_one({"id": u}))["produto"]["itens"] for u in U.values()] == [[pri["id"]]] * 2)
        pr = await db.loteamentos.find_one({"id": pri["id"]}, {"_id": 0})
        chk("principal sem localização herda a do produto (ponto do plantão igual), com histórico", pr["lat"] == LAT and pr["lng"] == LNG and "herdada" in pr["historico_localizacao"][-1]["origem"], pr.get("historico_localizacao"))
        aud = await db.audit.find_one({"action": "loteamento.subdivisao", "entity_id": filho["id"]}, {"_id": 0})
        mg = (aud or {}).get("details", {}).get("migrado") or {}
        chk("auditoria registra tudo o que foi levado (ids)", set(mg.get("roletas", [])) == {f"{P}rol", f"{P}rolp"} and set(mg.get("locais", [])) == {f"{P}L1", f"{P}L2"} and mg.get("leads") == [f"{P}antigo"]
            and mg.get("links") == [f"{P}link"] and mg.get("mapeamentos") == [f"{P}map"], aud)
        chk("registro da migração guardado para conferir/desfazer", await db.subdivisao_migracoes.count_documents({"filho_id": filho["id"], "pai_id": pri["id"]}) == 1)
        chk("resposta resume a migração e avisa das 2 roletas de plantão? (só 1 de plantão: sem aviso)", r["migrado"]["roletas"] == 2 and r["aviso"] is None, r)
        chk("listas de produto: mostra o principal e não a subdivisão", pri["id"] in [x["id"] for x in await RLD.produtos()] and filho["id"] not in [x["id"] for x in await RLD.produtos()])
        # 3) roleta/escala/presença do principal funcionando (Etapa 0, vinculadas, ponto do produto)
        prod = {"id": pri["id"], "nome": pri["nome"]}
        m, x = await enviar(1, prod, f"{P}rol")
        chk("Etapa 0 no principal: ninguém com presença → REPRESADO", m is None and x.get("represado"), (m, x.get("represado")))
        rp = await rpl.marcar_presenca(f"{P}plB", None, rpl.PresencaIn(lat=LAT - 0.0005, lng=LNG, precisao=10), {"id": U["B"], "name": f"{P}B", "role": "CORRETOR"})
        x = await db.leads.find_one({"id": f"{P}lead1"}, {"_id": 0})
        chk("presença por GPS no ponto herdado do principal confere (origem produto)", rp["presenca"]["via"] == "gps" and rp["presenca"]["origem_coord"] == "empreendimento", rp.get("presenca"))
        chk("escala vinculada continua junto: B (Stand 2) recebe o represado", (x.get("oferta") or {}).get("corretor_id") == U["B"] and not x.get("represado"), x.get("oferta"))
        try:
            await rpl.marcar_presenca(f"{P}plA", None, rpl.PresencaIn(lat=LAT - 0.02, lng=LNG, precisao=10), {"id": U["A"], "name": f"{P}A", "role": "CORRETOR"})
            chk("longe do ponto do principal: bloqueia (regras exatas)", False, "marcou")
        except HTTPException as e:
            chk("longe do ponto do principal: bloqueia (regras exatas)", e.status_code == 400, e.detail)
        tu = await rpl.turno_atual(await db.roletas.find_one({"id": f"{P}rolp"}, {"_id": 0}))
        chk("Roleta do Plantão do principal enxerga os plantões levados", tu and {e["user_id"] for e in tu["escalados"]} == set(U.values()), tu and tu["escalados"])
        lv = await ev.listar(f"{P}E1", adm)
        chk("escalas seguem vinculadas (mesmo produto agora = principal)", [y["id"] for y in lv["vinculadas"]] == [f"{P}E2"], lv["vinculadas"])
        ver = await res.verificar(pri["id"], pri["nome"], [f"{P}L1"])
        chk("ligar roleta à escala no principal: crítica ok com a vinculada", "participam juntas" in ver["mensagem"], ver.get("mensagem"))
        # 4) produto sem uso continua indo direto (sem pedir)
        livre = await novo(f"{P}Livre")
        r = await RL.definir_principal(livre["id"], RL.PrincipalIn(parent_id=pri["id"]), adm)
        chk("produto sem uso: vira subdivisão sem pedir confirmação", r["ok"] and r["migrado"] is None)
    finally:
        RELOGIO["t"] = None
        rx = {"$regex": f"^{P}"}
        await db.loteamentos.delete_many({"id": {"$in": criados}})
        for c in ("roletas", "plantao_locais", "escalas", "plantoes", "users", "leads", "links_contato", "origem_mapeamentos"):
            await db[c].delete_many({"id": rx})
        await db.audit.delete_many({"entity_id": {"$in": criados}})
        await db.subdivisao_migracoes.delete_many({"filho_id": {"$in": criados}})
        await db.escala_log.delete_many({"escala_id": rx})
        print("OK", len(OK))
        print("FALHAS", FAIL)

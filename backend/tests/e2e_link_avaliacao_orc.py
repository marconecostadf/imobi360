"""RODADA: link de cadastro (campos, modelos, 48h, base temporária), detalhes dos ambientes e impressão do orçamento. Só TESTE; avisos capturados."""
import asyncio, sys
from datetime import date, timedelta
sys.path.insert(0, "/app/backend")
from starlette.requests import Request
import server  # noqa: F401
import core, tenant
import routes_rodada2 as r2
import cadastro_link as cl
import aval_opcoes as ao
import imoveis_terceiros as it
import routes_comercial as rc
from tenant import LUH

NOT = []


async def cap(*a, **k):
    NOT.append((a, k))

for m in (r2, cl, core):
    m.notify = cap
db = core.db
OK, FAIL = [], []
U, AUTOS, PEOPLE, MODS = [], [], [], []
REQ = Request({"type": "http", "headers": [], "client": ("203.0.113.9", 1)})


def chk(n, c, i=""):
    (OK if c else FAIL).append(n + ("" if c else f" → {i}"))


async def erro(coro):
    try:
        await coro
    except Exception as e:  # noqa: BLE001
        return (getattr(e, "status_code", None), str(getattr(e, "detail", e)))
    return None


async def usuario(uid, role, sup=None):
    u = {"id": uid, "name": f"TEST {uid}", "email": f"{uid.lower()}@example.invalid", "role": role, "active": True, "teste": True, "superior_id": sup}
    await db.users.insert_one(dict(u)); U.append(uid)
    u["permissions"] = await core.role_perms(role)
    return u


async def link(C, nome, **kw):
    r = await r2.gerar_link(r2.AutoLinkIn(nome=nome, telefone="61999990011", canal="copiar", **kw), C)
    AUTOS.append(r["id"])
    a = await db.autocadastros.find_one({"id": r["id"]}, {"_id": 0})
    await db.autocadastros.update_one({"id": r["id"]}, {"$set": {"aberto_em": core.iso(core.now() - timedelta(minutes=5))}})
    return r, a


async def velho():
    await db.autocadastros.update_many({"id": {"$in": AUTOS}}, {"$set": {"aberto_em": core.iso(core.now() - timedelta(minutes=5))}})


async def main():
    tenant.definir(LUH)
    tenant.modo_teste.set(True); tenant.ver_teste.set(True)
    try:
        G = await usuario("TEST_LC_GER", "GERENTE")
        C = await usuario("TEST_LC_COR", "CORRETOR", G["id"])
        # ---- ITEM 1
        cat = await cl.catalogo(C)
        chk("tela de campos com todos os campos (nome e telefone fixos)", len(cat["campos"]) >= 20 and all(c["fixo"] for c in cat["campos"] if c["key"] in ("nome", "whatsapp")))
        campos = {k: v for k, v in cl.PADRAO.items() if k not in ("rg", "renda", "nome", "whatsapp")}
        campos["doc_numero"] = "opcional"
        r, a = await link(C, "TESTE LINK UM", campos=campos)
        chk("desmarcados (RG, renda) fora do formulário; nome/telefone sempre", "rg" not in a["campos"] and "renda" not in a["campos"] and a["campos"]["nome"] == a["campos"]["whatsapp"] == "obrigatorio")
        from datetime import datetime as _dt
        h = (_dt.fromisoformat(a["expires_at"]) - _dt.fromisoformat(a["created_at"])).total_seconds() / 3600
        chk("validade de 48 horas", 47.9 < h < 48.1, h)
        pub = await r2.pub_auto(a["token"])
        chk("formulário recebe só os campos marcados + validade", "rg" not in pub["campos"] and pub["expires_at"] == a["expires_at"])
        chk("corretor não cria modelo da empresa", (await erro(cl.criar_modelo(cl.ModeloIn(nome="x", campos={}), C)))[0] == 403)
        m = await cl.criar_modelo(cl.ModeloIn(nome="TESTE Modelo Construtora X", campos={"nome": "obrigatorio", "whatsapp": "obrigatorio", "email": "obrigatorio", "doc_renda": "opcional"}, padrao_produtos=["TEST_PROD_U"]), G)
        MODS.append(m["id"])
        c2, _ = await cl.campos_do_envio({}, None, "cliente", "TEST_PROD_U")
        chk("modelo padrão do produto vem no envio", set(c2) == {"nome", "whatsapp", "email", "doc_renda"}, c2)
        await cl.campos_do_envio({**c2, "profissao": "opcional"}, m["id"], "cliente", "TEST_PROD_U")
        chk("ajuste no envio não altera o modelo", "profissao" not in (await db.cadastro_modelos.find_one({"id": m["id"]}))["campos"])
        # cliente envia (CPF opcional em branco) → link encerrado na hora
        NOT.clear()
        d = {"nome": "Teste Cliente", "whatsapp": "61999990011", "data_nascimento": "1990-01-01", "estado_civil": "Solteiro(a)"}
        await velho(); await r2.enviar_auto(a["token"], r2.PubAutoIn(dados=d, aceite_lgpd=True, aberto_em=core.iso()), REQ)
        chk("campo opcional em branco: cliente consegue enviar", (await db.autocadastros.find_one({"id": r["id"]}))["status"] == "recebido")
        chk("após o retorno o link é encerrado (sem dados)", (await erro(r2.pub_auto(a["token"])))[1] == cl.MSG_EXPIRADO)
        chk("corretor avisado do envio", any(C["id"] in k.get("extra_users", []) for a_, k in NOT))
        # obrigatório faltando
        r3, a3 = await link(C, "TESTE LINK TRES")
        chk("obrigatório em branco → não envia", (await velho(), await erro(r2.enviar_auto(a3["token"], r2.PubAutoIn(dados={"nome": "X", "whatsapp": "61999990011"}, aceite_lgpd=True), REQ)))[1][0] == 400)
        # 6h e expiração
        await db.autocadastros.update_one({"id": r3["id"]}, {"$set": {"expires_at": core.iso(core.now() + timedelta(hours=5))}})
        NOT.clear(); await cl.tick()
        chk("aviso ao corretor faltando 6h", any("expira em menos de 6h" in a_[1] for a_, k in NOT))
        await db.autocadastros.update_one({"id": r3["id"]}, {"$set": {"expires_at": core.iso(core.now() - timedelta(minutes=1))}})
        chk("após 48h → 'Este link expirou…' sem dados", (await erro(r2.pub_auto(a3["token"])))[1] == cl.MSG_EXPIRADO)
        r4, a4 = await link(C, "TESTE LINK TRES")
        chk("novo link funciona e o anterior não", (await r2.pub_auto(a4["token"]))["corretor"] and (await erro(r2.pub_auto(a3["token"])))[0] == 410)
        # converter
        cpf = "52998224725"
        await db.autocadastros.update_one({"id": r["id"]}, {"$set": {"dados.doc_numero": cpf}})
        v = await r2.validar_auto(r["id"], r2.ValidarIn(dados={**d, "doc_numero": cpf, "nome": "TESTE CLIENTE"}), C)
        PEOPLE.append(v["pessoa_id"])
        x = await db.autocadastros.find_one({"id": r["id"]}, {"_id": 0})
        chk("converter → vai para clientes e some da base temporária", await db.people.find_one({"id": v["pessoa_id"]}) and x["dados"] is None and x["documentos"] == [])
        # já existente pelo CPF → diferenças
        r5, a5 = await link(C, "TESTE LINK CINCO")
        await velho(); await r2.enviar_auto(a5["token"], r2.PubAutoIn(dados={**d, "doc_numero": cpf, "profissao": "ENGENHEIRA"}, aceite_lgpd=True), REQ)
        vv = await r2.ver_auto(r5["id"], C)
        chk("cliente existente pelo CPF → mostra diferenças", vv["existente"] and any(x["campo"] == "profissao" for x in vv.get("diferencas", [])), vv.get("diferencas"))
        chk("descartar sem motivo → bloqueado", (await erro(cl.descartar(r5["id"], cl.DescartarIn(motivo=""), C)))[0] == 400)
        await cl.descartar(r5["id"], cl.DescartarIn(motivo="duplicado TESTE"), C)
        chk("descartar com motivo → dados apagados", (await db.autocadastros.find_one({"id": r5["id"]}))["dados"] is None)
        # 2, 5, 23 e 30 dias
        r6, a6 = await link(C, "TESTE LINK SEIS")
        await velho(); await r2.enviar_auto(a6["token"], r2.PubAutoIn(dados=d, aceite_lgpd=True), REQ)
        for dias, txt in ((2, "aguarda tratamento há 2 dias"), (5, "sem tratamento há 5 dias"), (23, "será apagado em 7 dias")):
            await db.autocadastros.update_one({"id": r6["id"]}, {"$set": {"recebido_em": core.iso(core.now() - timedelta(days=dias, minutes=1))}})
            NOT.clear(); await cl.tick()
            chk(f"{dias} dias sem tratamento → aviso", any(txt in a_[1] for a_, k in NOT), [a_[1] for a_, k in NOT])
        await db.autocadastros.update_one({"id": r6["id"]}, {"$set": {"recebido_em": core.iso(core.now() - timedelta(days=30, minutes=1))}})
        await cl.tick()
        chk("30 dias → apagado automaticamente", (await db.autocadastros.find_one({"id": r6["id"]}))["status"] == "apagado_prazo")
        # ---- ITEM 2
        o = await ao.opcoes(C)
        chk("opções: piso com Porcelanato; banheiro da suíte no quarto", "Porcelanato" in o["listas"]["piso"] and any(c["k"] == "sb_banheira" for c in o["por_comodo"]["quartos"]))
        det = {"armario": "Planejado", "piso": "Porcelanato", "e_suite": True, "sb_box": "Vidro temperado", "sb_banheira": "Jacuzzi-hidromassagem", "sb_bancada": "Granito", "sb_rev_altura": "Até o teto", "closet": "Aberto"}
        rs = ao.resumo("quartos", det)
        chk("resumo só com o preenchido (quarto suíte)", "Banheiro da suíte – Banheira: Jacuzzi-hidromassagem" in rs and "Closet: Aberto" in rs and "Teto" not in rs, rs)
        chk("resumo sem 'É suíte' esconde banheiro da suíte", "Banheiro da suíte" not in ao.resumo("quartos", {**det, "e_suite": False}))
        ficha = {"dados": {"tipo": "Casa", "comodos": {"quartos": {"on": True, "linhas": [{"det": det}, {}, {}]}, "cozinha": {"on": True, "linhas": [{"det": {"armario": "Planejados", "cooktop": "Gás", "bancada": "Ardósia"}}]},
                                                        "lazer": {"on": True, "linhas": [{"det": {"piscina": "Alvenaria", "aquecida": True}}]}}, "gerais": {"solar": "Sim"}}}
        ds = it.descricao_sugerida({}, ficha)
        chk("descrição sugerida com destaques", all(x in ds for x in ("suíte com hidro", "cozinha planejada com cooktop", "porcelanato", "piscina aquecida", "energia solar")), ds)
        G2 = {**G, "role": "GERENTE"}
        chk("Gerente não edita opções (só Ger. Adm/Diretor/Admin)", (await erro(ao.salvar_opcoes({"listas": {}}, G2)))[0] == 403)
        # ---- ITEM 3
        chk("validade = último dia do mês", rc.fim_do_mes(date(2026, 12, 10)) == date(2026, 12, 31) and rc.fim_do_mes(date(2027, 2, 5)) == date(2027, 2, 28) and rc.fim_do_mes(date(2028, 2, 5)) == date(2028, 2, 29))
        v1 = rc._validade(None, {"regras": {}})
        chk("orçamento novo: válido até o último dia do mês atual", rc._data_br(v1.isoformat()) == rc.fim_do_mes(rc._data_br(core.iso())), v1)
        ser = {"pf": [{"qtd": 24, "valor": 1824.41, "descricao": "Plano Fácil"}], "men": [{"qtd": 132, "valor": 900.0, "descricao": "Mensais"}], "anu": [], "ent": []}
        rot = [x[0] for x in rc._plano_ordem(ser, {}, lambda xs, r=False: "x")]
        chk("156x: Plano Fácil (1 a 24) antes de Financiamento (25 a 156)", rot[0] == "PLANO FÁCIL (1 a 24 meses) – Parcelas fixas" and rot[2] == "FINANCIAMENTO (25 a 156 meses)", rot)
        chk("120x: Financiamento (25 a 120 meses)", [x[0] for x in rc._plano_ordem({**ser, "men": [{"qtd": 96, "valor": 1, "descricao": "Mensais"}]}, {}, lambda xs, r=False: "x")][2] == "FINANCIAMENTO (25 a 120 meses)")
    finally:
        b = db.bruto
        await b.autocadastros.delete_many({"id": {"$in": AUTOS}})
        await b.cadastro_modelos.delete_many({"id": {"$in": MODS}})
        await b.people.delete_many({"id": {"$in": PEOPLE}, "teste": True})
        await b.notifications.delete_many({"teste": True, "user_id": {"$in": U}})
        await b.audit_logs.delete_many({"user_id": {"$in": U}})
        await b.users.delete_many({"id": {"$in": U}, "teste": True})
    print("OK", len(OK)); [print("  ✓", x) for x in OK]
    print("FALHAS", FAIL)
    print("avisos capturados (nenhum real):", len(NOT))

asyncio.run(main())

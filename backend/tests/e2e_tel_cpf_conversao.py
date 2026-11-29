"""Conversão do cadastro pelo link: achar cliente pelo telefone (últimos 11 dígitos) e nunca trocar CPF sem escolha. Só TESTE."""
import asyncio, sys
sys.path.insert(0, "/app/backend")
import server  # noqa: F401
import core, tenant
import routes_rodada2 as r2
from tenant import LUH

NOT = []


async def cap(*a, **k):
    NOT.append((a, k))

for m in (r2, core):
    m.notify = cap
db = core.db
OK, FAIL = [], []
U, AUTOS, PEOPLE = [], [], []
MODO = sys.argv[1] if len(sys.argv) > 1 else "teste"


def chk(n, c, i=""):
    (OK if c else FAIL).append(n + ("" if c else f" → {i}"))


def cpf(base):
    d = [int(x) for x in base]
    for n in (10, 11):
        s = sum(v * (n - i) for i, v in enumerate(d)) % 11
        d.append(0 if s < 2 else 11 - s)
    return "".join(map(str, d))


async def erro(coro):
    try:
        await coro
    except Exception as e:  # noqa: BLE001
        return (getattr(e, "status_code", None), str(getattr(e, "detail", e)))
    return None


async def pessoa(nome, tel, doc, owner):
    pid = core.new_id()
    await db.people.insert_one({"id": pid, "nome": nome, "whatsapp": tel, "doc_numero": doc, "tipos": ["cliente"], "owner_id": owner, "teste": True, "created_at": core.iso(), "historico": []})
    PEOPLE.append(pid)
    return pid


async def auto(nome, tel, doc, cor):
    aid = core.new_id()
    await db.autocadastros.insert_one({"id": aid, "token": core.new_id(), "status": "recebido", "teste": True, "corretor_id": cor, "corretor_nome": "TEST", "tipo": "cliente", "created_at": core.iso(), "recebido_em": core.iso(),
                                       "expires_at": core.iso(), "dados": {"nome": nome, "whatsapp": tel, "doc_numero": doc, "data_nascimento": "1990-01-01", "estado_civil": "Solteiro(a)"}, "documentos": [], "historico": []})
    AUTOS.append(aid)
    return aid


async def novos_por_tel(tel):
    return await db.people.count_documents({"whatsapp": {"$regex": f"{tel[-11:]}$"}})


async def main():
    tenant.definir(LUH)
    tenant.modo_teste.set(True); tenant.ver_teste.set(True)
    A = {"id": "TEST_TC_ADM", "name": "TEST TC ADM", "role": "ADMIN", "active": True, "teste": True}
    await db.users.insert_one(dict(A)); U.append(A["id"])
    A["permissions"] = await core.role_perms("ADMIN")
    try:
        # CASO 1: cliente salvo "61988887701" sem CPF; recebido "+5561988887701"
        p1 = await pessoa("TEST TC UM", "61988887701", "", A["id"])
        a1 = await auto("TEST TC UM", "55 (61) 98888-7701", cpf("529982247"), A["id"])
        v = await r2.ver_auto(a1, A)
        print("caso 1 – Conferir mostra existente:", (v.get("existente") or {}).get("id") == p1)
        r = await r2.validar_auto(a1, r2.ValidarIn(dados=v["dados"]), A)
        print("caso 1 – conversão: pessoa", "EXISTENTE" if r["pessoa_id"] == p1 else "NOVA (duplicado)", "| total com o telefone:", await novos_por_tel("61988887701"))
        PEOPLE.append(r["pessoa_id"])
        if MODO == "teste":
            chk("caso 1: +55 acha o cliente salvo sem +55 (sem duplicar)", r["pessoa_id"] == p1 and await novos_por_tel("61988887701") == 1, r)
        # CASO 2: telefone igual, CPF diferente
        c_ant, c_novo = cpf("111444777"), cpf("123456789")
        p2 = await pessoa("TEST TC DOIS", "5561988887702", c_ant, A["id"])
        a2 = await auto("TEST TC DOIS", "+5561988887702", c_novo, A["id"])
        v = await r2.ver_auto(a2, A)
        e = await erro(r2.validar_auto(a2, r2.ValidarIn(dados=v["dados"]), A))
        doc = (await db.people.find_one({"id": p2}))["doc_numero"]
        print("caso 2 – conversão sem escolha:", e or "aceitou", "| CPF do cliente:", "TROCADO" if doc != c_ant else "mantido")
        if MODO == "teste":
            cf = v.get("conflito_cpf") or {}
            chk("caso 2: Conferir mostra a diferença de CPF", cf.get("atual") == c_ant and cf.get("recebido") == c_novo, v.get("conflito_cpf"))
            chk("caso 2: sem escolha → bloqueia e não troca o CPF", e and e[0] == 409 and doc == c_ant, (e, doc))
            r = await r2.validar_auto(a2, r2.ValidarIn(dados=v["dados"], acao="novo"), A)
            PEOPLE.append(r["pessoa_id"])
            doc = (await db.people.find_one({"id": p2}))["doc_numero"]
            chk("caso 2: 'criar novo' cria outro cliente e mantém o CPF do existente", r["pessoa_id"] != p2 and doc == c_ant, r)
            p3 = await pessoa("TEST TC TRES", "61988887703", cpf("987654321"), A["id"])
            a3 = await auto("TEST TC TRES", "+5561988887703", cpf("135792468"), A["id"])
            v = await r2.ver_auto(a3, A)
            r = await r2.validar_auto(a3, r2.ValidarIn(dados=v["dados"], acao="atualizar"), A)
            doc = (await db.people.find_one({"id": p3}))["doc_numero"]
            chk("caso 2: 'atualizar este cliente' (escolha do usuário) atualiza o mesmo cliente", r["pessoa_id"] == p3 and doc == cpf("135792468"), (r, doc))
            h = (await db.people.find_one({"id": p3}))["historico"]
            chk("caso 2: histórico registra a troca de CPF por escolha", any("CPF" in (x.get("descricao") or "") for x in h), h[-1:])
            lst = await r2.listar_auto("descartado", A)
            chk("filtro Descartados responde", isinstance(lst, list))
    finally:
        await db.people.delete_many({"id": {"$in": PEOPLE}, "teste": True})
        await db.autocadastros.delete_many({"id": {"$in": AUTOS}, "teste": True})
        await db.users.delete_many({"id": {"$in": U}, "teste": True})
    if MODO == "teste":
        print("OK", len(OK)); [print("  ✓", x) for x in OK]
        print("FALHAS", FAIL)
    print("avisos capturados (nenhum real):", len(NOT))

asyncio.run(main())

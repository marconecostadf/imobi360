"""E2E (dados de TESTE): propostas Botânico (dia 18 + 1 parcela ajustada) e Unique (de orçamento) → PDFs + boletos SANDBOX; sem notificações; apaga tudo no fim."""
import asyncio, io, json, os, random, re, sys
sys.path.insert(0, "/app/backend")
from dotenv import dotenv_values
for k, v in dotenv_values("/app/backend/.env").items():
    os.environ.setdefault(k, v)
pid = os.popen("pgrep -f 'uvicorn server' | head -1").read().strip()
for l in open(f"/proc/{pid}/environ").read().split("\0"):
    if l.startswith("ASAAS_API_KEY="):
        os.environ["ASAAS_API_KEY"] = l.split("=", 1)[1]

import server  # noqa: F401  (carrega todas as rotas)
import core, tenant, routes_financeiro as rf, routes_propostas as rp, routes_comercial as rc
from pypdf import PdfReader

ENVIADOS = []


async def bloqueado(*a, **k):
    ENVIADOS.append(str(a[:2])[:120])
    return (True, None)

for m in list(sys.modules.values()):
    for nome in ("notify", "send_email", "send_push", "entregar_push", "enfileirar_push", "relay_push"):
        if getattr(m, "__name__", "").startswith(("core", "routes", "server", "docs", "fcm", "notif")) and hasattr(m, nome):
            setattr(m, nome, bloqueado)
rp._enviar = bloqueado
rf.URLS["producao"] = rf.URLS["sandbox"]  # trava: só sandbox

db = core.db
BOT = ("99475aa1-0ad1-428f-8839-e565634a9fc1", "5dc9b6a0-b2ea-4ce5-9b42-4c8bbc0f1d7e")
UNI = ("8ccbd960-8fcf-470c-a704-a48252529b7e", "a72b7cb6-1e5d-4c6b-af63-f948df46c3f2")
IDS = {"propostas": [], "orcamentos": [], "people": [], "asaas_pay": [], "asaas_cus": []}
DT = re.compile(r"\b\d{2}/\d{2}/\d{4}\b")


def cpf():
    n = [random.randint(0, 9) for _ in range(9)]
    for _ in range(2):
        t = sum(v * w for v, w in zip(n, range(len(n) + 1, 1, -1)))
        n.append((t * 10 % 11) % 10)
    return "".join(map(str, n))


def add_mes(iso, k, dia):
    y, m, _ = map(int, iso.split("-"))
    t = (m - 1 + k)
    yy, mm = y + t // 12, t % 12 + 1
    import calendar
    return f"{yy}-{mm:02d}-{min(dia, calendar.monthrange(yy, mm)[1]):02d}"


def to_iso(br):
    return "-".join(reversed(br.split("/")))


def valores(res):
    return {"valor_final": res["valor_final"], "entrada": res["entrada"]["total"],
            "partes": [(p["nome"], p.get("valor"), round(sum(x["valor"] for x in p.get("parcelas") or []), 2)) for p in res["entrada"]["partes"]],
            "planos": [[(s["descricao"], s["qtd"], s["valor"]) for s in pl["series"]] for pl in res["planos"]]}


def datas(res, plano_id):
    out = {p["nome"]: [x["vencimento"] for x in p.get("parcelas") or []] for p in res["entrada"]["partes"]}
    pl = next((x for x in res["planos"] if x["id"] == plano_id), None)
    out["PLANO"] = [(s["descricao"], s.get("inicio")) for s in (pl or {}).get("series") or []]
    return out


def pdf_txt(b):
    return "\n".join(pg.extract_text() or "" for pg in PdfReader(io.BytesIO(b)).pages)


async def main():
    tenant.definir(tenant.LUH)
    adm = await db.users.find_one({"email": os.environ["ADMIN_EMAIL"]}, {"_id": 0, "password_hash": 0})
    adm["permissions"] = await core.role_perms(adm["role"])
    cont = {c: (await db.counters.find_one({"id": c}) or {}).get("seq") for c in ("propostas", "orcamentos")}
    rep = {}
    try:
        doc = cpf()
        cli = {"id": core.new_id(), "nome": "TEST_DATAS Cliente Teste", "doc_numero": doc, "rg": "0000000", "orgao_expedidor": "SSP", "data_nascimento": "1990-01-01",
               "estado_civil": "Solteiro(a)", "profissao": "Teste", "email": "teste.datas@example.invalid", "whatsapp": "+5500000000000", "tipos": ["cliente"],
               "endereco": {"cep": "70000000", "logradouro": "Rua Teste", "numero": "1", "bairro": "Teste", "cidade": "Brasília", "uf": "DF"},
               "owner_id": adm["id"], "created_at": core.iso(), "historico": []}
        await db.people.insert_one(dict(cli))
        IDS["people"].append(cli["id"])
        cus = await rf.asaas("POST", "/customers", json={"name": cli["nome"], "cpfCnpj": doc, "notificationDisabled": True, "externalReference": cli["id"]})
        IDS["asaas_cus"].append(cus["id"])
        await db.people.update_one({"id": cli["id"]}, {"$set": {"asaas_id": cus["id"]}})

        # ---- Botânico: dia 18 + 1 parcela ajustada (dia 24) ----
        from calc import is_imob, parte_loteadora
        l = await db.loteamentos.find_one({"id": BOT[0]}, {"_id": 0})
        base = rp.PropostaIn(cliente_id=cli["id"], loteamento_id=BOT[0], lote_id=BOT[1], params={})
        m0 = await rp._montar(base, adm)
        partes = m0["res"]["entrada"]["partes"]
        pl, pi = parte_loteadora(partes, l["regras"]), next((x for x in partes if is_imob(x.get("nome"), l["regras"])), None)
        hoje = rf.hoje_br().isoformat()

        prim = add_mes(hoje, 1, 10)

        def lista(p, n=3):
            a = round(p["valor"] / n, 2)
            return [{"valor": a if i < n - 1 else round(p["valor"] - a * (n - 1), 2), "vencimento": add_mes(prim, i, 10), "editada": False} for i in range(n)]
        lot, imob = lista(pl), lista(pi)
        aj = 1
        lot[aj] = {**lot[aj], "vencimento": lot[aj]["vencimento"][:8] + "24", "data_ajustada": True}
        params = {"parcelas_lot": lot, "parcelas_imob": imob, "dia_vencimento": 10}
        r = await rp.emitir(rp.PropostaIn(cliente_id=cli["id"], loteamento_id=BOT[0], lote_id=BOT[1], params=params, plano_id="anual"), adm)
        IDS["propostas"].append(r["id"])
        rep["botanico"] = {"numero": r["numero"], "status": r["status"], "ajustada": f"parcela {aj + 1} de {pl['nome']}"}

        # ---- Unique a partir de orçamento ----
        o = await rc.criar_orcamento(rc.OrcIn(cliente_id=cli["id"], loteamento_id=UNI[0], lote_id=UNI[1], cenarios=[rc.Cenario(nome="Teste datas", params={"entrada_parcelas": 2, "plano_facil": True}, plano_id="156")]), adm)
        IDS["orcamentos"].append(o["id"])
        orc = await db.orcamentos.find_one({"id": o["id"]}, {"_id": 0})
        mo = await rp._montar(rp.PropostaIn(orcamento_id=o["id"]), adm)
        r2 = await rp.emitir(rp.PropostaIn(orcamento_id=o["id"]), adm)
        IDS["propostas"].append(r2["id"])
        rep["unique"] = {"numero": r2["numero"], "status": r2["status"], "orcamento": orc["numero"]}
        await asyncio.sleep(1)

        for chave, base_res, prop_id in (("botanico", m0["res"], r["id"]), ("unique", mo["res"], r2["id"])):
            p = await db.propostas.find_one({"id": prop_id}, {"_id": 0})
            out = rep[chave]
            if chave == "botanico":
                v_base, v_prop = valores(base_res), valores(p["resultado"])
            else:
                v_base, v_prop = valores(orc["cenarios"][0].get("resultado") or base_res), valores(p["resultado"])
            out["valores_iguais"] = v_base == v_prop
            out["valor_final"] = p["resultado"]["valor_final"]
            out["datas_proposta"] = datas(p["resultado"], p["plano_id"])
            out["data_financiamento"] = p["resultado"].get("data_financiamento")
            out["docs"] = {}
            for d in p["documentos"]:
                _, data, _ = await core.read_file(d["file_id"])
                t = pdf_txt(data)
                linhas = [ln.strip()[:160] for ln in t.splitlines() if DT.search(ln)]
                out["docs"][d["nome"]] = linhas[:60]
            pcs = await db.fin_parcelas.find({"venda_id": prop_id}, {"_id": 0}).sort([("grupo", 1), ("n", 1)]).to_list(200)
            out["fin_parcelas"] = [(x["grupo"], x["parte"], x["n"], x["valor"], x["vencimento"]) for x in pcs]
            ids = [x["id"] for x in pcs if x["grupo"] == "imobiliaria"]
            if ids:
                await rf.solicitar(rf.IdsIn(parcela_ids=ids), adm)
                await rf.decidir_boletos(rf.IdsIn(parcela_ids=ids, acao="aprovar"), adm)
            bol = []
            for x in await db.fin_parcelas.find({"id": {"$in": ids}}, {"_id": 0}).sort("n", 1).to_list(200):
                if x.get("asaas_id"):
                    IDS["asaas_pay"].append(x["asaas_id"])
                    pay = await rf.asaas("GET", f"/payments/{x['asaas_id']}")
                    bol.append({"n": x["n"], "venc_parcela": x["vencimento"], "asaas_dueDate": pay["dueDate"], "valor_parcela": x["valor"], "asaas_value": pay["value"], "status": x["status"]})
                else:
                    bol.append({"n": x["n"], "status": x["status"], "erro": x.get("erro")})
            out["boletos_sandbox"] = bol
        rep["ambiente_asaas"] = (await rf.integ()).get("ambiente")
    finally:
        rep["envios_bloqueados"] = ENVIADOS
        rep["limpeza"] = await limpar(cont)
        json.dump(rep, open("/tmp/e2e_datas_rep.json", "w"), ensure_ascii=False, indent=1, default=str)


async def limpar(cont):
    n = {}
    for pay in IDS["asaas_pay"]:
        try:
            await rf.asaas("DELETE", f"/payments/{pay}")
        except Exception as e:
            n.setdefault("erros", []).append(str(e))
    for c in IDS["asaas_cus"]:
        try:
            await rf.asaas("DELETE", f"/customers/{c}")
        except Exception as e:
            n.setdefault("erros", []).append(str(e))
    props = await db.propostas.find({"id": {"$in": IDS["propostas"]}}, {"_id": 0}).to_list(10)
    fids = [d["file_id"] for p in props for d in p.get("documentos") or []]
    fids += [f["id"] for f in await db.files.find({"folder": {"$in": [f"propostas/{i}" for i in IDS["propostas"]]}}, {"_id": 0, "id": 1}).to_list(100)]
    for f in set(fids):
        await core.purge_file(f, "teste")
    n["files"] = (await db.files.delete_many({"id": {"$in": list(set(fids))}})).deleted_count
    for p in props:
        await db.lots.update_one({"id": p["lote"]["id"]}, {"$set": {"status": "disponivel", "reserva_id": None, "reserva_tipo": None, "reserva_corretor_id": None}})
    allids = IDS["propostas"] + IDS["orcamentos"] + IDS["people"]
    n["reservas"] = (await db.reservas.delete_many({"proposta_id": {"$in": IDS["propostas"]}})).deleted_count
    n["fin_parcelas"] = (await db.fin_parcelas.delete_many({"venda_id": {"$in": IDS["propostas"]}})).deleted_count
    n["comissoes"] = (await db.comissoes.delete_many({"venda_id": {"$in": IDS["propostas"]}})).deleted_count
    n["propostas"] = (await db.propostas.delete_many({"id": {"$in": IDS["propostas"]}})).deleted_count
    n["orcamentos"] = (await db.orcamentos.delete_many({"id": {"$in": IDS["orcamentos"]}})).deleted_count
    n["people"] = (await db.people.delete_many({"id": {"$in": IDS["people"]}})).deleted_count
    n["audit"] = (await db.audit.delete_many({"entity_id": {"$in": allids}})).deleted_count
    n["notifications"] = (await db.notifications.delete_many({"$or": [{"link": {"$regex": "|".join(allids)}}, {"message": {"$regex": "TEST_DATAS"}}]})).deleted_count
    n["integracao_log"] = (await db.integracao_log.delete_many({"cobranca": {"$in": IDS["asaas_pay"] + IDS["asaas_cus"]}})).deleted_count
    for c, v in cont.items():
        if v is not None:
            await db.counters.update_one({"id": c}, {"$set": {"seq": v}})
    n["counters_restaurados"] = cont
    return n

asyncio.run(main())

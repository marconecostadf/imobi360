"""Regressão ROLETA – corretor pede para entrar na roleta em andamento, gerente autoriza, sai sozinho ao fim do plantão (banco isolado, envios bloqueados)."""
import asyncio, sys
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
sys.path.insert(0, "/app/backend")
import server  # noqa: F401
import core, tenant, routes_sdr as sdr, roleta_plantao as rpl, roleta_escala as res, represados as rep, roleta_pedidos as rp, roleta_painel as painel, excluir_usuario
from fastapi import HTTPException

TZ = ZoneInfo("America/Sao_Paulo")
ENV = []


async def bloq(ev="", titulo="", msg="", *a, **k):
    ENV.append((ev, titulo, msg, set(k.get("extra_users") or [])))

for m in list(sys.modules.values()):
    if getattr(m, "__name__", "").startswith(("core", "routes", "roleta", "server", "escala", "notif", "fcm", "lead", "represados")):
        for n in ("notify", "send_email", "send_push", "entregar_push", "enfileirar_push"):
            if hasattr(m, n):
                setattr(m, n, bloq)

RELOGIO = {"t": None}
_now = core.now
for m in (core, rpl, res, sdr, rep, rp):
    m.now = lambda: RELOGIO["t"] or _now()

db = core.db
HOJE = datetime.now(TZ).date()
P = "TEST_RP_"
PROD, LOCAL, ESC = f"{P}prod", f"{P}local", f"{P}esc"
OK, FAIL = [], []
N = {"n": 0}


def chk(nome, cond, info=""):
    (OK if cond else FAIL).append(nome + ("" if cond else f" → {info}"))


def em(h, m=0, d=0):
    RELOGIO["t"] = datetime.combine(HOJE + timedelta(days=d), datetime.min.time()).replace(hour=h, minute=m, tzinfo=TZ)


def usr(k, role="CORRETOR", sup="G", **x):
    return {"id": P + k, "name": k, "email": f"{P}{k}@example.invalid", "role": role, "superior_id": P + sup if sup else None, "active": True, "permissions": core.DEFAULT_ROLE_PERMS[role],
            "produto": {"modo": "todos", "itens": []}, "perfil_atendimento": ["Todos"], "created_at": core.iso(), **x}


US = {k: usr(k) for k in "ABCD"} | {"G": usr("G", "GERENTE", None), "G2": usr("G2", "GERENTE", None), "F": usr("F", produto={"modo": "focado", "itens": ["outro"]})}


async def roleta(rid, membros="", **x):
    await db.roletas.insert_one({"id": rid, "nome": rid, "produto_id": PROD, "produto_nome": "Prod", "tipo": "normal", "status": "ativa", "dias": list(range(7)), "hora_ini": "08:00", "hora_fim": "20:00",
                                 "membros": [{"user_id": P + k, "nome": k, "qtd": None, "ausente": False} for k in membros], "qtd_padrao": 1, "forma": "sequencial", "fora_horario": "fila", "perde_vez": True,
                                 "pos": 0, "na_vez": 0, "volta": {}, "rodada": 1, "historico": [], "created_by": P + "G", **x})


async def enviar(rid):
    N["n"] += 1
    ld = {"id": f"{P}lead{N['n']}", "nome": f"LEAD {N['n']}", "telefone": f"6191200{N['n']:04d}", "produto": {"id": PROD, "nome": "Prod"}, "status": "novo", "corretor_id": None, "created_at": core.iso(), "historico": [], "passagens": []}
    await db.leads.insert_one(dict(ld))
    m = await sdr.enviar_para_roleta(ld, await ler(rid))
    return (m or {}).get("user_id", "").replace(P, "")


async def ler(rid):
    return await db.roletas.find_one({"id": rid}, {"_id": 0})


async def nomes(rid):
    return "".join(m["nome"] for m in (await ler(rid))["membros"] if not m.get("ausente") and not m.get("fora_plantao"))


async def ver(k, rid):
    return next((x for x in await rp.roletas_em_andamento(US[k]) if x["id"] == rid), None)


async def erro(coro):
    try:
        await coro
    except HTTPException as e:
        return str(e.detail)
    return None


class Foto:
    def __init__(self, dados=b"foto", tipo="image/jpeg"):
        self.dados, self.content_type = dados, tipo

    async def read(self, n=-1):
        return self.dados


ARQ = {"fora": False}


def _put(path, data, ct):
    if ARQ["fora"]:
        raise RuntimeError("armazenamento fora do ar")
    ARQ[path] = data
    return {"path": path, "size": len(data)}


core._put, core._get = _put, lambda path: (ARQ[path], "image/jpeg")


async def pedir(rid, motivo="", user=None, origem="camera", selfie=Foto()):
    return await rp.pedir(rid, motivo, origem, selfie, user)


async def foto(p, k="G"):
    """Conteúdo da selfie como o usuário k a vê, ou a mensagem de erro."""
    try:
        return (await rp.ver_selfie(p["id"], None, US[k])).body
    except HTTPException as e:
        return str(e.detail)


async def apagada(p):
    d = await db.roleta_pedidos.find_one({"id": p["id"]})
    a = await db.files.find_one({"owner_id": d["corretor_id"], "folder": rp.PASTA}, sort=[("created_at", -1)])
    return d["selfie_id"] is None and a["is_deleted"] and ARQ[a["storage_path"]] == b""


async def entrar(k, rid):
    p = await pedir(rid, user=US[k])
    return (await rp.decidir(p["id"], rp.DecidirIn(aprovar=True), US["G"])) | p


async def plantao(pid, ini, fim, k=None, presenca=False):
    await db.plantoes.insert_one({"id": P + pid, "escala_id": ESC, "data": HOJE.isoformat(), "local_id": LOCAL, "local_nome": "Stand", "periodo_id": pid, "inicio": ini, "fim": fim, "vaga": 1,
                                  "corretor_id": P + k if k else None, "corretor_nome": k, "status": "ok" if k else "vago", "presenca": {"hora": ini} if presenca else None})


async def main():
    tenant.definir("test_regressao_roleta_pedidos")
    try:
        await db.users.insert_many([{k: v for k, v in u.items() if k != "permissions"} for u in US.values()])
        # ---- roleta comum, sem escala: até o fim do horário da roleta
        em(10)
        await roleta("comum", "AB")
        x = await ver("C", "comum")
        chk("comum: aparece para o corretor com o fim do horário", x and x["situacao"] == "livre" and x["ate"] == "20:00", x)
        chk("quem já participa não pede", (await ver("A", "comum"))["situacao"] == "participando" and "já está" in (await erro(pedir("comum", user=US["A"])) or ""))
        chk("corretor de outro produto não vê a roleta e o servidor recusa o pedido", await ver("F", "comum") is None and "não atende" in (await erro(pedir("comum", user=US["F"])) or ""))
        await roleta("geral", "A", status="ativa")
        await db.roletas.update_one({"id": "geral"}, {"$set": {"produto_id": "todos"}})
        chk("roleta de todos os produtos aparece para todos", (await ver("F", "geral"))["situacao"] == "livre")
        await db.roletas.delete_one({"id": "geral"})
        ENV.clear()
        p = await pedir("comum", motivo="estou no stand", user=US["C"])
        chk("gerente do corretor é avisado", any(e[0] == "roleta.pedido" and e[3] == {P + "G"} for e in ENV), ENV)
        chk("pedido pendente aparece e não repete", (await ver("C", "comum"))["situacao"] == "pendente" and "aguarde" in (await erro(pedir("comum", user=US["C"])) or ""))
        chk("pendente ainda não recebe lead", await nomes("comum") == "AB")
        chk("outro gerente não vê nem decide", not (await rp.listar(US["G2"]))["pendentes"] and "equipe" in (await erro(rp.decidir(p["id"], rp.DecidirIn(aprovar=True), US["G2"])) or ""))
        chk("gerente vê o pedido com o motivo", [(y["corretor_nome"], y["motivo"]) for y in (await rp.listar(US["G"]))["pendentes"]] == [("C", "estou no stand")])
        await rp.decidir(p["id"], rp.DecidirIn(aprovar=True), US["G"])
        chk("autorizado entra no fim da fila", await nomes("comum") == "ABC", await nomes("comum"))
        chk("segunda resposta é recusada", "já foi respondido" in (await erro(rp.decidir(p["id"], rp.DecidirIn(aprovar=False), US["G"])) or ""))
        seq = [await enviar("comum") for _ in range(4)]
        chk("recebe na vez dele: A, B, C, A", seq == list("ABCA"), seq)
        # salvar a roleta na tela de edição não muda o temporário
        r = await ler("comum")
        cu = {"nome": "comum", "produto_id": "todos", "dias": list(range(7))}
        mk = lambda ms: sdr.RoletaIn(**cu, membros=ms)
        b = mk([{"user_id": m["user_id"], "temporario": bool(m.get("temporario"))} for m in r["membros"]])
        d = await sdr._montar(b, {**US["G"], "role": "ADMIN"}, r)
        chk("salvar a roleta mantém temporário", [bool(m.get("temporario")) for m in d["membros"]] == [False, False, True], d["membros"])
        d = await sdr._montar(mk([{"user_id": P + "A"}]), {**US["G"], "role": "ADMIN"}, r)
        chk("tela aberta antes da autorização não tira o temporário", [m["nome"] for m in d["membros"]] == ["A", "C"], d["membros"])
        em(19, 59)
        await rp.tick()
        chk("19:59 continua", await nomes("comum") == "ABC")
        em(20)
        chk("20:00 não recebe mais, mesmo antes do job do minuto", "C" not in [await enviar("comum") for _ in range(3)])
        ENV.clear()
        await rp.tick()
        r = await ler("comum")
        chk("fim: sai sozinho, com histórico e aviso", await nomes("comum") == "AB" and not r["temporarios"] and "fim do plantão" in r["historico"][-1]["descricao"] and any(e[3] == {P + "C"} for e in ENV), (r["membros"], ENV))
        chk("pedido encerrado", (await db.roleta_pedidos.find_one({"id": p["id"]}))["status"] == "encerrado")
        d = await sdr._montar(b, {**US["G"], "role": "ADMIN"}, r)
        chk("tela velha salva depois do fim não o torna fixo", [m["nome"] for m in d["membros"]] == ["A", "B"], d["membros"])
        # ---- membro desmarcado volta a desmarcado
        em(10, d=1)
        await db.roletas.update_one({"id": "comum", "membros.user_id": P + "B"}, {"$set": {"membros.$.ausente": True}})
        y = await entrar("B", "comum")
        chk("membro desmarcado participa", await nomes("comum") == "AB")
        await rp.sair(y["id"], US["B"])
        r = await ler("comum")
        chk("ao sair volta a desmarcado e segue na roleta", [(m["nome"], bool(m["ausente"])) for m in r["membros"]] == [("A", False), ("B", True)], r["membros"])
        y = await entrar("C", "comum")
        await painel.acao("comum", painel.AcaoIn(user_id=P + "C", acao="retirar"), US["G"])
        chk("gerente retira do turno", await nomes("comum") == "A")
        await entrar("C", "comum")
        chk("retirado pode pedir de novo e voltar", await nomes("comum") == "AC" and (await db.roleta_pedidos.find_one({"id": y["id"]}))["status"] == "encerrado")
        await excluir_usuario._tirar_das_roletas(US["C"])
        await sdr.aberta(await ler("comum"))
        chk("usuário excluído não volta", await nomes("comum") == "A")
        # ---- selfie: obrigatória, só quem decide vê, apagada no fim
        em(11, d=1)
        for nome, x in {"sem selfie": {"selfie": None}, "foto da galeria": {"origem": ""}, "arquivo que não é foto": {"selfie": Foto(tipo="image/svg+xml")}, "foto vazia": {"selfie": Foto(b"")}}.items():
            chk(f"selfie: {nome} é recusado", "selfie" in (await erro(pedir("comum", user=US["D"], **x)) or ""))
        ARQ["fora"] = True
        chk("selfie: armazenamento fora do ar não cria pedido", "guardar a selfie" in (await erro(pedir("comum", user=US["D"])) or "") and (await ver("D", "comum"))["situacao"] == "livre")
        ARQ["fora"] = False
        p = await pedir("comum", user=US["D"])
        l = (await rp.listar(US["G"]))["pendentes"][0]
        chk("selfie: lista avisa que tem foto sem expor o arquivo", l["tem_selfie"] and "selfie_id" not in l, l)
        chk("selfie: gerente do corretor vê, outro gerente não", await foto(p) == b"foto" and "não encontrada" in str(await foto(p, "G2")))
        import routes_people
        fid = (await db.roleta_pedidos.find_one({"id": p["id"]}))["selfie_id"]
        chk("selfie: link direto do arquivo é negado até ao administrador", "não encontrado" in (await erro(routes_people.get_file(fid, None, False, {**US["G"], "role": "ADMIN"})) or ""))
        await rp.tick()
        chk("selfie: fica enquanto o pedido espera", await foto(p) == b"foto")
        await rp.decidir(p["id"], rp.DecidirIn(aprovar=True), US["G"])
        await rp.tick()
        chk("selfie: fica durante a participação", await foto(p) == b"foto")
        await rp.sair(p["id"], US["D"])
        ARQ["fora"] = True
        await rp.tick()
        chk("selfie: falha ao apagar tenta de novo", not await apagada(p))
        ARQ["fora"] = False
        await rp.tick()
        chk("selfie: apagada ao terminar a participação", await apagada(p) and "não encontrada" in str(await foto(p)))
        p = await pedir("comum", user=US["D"])
        await rp.decidir(p["id"], rp.DecidirIn(aprovar=False), US["G"])
        await rp.tick()
        chk("selfie: apagada na recusa", await apagada(p))
        # ---- recusa, desistência e pedido sem resposta
        p = await pedir("comum", user=US["D"])
        ENV.clear()
        await rp.decidir(p["id"], rp.DecidirIn(aprovar=False, motivo="equipe completa"), US["G"])
        chk("recusa avisa o corretor com o motivo", any("equipe completa" in e[2] and e[3] == {P + "D"} for e in ENV) and await nomes("comum") == "A", ENV)
        p = await pedir("comum", user=US["D"])
        await rp.sair(p["id"], US["D"])
        chk("corretor desiste", (await ver("D", "comum"))["situacao"] == "livre")
        p = await pedir("comum", user=US["D"])
        em(20, 1, d=1)
        chk("autorizar depois do fim não coloca", "encerrado" in (await erro(rp.decidir(p["id"], rp.DecidirIn(aprovar=True), US["G"])) or ""))
        chk("fora do horário não aparece", await ver("D", "comum") is None)
        # ---- 24 horas sem escala: 12 horas
        em(22)
        await roleta("vinte4", "A", h24=True)
        y = await entrar("C", "vinte4")
        chk("24 horas: 12 horas a partir da autorização", (await ler("vinte4"))["temporarios"][P + "C"]["ate"][:16] == core.iso(RELOGIO["t"] + timedelta(hours=12))[:16] and " de " in y["ate"], y)
        # ---- ligada à escala: fim do turno
        await db.escalas.insert_one({"id": ESC, "nome": "Esc", "status": "publicada", "inicio": HOJE.isoformat(), "fim": HOJE.isoformat(), "local_ids": [LOCAL]})
        await db.plantao_locais.insert_one({"id": LOCAL, "nome": "Stand", "empreendimento_id": PROD, "ativo": True, "periodos": []})
        await plantao("m", "09:00", "13:00", "A", presenca=True)
        await plantao("t", "13:00", "18:00", "B")
        await plantao("n", "18:00", "19:00")
        await roleta("esc", "D", escala={"ativo": True, "locais": [LOCAL], "participantes": "todos"})
        em(8, 30)
        chk("ligada, antes do plantão: até o próximo plantão", (await ver("C", "esc"))["ate"] == "09:00")
        em(10)
        chk("ligada: até o fim do turno", (await ver("C", "esc"))["ate"] == "13:00", await ver("C", "esc"))
        await entrar("C", "esc")
        chk("ligada: recebe junto com o escalado", await nomes("esc") == "CA" or await nomes("esc") == "AC", await nomes("esc"))
        chk("ligada: os dois recebem", sorted([await enviar("esc"), await enviar("esc")]) == ["A", "C"])
        em(13)
        chk("troca de turno: saiu e turno sem presença represa", await enviar("esc") == "" and await nomes("esc") == "", await nomes("esc"))
        chk("escalado sem presença usa Estou no plantão", "Estou no plantão" in (await ver("B", "esc"))["motivo"])
        y = await entrar("D", "esc")
        chk("membro fora do turno entra e recebe o represado", (await db.leads.find_one({"id": f"{P}lead{N['n']}"}) or {}).get("foi_represado") and await enviar("esc") == "D" and y["ate"] == "18:00", y)
        await rep.tick()
        chk("represado distribuído ao autorizado", not await rep.represados("esc"))
        em(18, 10)
        await rp.tick()
        chk("vaga vazia: ninguém recebe e o membro fixo continua na roleta", await enviar("esc") == "" and any(m["nome"] == "D" and not m.get("temporario") for m in (await ler("esc"))["membros"]))
        y = await entrar("C", "esc")
        chk("vaga vazia: autorizado recebe até o fim do turno", y["ate"] == "19:00" and await enviar("esc") == "C", y)
        # ---- Roleta do Plantão
        await roleta("plant", tipo="plantao", locais=[LOCAL], hora_ini="00:00", hora_fim="23:59")
        em(8)
        chk("plantão: fora do turno não aparece", await ver("C", "plant") is None)
        em(10)
        y = await entrar("C", "plant")
        chk("plantão: participa com o escalado até o fim do turno", sorted(await nomes("plant")) == ["A", "C"] and y["ate"] == "13:00", y)
        k = await painel.kanban("plant", US["G"])
        chk("painel mostra até quando", any("até 13:00" in c["origem"] for col in k["colunas"].values() for c in col), k["colunas"])
        await painel.acao("plant", painel.AcaoIn(user_id=P + "C", acao="retirar"), US["G"])
        a = await nomes("plant")
        await painel.acao("plant", painel.AcaoIn(user_id=P + "C", acao="incluir"), US["G"])
        chk("plantão: retirar e incluir de volta continua temporário", a == "A" and sorted(await nomes("plant")) == ["A", "C"] and not (await ler("plant"))["turno"]["incluidos"], a)
        em(13)  # próximo turno emenda no mesmo dia: a rodada continua, mas o autorizado sai
        await rpl.sync(await ler("plant"))
        chk("plantão: sai na troca de turno emendada", await nomes("plant") == "", await nomes("plant"))
    finally:
        RELOGIO["t"] = None
        for c in ("users", "roletas", "roleta_pedidos", "leads", "escalas", "plantoes", "plantao_locais", "audit"):
            await db[c].delete_many({})
    print("OK", len(OK)); print("FALHAS", FAIL)

if __name__ == "__main__":
    asyncio.run(main())

"""Regressão ROLETA – distribuição sequencial e aleatória por rodadas, desmarcados não recebem, presença obrigatória (banco isolado, envios bloqueados)."""
import asyncio, os, sys
from datetime import datetime
from zoneinfo import ZoneInfo
sys.path.insert(0, "/app/backend")
import server  # noqa: F401
import core, tenant, routes_sdr as sdr

ENV = []


async def bloq(*a, **k):
    ENV.append(a[1] if len(a) > 1 else "")

for m in list(sys.modules.values()):
    if getattr(m, "__name__", "").startswith(("core", "routes", "roleta", "server", "escala", "notif", "fcm", "lead", "plantao")):
        for n in ("notify", "send_email", "send_push", "entregar_push", "enfileirar_push"):
            if hasattr(m, n):
                setattr(m, n, bloq)

db = core.db
TZ = ZoneInfo("America/Sao_Paulo")
P = "TEST_RB_"
U = {k: f"{P}{k}" for k in "ABCDE"}
BOT = "TEST_PROD_BOT"
OK, FAIL = [], []
N = {"n": 0}


def chk(nome, cond, info=""):
    (OK if cond else FAIL).append(nome + ("" if cond else f" → {info}"))


async def roleta(rid, membros, **x):
    await db.roletas.insert_one({"id": rid, "nome": f"{P}{rid}", "produto_id": BOT, "produto_nome": "Botânico", "tipo": "normal", "status": "ativa", "dias": list(range(7)),
                                 "hora_ini": "00:00", "hora_fim": "23:59", "membros": [{"user_id": U[k], "nome": f"{P}{k}", "qtd": None, "ausente": k in x.get("ausentes", "")} for k in membros],
                                 "qtd_padrao": 1, "forma": x.get("forma", "sequencial"), "fora_horario": "fila", "perde_vez": True, "pos": 0, "na_vez": 0, "volta": {}, "rodada": 1,
                                 "historico": [], **x.get("extra", {})})


async def enviar(rid):
    N["n"] += 1
    ld = {"id": f"{P}lead{N['n']}", "nome": f"{P}LEAD {N['n']}", "telefone": f"6191000{N['n']:04d}", "produto": {"id": BOT, "nome": "Botânico"}, "status": "novo", "corretor_id": None,
          "created_at": core.iso(), "historico": [], "passagens": []}
    await db.leads.insert_one(dict(ld))
    m = await sdr.enviar_para_roleta(ld, await db.roletas.find_one({"id": rid}, {"_id": 0}))
    return (m or {}).get("user_id")


async def main():
    tenant.definir("test_regressao_roleta")
    try:
        for k, uid in U.items():
            await db.users.insert_one({"id": uid, "name": f"{P}{k}", "email": f"{uid}@example.invalid", "role": "CORRETOR", "active": True, "produto": {"modo": "todos", "itens": []},
                                       "perfil_atendimento": ["Todos"], "created_at": core.iso()})
        await roleta("seq", "ABC")
        seq = [await enviar("seq") for _ in range(6)]
        chk("sequencial: A, B, C, A, B, C", seq == [U[k] for k in "ABCABC"], seq)
        await roleta("ale", "ABCD", forma="aleatoria")
        ale = [await enviar("ale") for _ in range(8)]
        chk("aleatória: cada rodada entrega 1 lead para cada participante", sorted(ale[:4]) == sorted(U[k] for k in "ABCD") and sorted(ale[4:]) == sorted(U[k] for k in "ABCD"), ale)
        r = await db.roletas.find_one({"id": "ale"}, {"_id": 0})
        chk("aleatória: rodada avança", int(r.get("rodada") or 1) >= 2, r.get("rodada"))
        await roleta("des", "ABCD", ausentes="BD")
        n0 = len(ENV)
        des = [await enviar("des") for _ in range(6)]
        chk("desmarcados (B, D) não recebem", set(des) == {U["A"], U["C"]}, des)
        chk("desmarcados: sem crítica/aviso para eles", not [e for e in ENV[n0:] if f"{P}B" in str(e) or f"{P}D" in str(e)], ENV[n0:])
        # presença obrigatória (roleta de plantão): só quem confirmou "Estou no plantão"
        hoje = datetime.now(TZ).date().isoformat()
        await db.plantao_locais.insert_one({"id": f"{P}loc", "nome": f"{P}Stand", "empreendimento_id": BOT, "dias": list(range(7)), "ativo": True,
                                            "periodos": [{"id": "d", "nome": "Dia", "inicio": "00:00", "fim": "23:59", "vagas": 3}]})
        await db.escalas.insert_one({"id": f"{P}esc", "nome": f"{P}Escala", "status": "publicada", "inicio": hoje, "fim": hoje, "local_ids": [f"{P}loc"]})
        for i, k in enumerate("ABC"):
            await db.plantoes.insert_one({"id": f"{P}pl{k}", "escala_id": f"{P}esc", "data": hoje, "local_id": f"{P}loc", "local_nome": f"{P}Stand", "periodo_id": "d", "inicio": "00:00", "fim": "23:59",
                                          "vaga": i + 1, "corretor_id": U[k], "corretor_nome": f"{P}{k}", "status": "escalado", "historico": [],
                                          **({"presenca": {"hora": "08:00", "em": core.iso()}} if k in "AC" else {})})
        await roleta("pla", "", extra={"tipo": "plantao", "locais": [f"{P}loc"]})
        pla = [await enviar("pla") for _ in range(4)]
        chk("presença obrigatória: só A e C (confirmaram) recebem; B não", set(pla) == {U["A"], U["C"]}, pla)
    finally:
        for c in ("leads", "roletas", "users", "plantoes", "escalas", "plantao_locais", "notifications", "audit"):
            await db[c].delete_many({})  # só a imobiliária de TESTE da regressão
        tenant.definir(tenant.LUH)
    print("OK", len(OK), OK)
    print("FALHAS", FAIL)
    print("envios bloqueados:", len(ENV))

if __name__ == "__main__":
    asyncio.run(main())

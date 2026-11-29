"""DIAGNÓSTICO (somente leitura do código atual): simula no banco ISOLADO de regressão a roleta "Ligar à escala" e a Roleta do Plantão e imprime o log de distribuição de cada lead."""
import asyncio, os, sys
sys.path.insert(0, "/app/backend")
assert os.environ.get("DB_NAME", "").endswith("_regressao"), "rodar só no banco isolado (_regressao)"
import regressao.roleta_escala as T  # reusa o cenário da regressão (corretores A–F, local Botânico 08–13 A,B / 13–18 C,D)
from regressao.roleta_escala import db, core, tenant, em, RELOGIO, U, P, ROL, LOCAL, HOJE

NOME = {v: k for k, v in U.items()}


async def log(rot, n, rid=ROL):
    m, x = await T.enviar(n, rid)
    hist = [h["descricao"] for h in x["historico"] if h.get("usuario") in ("Roleta", "Sistema")]
    print(f"\n[{rot}]\n  quem recebeu: {NOME.get(m, 'NINGUÉM')} | roleta_fila (Aguardando distribuição): {bool(x.get('roleta_fila'))}")
    print(f"  distribuicao gravada: {x.get('distribuicao')}")
    for h in hist:
        print(f"  log: {h}")
    return m


async def main():
    tenant.definir(tenant.LUH)
    cfg0 = await db.settings.find_one({"id": "roleta_escala_cfg"}, {"_id": 0})
    try:
        await T.setup()
        await db.escalas.insert_one({"id": T.ESC, "nome": f"{P}Escala Botânico", "status": "publicada", "inicio": HOJE.isoformat(), "fim": HOJE.isoformat(), "local_ids": [LOCAL]})
        await T.plantoes(HOJE.isoformat())
        membros = [{"user_id": U[k], "nome": f"{P}{k}", "qtd": None, "ausente": False} for k in "ABCE"]
        await db.roletas.insert_one({"id": ROL, "nome": f"{P}Roleta Botânico (ligada à escala)", "produto_id": T.BOT, "produto_nome": "Botânico", "tipo": "normal", "status": "ativa",
                                     "dias": list(range(7)), "hora_ini": "00:00", "hora_fim": "23:59", "membros": membros, "qtd_padrao": 1, "forma": "sequencial", "fora_horario": "fila",
                                     "perde_vez": True, "pos": 0, "na_vez": 0, "volta": {}, "rodada": 1, "atual": None, "ultimo": None, "historico": [],
                                     "escala": {"ativo": True, "locais": [LOCAL], "participantes": "todos"}})
        print("CENÁRIO: escala publicada hoje no local Botânico: 08–13 A e B; 13–18 C e D. Roleta marcados: A, B, C, E. Ninguém marcou 'Estou no plantão'.")
        RELOGIO["t"] = em(10)
        await log("10:00 – DENTRO da escala, ninguém marcou presença (lead 1)", 1)
        await log("10:00 – DENTRO da escala (lead 2)", 2)
        await db.plantoes.update_one({"id": f"{P}pl{HOJE.isoformat()}pmA"}, {"$set": {"presenca": {"em": core.iso(), "hora": "10:05", "atraso_min": 125}}})
        await log("10:05 – A marcou presença, B não (lead 3)", 3)
        await log("10:05 – (lead 4)", 4)
        RELOGIO["t"] = em(20)
        await log("20:00 – FORA da escala, configuração atual 'fora' = aguardar (padrão)", 20)
        await db.settings.update_one({"id": "roleta_escala_cfg"}, {"$set": {"fora": "todos"}}, upsert=True)
        await log("20:00 – FORA da escala com 'fora' = todos os participantes", 21)
        await log("20:00 – FORA da escala com 'fora' = todos (lead seguinte)", 22)
        await db.settings.update_one({"id": "roleta_escala_cfg"}, {"$set": {"fora": "aguardar"}})
        RELOGIO["t"] = em(13, 30, d=1)
        await log("amanhã 13:30 – dia sem escala publicada (escala só cobre hoje)", 23)
        await db.roletas.update_one({"id": ROL}, {"$set": {"tipo": "plantao", "escala": {}, "membros": [], "pos": 0, "turno": {}, "locais": [LOCAL]}})
        RELOGIO["t"] = em(14)
        await log("ROLETA DO PLANTÃO 14:00 – C e D escalados, ninguém marcou presença", 30)
        await db.plantoes.update_one({"id": f"{P}pl{HOJE.isoformat()}ptC"}, {"$set": {"presenca": {"em": core.iso(), "hora": "14:02", "atraso_min": 62}}})
        await log("ROLETA DO PLANTÃO 14:02 – C marcou presença", 31)
    finally:
        RELOGIO["t"] = None
        ids = [f"{P}lead{i}" for i in range(0, 60)]
        for c, q in (("leads", {"id": {"$in": ids}}), ("roletas", {"id": {"$in": [ROL, T.RES]}}), ("plantoes", {"id": {"$regex": f"^{P}"}}), ("escalas", {"id": T.ESC}),
                     ("plantao_locais", {"id": {"$regex": f"^{P}"}}), ("users", {"id": {"$regex": f"^{P}"}}), ("notifications", {"user_id": {"$regex": f"^{P}"}})):
            await db[c].delete_many(q)
        if cfg0:
            await db.settings.replace_one({"id": "roleta_escala_cfg"}, cfg0)
        else:
            await db.settings.delete_one({"id": "roleta_escala_cfg"})
        print("\navisos bloqueados (nenhum enviado):", len(T.ENV))

asyncio.run(main())

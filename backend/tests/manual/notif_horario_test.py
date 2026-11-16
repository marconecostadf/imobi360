import asyncio, sys, uuid
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
sys.path.insert(0, "/app/backend")
from core import db, iso, notify, processar_fila_push
import notif_horario as nh, routes_sdr as rs

TZ = ZoneInfo("America/Sao_Paulo")
def ok(c, m): print(("PASS " if c else "FAIL ") + m)

async def m():
    n = "TESTE-NH-" + uuid.uuid4().hex[:5]
    U, G, E, P, R = n + "-U", n + "-G", n + "-E", n + "-P", n + "-R"
    t = datetime.now(TZ)
    await db.users.insert_many([{"id": G, "name": n + " GER", "role": "GERENTE", "active": True, "email": G + "@t"},
                                {"id": U, "name": n + " COR", "role": "CORRETOR", "active": True, "superior_id": G, "email": U + "@t",
                                 "notif_prefs": {"push_off": ["leads"], "silencio": {"ativo": True, "inicio": "00:00", "fim": "23:59"}}}])
    # fora do horário (sem plantão)
    fora = {"inicio": (t + timedelta(hours=2)).strftime("%H:%M"), "fim": (t + timedelta(hours=3)).strftime("%H:%M")}
    ok(nh.permite_push({"role": "CORRETOR", "notif_horario": fora}) is False and nh.permite_push({"role": "CORRETOR", "notif_horario": {"inicio": (t - timedelta(hours=1)).strftime("%H:%M"), "fim": (t + timedelta(hours=1)).strftime("%H:%M")}}), "faixa: fora bloqueia, dentro permite")
    ok(nh.faixa({}) == {"inicio": "08:00", "fim": "18:00"}, "padrão 08:00–18:00")
    r = await nh.verificar(U)
    ok(r == {"em_plantao": False, "bloqueado": False} and (await db.users.find_one({"id": U}))["notif_prefs"]["push_off"] == ["leads"], "sem escala+roleta: não religa nem bloqueia")
    # escala + roleta
    await db.escalas.insert_one({"id": E, "status": "publicada"})
    await db.plantoes.insert_one({"id": P, "escala_id": E, "data": t.date().isoformat(), "corretor_id": U, "corretor_nome": n + " COR", "inicio": (t - timedelta(minutes=30)).strftime("%H:%M"), "fim": (t + timedelta(hours=1)).strftime("%H:%M"), "status": "confirmado", "local_id": "x"})
    await db.roletas.insert_one({"id": R, "nome": n, "tipo": "normal", "status": "ativa", "membros": [{"user_id": U, "nome": "COR"}, {"user_id": G, "nome": "OUTRO"}], "qtd_padrao": 1, "volta": {}})
    r = await nh.verificar(U)
    u = await db.users.find_one({"id": U})
    ok(r["em_plantao"] and r["religado"] and u["notif_prefs"]["push_off"] == [] and not u["notif_prefs"]["silencio"]["ativo"] and u["notif_historico"], "escala+roleta: religa preferências e registra no histórico")
    ok(r["bloqueado"] and u["notif_bloqueio"], "sem aparelho: bloqueado para leads")
    ok(bool(await db.notifications.find_one({"user_id": G, "message": {"$regex": "notificações desligadas"}})), "gerente avisado")
    rr = await db.roletas.find_one({"id": R}, {"_id": 0})
    mm = await rs._avancar(rr)
    ok(mm["user_id"] == G and rr["volta"].get(U) is None, "fora da roleta enquanto desligado (não conta vez)")
    st = rs.status_rodada(rr)
    await db.expo_push_tokens.insert_one({"user_id": U, "token": "ExponentPushToken[teste]"})
    r = await nh.verificar(U)
    ok(not r["bloqueado"] and not (await db.users.find_one({"id": U})).get("notif_bloqueio"), "religou: desbloqueado")
    rr = await db.roletas.find_one({"id": R}, {"_id": 0}); rr["volta"] = {G: 1}
    ok((await rs._avancar(rr))["user_id"] == U, "volta à roleta como 'ainda não recebeu'")
    # fora do horário durante o plantão → push liberado
    await db.users.update_one({"id": U}, {"$set": {"notif_horario": fora}})
    u = await db.users.find_one({"id": U}, {"_id": 0})
    from core import _faixa_ok
    ok(await _faixa_ok(U, u), "no plantão recebe mesmo fora da faixa")
    await db.plantoes.delete_one({"id": P})
    ok(not await _faixa_ok(U, u), "fora do plantão e fora da faixa: sem push")
    await notify("teste", "Teste", f"{n} msg", None, extra_users=[U], admins=False)
    await processar_fila_push()
    nt = await db.notifications.find_one({"user_id": U, "message": f"{n} msg"})
    ok(nt and nt.get("push_status") == "fora_horario", f"notificação guardada no sino (status {nt and nt.get('push_status')})")
    for c, q in (("users", {"id": {"$in": [U, G]}}), ("escalas", {"id": E}), ("plantoes", {"id": P}), ("roletas", {"id": R}), ("expo_push_tokens", {"user_id": U}), ("audit", {"entity_id": U})):
        await db[c].delete_many(q)
    for c in ("notifications", "push_fila", "activities"):
        await db[c].delete_many({"$or": [{"user_id": {"$in": [U, G]}}, {"message": {"$regex": n}}]})
    print("cleanup ok")
asyncio.run(m())

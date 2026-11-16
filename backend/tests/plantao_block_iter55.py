# iter55 plantão notif block check (escala+plantão+roleta fake product inserted in DB). Run: python plantao_block_iter55.py
import sys, json, datetime, requests
sys.path.insert(0, "/app/backend/tests")
from zoneinfo import ZoneInfo
from test_iter55_nova_rodada7 import DB, API, login
st = json.load(open("/tmp/ui55.json"))
cor, em = st["cor"], st["email"]
t = datetime.datetime.now(ZoneInfo("America/Sao_Paulo"))
dia = t.date().isoformat()
ini = (t - datetime.timedelta(hours=1)).strftime("%H:%M"); fim = (t + datetime.timedelta(hours=1)).strftime("%H:%M")
if fim < ini:
    ini, fim = "00:00", "23:59"
if len(sys.argv) > 1 and sys.argv[1] == "cleanup":
    DB.escalas.delete_many({"id": "TESTE55-ESC"}); DB.plantoes.delete_many({"id": "TESTE55-PL"}); DB.roletas.delete_many({"id": "TESTE55-ROL"})
    n = DB.notifications.delete_many({"body": {"$regex": "TESTE CORRETOR UI"}}).deleted_count
    DB.users.update_one({"id": cor}, {"$set": {"notif_bloqueio": None}})
    print("cleanup ok, notif removed", n); sys.exit()
DB.escalas.insert_one({"id": "TESTE55-ESC", "status": "publicada", "nome": "TESTE55"})
DB.plantoes.insert_one({"id": "TESTE55-PL", "escala_id": "TESTE55-ESC", "data": dia, "corretor_id": cor, "inicio": ini, "fim": fim, "status": "confirmado"})
DB.roletas.insert_one({"id": "TESTE55-ROL", "nome": "TESTE55 ROL FAKE", "produto_id": "TESTE55-FAKEPROD", "status": "ativa", "tipo": "normal", "membros": [{"user_id": cor}]})
DB.users.update_one({"id": cor}, {"$set": {"notif_prefs": {"push_off": ["leads"], "silencio": {"ativo": True, "inicio": "22:00", "fim": "07:00"}}}})
tok = login(em, "Teste@123").json()["token"]
r = requests.get(f"{API}/me/plantao-notif", headers={"Authorization": "Bearer " + tok}).json()
print("plantao-notif:", r)
u = DB.users.find_one({"id": cor}, {"_id": 0, "notif_bloqueio": 1, "notif_prefs": 1})
print("user:", u)

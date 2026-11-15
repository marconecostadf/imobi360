import pymongo
from dotenv import dotenv_values
e = dotenv_values('/app/backend/.env'); db = pymongo.MongoClient(e['MONGO_URL'])[e['DB_NAME']]
uids = [u["id"] for u in db.users.find({"teste_rp": True}, {"id": 1})]
rids = [r["id"] for r in db.roletas.find({"nome": {"$regex": "^TESTE RP"}}, {"id": 1})]
lids = [l["id"] for l in db.leads.find({"nome": {"$regex": "^TESTE RP"}}, {"id": 1})]
print("leads", db.leads.delete_many({"id": {"$in": lids}}).deleted_count,
      "agenda", db.agenda.delete_many({"lead_id": {"$in": lids}}).deleted_count,
      "notif", db.notifications.delete_many({"$or": [{"user_id": {"$in": uids}}, {"event": {"$in": ["roleta.plantao_confirmar"]}}, {"message": {"$regex": "TESTE RP"}}, {"title": {"$regex": "TESTE RP"}}]}).deleted_count,
      "roletas", db.roletas.delete_many({"id": {"$in": rids}}).deleted_count,
      "plantoes", db.plantoes.delete_many({"teste_rp": True}).deleted_count,
      "escalas", db.escalas.delete_many({"teste_rp": True}).deleted_count,
      "locais", db.plantao_locais.delete_many({"teste_rp": True}).deleted_count,
      "sessions", db.sessions.delete_many({"user_id": {"$in": uids}}).deleted_count,
      "audit", db.audit.delete_many({"$or": [{"entity_id": {"$in": rids + lids}}, {"user_id": {"$in": uids}}]}).deleted_count,
      "users", db.users.delete_many({"teste_rp": True}).deleted_count)

"""Iter120 setup: TEST corretor + TEST lead (teste=True) directly in mongo for /dados-teste 403 and TESTE tag checks."""
import asyncio, sys
sys.path.insert(0, "/app/backend")
import server  # noqa
import core, tenant
from termos_padrao import versao_atual

async def main():
    tenant.definir("luh")
    db = core.db.bruto
    v = await versao_atual()
    adm = await db.users.find_one({"email": "admin@luhimoveis.com.br"}, {"_id": 0, "id": 1, "name": 1})
    await db.users.delete_many({"id": "TEST_I120_COR", "teste": True})
    await db.users.insert_one({"id": "TEST_I120_COR", "email": "test_i120_cor@example.invalid", "name": "TEST ETAPA2 Corretor", "role": "CORRETOR", "active": True,
        "pending": False, "cadastro_completo": True, "must_change_password": False, "password_hash": core.hash_password("Teste@1234"),
        "termos_versao_aceita": v, "teste": True, "imobiliaria_id": "luh", "created_at": core.iso()})
    await db.leads.delete_many({"id": "TEST_I120_LEAD", "teste": True})
    await db.leads.insert_one({"id": "TEST_I120_LEAD", "nome": "TEST ETAPA2 Lead", "telefone": "61900000000", "status": "novo", "crm_etapa": "novo",
        "corretor_id": adm["id"], "corretor_nome": adm["name"], "origem": "Indicação", "created_by": adm["id"], "created_at": core.iso(),
        "observacoes": [], "historico": [], "teste": True, "imobiliaria_id": "luh"})
    print("setup ok", adm["id"])

asyncio.run(main())

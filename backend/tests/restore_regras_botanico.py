import asyncio, os
from dotenv import load_dotenv; load_dotenv('/app/backend/.env')
from motor.motor_asyncio import AsyncIOMotorClient


async def m():
    db = AsyncIOMotorClient(os.environ['MONGO_URL'])[os.environ['DB_NAME']]
    await db.loteamentos.update_one({'id': '99475aa1-0ad1-428f-8839-e565634a9fc1'}, {'$set': {'regras_comissao.corretor.valor': 2.5, 'regras_comissao.gerente.valor': 0.5}})
    print((await db.loteamentos.find_one({'id': '99475aa1-0ad1-428f-8839-e565634a9fc1'}, {'_id': 0, 'regras_comissao': 1}))['regras_comissao']['corretor'])
asyncio.run(m())

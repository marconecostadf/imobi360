import asyncio
import os
import sys
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from dotenv import load_dotenv

load_dotenv(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".env"))
from core import db, new_id  # noqa: E402
from routes_crm import lead_cfg  # noqa: E402

# nome, produto, origem, status, atribuido_admin, timer: (min_atras, prazo_min, estado)
LEADS = [
    ("TESTE – Ana Fictícia Moraes", "Condomínio Unique Club Residence One", "Instagram", "atribuido", True, (10, 120, "rodando")),
    ("TESTE – Bruno Exemplo Lima", "Residencial Horizontal Botânico", "WhatsApp", "atribuido", True, (95, 120, "rodando")),
    ("TESTE – Carla Demonstração Souza", "Vale do Sol", "Site", "novo", False, None),
    ("TESTE – Diego Simulado Rocha", "Reserva do Vale", "Facebook", "novo", False, None),
    ("TESTE – Elisa Modelo Prado", "Condomínio Unique Club Residence One", "Google", "vencido", True, (180, 120, "vencido")),
    ("TESTE – Fábio Amostra Nunes", "Residencial Horizontal Botânico", "Indicação", "em_atendimento", True, (300, 120, "atendido")),
    ("TESTE – Gabriela Piloto Reis", "Reserva do Vale", "Placa/Plantão", "agendado", True, (1500, 120, "atendido")),
    ("TESTE – Henrique Ensaio Dias", "Vale do Sol", "Instagram", "perdido", True, (2900, 120, "atendido")),
]


def ts(d):
    return d.isoformat()


async def main():
    admin = await db.users.find_one({"email": {"$regex": "^admin@"}}, {"_id": 0, "id": 1, "name": 1})
    lots = {x["nome"]: x async for x in db.loteamentos.find({"parent_id": None}, {"_id": 0, "id": 1, "nome": 1})}
    cfg = await lead_cfg()
    now = datetime.now(timezone.utc)
    for i, (nome, prod, origem, status, meu, tmr) in enumerate(LEADS):
        if await db.leads.find_one({"nome": nome}):
            continue
        created = now - timedelta(minutes=(tmr[0] if tmr else 20 + i * 15))
        d = {"id": new_id(), "nome": nome, "email": f"teste{i + 1}@exemplo.invalid", "telefone": f"1199990000{i}",
             "produto": {"id": lots[prod]["id"], "nome": prod, "imovel_id": None, "imovel_nome": None}, "origem": origem, "status": status,
             "corretor_id": admin["id"] if meu else None, "corretor_nome": admin["name"] if meu else None,
             "interesse_detalhe": "Lead fictício para testes", "info_comercial": {}, "origem_ia": False, "demo_teste": True,
             "created_by": admin["id"], "created_at": ts(created), "observacoes": [], "timer_eventos": [],
             "historico": [{"data": ts(created), "usuario": "Sistema", "descricao": "Lead fictício criado para testes"}]}
        if tmr:
            ini = now - timedelta(minutes=tmr[0])
            tm = {"inicio": ts(ini), "prazo_s": tmr[1] * 60, "modo": "corrido", "horario": cfg["horario"], "aviso": tmr[0] >= tmr[1] * 0.8,
                  "atendido_em": None, "vencido_em": None}
            if tmr[2] == "vencido":
                tm["vencido_em"] = ts(ini + timedelta(minutes=tmr[1]))
                d["timer_eventos"].append({"corretor_id": admin["id"], "nome": admin["name"], "resultado": "vencido", "em": tm["vencido_em"]})
            elif tmr[2] == "atendido":
                tm["atendido_em"] = ts(ini + timedelta(minutes=25))
                d["timer_eventos"].append({"corretor_id": admin["id"], "nome": admin["name"], "resultado": "no_prazo", "tempo_s": 1500, "em": tm["atendido_em"]})
            d["timer"] = tm
        await db.leads.insert_one(d)
        print("criado", nome, status)


asyncio.run(main())

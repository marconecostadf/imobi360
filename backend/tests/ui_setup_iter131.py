"""Iter131: cria/limpa avaliação TESTE (X-Modo-Teste) para a ficha com DETALHAR e checa o PDF. Uso: python ui_setup_iter131.py criar|pdf <id>|limpar <id>"""
import os
import sys
import io
from datetime import datetime, timedelta, timezone
import requests
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv("/app/frontend/.env"); load_dotenv("/app/backend/.env")
B = os.environ["REACT_APP_BACKEND_URL"].rstrip("/")
m = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]


def sess():
    s = requests.Session()
    t = s.post(f"{B}/api/auth/login", json={"email": "admin@luhimoveis.com.br", "password": "Admin@123", "forcar": True}).json()["token"]
    s.headers.update({"Authorization": f"Bearer {t}", "X-Modo-Teste": "1"})
    return s


cmd = sys.argv[1]
if cmd == "criar":
    s = sess()
    ini = (datetime.now(timezone.utc) + timedelta(days=2)).replace(microsecond=0).isoformat()
    r = s.post(f"{B}/api/avaliacoes", json={"proprietario": {"nome": "TEST PROPRIETARIO AVAL", "telefone": "61999990041"}, "imovel": {"tipo": "Casa", "bairro": "TEST BAIRRO"}, "inicio": ini, "duracao_min": 60, "fotos": [], "mensagem": "", "convocar": False, "convocados": []})
    print(r.status_code, r.text[:300])
    if r.ok:
        print("AVAL_ID", r.json()["id"], "teste flag:", m.avaliacoes.find_one({"id": r.json()["id"]}).get("teste"))
elif cmd == "pdf":
    s = sess()
    aid = sys.argv[2]
    f = s.get(f"{B}/api/avaliacoes/{aid}/ficha").json()
    print("ficha dados quartos:", (f.get("dados", {}).get("comodos", {}).get("quartos") or {}).get("linhas", [{}])[0].get("det"))
    print("gerais:", f.get("dados", {}).get("gerais"), "problemas:", f.get("dados", {}).get("problemas"))
    r = s.get(f"{B}/api/avaliacoes/{aid}/ficha/pdf")
    print("pdf status", r.status_code, r.headers.get("content-type"))
    if r.ok:
        from pypdf import PdfReader
        txt = "\n".join(p.extract_text() for p in PdfReader(io.BytesIO(r.content)).pages)
        for k in ["Porcelanato", "Planejado", "Banheiro da suíte", "Jacuzzi", "Closet", "Teto", "PROBLEMAS", "Infiltração", "Itens gerais", "Energia solar", "Solar"]:
            print(f"  {k!r} in pdf:", k in txt)
        i = txt.find("Porcelanato")
        print("snippet:", txt[max(0, i - 200):i + 300].replace("\n", " | "))
elif cmd == "limpar":
    aid = sys.argv[2]
    print("aval", m.avaliacoes.delete_one({"id": aid, "teste": True}).deleted_count,
          "ficha", m.aval_fichas.delete_many({"avaliacao_id": aid}).deleted_count,
          "agenda", m.agenda.delete_many({"avaliacao_id": aid}).deleted_count)

"""Regressão SINCRONIZAÇÃO 9: importação de leads – ajuste automático do telefone (país, DDD, 9) não conta como erro e
"+"/"00" antes de número brasileiro é aceito (puro, sem banco)."""
import os, sys
sys.path.insert(0, "/app/backend")
from dotenv import dotenv_values
for k, v in dotenv_values("/app/backend/.env").items():
    os.environ.setdefault(k, v)
import tel_import as T, rodada_import as RI

OK, FAIL = [], []
CFG = {"ddd_padrao": "61"}


def chk(nome, cond, info=""):
    (OK if cond else FAIL).append(nome + ("" if cond else f" → {info}"))


async def main():
    casos = [("+61 98123-4567", "+5561981234567", ["+ ou 00 inicial retirado", "código do país incluído"]),
             ("0061981234567", "+5561981234567", ["+ ou 00 inicial retirado", "código do país incluído"]),
             ("61 8123-4567", "+5561981234567", ["9 incluído", "código do país incluído"]),
             ("98123-4567", "+5561981234567", ["DDD incluído", "código do país incluído"]),
             ("+55 61 98123-4567", "+5561981234567", []),
             ("+351 912 345 678", "+351912345678", []),
             ("+44 7911 123456", "+447911123456", [])]
    for v, e164, aj in casos:
        r = T.corrigir(v, CFG)
        chk(f"telefone {v!r} → {e164} {aj or '(sem ajuste)'}", r["ok"] and r["e164"] == e164 and r["ajustes"] == aj, r)
    r = T.corrigir("+61 4 1234 5678", CFG)
    chk("telefone curto demais com + continua inválido", not r["ok"] and r.get("erro") == "Telefone inválido", r)
    out = [{"status": "novo", "ajustes": ["DDD incluído", "código do país incluído"]}, {"status": "novo", "ajustes": []},
           {"status": "existente", "ajustes": ["+ ou 00 inicial retirado"]}, {"status": "rejeitada", "ajustes": ["9 incluído"]}, {"status": "ignorada"}]
    res = RI._resumo(out)
    chk("resumo: ajustados automaticamente contam à parte (não são erro)", res["tel_ajustados"] == 2 and res["com_erro"] == 1 and res["prontas"] == 3, res)
    msg = RI._msg(res)
    chk("mensagem explica que o ajuste não é erro", "2 telefone(s) ajustado(s) automaticamente (país, DDD ou 9): não é erro" in msg and "1 com erro" in msg, msg)
    chk("sem ajuste: mensagem como antes", "ajustado" not in RI._msg(RI._resumo([{"status": "novo", "ajustes": []}])))
    print("OK", len(OK))
    print("FALHAS", FAIL)

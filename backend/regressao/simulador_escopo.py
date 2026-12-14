"""Regressão – acesso do simulador instalado só alcança as telas da simulação."""
import sys
sys.path.insert(0, "/app/backend")
from simulador_app import sim_permitido

OK, FAIL = [], []


def chk(nome, cond, info=""):
    (OK if cond else FAIL).append(nome + ("" if cond else f" → {info}"))


async def main():
    pode = [("GET", "/api/auth/me"), ("GET", "/api/loteamentos"), ("GET", "/api/loteamentos/x"), ("GET", "/api/lots"), ("POST", "/api/calc"),
            ("POST", "/api/orcamentos"), ("POST", "/api/orcamentos/lead-whatsapp"), ("POST", "/api/orcamentos/abc/links"), ("POST", "/api/imprimir/orcamento"),
            ("GET", "/api/people"), ("POST", "/api/simulador/token")]
    nao = [("GET", "/api/leads"), ("GET", "/api/users"), ("POST", "/api/leads"), ("PUT", "/api/orcamentos/abc"), ("DELETE", "/api/orcamentos/abc"),
           ("POST", "/api/orcamentos/abc/aprovar"), ("GET", "/api/people/abc"), ("POST", "/api/people"), ("GET", "/api/propostas"), ("POST", "/api/auth/logout")]
    for m, p in pode:
        chk(f"libera {m} {p}", sim_permitido(p, m))
    for m, p in nao:
        chk(f"barra {m} {p}", not sim_permitido(p, m))
    print("OK", len(OK))
    print("FALHAS", FAIL)

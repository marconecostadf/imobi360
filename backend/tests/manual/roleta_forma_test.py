import asyncio, sys
sys.path.insert(0, "/app/backend")
import routes_sdr as rs

def ok(c, m): print(("PASS " if c else "FAIL ") + m)
def mk(forma, qtd=1, n=4):
    return {"id": "t", "nome": "T", "forma": forma, "qtd_padrao": qtd, "membros": [{"user_id": f"c{i+1}", "nome": f"C{i+1}", "qtd": None} for i in range(n)], "pos": 0, "na_vez": 0, "volta": {}}

async def run(r, k):
    out = []
    for _ in range(k):
        m = await rs._avancar(r); r.pop("_dist", None); out.append(m["user_id"])
    return out

async def m():
    r = mk("sequencial"); s = await run(r, 9)
    ok(s == ["c1","c2","c3","c4"]*2 + ["c1"], f"sequencial 1a1: {s}")
    r = mk("sequencial", 2); s = await run(r, 10)
    ok(s == ["c1","c1","c2","c2","c3","c3","c4","c4","c1","c1"], f"sequencial 2a2: {s}")
    falhas = 0
    for _ in range(200):
        r = mk("aleatoria"); s = await run(r, 12)
        rods = [s[i:i+4] for i in range(0, 12, 4)]
        if any(sorted(x) != ["c1","c2","c3","c4"] for x in rods) or any(rods[i][-1] == rods[i+1][0] for i in range(2)):
            falhas += 1
    ok(falhas == 0, f"aleatória 1a1: 200 simulações, todos 1x por rodada e sem 2 seguidos entre rodadas (falhas {falhas}); ex {s}")
    falhas = 0
    for _ in range(200):
        r = mk("aleatoria", 2); s = await run(r, 16)
        rods = [s[i:i+8] for i in range(0, 16, 8)]
        if any(sorted(x) != sorted(["c1","c2","c3","c4"]*2) for x in rods) or any(s[i] != s[i+1] for i in range(0, 16, 2)):
            falhas += 1
    ok(falhas == 0, f"aleatória 2a2: cada um recebe 2 seguidos e todos 2 por rodada (falhas {falhas}); ex {s}")
    # entra/sai no meio da rodada
    r = mk("sequencial"); s = await run(r, 2)
    r["membros"].append({"user_id": "c5", "nome": "C5", "qtd": None}); r["membros"] = [x for x in r["membros"] if x["user_id"] != "c4"]
    s += await run(r, 4)
    ok(s == ["c1","c2","c3","c5","c1","c2"], f"entra C5 (fim da fila) e sai C4 no meio da rodada: {s}")
    # rodada mantida ao mudar forma
    r = mk("sequencial"); await run(r, 2); r["forma"] = "aleatoria"; s = await run(r, 2)
    ok(sorted(s) == ["c3","c4"], f"troca para aleatória mantém quem já recebeu: {s}")
    # perde vez falsa
    st = rs.status_rodada(mk("sequencial"))
    ok(st["proximo"] == "C1" and st["rodada"] == 1, f"status: {st}")
asyncio.run(m())

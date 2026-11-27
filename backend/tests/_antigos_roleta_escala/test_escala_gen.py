import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import escala_gen as g

BOT = {"id": "L1", "nome": "Botânico", "empreendimento_id": "bot", "dias": [1, 2, 3, 4, 5],
       "periodos": [{"id": "m", "nome": "Manhã", "inicio": "08:00", "fim": "13:00", "vagas": 1}, {"id": "t", "nome": "Tarde", "inicio": "13:00", "fim": "18:00", "vagas": 1}]}
GAR = {"id": "L2", "nome": "GARDEN", "empreendimento_id": "gar", "dias": [5], "periodos": [{"id": "g", "nome": "Dia", "inicio": "09:00", "fim": "17:00", "vagas": 1}]}
C = {"a": {"name": "Ana", "produto": {"modo": "todos"}}, "b": {"name": "Bia", "produto": {"modo": "todos"}},
     "c": {"name": "Caio", "produto": {"modo": "focado", "itens": ["bot"]}}}


def test_igualitario_e_focado():
    slots, avisos = g.gerar("2026-12-07", "2026-12-11", [BOT, GAR], C, [])
    n = {k: sum(1 for s in slots if s["corretor_id"] == k) for k in C}
    assert len(slots) == 11 and all(s["corretor_id"] for s in slots)
    assert max(n.values()) - min(n.values()) <= 1
    assert not any(s["corretor_id"] == "c" and s["local_id"] == "L2" for s in slots)
    assert any(a["tipo"] == "focado" and a["corretor_id"] == "c" for a in avisos)


def test_fixo_adicional_indisponivel_periodo():
    regras = [{"corretor_id": "a", "tipo": "fixo", "dia_semana": 2, "local_id": "L1", "periodo_id": "m"},
              {"corretor_id": "a", "tipo": "adicional", "qtd": 1},
              {"corretor_id": "b", "tipo": "indisponivel", "data_inicio": "2026-12-09", "data_fim": "2026-12-09"},
              {"corretor_id": "c", "tipo": "periodo", "periodo": "tarde"}]
    slots, _ = g.gerar("2026-12-07", "2026-12-11", [BOT], C, regras)
    terca = [s for s in slots if s["data"] == "2026-12-08" and s["periodo_id"] == "m"][0]
    assert terca["corretor_id"] == "a" and terca["origem"] == "fixo"
    assert sum(1 for s in slots if s["corretor_id"] == "a" and s["origem"] == "auto") == 1
    assert not any(s["corretor_id"] == "b" and s["data"] == "2026-12-09" for s in slots)
    assert not any(s["corretor_id"] == "c" and s["periodo_id"] == "m" for s in slots)


def test_recorrente_quinzenal_e_vagas():
    regras = [{"corretor_id": "a", "tipo": "recorrente", "dia_semana": 5, "local_id": "L2", "frequencia": "quinzenal", "data_ref": "2026-12-04"}]
    slots, _ = g.gerar("2026-12-01", "2026-12-31", [GAR], {"a": C["a"]}, regras)
    sex_a = sorted(s["data"] for s in slots if s["corretor_id"] == "a")
    assert sex_a == ["2026-12-04", "2026-12-18"]
    assert sum(1 for s in slots if not s["corretor_id"]) == 2  # 11 e 25 sem ninguém elegível


def test_personalizado_peso_e_limite():
    slots, _ = g.gerar("2026-12-07", "2026-12-11", [BOT], {"a": C["a"], "b": C["b"]}, [], "personalizado", pesos={"a": 3, "b": 1})
    na = sum(1 for s in slots if s["corretor_id"] == "a")
    assert na >= 7
    slots, _ = g.gerar("2026-12-07", "2026-12-11", [BOT], {"a": C["a"]}, [{"corretor_id": "a", "tipo": "limite", "max_semana": 3}])
    assert sum(1 for s in slots if s["corretor_id"] == "a") == 3


def test_sem_sobreposicao_de_horario():
    slots, _ = g.gerar("2026-12-12", "2026-12-12", [{**BOT, "dias": [6]}, {**GAR, "dias": [6]}], {"a": C["a"], "b": C["b"]}, [])
    por = {}
    for s in slots:
        if s["corretor_id"]:
            por.setdefault(s["corretor_id"], []).append((s["inicio"], s["fim"]))
    for iv in por.values():
        iv.sort()
        assert all(iv[i][1] <= iv[i + 1][0] for i in range(len(iv) - 1))

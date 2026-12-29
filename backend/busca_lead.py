"""Busca de lead num campo só: parte do nome (sem acento, em qualquer ordem) ou qualquer trecho do telefone, com ou sem máscara."""
import re
import unicodedata

_ACENTOS = {"a": "aáàâãä", "e": "eéèêë", "i": "iíìîï", "o": "oóòôõö", "u": "uúùûü", "c": "cç", "n": "nñ"}


def _sem_acento(s):
    return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn").lower()


def _rx_nome(t):
    return "".join(f"[{_ACENTOS[c]}{_ACENTOS[c].upper()}]" if c in _ACENTOS else re.escape(c) for c in _sem_acento(t))


def _rx_tel(dig):
    return r"\D*".join(dig)


def _telefones(q):
    """Trechos a procurar: sem +55 nem o 0 do DDD; número digitado inteiro casa com ou sem o 9 do celular."""
    d = re.sub(r"\D", "", q)
    if d.startswith("55") and (len(d) in (12, 13) or q.strip().startswith("+")):
        d = d[2:]
    if d.startswith("0") and len(d) in (11, 12):
        d = d[1:]
    out = [d] if d else []
    if len(d) == 11 and d[2] == "9":
        out.append(d[:2] + d[3:])
    elif len(d) == 10:
        out.append(d[:2] + "9" + d[2:])
    return out


def filtro_busca(q):
    """Condição do Mongo para o texto digitado, ou None quando ainda não há letra nem número."""
    q = (q or "").strip()
    if not re.search(r"\w", q):
        return None
    if not re.search(r"[^\W\d_]", q):  # só números (e máscara): telefone; o nome também pode ter número
        tel = [{"telefone": {"$regex": _rx_tel(d)}} for d in _telefones(q)]
        return {"$or": tel + [{"nome": {"$regex": re.escape(q)}}]}
    conds = []
    for t in q.split():
        nome = {"nome": {"$regex": _rx_nome(t), "$options": "i"}}
        dig = re.sub(r"\D", "", t)
        conds.append({"$or": [nome, {"telefone": {"$regex": _rx_tel(dig)}}]} if dig and not re.search(r"[^\W\d_]", t) else nome)
    return {"$and": conds}

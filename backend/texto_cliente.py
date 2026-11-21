import re

_IDX = r"(?:IPCA|INCC|IGP-?M|IGP|INPC)"


def sem_correcao(s):
    """Tira do texto ao cliente as palavras de correção/índice e "Price" (só o rótulo; valores intactos)."""
    if not isinstance(s, str):
        return s
    s = re.sub(rf"\s*\(\s*(?:Price|{_IDX})\s*\)", "", s, flags=re.I)
    s = re.sub(rf"\s*\+\s*{_IDX}\b", "", s, flags=re.I)
    s = re.sub(r"\s*[-–]?\s*\bPrice\b", "", s)
    return s.strip()

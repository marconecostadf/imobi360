"""Leitura determinística das tabelas de preço em PDF conhecidas (Unique/URBA, Reserva do Vale, Botânico)."""
import io
import re

N = r"([\d.]+,\d{2})"


def _n(s):
    return float(s.replace(".", "").replace(",", "."))


def _z(s):
    s = s.lstrip("0") or "0"
    return s.zfill(2) if s.isdigit() else s.upper()


def texto(data):
    from pypdf import PdfReader
    return "\n".join(p.extract_text() or "" for p in PdfReader(io.BytesIO(data)).pages)


def unique(t):
    rx = re.compile(r"CONJUNTO (\d+) .*?LOTE (\d+) ([\d.,]+)m² (\S+).*?R\$ " + r" R\$ ".join([N] * 6))
    items = []
    for m in rx.finditer(t):
        g = m.groups()
        vt, dt, vf, ato, pf, fin = (_n(x) for x in g[4:])
        items.append({"quadra": _z(g[0]), "lote": _z(g[1]), "area": _n(g[2]) if "," in g[2] else float(g[2]), "disponibilidade": g[3],
                      "valor_tabela": vt, "desconto_tabela": dt, "valor_final": vf,
                      "planos_impressos": {"ato": ato, "pf_24": pf, "plano_facil": fin}})
    cri = [{"descricao": f"{m.group(1)} {m.group(2).strip()}", "parcelamento_max": int(m.group(3)), "pct_min_escrituracao": int(m.group(4))}
           for m in re.finditer(r"^((?:CRI \d+)|Inter) (.+?) \d+ (\d+) (\d+)%$", t, re.M)]
    return items, cri


RV_PLANOS = ["12", "24", "36", "48", "60", "84", "120", "180", "240", "baloes_b", "baloes"]


def reserva_vale(t):
    items = []
    for m in re.finditer(r"^Q[Dd] (\S+) L[Tt] (\S+) (.+)$", t, re.M):
        nums = [_n(x) for x in re.findall(r"[\d.]+,\d{2}", m.group(3))]
        if len(nums) not in (14, 15):
            continue
        area, vt = nums[0], nums[1]
        rest = nums[-12:]
        extra = {"valor_com_desconto": nums[2]} if len(nums) == 15 else {}
        items.append({"quadra": _z(m.group(1)), "lote": _z(m.group(2)), "area": area, "valor_tabela": vt, "desconto_tabela": 0.0,
                      "valor_final": vt, "planos_impressos": {**extra, "entrada": rest[0], **dict(zip(RV_PLANOS, rest[1:]))}})
    return items, None


def botanico(t):
    items = []
    for m in re.finditer(r"^(\d{3}) (\d{6}) ([\d,]+) (.+)$", t, re.M):
        nums = [_n(x) for x in re.findall(r"[\d.]+,\d{2}", m.group(4))]
        if len(nums) != 9:
            continue
        vt, desc, vf, ent, p60, p190, p228, an, men = nums
        items.append({"quadra": _z(m.group(1)), "lote": _z(m.group(2)), "area": _n(m.group(3)) if "," in m.group(3) else float(m.group(3)),
                      "valor_tabela": vt, "desconto_tabela": 0.0, "desconto_campanha": desc, "valor_final": vt,
                      "planos_impressos": {"entrada": ent, "60": p60, "190": p190, "228": p228, "anual_b": an, "anual": men}})
    return items, None


def ler(data):
    t = texto(data)
    for fn in (unique, reserva_vale, botanico):
        items, cri = fn(t)
        if items:
            return items, cri, fn.__name__
    return [], None, None

"""AVALIAÇÃO – detalhamento dos ambientes: esquema (listas/checks) com opções editáveis e resumo para PDF/descrição."""
from fastapi import APIRouter, Depends, HTTPException

from core import db, iso, get_current_user, audit

router = APIRouter()
LISTAS = {
    "piso": ["Porcelanato", "Cerâmica", "Laminado", "Vinílico", "Madeira/Taco", "Ardósia", "Granito", "Mármore", "Cimento queimado", "Carpete", "Outro"],
    "parede": ["Pintura", "Textura", "Cerâmica", "Porcelanato", "Papel de parede", "Ripado/Madeira", "Outro"],
    "teto": ["Laje", "Gesso/rebaixado", "Gesso com sanca", "PVC", "Madeira", "Sem forro"],
    "esquadria": ["Alumínio", "Vidro temperado", "Madeira", "PVC", "Ferro"],
    "estado": ["Novo", "Bom", "Regular", "Precisa de reforma"],
    "bancada_banho": ["Granito", "Mármore", "Porcelanato", "Quartzo/Silestone", "Ardósia", "Louça", "Outro"],
    "bancada_coz": ["Granito", "Ardósia", "Cerâmica", "Porcelanato", "Mármore", "Quartzo/Silestone", "Inox", "Outro"],
}
SN = ["Sim", "Não"]
COMUM = [("piso", "Piso", "l", "piso"), ("parede", "Parede", "l", "parede"), ("teto", "Teto/forro", "l", "teto"), ("ar", "Ar-condicionado", "l", ["Não", "Instalado", "Só infraestrutura"]),
         ("iluminacao", "Iluminação", "l", ["Comum", "LED – spots/embutida"]), ("esquadria", "Esquadrias/janelas", "l", "esquadria"), ("estado", "Estado do ambiente", "l", "estado"), ("area", "Área aproximada (m²)", "n", None)]
BANHO = [("armario", "Armário/gabinete", "l", ["Planejado", "Simples", "Sem armário"]), ("box", "Box", "l", ["Vidro temperado", "Acrílico", "Ausente"]),
         ("banheira", "Banheira", "l", ["Não tem", "Uma pessoa", "Duas pessoas", "Jacuzzi-hidromassagem"]), ("bancada", "Bancada", "l", "bancada_banho"),
         ("rev_piso", "Revestimento do piso", "l", "piso"), ("rev_parede", "Revestimento da parede", "l", "parede"), ("rev_altura", "Altura do revestimento", "l", ["Até o teto", "Meia parede", "Só área do box"]),
         ("chuveiro", "Aquecimento do chuveiro", "l", ["Elétrico", "Gás", "Solar", "Aquecedor central"]), ("ducha", "Ducha higiênica", "c", None), ("nichos", "Nichos", "c", None),
         ("espelho", "Espelho", "c", None), ("ventilacao", "Ventilação natural (janela)", "c", None)]
QUARTO = [("armario", "Armário", "l", ["Planejado", "Embutido simples", "Sem armário"]), ("e_suite", "É SUÍTE", "c", None),
          *[(f"sb_{k}", f"Banheiro da suíte – {l}", t, o) for k, l, t, o in BANHO], ("closet", "Closet", "l", ["Não", "Aberto", "Fechado"]), ("varanda", "Varanda/sacada", "l", SN)]
COZ = [("armario", "Armários", "l", ["Planejados", "Simples", "Sem armários"]), ("paneleiro", "Paneleiro/torre quente", "c", None), ("forno", "Forno embutido", "c", None),
       ("coifa", "Coifa/depurador", "c", None), ("ilha", "Ilha ou península", "c", None), ("eletros", "Eletrodomésticos inclusos (descrever)", "t", None),
       ("pia", "Pia/cuba", "l", ["Inox", "Granito", "Louça", "Esculpida na bancada"]), ("cuba", "Cuba", "l", ["Simples", "Dupla"]), ("cooktop", "Cooktop", "l", ["Não", "Gás", "Indução", "Elétrico"]),
       ("bancada", "Bancada", "l", "bancada_coz"), ("rev_piso", "Revestimento do piso", "l", "piso"), ("rev_parede", "Revestimento da parede", "l", "parede"),
       ("rev_altura", "Altura do revestimento", "l", ["Até o teto", "Meia parede", "Só faixa da bancada"]), ("gas", "Ponto de gás", "l", ["Encanado", "Botijão", "Não tem"])]
SALA = [("painel", "Painel para TV planejado", "l", SN), ("rack", "Rack planejado", "l", SN), ("sanca", "Rebaixamento/sanca", "c", None), ("lareira", "Lareira", "c", None),
        ("som", "Home theater/infra de som", "c", None), ("porta_vidro", "Porta de vidro para varanda", "c", None)]
LAV = [("armarios", "Armários planejados", "l", SN), ("tanque", "Tanque", "l", ["Louça", "Inox", "Granito", "Sintético"]), ("coberta", "Lavanderia", "l", ["Coberta", "Descoberta"]),
       ("banh_servico", "Área de serviço com banheiro de serviço", "c", None)]
GOURMET = [("churrasqueira", "Churrasqueira", "l", ["Não", "Alvenaria", "Pré-moldada", "Elétrica", "A gás"]), ("pia", "Pia", "c", None), ("bancada", "Bancada", "l", "bancada_coz"),
           ("pizza", "Forno de pizza", "c", None), ("vidro", "Fechamento em vidro", "c", None)]
LAZER = [("piscina", "Piscina", "l", ["Não", "Alvenaria", "Fibra", "Vinil"]), ("aquecida", "Piscina aquecida", "c", None), ("hidro", "Com hidro/cascata", "c", None), ("sauna", "Sauna", "c", None),
         ("gourmet", "Espaço gourmet", "c", None), ("playground", "Playground", "c", None), ("quadra", "Quadra", "c", None), ("jardim", "Jardim", "c", None)]
GAR = [("cobertura", "Garagem", "l", ["Coberta", "Descoberta", "Parcialmente coberta"]), ("portao", "Portão", "l", ["Automático", "Manual"])]
QUINTAL = [("gramado", "Gramado", "c", None), ("pavimentado", "Pavimentado", "c", None), ("jardim", "Jardim", "c", None), ("frutiferas", "Árvores frutíferas", "c", None),
           ("horta", "Horta", "c", None), ("canil", "Canil", "c", None)]
ESC = [("estante", "Estante/armário planejado", "l", SN), ("mesa", "Bancada/mesa planejada", "l", SN)]
SEG = [("qt", "Quartos", "n", None), ("bh", "Banheiros", "n", None), ("coz", "Cozinha", "l", SN)]
POR_COMODO = {"quartos": QUARTO, "suite": QUARTO, "banheiro": BANHO, "lavabo": BANHO, "cozinha": COZ, "sala_tv": SALA, "sala_estar": SALA, "sala_jantar": SALA, "hall": SALA,
              "lavanderia": LAV, "varanda": GOURMET, "lazer": LAZER, "garagem": GAR, "quintal": QUINTAL, "escritorio": ESC, "segunda_casa": SEG}
GERAIS = [("agua_quente", "Água quente", "l", ["Elétrica", "Gás", "Solar", "Não tem"]), ("solar", "Energia solar fotovoltaica", "l", SN), ("solar_kwp", "Energia solar (kWp)", "n", None),
          ("caixa", "Caixa d'água (capacidade)", "t", None), ("cisterna", "Cisterna", "c", None), ("poco", "Poço artesiano", "c", None),
          *[(f"seg_{k}", f"Segurança – {l}", "c", None) for k, l in (("muro", "muro"), ("cerca", "cerca elétrica"), ("concertina", "concertina"), ("cameras", "câmeras"), ("alarme", "alarme"),
                                                                     ("interfone", "interfone/videoporteiro"), ("portao", "portão eletrônico"))],
          ("telhado", "Telhado", "l", ["Cerâmica", "Fibrocimento", "Metálico-sanduíche", "Laje impermeabilizada"]), ("telhado_estado", "Estado do telhado", "l", ["Bom", "Precisa revisão"]),
          ("posicao", "Posição solar", "l", ["Nascente", "Poente", "Norte", "Sul"]), ("mobiliado", "Mobiliado", "l", ["Não", "Semimobiliado", "Mobiliado"]), ("mobiliado_desc", "O que fica (mobília)", "t", None),
          ("andar", "Andar (apto/condomínio)", "n", None), ("elevador", "Elevador", "l", SN), ("condominio", "Valor do condomínio (R$)", "n", None), ("portaria", "Portaria 24h", "c", None),
          ("areas_comuns", "Áreas comuns", "t", None), ("iptu", "IPTU anual (R$)", "n", None), ("terreo", "Imóvel térreo/sem escadas", "c", None), ("rampas", "Rampas", "c", None),
          ("banh_adaptado", "Banheiro adaptado", "c", None)]
PROBLEMAS = [("infiltracao", "Infiltração/umidade"), ("rachaduras", "Rachaduras/trincas"), ("mofo", "Mofo"), ("eletrico", "Problema elétrico"), ("hidraulico", "Problema hidráulico"), ("cupim", "Cupim")]
EDITORES = ("GERENTE_ADM", "DIRETOR", "ADMIN")


async def listas():
    d = await db.settings.find_one({"id": "aval_opcoes"}, {"_id": 0}) or {}
    return {k: d.get("listas", {}).get(k) or v for k, v in LISTAS.items()}


def _campos(defs, ls):
    return [{"k": k, "l": l, "t": t, "o": (ls[o] if isinstance(o, str) else o)} for k, l, t, o in defs]


@router.get("/avaliacao/opcoes")
async def opcoes(user=Depends(get_current_user)):
    ls = await listas()
    return {"listas": ls, "comum": _campos(COMUM, ls), "por_comodo": {k: _campos(v, ls) for k, v in POR_COMODO.items()}, "gerais": _campos(GERAIS, ls), "problemas": PROBLEMAS,
            "pode_editar": user["role"] in EDITORES}


@router.put("/avaliacao/opcoes")
async def salvar_opcoes(body: dict, user=Depends(get_current_user)):
    if user["role"] not in EDITORES:
        raise HTTPException(403, "Opções da avaliação: somente Gerente Administrativo/Diretor e Administrador")
    ls = {k: [str(x).strip() for x in (body.get("listas") or {}).get(k, []) if str(x).strip()] for k in LISTAS}
    ls = {k: v for k, v in ls.items() if v}
    await db.settings.update_one({"id": "aval_opcoes"}, {"$set": {"listas": ls, "atualizado_em": iso()}}, upsert=True)
    await audit(user, "config.aval_opcoes", "settings", "aval_opcoes", ls)
    return await listas()


def campos_de(k):
    return [(c, l, t) for c, l, t, _ in COMUM + POR_COMODO.get(k, [])]


def resumo(k, det):
    """Só o que foi preenchido: 'Piso: Porcelanato · Armário: Planejado · Ducha higiênica'."""
    out = []
    for c, l, t in campos_de(k):
        v = (det or {}).get(c)
        if c.startswith("sb_") and not (det or {}).get("e_suite"):
            continue
        if t == "c" and v:
            out.append(l)
        elif t != "c" and v not in (None, ""):
            out.append(f"{l}: {v}")
    if (det or {}).get("obs"):
        out.append(f"Obs.: {det['obs']}")
    return " · ".join(out)


def destaques(d):
    """Destaques para a descrição sugerida (ex.: '1 suíte com hidro, cozinha planejada com cooktop, porcelanato, energia solar')."""
    com, g, out = d.get("comodos") or {}, d.get("gerais") or {}, []
    dets = lambda k: [l.get("det") or {} for l in (com.get(k) or {}).get("linhas") or []] if (com.get(k) or {}).get("on") else []  # noqa: E731
    if any(x.get("sb_banheira") == "Jacuzzi-hidromassagem" or x.get("banheira") == "Jacuzzi-hidromassagem" for x in dets("quartos") + dets("suite")):
        out.append("suíte com hidro")
    cz = (dets("cozinha") or [{}])[0]
    if cz.get("armario") == "Planejados":
        out.append("cozinha planejada" + (" com cooktop" if cz.get("cooktop") not in (None, "", "Não") else ""))
    pisos = {x.get("piso") for k in POR_COMODO for x in dets(k)}
    if "Porcelanato" in pisos:
        out.append("porcelanato")
    lz = (dets("lazer") or [{}])[0]
    if lz.get("piscina") not in (None, "", "Não"):
        out.append("piscina" + (" aquecida" if lz.get("aquecida") else ""))
    if any(x.get("churrasqueira") not in (None, "", "Não") for x in dets("varanda")):
        out.append("área gourmet com churrasqueira")
    if g.get("solar") == "Sim":
        out.append("energia solar")
    return out

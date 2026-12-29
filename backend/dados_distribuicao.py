"""Dados do lead corrigidos na própria tela de distribuir/redistribuir/transferir: nome, interesse (com o produto) e origem
(pedido do Marcone, 29/12/2026). Só para 1 lead por vez.

`preparar` valida e altera o lead só em memória, para as conferências da rota (roleta, corretor que não atende o produto) já valerem
com os dados novos; `gravar` salva depois que tudo passou. Assim, envio recusado não deixa o lead alterado pela metade."""
from typing import Optional

from fastapi import HTTPException
from pydantic import BaseModel

from core import db, iso, audit


class DadosLead(BaseModel):
    nome: Optional[str] = None
    interesse_id: Optional[str] = None
    origem: Optional[str] = None


async def preparar(leads, dados: Optional[DadosLead], user):
    """Altera leads[0] em memória e devolve o que `gravar` precisa (None = nada mudou)."""
    if not dados or not leads:
        return None
    if len(leads) != 1:
        raise HTTPException(400, "Altere os dados de um lead por vez")
    from routes_leads import produtos, IMOVEIS
    ld = leads[0]
    antes, novos = dict(ld), {}
    if dados.nome is not None:
        nome = dados.nome.strip().upper()
        if not nome:
            raise HTTPException(400, "Informe o nome")
        if nome != ld.get("nome"):
            novos["nome"] = nome
    if dados.interesse_id and dados.interesse_id != (ld.get("interesse") or {}).get("id"):
        from interesses import selo
        it = await db.interesses.find_one({"id": dados.interesse_id, "ativo": True}, {"_id": 0})
        if not it:
            raise HTTPException(400, "Interesse inválido")
        novos["interesse"] = selo(it)
        # como no Novo lead: o produto vem do interesse; interesse sem produto (MCMV, OUTROS) = imóvel genérico
        pid = it.get("produto_id") or IMOVEIS["id"]
        if pid != (ld.get("produto") or {}).get("id"):
            p = next((x for x in await produtos() if x["id"] == pid), None)
            if not p:
                raise HTTPException(400, "Produto de interesse inválido")
            novos["produto"] = {"id": p["id"], "nome": p["nome"], "imovel_id": None, "imovel_nome": None}
            ld["roleta"] = None  # a roleta em que ele aguardava era a do produto antigo
    origem = None
    if dados.origem is not None and dados.origem.strip() != (ld.get("origem") or ""):
        from routes_origens import GESTORES, validar_origem
        if user["role"] not in GESTORES:
            raise HTTPException(403, "Alterar a origem do lead: somente Gerente, Diretor e Administrador")
        origem = await validar_origem(dados.origem, novo=False)
        ld["origem"] = origem
    ld.update(novos)
    return {"antes": antes, "novos": novos, "origem": origem} if novos or origem is not None else None


async def gravar(pend, user):
    """Salva e registra no histórico. Não avisa o corretor atual: ele não deve saber que o lead está saindo (ver origem_lead.py)."""
    if not pend:
        return
    from routes_leads import hist
    from routes_leads_edit import CAMPOS, _txt
    antes, novos = pend["antes"], pend["novos"]
    if novos:
        hs = [hist(user, f"{CAMPOS[k]}: {_txt(antes.get(k))} → {_txt(v)} (por {user['name']}, {user['role']})") for k, v in novos.items()]
        await db.leads.update_one({"id": antes["id"]}, {"$set": {**novos, "atualizado_em": iso()}, "$push": {"historico": {"$each": hs}}})
    if pend["origem"] is not None:
        from routes_origens import alterar_origem
        await alterar_origem(antes, pend["origem"], user)
    await audit(user, "lead.dados_distribuicao", "lead", antes["id"], {**{k: _txt(v) for k, v in novos.items()}, **({"origem": pend["origem"]} if pend["origem"] is not None else {})})

# Rotinas idempotentes de recuperação executadas na inicialização (corrigem dados de produção sem perder nada)
from core import db, iso, audit, notify, manager_of, only_digits, logger

PUBLICACOES = ("pendente", "ajuste", "recusado", "aprovado")
STATUS_IMOVEL = ("disponivel", "reservado", "vendido", "suspenso")


async def recuperar_imoveis():
    g = await db.settings.find_one({"id": "general"}, {"_id": 0}) or {}
    exige = g.get("imovel_requer_aprovacao", True)
    out = {"publicacao": 0, "status": 0, "listas": 0, "captador_nome": 0, "gerente": 0, "notificados": 0}
    async for i in db.imoveis.find({}, {"_id": 0}):
        upd = {}
        if i.get("publicacao") not in PUBLICACOES:
            upd["publicacao"] = "pendente" if exige else "aprovado"
            out["publicacao"] += 1
        if i.get("status") not in STATUS_IMOVEL:
            upd["status"] = "disponivel"
            out["status"] += 1
        for k in ("fotos", "documentos", "proprietarios"):
            if not isinstance(i.get(k), list):
                upd[k] = []
                out["listas"] += 1
        cap = await db.users.find_one({"id": i.get("captador_id")}, {"_id": 0, "name": 1}) if i.get("captador_id") else None
        if cap and not i.get("captador_name"):
            upd["captador_name"] = cap["name"]
            out["captador_nome"] += 1
        if "gerente_id" not in i or (i.get("gerente_id") is None and i.get("publicacao", upd.get("publicacao")) == "pendente"):
            ger = await manager_of(i["captador_id"]) if i.get("captador_id") else None
            if ger or "gerente_id" not in i:
                upd.update(gerente_id=ger["id"] if ger else None, gerente_nome=ger["name"] if ger else None)
                out["gerente"] += 1 if ger else 0
        if upd:
            await db.imoveis.update_one({"id": i["id"]}, {"$set": upd})
        i.update(upd)
        if i.get("publicacao") == "pendente" and not i.get("aprovacao_notificada"):
            await notify("aprovacao.imovel", "Imóvel aguardando aprovação", f"{i.get('captador_name') or 'Corretor'} cadastrou {i.get('titulo') or 'um imóvel'} — publicação pendente",
                         i.get("captador_id"), extra_users=[x for x in [i.get("gerente_id")] if x], link=f"/imoveis/{i['id']}")
            await db.imoveis.update_one({"id": i["id"]}, {"$set": {"aprovacao_notificada": True}})
            out["notificados"] += 1
    return out


def _nome_alternativo(p):
    for k in ("nome_completo", "razao_social", "name", "nome_cliente"):
        if (p.get(k) or "").strip():
            return p[k].strip()
    return None


async def recuperar_clientes():
    out = {"nome": 0, "tipos": 0, "corretor": 0, "sem_corretor": 0}
    async for p in db.people.find({}, {"_id": 0, "historico": 0, "documentos": 0}):
        upd = {}
        if not (p.get("nome") or "").strip():
            nome = _nome_alternativo(p)
            if not nome and p.get("lead_id"):
                nome = ((await db.leads.find_one({"id": p["lead_id"]}, {"_id": 0, "nome": 1})) or {}).get("nome")
            if not nome:
                nome = ((await db.leads.find_one({"cliente_id": p["id"]}, {"_id": 0, "nome": 1})) or {}).get("nome")
            upd["nome"] = nome or f"(nome não informado) CPF {only_digits(p.get('doc_numero') or '')[:3]}***"
            out["nome"] += 1
        tipos = p.get("tipos")
        if not isinstance(tipos, list) or not tipos:
            t = p.get("tipo") or p.get("papel")
            upd["tipos"] = [t] if t in ("cliente", "proprietario") else ["cliente"]
            out["tipos"] += 1
        if not p.get("owner_id") or not await db.users.find_one({"id": p["owner_id"]}, {"_id": 0, "id": 1}):
            dono = p.get("created_by")
            if not dono or not await db.users.find_one({"id": dono}, {"_id": 0, "id": 1}):
                ld = await db.leads.find_one({"$or": [{"cliente_id": p["id"]}, {"id": p.get("lead_id") or "-"}], "corretor_id": {"$ne": None}}, {"_id": 0, "corretor_id": 1})
                dono = (ld or {}).get("corretor_id")
            if dono:
                upd["owner_id"] = dono
                out["corretor"] += 1
            else:
                out["sem_corretor"] += 1
        if upd:
            await db.people.update_one({"id": p["id"]}, {"$set": upd, "$push": {"historico": {"data": iso(), "tipo": "recuperacao", "descricao": "Cadastro corrigido automaticamente: " + ", ".join(upd), "usuario": "Sistema"}}})
    return out


async def marcar_leads_proprios():
    n = 0
    async for ld in db.leads.find({"proprio": {"$exists": False}}, {"_id": 0, "id": 1, "created_by": 1, "corretor_id": 1, "roleta": 1}):
        u = await db.users.find_one({"id": ld.get("created_by")}, {"_id": 0, "role": 1}) if ld.get("created_by") else None
        proprio = bool(u and u["role"] == "CORRETOR" and ld.get("corretor_id") == ld.get("created_by") and not ld.get("roleta"))
        await db.leads.update_one({"id": ld["id"]}, {"$set": {"proprio": proprio}})
        n += proprio
    return n


async def leads_encerrados_fora_do_perfil():
    """Regra A: leads já encerrados saem do perfil do corretor (o corretor fica registrado em encerrado.corretor_id)."""
    n = 0
    async for ld in db.leads.find({"encerrado": {"$nin": [None, {}]}, "corretor_id": {"$ne": None}}, {"_id": 0, "id": 1, "encerrado": 1, "corretor_id": 1, "corretor_nome": 1}):
        e = ld["encerrado"] if isinstance(ld["encerrado"], dict) else {"motivo": str(ld["encerrado"])}
        e.setdefault("corretor_id", ld["corretor_id"]); e.setdefault("corretor_nome", ld.get("corretor_nome"))
        e.setdefault("recontatar_em", None); e.setdefault("recontato_avisado", True)
        await db.leads.update_one({"id": ld["id"]}, {"$set": {"encerrado": e, "corretor_id": None, "corretor_nome": None, "oferta": None}})
        n += 1
    return n


async def remover_cri():
    a = await db.loteamentos.update_many({"regras.cri_operacoes": {"$exists": True}}, {"$unset": {"regras.cri_operacoes": ""}})
    b = await db.lots.update_many({"cri": {"$exists": True}}, {"$unset": {"cri": ""}})
    c = await db.price_tables.update_many({"cri": {"$exists": True}}, {"$unset": {"cri": ""}})
    return a.modified_count + b.modified_count + c.modified_count


async def biometria_computador():
    """Biometria só no celular: desativa as cadastradas em computadores (pelo navegador/aparelho registrado); as do celular continuam."""
    import re
    n = 0
    async for c in db.webauthn_credentials.find({"kind": {"$ne": "nativo"}, "desativada_computador": {"$ne": True}}, {"_id": 0, "id": 1, "device_name": 1, "user_agent": 1}):
        txt = f"{c.get('device_name') or ''} {c.get('user_agent') or ''}"
        if not re.search(r"android|iphone|ipad|ipod|mobile", txt, re.I) and re.search(r"windows|mac|linux|cros|x11", txt, re.I):
            await db.webauthn_credentials.update_one({"id": c["id"]}, {"$set": {"desativada_computador": True}})
            n += 1
    return n


async def senha_autocadastro():
    """Quem criou a conta pelo 'Crie a sua conta' já definiu a senha: remove a troca obrigatória pendente."""
    r = await db.users.update_many({"self_signup": True, "must_change_password": True, "temp_password_hash": {"$exists": False}, "temp_access_expires": {"$exists": False}},
                                   {"$set": {"must_change_password": False}})
    return r.modified_count


async def roleta_forma_padrao():
    r = await db.roletas.update_many({"forma": {"$exists": False}}, {"$set": {"forma": "sequencial"}})
    return r.modified_count


async def executar():
    try:
        r = {"imoveis": await recuperar_imoveis(), "clientes": await recuperar_clientes(), "leads_proprios": await marcar_leads_proprios(),
             "encerrados_fora_perfil": await leads_encerrados_fora_do_perfil(), "cri_removido": await remover_cri(), "biometria_computador": await biometria_computador(), "senha_autocadastro": await senha_autocadastro(), "roleta_forma": await roleta_forma_padrao()}
        mudou = any(v for v in r["imoveis"].values()) or any(v for k, v in r["clientes"].items() if k != "sem_corretor") or r["leads_proprios"]
        if mudou:
            await audit(None, "sistema.recuperacao", "sistema", "recuperacao", r)
        logger.info(f"recuperação: {r}")
    except Exception as e:
        logger.error(f"recuperação falhou: {e}")

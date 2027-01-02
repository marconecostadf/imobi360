import os
from core import db, hash_password, new_id, iso, DEFAULT_ROLE_PERMS, PERMISSIONS, logger
from calc import DEFAULT_RULES, COMMON_RULES, RESERVA_RULES, RESERVA_DIAS_RULES

MSG_PADRAO = ("Olá, {cliente}! Sou {PRIMEIRO_NOME_USUARIO}, {CARGO_USUARIO} da LUH Imóveis. Conheça o {loteamento}: lotes a partir de {a_partir_de}, "
              "com entrada a partir de {entrada_minima} e parcelas a partir de {parcela_minima}. "
              "Veja fotos, mapa e condições: {link} — Fale comigo: {telefone_corretor}")


def _lot(nome, motor, org, extra_rules=None, parent_id=None, **kw):
    regras = dict(COMMON_RULES)
    regras.update(DEFAULT_RULES.get(motor, {}))
    regras.update(extra_rules or {})
    doc = {"id": new_id(), "nome": nome, "parent_id": parent_id, "motor": motor, "organizacao": org,
           "cidade": "Valparaíso de Goiás", "uf": "GO", "status": "ativo", "regras": regras,
           "mensagem_card": MSG_PADRAO, "descricao": "", "descricao_curta": "", "diferenciais": "", "infraestrutura": "",
           "loteadora": "", "coligada": "", "proprietaria": "", "endereco": "", "lat": None, "lng": None,
           "area_total": "", "qtd_quadras": "", "qtd_lotes": "", "registro": "", "previsao_entrega": "",
           "contatos": "", "arquivos": [], "foto_principal_id": None, "created_at": iso()}
    doc.update(kw)
    return doc


async def seed():
    email = os.environ["ADMIN_EMAIL"].lower()
    if not await db.users.find_one({"email": email}):
        await db.users.insert_one({
            "id": new_id(), "email": email, "password_hash": hash_password(os.environ["ADMIN_PASSWORD"]),
            "name": "Administrador LUH", "role": "ADMIN", "active": True, "must_change_password": False,
            "cpf": "", "creci": "", "phone": "", "birth_date": "", "region": "", "superior_id": None,
            "photo_id": None, "created_at": iso()})
        logger.info("Admin criado")
    await restaurar_admin_uma_vez(email)
    defaults = {
        "permissions": {"roles": DEFAULT_ROLE_PERMS},
        "regions": {"items": ["Valparaíso de Goiás", "Cidade Ocidental", "Luziânia", "Novo Gama", "Brasília/DF"]},
        "company": {"razao_social": "LUH IMÓVEIS", "nome_fantasia": "LUH IMÓVEIS", "cnpj": "", "creci": "", "email": "",
                    "telefone": "", "endereco": "", "foro": "Valparaíso de Goiás/GO", "logo_id": None},
        "general": {"limite_reservas_geral": 3, "imovel_requer_aprovacao": True},
        "ai": {"anthropic_key": "", "model": "claude-sonnet-5-5"},
    }
    for k, v in defaults.items():
        if not await db.settings.find_one({"id": k}):
            await db.settings.insert_one({"id": k, **v})
    perm = await db.settings.find_one({"id": "permissions"}, {"_id": 0})
    known = set(perm.get("known") or [p for r in perm["roles"].values() for p in r])
    roles = perm["roles"]
    for p in PERMISSIONS:
        if p not in known:
            for r, lst in DEFAULT_ROLE_PERMS.items():
                if p in lst and p not in roles.setdefault(r, []):
                    roles[r].append(p)
    await db.settings.update_one({"id": "permissions"}, {"$set": {"roles": roles, "known": list(PERMISSIONS)}})
    g = await db.settings.find_one({"id": "general"}, {"_id": 0})
    for k, v in {"comissao_captador_pct": 30, "comissao_vendedor_pct": 40, "comissao_imobiliaria_pct": 30, "alerta_documentos_dias": 15,
                 "imovel_tipos": ["Casa em condomínio", "Apartamento em condomínio", "Lote em condomínio", "Casa de rua", "Apartamento de rua",
                                  "Lote em loteamento aberto", "Sala comercial", "Loja", "Chácara"]}.items():
        if k not in g:
            await db.settings.update_one({"id": "general"}, {"$set": {k: v}})
    if await db.loteamentos.count_documents({}) == 0:
        docs = [
            _lot("Residencial Horizontal Botânico", "botanico", "Quadra", loteadora="GRUPOCAP / Brasal Incorporações",
                 proprietaria="GRUPOCAP", descricao_curta="Loteamento horizontal em Valparaíso de Goiás."),
            _lot("Condomínio Unique Club Residence One", "unique", "Conjunto", loteadora="URBA", proprietaria="URBA",
                 descricao_curta="Condomínio fechado com lazer completo."),
            _lot("Vale do Sol", "padrao", "Quadra", descricao_curta="Regras e tabela a definir."),
        ]
        rv = _lot("Reserva do Vale", "reserva_vale", "Quadra", descricao_curta="Complexo Reserva do Vale.")
        docs.append(rv)
        docs += [
            _lot("Mirante do Vale", "reserva_vale", "Quadra", parent_id=rv["id"],
                 proprietaria="MIRANTE DO VALE EMPREENDIMENTOS IMOBILIÁRIOS SPE LTDA"),
            _lot("Brisas do Vale", "reserva_vale", "Quadra", parent_id=rv["id"],
                 proprietaria="GRAN PACAEMBU ADMINISTRAÇÃO LTDA"),
            _lot("Vista do Vale", "reserva_vale", "Quadra", {"desconto_prevenda_pct": 10}, parent_id=rv["id"],
                 proprietaria="GRAN PACAEMBU ADMINISTRAÇÃO LTDA", descricao_curta="Pré-lançamento com 10% de desconto."),
        ]
        await db.loteamentos.insert_many(docs)
        logger.info("Loteamentos iniciais criados")
    rv = await db.loteamentos.find_one({"nome": "Reserva do Vale", "parent_id": None}, {"_id": 0, "id": 1})
    if rv and not await db.loteamentos.find_one({"motor": "casas_vale"}):
        await db.loteamentos.insert_one(_lot("Casas do Vale", "casas_vale", "Quadra", parent_id=rv["id"],
                                             proprietaria="PLANO URBANO INCORPORACAO E CONSTRUCAO LTDA",
                                             descricao_curta="Projeto independente de casas no condomínio Vista do Vale."))
        logger.info("Casas do Vale criado")
    await db.users.create_index("email", unique=True)
    await db.users.create_index("id", unique=True)
    await db.people.create_index("id", unique=True)
    await db.people.create_index("doc_numero")
    await db.lots.create_index([("loteamento_id", 1), ("quadra", 1), ("lote", 1)])
    await db.reservas.create_index([("status", 1), ("expires_at", 1)])
    await db.notifications.create_index([("user_id", 1), ("created_at", -1)])
    await db.login_attempts.create_index("identifier")
    await db.password_tokens.create_index("token")
    await db.propostas.create_index("id", unique=True)
    await db.propostas.create_index("assinaturas.token")
    await db.imoveis.create_index("id", unique=True)
    await db.push_subs.create_index("endpoint", unique=True)
    await migrar_regras_v2()
    await migrar_prazos_reserva()
    await migrar_prazo_reserva_dias()
    await migrar_pf_taxa_modo()
    await migrar_max_parc_entrada()
    await migrar_permissoes_msg()
    await migrar_permissoes_etapa2()
    await migrar_permissoes_7itens()
    await migrar_permissoes_pwa()
    await migrar_permissoes_captacao()
    await migrar_permissoes_fu_crm()
    await migrar_rodada_aval()
    await migrar_permissoes_v3()
    await migrar_permissoes_leads()
    await migrar_permissoes_interesse_flyer()
    await migrar_permissoes_sdr_escala_arquivos()
    await migrar_sdr_arquivos_individuais()
    await migrar_autorizar_simulacao()
    await migrar_autorizar_roleta()


RESTAURO_ADMIN = "admin_restore_2026_11"


async def restaurar_admin_uma_vez(email):
    """Restauro ÚNICO do acesso do ADMINISTRADOR principal (pedido do usuário). Marcador impede repetir em reinícios."""
    if await db.settings.find_one({"id": RESTAURO_ADMIN}):
        return
    u = await db.users.find_one({"email": email}, {"_id": 0, "id": 1})
    if not u:
        return
    await db.users.update_one({"id": u["id"]}, {"$set": {"password_hash": hash_password(os.environ["ADMIN_PASSWORD"]), "role": "ADMIN", "active": True, "pending": False,
                                                          "must_change_password": True, "sessions_valid_after": iso()},
                                                 "$unset": {"temp_access_expires": "", "temp_password_hash": "", "bloqueado": "", "locked_until": ""}})
    await db.login_attempts.delete_many({"identifier": {"$regex": email.replace(".", "\\.")}})
    await db.sessions.update_many({"user_id": u["id"], "revoked": False}, {"$set": {"revoked": True, "revoked_at": iso(), "motivo": "restauro_admin"}})
    await db.settings.insert_one({"id": RESTAURO_ADMIN, "feito_em": iso(), "user_id": u["id"]})
    await db.audit.insert_one({"id": new_id(), "actor_id": None, "actor_name": "Sistema (implantação)", "action": "usuario.acesso_admin_restaurado", "entity": "user", "entity_id": u["id"], "created_at": iso()})
    logger.info("Acesso do administrador principal restaurado (uma única vez)")


async def migrar_permissoes_msg():
    doc = await db.settings.find_one({"id": "permissions"}, {"_id": 0})
    if not doc or doc.get("msg_extracao_v1"):
        return
    novas = {"ADMIN": ["mensagens.equipe", "mensagens.clientes", "extracao.usar"], "GERENTE": ["mensagens.equipe", "mensagens.clientes", "extracao.usar"],
             "SUPERVISOR": ["mensagens.clientes", "extracao.usar"], "CORRETOR": ["mensagens.clientes", "extracao.usar"], "SDR": ["extracao.usar"]}
    roles = doc.get("roles") or {}
    for r, ps in novas.items():
        roles[r] = list(dict.fromkeys((roles.get(r) or []) + ps))
    await db.settings.update_one({"id": "permissions"}, {"$set": {"roles": roles, "msg_extracao_v1": True}})


async def migrar_pf_taxa_modo():
    async for l in db.loteamentos.find({"motor": "unique", "regras.pf_taxa_modo": {"$exists": False}}, {"_id": 0, "id": 1}):
        await db.loteamentos.update_one({"id": l["id"]}, {"$set": {"regras.pf_taxa_modo": "todos"}})
        await db.regras_historico.insert_one({"id": new_id(), "loteamento_id": l["id"], "campo": "pf_taxa_modo", "de": "faixa (0,65% só no 24 + 156)", "para": "todos",
                                              "usuario_id": None, "usuario": "Sistema (taxa do Plano Fácil igual ao simulador da Urba)", "em": iso()})


async def migrar_max_parc_entrada():
    """Unique: prazo máximo da entrada parcelada passa a vir do cadastro do produto (0 = sem limite, como era)."""
    async for l in db.loteamentos.find({"motor": "unique", "regras.max_parc_entrada": {"$exists": False}}, {"_id": 0, "id": 1}):
        await db.loteamentos.update_one({"id": l["id"]}, {"$set": {"regras.max_parc_entrada": 0}})


async def migrar_prazos_reserva():
    async for l in db.loteamentos.find({"regras.prazo_reserva_sem_cliente_min": {"$exists": False}}, {"_id": 0, "id": 1, "regras": 1}):
        cur = dict(l.get("regras") or {})
        nova = {k: v for k, v in cur.items() if k not in ("prazo_reserva_h", "aviso_vencimento_h")}
        nova.update(RESERVA_RULES)
        await db.loteamentos.update_one({"id": l["id"]}, {"$set": {"regras": nova}})
        await db.regras_historico.insert_many([{"id": new_id(), "loteamento_id": l["id"], "campo": k, "de": cur.get(k), "para": nova.get(k), "usuario_id": None,
                                                "usuario": "Sistema (prazos de reserva com/sem cliente)", "em": iso()}
                                               for k in sorted(set(cur) | set(nova)) if cur.get(k) != nova.get(k)])


async def migrar_prazo_reserva_dias():
    """Acrescenta o prazo da reserva em dias (padrão 3) e os dias de lançamento (prazo em horas) sem mexer no resto."""
    async for l in db.loteamentos.find({"regras.prazo_reserva_dias": {"$exists": False}}, {"_id": 0, "id": 1, "regras": 1}):
        cur = l.get("regras") or {}
        sets = {f"regras.{k}": v for k, v in RESERVA_DIAS_RULES.items() if k not in cur}
        if not sets:
            continue
        await db.loteamentos.update_one({"id": l["id"]}, {"$set": sets})
        await db.regras_historico.insert_many([{"id": new_id(), "loteamento_id": l["id"], "campo": k.split(".", 1)[1], "de": None, "para": v, "usuario_id": None,
                                                "usuario": "Sistema (prazo da reserva em dias)", "em": iso()} for k, v in sets.items()])


OBSOLETAS = ["taxa_anuais_aa_pct", "entrada_pct", "planos_price", "baloes_qtd", "baloes_mensais_qtd", "baloes_pct_saldo", "intermediacao_pct",
             "desconto_modo", "desconto_avista_ativo", "max_faixas_entrada"]
MANTER = {"desconto_campanha_valor", "desconto_campanha_nome", "desconto_campanha_validade", "desconto_prevenda_pct", "desconto_campanha_pct", "gestora_nome", "loteadora_sigla"}


async def migrar_regras_v2():
    async for l in db.loteamentos.find({"regras.regras_versao": {"$ne": 2}, "motor": {"$in": ["botanico", "reserva_vale", "unique", "padrao"]}}, {"_id": 0}):
        cur = dict(l.get("regras") or {})
        nova = dict(cur)
        for k in OBSOLETAS:
            if not (l["motor"] == "botanico" and k == "intermediacao_pct"):
                nova.pop(k, None)
        if l["motor"] == "unique":
            nova.pop("projecao_indice_pct", None)
        for k, v in DEFAULT_RULES[l["motor"]].items():
            if k not in MANTER or k not in nova:
                nova[k] = v
        for k, v in COMMON_RULES.items():
            nova.setdefault(k, v)
        nova["regras_versao"] = 2
        await db.loteamentos.update_one({"id": l["id"]}, {"$set": {"regras": nova}})
        hist = [{"id": new_id(), "loteamento_id": l["id"], "campo": k, "de": cur.get(k), "para": nova.get(k), "usuario_id": None,
                 "usuario": "Sistema (correção do motor de cálculo)", "em": iso()} for k in sorted(set(cur) | set(nova)) if cur.get(k) != nova.get(k)]
        if hist:
            await db.regras_historico.insert_many(hist)
        logger.info("Regras v2 aplicadas em %s", l["nome"])


async def migrar_permissoes_interesse_flyer():
    """Só ACRESCENTA as 3 permissões novas nos perfis salvos (não remove nada)."""
    from core import NOVAS_INTERESSE_FLYER
    doc = await db.settings.find_one({"id": "permissions"}, {"_id": 0})
    if not doc or doc.get("interesse_flyer_v2"):
        return
    roles = doc.get("roles") or {}
    for p, rs in NOVAS_INTERESSE_FLYER.items():
        for r in rs:
            if r in roles:
                roles[r] = list(dict.fromkeys(roles[r] + [p]))
    await db.settings.update_one({"id": "permissions"}, {"$set": {"roles": roles, "interesse_flyer_v1": True, "interesse_flyer_v2": True}})


async def migrar_permissoes_sdr_escala_arquivos():
    """SDR: Escala geral (consulta) no menu e envio de arquivos nos produtos. Só ACRESCENTA nos perfis salvos, uma vez."""
    from core import SDR_ESCALA_ARQUIVOS
    doc = await db.settings.find_one({"id": "permissions"}, {"_id": 0})
    if not doc or doc.get("sdr_escala_arquivos_v1"):
        return
    roles = doc.get("roles") or {}
    for r in ("SDR", "ADMIN", "GERENTE_ADM"):
        if r in roles:
            roles[r] = list(dict.fromkeys(roles[r] + SDR_ESCALA_ARQUIVOS))
    await db.settings.update_one({"id": "permissions"}, {"$set": {"roles": roles, "sdr_escala_arquivos_v1": True}})


async def migrar_sdr_arquivos_individuais():
    """SDR com acesso individual (permissões próprias ou perfil de acesso clonado) não recebia a migração do perfil SDR:
    acrescenta Escala geral e arquivos dos produtos também nesses casos, uma vez."""
    from core import SDR_ESCALA_ARQUIVOS
    MARCA = "mig_sdr_escala_arquivos_ind_v1"
    if await db.settings.find_one({"id": MARCA}):
        return
    doc = await db.settings.find_one({"id": "permissions"}, {"_id": 0, "perfis": 1}) or {}
    perfis, mudou_perfis = doc.get("perfis") or [], False
    async for u in db.users.find({"role": "SDR"}, {"_id": 0, "id": 1, "permissoes_proprias": 1, "perfil_acesso_id": 1}):
        if isinstance(u.get("permissoes_proprias"), list):
            await db.users.update_one({"id": u["id"]}, {"$set": {"permissoes_proprias": list(dict.fromkeys(u["permissoes_proprias"] + SDR_ESCALA_ARQUIVOS))}})
        for pf in perfis:
            if u.get("perfil_acesso_id") and pf.get("id") == u["perfil_acesso_id"]:
                novo = list(dict.fromkeys(list(pf.get("permissions") or []) + SDR_ESCALA_ARQUIVOS))
                if novo != pf.get("permissions"):
                    pf["permissions"], mudou_perfis = novo, True
    if mudou_perfis:
        await db.settings.update_one({"id": "permissions"}, {"$set": {"perfis": perfis}})
    await db.settings.insert_one({"id": MARCA, "feito_em": iso()})


async def migrar_autorizar_simulacao():
    """Função nova "orcamento.autorizar": quem já não tinha limite (gerente e administrador) continua sem pedir, em todas as imobiliárias,
    inclusive gerente com acesso personalizado. Só ACRESCENTA, uma vez."""
    await _funcao_de_gerente("orcamento.autorizar", "autorizar_simulacao")


async def migrar_autorizar_roleta():
    """Função nova "roleta.autorizar" (pedido do corretor para entrar na roleta): mesma regra."""
    await _funcao_de_gerente("roleta.autorizar", "autorizar_roleta")


async def _funcao_de_gerente(P, nome):
    raw, v1 = db.bruto, f"{nome}_v1"
    async for doc in raw.settings.find({"id": "permissions", v1: {"$ne": True}}):
        roles = doc.get("roles") or {}
        for r in ("GERENTE", "GERENTE_ADM", "ADMIN"):
            if r in roles and P not in roles[r]:
                roles[r].append(P)
        await raw.settings.update_one({"_id": doc["_id"]}, {"$set": {"roles": roles, v1: True}})
    MARCA = f"mig_{nome}_ind_v1"
    if not await db.settings.find_one({"id": MARCA}):
        await raw.users.update_many({"role": "GERENTE", "$or": [{"permissoes_proprias": {"$type": "array"}}, {"perfil_acesso_id": {"$nin": [None, ""]}}]}, {"$addToSet": {"permissoes_extras": P}})
        await db.settings.insert_one({"id": MARCA, "feito_em": iso()})


async def migrar_permissoes_leads():
    from core import ALL
    doc = await db.settings.find_one({"id": "permissions"}, {"_id": 0})
    if not doc or doc.get("leads_cadastrar_v1"):
        return
    roles = doc.get("roles") or {}
    roles["CORRETOR"] = list(dict.fromkeys((roles.get("CORRETOR") or []) + ["leads.cadastrar"]))
    roles["ADMIN"] = ALL
    roles["GERENTE_ADM"] = ALL
    await db.settings.update_one({"id": "permissions"}, {"$set": {"roles": roles, "leads_cadastrar_v1": True}})


async def migrar_permissoes_v3():
    from core import ALL
    doc = await db.settings.find_one({"id": "permissions"}, {"_id": 0})
    if not doc or doc.get("versoes_v1"):
        return
    roles = doc.get("roles") or {}
    roles["ADMIN"] = ALL
    roles["GERENTE_ADM"] = ALL
    roles["GERENTE"] = list(dict.fromkeys((roles.get("GERENTE") or []) + ["usuarios.aprovar"]))
    await db.settings.update_one({"id": "permissions"}, {"$set": {"roles": roles, "versoes_v1": True}})


async def migrar_permissoes_etapa2():
    from core import FIN_PERMS, DEFAULT_ROLE_PERMS, ALL
    doc = await db.settings.find_one({"id": "permissions"}, {"_id": 0})
    await db.loteamentos.update_one({"motor": "botanico", "regras_comissao": {"$exists": False}}, {"$set": {"regras_comissao": {
        "corretor": {"tipo": "pct", "valor": 2.5, "base": "desconto"}, "gerente": {"tipo": "pct", "valor": 0.5, "base": "desconto"},
        "supervisor": {"tipo": "pct", "valor": 0, "base": "desconto"}, "diretor": {"tipo": "pct", "valor": 0, "base": "desconto"}, "captador": {"tipo": "pct", "valor": 0, "base": "desconto"}}}})
    if not doc or doc.get("etapa2_v1"):
        return
    roles = doc.get("roles") or {}
    novas = {**FIN_PERMS, "ADMIN": ALL}
    for r, ps in novas.items():
        roles[r] = list(dict.fromkeys((roles.get(r) or []) + ps))
    roles.setdefault("DIRETOR", DEFAULT_ROLE_PERMS["DIRETOR"])
    roles["GERENTE_ADM"] = ALL
    await db.settings.update_one({"id": "permissions"}, {"$set": {"roles": roles, "etapa2_v1": True}})


async def migrar_rodada_aval():
    """Uma vez: nome de guerra (primeiro e último nome) dos usuários já cadastrados + permissões de Avaliações/Fileiras."""
    from core import nome_guerra
    if not await db.settings.find_one({"id": "nome_guerra_v1"}):
        async for u in db.users.find({"nome_guerra": {"$exists": False}}, {"_id": 0, "id": 1, "name": 1}):
            await db.users.update_one({"id": u["id"]}, {"$set": {"nome_guerra": await nome_guerra(None, u.get("name"))}})
        await db.settings.update_one({"id": "nome_guerra_v1"}, {"$set": {"em": iso()}}, upsert=True)
    doc = await db.settings.find_one({"id": "permissions"}, {"_id": 0})
    if doc and not doc.get("aval_v1"):
        roles = doc.get("roles") or {}
        add = {"CORRETOR": ["avaliacoes.ver"], "SUPERVISOR": ["avaliacoes.ver", "avaliacoes.equipe"], "GERENTE": ["avaliacoes.ver", "avaliacoes.equipe", "avaliacoes.config", "crm.fileiras"],
               "GERENTE_ADM": ["avaliacoes.ver", "avaliacoes.equipe", "avaliacoes.config", "crm.fileiras"], "DIRETOR": ["avaliacoes.ver", "avaliacoes.equipe"],
               "ADMIN": ["avaliacoes.ver", "avaliacoes.equipe", "avaliacoes.config", "crm.fileiras"]}
        for r, ps in add.items():
            if r in roles:
                roles[r] = list(dict.fromkeys(roles[r] + ps))
        await db.settings.update_one({"id": "permissions"}, {"$set": {"roles": roles, "aval_v1": True}})
    doc = await db.settings.find_one({"id": "permissions"}, {"_id": 0})
    if doc and not doc.get("import_termo_v1"):
        roles = doc.get("roles") or {}
        eq = ["leads.importar", "leads.importar_equipe", "leads.termometro"]
        add = {"CORRETOR": ["leads.importar", "leads.termometro"], "SUPERVISOR": eq, "DIRETOR": eq, "GERENTE": eq + ["importacao.config"],
               "GERENTE_ADM": eq + ["importacao.config"], "ADMIN": eq + ["importacao.config"]}
        for r, ps in add.items():
            if r in roles:
                roles[r] = list(dict.fromkeys(roles[r] + ps))
        await db.settings.update_one({"id": "permissions"}, {"$set": {"roles": roles, "import_termo_v1": True}})
    doc = await db.settings.find_one({"id": "permissions"}, {"_id": 0})
    if doc and not doc.get("chaves_v1"):
        roles = doc.get("roles") or {}
        add = {"CORRETOR": ["chaves.retirar"], "SDR": ["chaves.retirar", "chaves.controle"], "GERENTE": ["chaves.retirar", "chaves.controle", "chaves.config"],
               "GERENTE_ADM": ["chaves.retirar", "chaves.controle", "chaves.config"], "ADMIN": ["chaves.retirar", "chaves.controle", "chaves.config"]}
        for r, ps in add.items():
            if r in roles:
                roles[r] = list(dict.fromkeys(roles[r] + ps))
        await db.settings.update_one({"id": "permissions"}, {"$set": {"roles": roles, "chaves_v1": True}})
    doc = await db.settings.find_one({"id": "permissions"}, {"_id": 0})
    if doc and not doc.get("materiais_v1"):
        roles = doc.get("roles") or {}
        tudo = ["materiais.retirar", "materiais.controle"]
        add = {"CORRETOR": ["materiais.retirar"], "SDR": tudo, "CONTROLADOR_CHAVES": tudo, "GERENTE": tudo, "GERENTE_ADM": tudo, "ADMIN": tudo}
        for r, ps in add.items():
            if r in roles:
                roles[r] = list(dict.fromkeys(roles[r] + ps))
        await db.settings.update_one({"id": "permissions"}, {"$set": {"roles": roles, "materiais_v1": True}})
    doc = await db.settings.find_one({"id": "permissions"}, {"_id": 0})
    if doc and not doc.get("fu_canais_v1"):
        roles = doc.get("roles") or {}
        add = {"GERENTE": ["followup.canais_config"], "GERENTE_ADM": ["followup.canais_config", "followup.equipe"], "ADMIN": ["followup.canais_config", "followup.equipe"],
               "DIRETOR": ["followup.equipe"], "SUPERVISOR": ["followup.equipe"]}
        for r, ps in add.items():
            if r in roles:
                roles[r] = list(dict.fromkeys(roles[r] + ps))
        await db.settings.update_one({"id": "permissions"}, {"$set": {"roles": roles, "fu_canais_v1": True}})
    doc = await db.settings.find_one({"id": "permissions"}, {"_id": 0})
    if doc and not doc.get("tel_import_v1"):
        roles = doc.get("roles") or {}
        for r in ("SUPERVISOR", "GERENTE", "GERENTE_ADM", "DIRETOR", "ADMIN"):
            if r in roles:
                roles[r] = list(dict.fromkeys(roles[r] + ["leads.corrigir_tel_equipe"]))
        await db.settings.update_one({"id": "permissions"}, {"$set": {"roles": roles, "tel_import_v1": True}})
    doc = await db.settings.find_one({"id": "permissions"}, {"_id": 0})
    if doc and not doc.get("roleta_escala_v1"):
        roles = doc.get("roles") or {}
        for r, ps in roles.items():
            if "roleta.gerenciar" in ps:
                ps.append("roleta.escala")
            if r in ("GERENTE", "GERENTE_ADM", "ADMIN"):
                ps.append("roleta.escala_config")
            roles[r] = list(dict.fromkeys(ps))
        await db.settings.update_one({"id": "permissions"}, {"$set": {"roles": roles, "roleta_escala_v1": True}})
    doc = await db.settings.find_one({"id": "permissions"}, {"_id": 0})
    if doc and not doc.get("whats_pref_v1"):
        roles = doc.get("roles") or {}
        for r in ("GERENTE", "GERENTE_ADM", "ADMIN"):
            if r in roles:
                roles[r] = list(dict.fromkeys(roles[r] + ["usuarios.whatsapp_pref"]))
        await db.settings.update_one({"id": "permissions"}, {"$set": {"roles": roles, "whats_pref_v1": True}})
    doc = await db.settings.find_one({"id": "permissions"}, {"_id": 0})
    if doc and not doc.get("escala_avisos_v1"):
        roles = doc.get("roles") or {}
        for r in ("SDR", "SUPERVISOR", "GERENTE", "GERENTE_ADM", "DIRETOR", "ADMIN"):
            if r in roles:
                roles[r] = list(dict.fromkeys(roles[r] + ["roleta.quem_recebe"] + (["escala.avisos"] if r in ("GERENTE", "GERENTE_ADM", "ADMIN") else [])))
        await db.settings.update_one({"id": "permissions"}, {"$set": {"roles": roles, "escala_avisos_v1": True}})
    doc = await db.settings.find_one({"id": "permissions"}, {"_id": 0})
    if doc and not doc.get("colunas_apagar_v1"):
        roles = doc.get("roles") or {}
        for r in ("GERENTE_ADM", "DIRETOR", "ADMIN"):
            if r in roles:
                roles[r] = list(dict.fromkeys(roles[r] + ["crm.colunas_apagar"]))
        await db.settings.update_one({"id": "permissions"}, {"$set": {"roles": roles, "colunas_apagar_v1": True}})
        doc = await db.settings.find_one({"id": "permissions"}, {"_id": 0})
    if doc and not doc.get("versoes_so_admin_v1"):
        roles = {r: ([p for p in ps if p != "versoes.gerenciar"] if r != "ADMIN" else ps) for r, ps in (doc.get("roles") or {}).items()}
        await db.settings.update_one({"id": "permissions"}, {"$set": {"roles": roles, "versoes_so_admin_v1": True}})
        doc = await db.settings.find_one({"id": "permissions"}, {"_id": 0})
    if doc and not doc.get("regressao_v1"):  # testes de regressão: somente Administrador
        roles = {r: (list(dict.fromkeys(ps + ["regressao.rodar"])) if r == "ADMIN" else [p for p in ps if p != "regressao.rodar"]) for r, ps in (doc.get("roles") or {}).items()}
        await db.settings.update_one({"id": "permissions"}, {"$set": {"roles": roles, "regressao_v1": True}})
        doc = await db.settings.find_one({"id": "permissions"}, {"_id": 0})
    if doc and not doc.get("aval_tickets_v1"):  # tickets de avaliação: Gerente, Gerente Adm., Diretor e Administrador
        roles = {r: (list(dict.fromkeys(ps + ["avaliacoes.tickets"])) if r in ("ADMIN", "GERENTE", "GERENTE_ADM", "DIRETOR") else ps) for r, ps in (doc.get("roles") or {}).items()}
        await db.settings.update_one({"id": "permissions"}, {"$set": {"roles": roles, "aval_tickets_v1": True}})
        doc = await db.settings.find_one({"id": "permissions"}, {"_id": 0})
    if doc and not doc.get("dados_teste_v1"):  # dados de teste: somente Administrador
        roles = {r: (list(dict.fromkeys(ps + ["dados_teste.gerenciar"])) if r == "ADMIN" else [p for p in ps if p != "dados_teste.gerenciar"]) for r, ps in (doc.get("roles") or {}).items()}
        await db.settings.update_one({"id": "permissions"}, {"$set": {"roles": roles, "dados_teste_v1": True}})


async def migrar_permissoes_fu_crm():
    """Rodada follow-up padrão / transferir lead / coluna TODOS / excluir produto: novas permissões nos perfis salvos."""
    doc = await db.settings.find_one({"id": "permissions"}, {"_id": 0})
    if not doc or doc.get("fu_crm_v1"):
        return
    roles = doc.get("roles") or {}
    sup = ["followup.equipe", "leads.transferir", "crm.todos"]
    add = {"ADMIN": sup + ["followup.config", "produtos.excluir", "produtos.excluir_vinculados"], "GERENTE_ADM": sup + ["followup.config", "produtos.excluir", "produtos.excluir_vinculados"],
           "GERENTE": sup + ["followup.config", "produtos.excluir"], "DIRETOR": sup, "SUPERVISOR": sup, "SDR": ["crm.todos"]}
    for r, ps in add.items():
        if r in roles:
            roles[r] = list(dict.fromkeys(roles[r] + ps))
    await db.settings.update_one({"id": "permissions"}, {"$set": {"roles": roles, "fu_crm_v1": True}})


async def migrar_permissoes_7itens():
    """Novas permissões da rodada '7 itens' nos perfis salvos (mesmas regras dos perfis padrão)."""
    doc = await db.settings.find_one({"id": "permissions"}, {"_id": 0})
    if not doc or doc.get("sete_itens_v1"):
        return
    roles = doc.get("roles") or {}
    add = {"ADMIN": ["leads.excluir", "leads.transferencia_decidir", "roleta.forma"], "GERENTE": ["leads.transferencia_decidir", "roleta.forma"],
           "GERENTE_ADM": ["leads.transferencia_decidir", "roleta.forma"], "DIRETOR": ["leads.transferencia_decidir", "roleta.forma"], "SDR": ["roleta.forma"]}
    for r, ps in add.items():
        if r in roles:
            roles[r] = list(dict.fromkeys(roles[r] + ps))
    await db.settings.update_one({"id": "permissions"}, {"$set": {"roles": roles, "sete_itens_v1": True}})


async def migrar_permissoes_pwa():
    """Migração para PWA: instalar, notificação de teste e alerta de avaliação não enviada para TODOS; aviso de corretor sem notificações para gestão; versões só Administrador."""
    from core import PWA_TODOS, PWA_GESTAO
    doc = await db.settings.find_one({"id": "permissions"}, {"_id": 0})
    if not doc or doc.get("pwa_v1"):
        return
    roles = doc.get("roles") or {}
    for r, ps in roles.items():
        roles[r] = [p for p in dict.fromkeys(ps + PWA_TODOS + (["equipe.aviso_sem_push"] if r in PWA_GESTAO else [])) if p != "versoes.gerenciar" or r == "ADMIN"]
    await db.settings.update_one({"id": "permissions"}, {"$set": {"roles": roles, "pwa_v1": True}})


async def migrar_permissoes_captacao():
    """Captação Etapa 1: Triagem SDR, mapeamento de origem e Integrações da captação nos perfis salvos."""
    from core import CAPT_PERMS
    doc = await db.settings.find_one({"id": "permissions"}, {"_id": 0})
    if not doc or doc.get("captacao_v2"):
        return
    roles = doc.get("roles") or {}
    for r, ps in CAPT_PERMS.items():
        if r in roles:  # já migrado na v1: só acrescenta o que é novo (links de contato)
            roles[r] = list(dict.fromkeys(roles[r] + ([p for p in ps if p == "captacao.links"] if doc.get("captacao_v1") else ps)))
    await db.settings.update_one({"id": "permissions"}, {"$set": {"roles": roles, "captacao_v1": True, "captacao_v2": True}})

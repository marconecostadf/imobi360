"""Multi-imobiliária: separação dos dados no servidor.

O `db` do sistema é envolvido por TenantDB: com uma imobiliária ativa no contexto (usuário logado ou job da
imobiliária), toda leitura/alteração/contagem/agregação nas coleções de dados recebe o filtro imobiliaria_id e todo
registro novo é gravado com ele. Sem contexto (páginas públicas por token, rotinas globais), lê sem filtro e grava
na LUH, que é a imobiliária original.
"""
import contextvars

LUH = "luh"
_atual = contextvars.ContextVar("imobiliaria_id", default=None)
publico = contextvars.ContextVar("pedido_publico", default=False)
origem = contextvars.ContextVar("pedido_publico_origem", default=None)  # devolve ao front a imobiliária da página pública
ROTAS_MARCA = ("/api/public/identidade", "/api/public/logo", "/api/public/icone", "/api/public/contato", "/api/public/link", "/api/public/convite", "/api/public/og.png", "/api/public/manifest.webmanifest")

GLOBAIS = {"imobiliarias", "counters", "login_attempts", "sessions", "password_tokens", "webauthn_challenges", "webauthn_credentials",
           "push_subs", "expo_push_tokens", "push_relay_devices", "push_fila", "notifications", "app_versoes", "builds_web", "app_downloads",
           "versao_eventos", "sessoes_hist", "orc_links", "status_checks"}
SETTINGS_GLOBAIS = {"build_web", "pasta_apk"}
# Dados de TESTE (campo teste=True): fora de listas, relatórios, métricas e painéis reais.
modo_teste = contextvars.ContextVar("modo_teste", default=False)  # sessão de teste: o que for gravado nasce com teste=True
ver_teste = contextvars.ContextVar("ver_teste", default=False)    # leituras incluem os registros TESTE
SEM_TESTE = {"settings", "audit", "dados_teste_log", "regressao_execucoes"}


def atual():
    return _atual.get()


def definir(tid):
    return _atual.set(tid)


class TenantCollection:
    def __init__(self, col):
        self._c = col

    def __getattr__(self, k):
        return getattr(self._c, k)

    def _t(self, filtro):
        t = _atual.get()
        if self._c.name == "settings":
            if isinstance(filtro, dict) and filtro.get("id") in SETTINGS_GLOBAIS:
                return None
            return t or LUH  # páginas públicas/rotinas sem imobiliária usam a configuração da LUH (nunca misturam)
        return t

    def _f(self, filtro):
        t = self._t(filtro)
        filtro = dict(filtro or {})
        if t and "imobiliaria_id" not in filtro:
            filtro["imobiliaria_id"] = t
        return filtro

    def _ft(self, filtro):
        """Listas/contagens/agregações/alterações em massa: sem os registros TESTE (salvo sessão de teste)."""
        f = self._f(filtro)
        if not ver_teste.get() and self._c.name not in SEM_TESTE and "teste" not in f:
            f["teste"] = {"$ne": True}
        return f

    def _doc(self, d):
        if isinstance(d, dict) and "imobiliaria_id" not in d and not (self._c.name == "settings" and d.get("id") in SETTINGS_GLOBAIS):
            d["imobiliaria_id"] = _atual.get() or LUH
        if isinstance(d, dict) and modo_teste.get() and self._c.name not in SEM_TESTE and "teste" not in d:
            d["teste"] = True
        return d

    def find(self, filtro=None, *a, **k):
        return self._c.find(self._ft(filtro), *a, **k)

    def _f1(self, filtro):
        """Busca de UM registro: por id/e-mail/token acha também o TESTE (abrir o registro, login); por outros critérios (escolher roleta/local/config) ignora TESTE."""
        if isinstance(filtro, dict) and any(k in ("id", "email", "user_id") or "token" in k for k in filtro):
            return self._f(filtro)
        return self._ft(filtro)

    async def find_one(self, filtro=None, *a, **k):
        r = await self._c.find_one(self._f1(filtro), *a, **k)
        if r and publico.get() and not _atual.get() and self._c.name != "settings":
            tid = r.get("imobiliaria_id") or ((await self._c.find_one(self._f(filtro), {"_id": 0, "imobiliaria_id": 1})) or {}).get("imobiliaria_id")
            if tid:  # página pública por token: daqui em diante tudo fica na imobiliária do registro
                _atual.set(tid)
                if origem.get() is not None:
                    origem.get()["tid"] = tid
        return r

    async def find_one_and_update(self, filtro, *a, **k):
        return await self._c.find_one_and_update(self._f1(filtro), *a, **k)

    async def find_one_and_delete(self, filtro, *a, **k):
        return await self._c.find_one_and_delete(self._f(filtro), *a, **k)

    async def update_one(self, filtro, *a, **k):
        return await self._c.update_one(self._f(filtro), *a, **k)

    async def update_many(self, filtro, *a, **k):
        return await self._c.update_many(self._ft(filtro), *a, **k)

    async def replace_one(self, filtro, doc, *a, **k):
        return await self._c.replace_one(self._f(filtro), self._doc(dict(doc)), *a, **k)

    async def delete_one(self, filtro, *a, **k):
        return await self._c.delete_one(self._f(filtro), *a, **k)

    async def delete_many(self, filtro, *a, **k):
        return await self._c.delete_many(self._ft(filtro), *a, **k)

    async def count_documents(self, filtro=None, *a, **k):
        return await self._c.count_documents(self._ft(filtro), *a, **k)

    async def distinct(self, campo, filtro=None, *a, **k):
        return await self._c.distinct(campo, self._ft(filtro), *a, **k)

    async def insert_one(self, doc, *a, **k):
        return await self._c.insert_one(self._doc(doc), *a, **k)

    async def insert_many(self, docs, *a, **k):
        return await self._c.insert_many([self._doc(d) for d in docs], *a, **k)

    def aggregate(self, pipeline, *a, **k):
        m = self._ft(None)
        return self._c.aggregate(([{"$match": m}] if m else []) + list(pipeline), *a, **k)


class TenantDB:
    def __init__(self, db):
        self._db = db

    def __getattr__(self, k):
        if k.startswith("_"):
            raise AttributeError(k)
        return self[k]

    def __getitem__(self, k):
        col = self._db[k]
        return col if k in GLOBAIS else TenantCollection(col)

    async def list_collection_names(self, *a, **k):
        return await self._db.list_collection_names(*a, **k)

    @property
    def bruto(self):
        return self._db


async def migrar(db):
    """Idempotente: cria a LUH e só ACRESCENTA imobiliaria_id='luh' onde ainda não existe. Não altera mais nada."""
    import logging
    from datetime import datetime, timezone
    raw = db.bruto
    if not await raw.imobiliarias.find_one({"id": LUH}):
        c = await raw.settings.find_one({"id": "company", "imobiliaria_id": {"$in": [None, LUH]}}, {"_id": 0}) or {}
        await raw.imobiliarias.insert_one({"id": LUH, "nome": c.get("razao_social") or c.get("nome_fantasia") or "LUH IMÓVEIS", "cnpj": c.get("cnpj") or "",
                                           "status": "ativa", "origem": "migracao", "created_at": datetime.now(timezone.utc).isoformat()})
    feitos = {}
    for col in await raw.list_collection_names():
        if col in GLOBAIS or col.startswith("system."):
            continue
        q = {"imobiliaria_id": {"$exists": False}}
        if col == "settings":
            q["id"] = {"$nin": list(SETTINGS_GLOBAIS)}
        r = await raw[col].update_many(q, {"$set": {"imobiliaria_id": LUH}})
        if r.modified_count:
            feitos[col] = r.modified_count
        await raw[col].create_index("imobiliaria_id")
    logging.getLogger("central").info(f"multi-imobiliária: migração → {feitos or 'nada a fazer'}")
    return feitos


async def ativas(db):
    return [x["id"] async for x in db.bruto.imobiliarias.find({"status": "ativa"}, {"_id": 0, "id": 1})]


def iniciar_job(fn, tid):
    """Roda um job (loop) dentro do contexto de UMA imobiliária: dados e destinatários só dela."""
    import asyncio
    tok = _atual.set(tid)
    try:
        return asyncio.create_task(fn())
    finally:
        _atual.reset(tok)

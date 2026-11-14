# Primeiro acesso obrigatório + aprovação; Versões do App (Drive); Sobre; Identidade visual
import os, sys, io, uuid, requests, pytest
sys.path.insert(0, "/app/backend/tests")
from test_central_vendas import API, ADMIN, gen_cpf, login, H

S = {}


@pytest.fixture(scope="module", autouse=True)
def setup():
    S["h"] = H(login(**ADMIN).json()["token"])
    S["suf"] = uuid.uuid4().hex[:4]
    yield


def _novo(role="CORRETOR", sup=None):
    u = {"name": f"TEST_V3 {role} {uuid.uuid4().hex[:4]}", "cpf": gen_cpf(), "phone": "61988887777", "email": f"test_v3_{uuid.uuid4().hex[:6]}@x.com", "role": role, **({"superior_id": sup} if sup else {})}
    r = requests.post(f"{API}/users", json=u, headers=S["h"]).json()
    return u, r


def _cadastro(u):
    return {"name": u["name"], "cpf": u["cpf"], "birth_date": "1990-01-01", "phone": "61988887777", "creci": f"GO{uuid.uuid4().hex[:5]}", "email": u["email"],
            "endereco": {"cep": "72870000", "logradouro": "Rua 1", "numero": "10", "bairro": "Centro", "cidade": "Valparaíso de Goiás", "uf": "GO"},
            "produto": {"modo": "todos", "itens": []}, "perfil_atendimento": ["Todos"], "pix": {"tipo": "cpf", "chave": u["cpf"], "titular": u["name"], "titular_doc": u["cpf"]}, "aceite_termos": True}


def test_primeiro_acesso_completo_e_aprovacao_pelo_gerente():
    gu, gr = _novo("GERENTE")
    # gerente também passa pelo primeiro acesso → master aprova
    tk = login(gu["email"], gr["temp_password"]).json()["token"]
    assert requests.post(f"{API}/auth/change-password", json={"current_password": gr["temp_password"], "new_password": "Teste@1234"}, headers=H(tk)).status_code == 200
    hg = H(login(gu["email"], "Teste@1234").json()["token"])
    assert requests.get(f"{API}/auth/me", headers=hg).json()["cadastro_status"] == "completar"
    assert requests.get(f"{API}/orcamentos", headers=hg).status_code == 403
    assert requests.post(f"{API}/me/completar-cadastro", json=_cadastro(gu), headers=hg).status_code == 200
    assert requests.post(f"{API}/users/{gr['id']}/aprovar", json={"role": "GERENTE"}, headers=S["h"]).status_code == 200
    hg = H(login(gu["email"], "Teste@1234").json()["token"])
    assert requests.get(f"{API}/auth/me", headers=hg).json()["cadastro_status"] is None
    S["ger"] = gr["id"]

    cu, cr = _novo("CORRETOR", gr["id"])
    tk = login(cu["email"], cr["temp_password"]).json()["token"]
    me = requests.get(f"{API}/auth/me", headers=H(tk)).json()
    assert me["cadastro_status"] == "senha"
    assert requests.get(f"{API}/orcamentos", headers=H(tk)).status_code == 403
    requests.post(f"{API}/auth/change-password", json={"current_password": cr["temp_password"], "new_password": "Teste@1234"}, headers=H(tk))
    hc = H(login(cu["email"], "Teste@1234").json()["token"])
    assert requests.get(f"{API}/auth/me", headers=hc).json()["cadastro_status"] == "completar"
    bad = _cadastro(cu); bad["aceite_termos"] = False
    assert requests.post(f"{API}/me/completar-cadastro", json=bad, headers=hc).status_code == 400
    bad = _cadastro(cu); bad["pix"]["titular_doc"] = gen_cpf()
    assert requests.post(f"{API}/me/completar-cadastro", json=bad, headers=hc).status_code == 400
    assert requests.post(f"{API}/me/completar-cadastro", json=_cadastro(cu), headers=hc).status_code == 200
    assert requests.get(f"{API}/auth/me", headers=hc).json()["cadastro_status"] == "analise"
    assert requests.get(f"{API}/propostas", headers=hc).status_code == 403
    ap = requests.get(f"{API}/usuarios/aprovacoes", headers=hg).json()
    assert any(p["id"] == cr["id"] for p in ap["pendentes"])
    assert requests.post(f"{API}/users/{cr['id']}/devolver", json={"motivo": "Corrija o CRECI"}, headers=hg).status_code == 200
    me = requests.get(f"{API}/auth/me", headers=hc).json()
    assert me["cadastro_status"] == "completar" and me["devolvido_motivo"] == "Corrija o CRECI"
    assert requests.post(f"{API}/me/completar-cadastro", json=_cadastro(cu), headers=hc).status_code == 200
    assert requests.post(f"{API}/users/{cr['id']}/aprovar", json={"role": "GERENTE", "superior_id": None}, headers=hg).status_code == 403
    assert requests.post(f"{API}/users/{cr['id']}/aprovar", json={"role": "CORRETOR", "superior_id": gr["id"]}, headers=hg).status_code == 200
    assert requests.get(f"{API}/auth/me", headers=hc).json()["cadastro_status"] is None
    assert requests.get(f"{API}/orcamentos", headers=hc).status_code == 200
    n = requests.get(f"{API}/notifications", headers=hc).json()
    assert any("aprovado" in (x.get("title") or "").lower() for x in (n if isinstance(n, list) else n.get("items", [])))


def test_admin_principal_nao_passa():
    assert requests.get(f"{API}/auth/me", headers=S["h"]).json()["cadastro_status"] is None


def test_versao_drive_link_e_publicacao_bloqueada():
    r = requests.post(f"{API}/app-versoes", json={"numero": "9.9.9", "link": "https://example.com/x", "perfis": ["CORRETOR"]}, headers=S["h"])
    assert r.status_code == 400
    r = requests.post(f"{API}/app-versoes", json={"numero": "9.9.9", "notas": "teste", "link": "https://drive.google.com/file/d/1AbCdEfGhIjKlMnOpQrStUvWxYz012345/view?usp=sharing", "perfis": ["CORRETOR"]}, headers=S["h"])
    assert r.status_code == 200, r.text
    assert r.json()["link_download"] == "https://drive.usercontent.google.com/download?id=1AbCdEfGhIjKlMnOpQrStUvWxYz012345&export=download&confirm=t"
    vid = r.json()["id"]
    S["vid"] = vid
    t = requests.post(f"{API}/app-versoes/{vid}/testar-link", headers=S["h"]).json()
    assert t["status"] in ("nao_encontrado", "nao_compartilhado")
    assert requests.post(f"{API}/app-versoes/{vid}/publicar", headers=S["h"]).status_code == 400
    r = requests.put(f"{API}/app-versoes/{vid}", json={"numero": "9.9.9", "link": "https://drive.google.com/open?id=1ZzYyXxWwVvUuTtSsRrQqPp", "perfis": ["CORRETOR"]}, headers=S["h"])
    assert "id=1ZzYyXxWwVvUuTtSsRrQqPp&" in r.json()["link_download"]


def test_versao_publicada_aviso_so_corretores_e_sobre():
    import pymongo
    from dotenv import load_dotenv
    load_dotenv("/app/backend/.env")
    db = pymongo.MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
    db.app_versoes.update_one({"id": S["vid"]}, {"$set": {"teste": {"status": "ativo", "label": "Link ativo", "em": "2026-01-01"}}})
    assert requests.post(f"{API}/app-versoes/{S['vid']}/publicar", headers=S["h"]).status_code == 200
    v = next(x for x in requests.get(f"{API}/app-versoes", headers=S["h"]).json() if x["id"] == S["vid"])
    assert v["status"] == "publicada" and v["publicada_em"]
    a = requests.post(f"{API}/app-versoes/{S['vid']}/avisar", json={}, headers=S["h"]).json()
    roles = {u["role"] for u in db.users.find({"active": True, "pending": {"$ne": True}, "role": "CORRETOR"})}
    assert a["avisados"] == db.users.count_documents({"active": True, "pending": {"$ne": True}, "role": "CORRETOR"}) and roles <= {"CORRETOR"}
    s = requests.get(f"{API}/sobre", params={"plataforma": "android", "versao": "9.9.8"}, headers=S["h"]).json()
    assert s["versao"]["nova"] is None  # admin não está liberado nessa versão
    p = requests.get(f"{API}/app-versoes/painel", headers=S["h"]).json()
    assert p["atual"]["numero"] == "9.9.9" and p["por_versao"][0]["liberados"] >= 1
    assert requests.post(f"{API}/app/versao/{S['vid']}/download", headers=S["h"]).json()["link"].startswith("https://drive.usercontent.google.com/")


def test_identidade_upload_e_restaurar():
    from PIL import Image
    b = io.BytesIO(); Image.new("RGBA", (300, 120), (10, 80, 40, 255)).save(b, "PNG")
    antes = requests.get(f"{API}/public/identidade").json()
    r = requests.post(f"{API}/settings/identidade/principal", files={"file": ("l.png", b.getvalue(), "image/png")}, data={"recortar": "true"}, headers=S["h"])
    assert r.status_code == 200, r.text
    d = requests.get(f"{API}/public/identidade").json()
    assert d["logo_id"] == r.json()["file_id"] and d["icone_id"]
    assert requests.post(f"{API}/settings/identidade/principal", files={"file": ("x.pdf", b"%PDF", "application/pdf")}, headers=S["h"]).status_code == 400
    assert requests.post(f"{API}/settings/identidade-restaurar", json={"tipo": "principal"}, headers=S["h"]).status_code == 200
    assert requests.get(f"{API}/public/identidade").json()["logo_id"] == antes["logo_id"]

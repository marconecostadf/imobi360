import os, json, re, sys
from pymongo import MongoClient
from dotenv import load_dotenv
load_dotenv('/app/backend/.env')
m = MongoClient(os.environ['MONGO_URL'])[os.environ['DB_NAME']]
DO = len(sys.argv) > 1 and sys.argv[1] == 'do'
people = list(m.people.find({'nome': {'$regex': '^TEST'}}, {'_id': 0, 'id': 1, 'nome': 1, 'created_at': 1}))
print('people', [(p['nome'], p['id']) for p in people])
pids = [p['id'] for p in people]
orcs = list(m.orcamentos.find({'$or': [{'cliente_id': {'$in': pids}}, {'cliente_nome': {'$regex': '^TEST'}}]}, {'_id': 0, 'id': 1, 'numero': 1, 'cliente_nome': 1}))
print('orcs', orcs)
oids = [o['id'] for o in orcs]
links = m.orc_links.count_documents({'orcamento_id': {'$in': oids}})
props = m.propostas.count_documents({'$or': [{'orcamento_id': {'$in': oids}}, {'cliente.nome': {'$regex': '^TEST'}}]})
print('links', links, 'propostas', props)
lk = '|'.join([re.escape(x) for x in pids + oids]) or 'NOPE'
nf = {'$or': [{'link': {'$regex': lk}}, {'message': {'$regex': 'TEST_|TEST CLIENTE|TEST_PROP'}}]}
act = {'$or': [{'link': {'$regex': lk}}, {'message': {'$regex': 'TEST_|TEST CLIENTE|TEST_PROP'}}]}
print('notifs', m.notifications.count_documents(nf), 'acts', m.activities.count_documents(act), 'push', m.push_fila.count_documents({'$or': [{'link': {'$regex': lk}}, {'message': {'$regex': 'TEST_|TEST CLIENTE|TEST_PROP'}}]}))
au = {'$or': [{'entity_id': {'$in': pids + oids}}, {'target_id': {'$in': pids + oids}}]}
print('audit_logs', m.audit_logs.count_documents(au), 'audit', m.audit.count_documents(au))
if DO:
    m.orc_links.delete_many({'orcamento_id': {'$in': oids}})
    m.orcamentos.delete_many({'id': {'$in': oids}})
    m.people.delete_many({'id': {'$in': pids}})
    for c in ('notifications', 'activities', 'push_fila'):
        m[c].delete_many(nf)
    m.audit_logs.delete_many(au); m.audit.delete_many(au)
    print('DELETED')
print('settings sessao_unica', m.settings.find_one({'id': 'sessao_unica'}, {'_id': 0}) or [s for s in m.settings.find({}, {'_id': 0, 'id': 1, 'sessao_unica': 1}) if 'sessao' in json.dumps(s, default=str)])

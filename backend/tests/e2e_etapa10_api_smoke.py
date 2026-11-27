import requests,os
B=open('/app/frontend/.env').read().split('REACT_APP_BACKEND_URL=')[1].split()[0].rstrip('/')+'/api'
s=requests.Session()
r=s.post(B+'/auth/login',json={'email':'admin@luhimoveis.com.br','password':'Admin@123','forcar':True});print('login',r.status_code)
H={'Authorization':'Bearer '+r.json()['token']}
r=s.get(B+'/painel-diretor',headers=H);print('painel',r.status_code);d=r.json();print([ (f['etapa'],f['n'],f['taxa']) for f in d['funil']],d['sem_contato'],d['followups_vencidos'],d['por_roleta'],d['por_plantao'],d['comparecimento'],d['avaliacoes'],d['escopo'],d['teste'],len(d['ranking']),d['efetividade_canal'])
r=s.get(B+'/painel-diretor/filtros',headers=H);print('filtros',r.status_code,{k:len(v) for k,v in r.json().items()}, r.json()['origens'])
r=s.get(B+'/painel-diretor/leads',params={'etapa':'recebido'},headers=H);print('leads',r.status_code,r.json())
for e in ['contato','sem_contato','followups_vencidos','roleta','plantao','xyz','corretor:-']:
  r=s.get(B+'/painel-diretor/leads',params={'etapa':e},headers=H);print(e,r.status_code,len(r.json()) if r.status_code==200 else r.text)
for fm in ['xlsx','pdf','csv']:
  r=s.get(B+'/painel-diretor/exportar',params={'formato':fm},headers=H);print(fm,r.status_code,r.headers.get('content-type'),r.headers.get('content-disposition'),r.content[:4])
r=s.get(B+'/painel-diretor',params={'so_teste':'true'},headers=H);print('so_teste admin',r.status_code,[f['n'] for f in r.json()['funil']] if r.ok else r.text)
r=s.get(B+'/painel-diretor');print('noauth',r.status_code)
for p in [{'ate':'abc'},{'de':'2026-11-01','ate':'2026-11-30'},{'de':'2099-01-01'},{'origem':'zzz'},{'gerente':'nonexist'},{'corretor':'nonexist'}]:
  r=s.get(B+'/painel-diretor',params=p,headers=H);print(p,r.status_code,[f['n'] for f in r.json()['funil']] if r.ok else r.text[:150])
r=s.get(B+'/painel-diretor/exportar',params={'formato':'xlsx','ate':'bad'},headers=H);print('export bad ate',r.status_code)

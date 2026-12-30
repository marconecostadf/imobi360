import { EscalaRoletaCfg } from "@/components/LigarEscala";
import { ChavesCfg } from "@/components/ChavesCfg";
import { ImportacaoCfg } from "@/components/Termometro";
import { comMarca, nomeMarca } from "@/components/Marca";
import { MensagensRodada2 } from "@/components/AcessosEquipe";
import OrigensCfg from "@/components/OrigensCfg";
import AniversariosCfg from "@/components/AniversariosCfg";
import { AjudaImpressao } from "@/components/Impressao";
import { IdentidadeVisual, SobreCfg } from "@/components/IdentidadeVisual";
import { useEffect, useState } from "react";
import { useLocation } from "react-router-dom";
import { toast } from "sonner";
import { api, errMsg, fileUrl } from "@/lib/api";
import { useAuth } from "@/context/Auth";
import { PageHead, Card, TextField } from "@/components/Kit";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import { Switch } from "@/components/ui/switch";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { FollowupPadraoCfg } from "@/components/RodadaCrm";
import { FuCanaisCfg } from "@/components/FuCanal";
import { AvalCfg, FileirasCfg, SessoesRegra, Hierarquia } from "@/components/RodadaAval";
import { ModelosDoc } from "@/components/ModelosDoc";
import { LogErrosEscala } from "@/components/escala/ErroEscala";
import { PhoneField } from "@/components/PhoneField";
import { ClonarPerfilBtn, LevarAcessoDialog } from "@/components/ClonarAcesso";
import { DivisaoCfg, RegionalCfg, SessaoUnicaCfg, SessoesAtivas, EnderecoFields, enderecoTexto, usePaises } from "@/components/Rodada11b";
import { norm as normBusca } from "@/lib/buscaSistema";
import { grupoPerm } from "@/lib/grupoPerm";
import { DiagnosticoDatas } from "@/components/DiagnosticoDatas";
import { InteressesCfg } from "@/components/FlyersMsgs";
import { OpcoesAvaliacaoCfg } from "@/components/AvalDetalhes";
import { SiteCfg } from "@/components/SiteAdmin";

function useSetting(key) {
  const [v, setV] = useState(null);
  const load = () => api.get(`/settings/${key}`).then((r) => setV(r.data));
  useEffect(() => { load(); }, []); // eslint-disable-line
  const save = async (body) => {
    try { await api.put(`/settings/${key}`, body || v); toast.success("Configuração salva"); load(); } catch (e) { toast.error(errMsg(e)); }
  };
  return [v, setV, save, load];
}

function Empresa() {
  const [c, setC, save0, load] = useSetting("company");
  const paises = usePaises();
  if (!c) return null;
  const save = () => save0({ ...c, endereco: c.endereco_obj ? enderecoTexto(c.endereco_obj) : c.endereco });
  const s = (k) => (val) => setC({ ...c, [k]: val });
  const logo = async (f) => {
    const fd = new FormData(); fd.append("file", f);
    try { await api.post("/settings/company/logo", fd); toast.success("Logotipo enviado — já sai nas simulações e propostas impressos"); load(); } catch (e) { toast.error(errMsg(e)); }
  };
  const remover = async () => { try { await api.delete("/settings/company/logo"); toast.success("Logotipo removido"); load(); } catch (e) { toast.error(errMsg(e)); } };
  return (
    <Card className="grid gap-4 sm:grid-cols-2">
      {[["razao_social", "Razão social"], ["nome_fantasia", "Nome fantasia"], ["cnpj", "CNPJ"], ["creci", "CRECI jurídico"], ["email", "E-mail"], ["site", "Site"], ["foro", "Foro"]].map(([k, l]) => (
        <TextField key={k} label={l} value={c[k]} onChange={s(k)} testid={`company-${k}-input`} />
      ))}
      <PhoneField label="Telefone" value={c.telefone} onChange={s("telefone")} testid="company-telefone-input" />
      <PhoneField label="WhatsApp" value={c.whatsapp} onChange={s("whatsapp")} testid="company-whatsapp-input" />
      <div className="sm:col-span-2"><p className="mb-2 text-sm font-semibold">Endereço completo da imobiliária</p>
        <EnderecoFields v={c.endereco_obj || { pais: "Brasil" }} set={(e) => setC({ ...c, endereco_obj: e })} paises={paises} testid="company-end" />
        {c.endereco && <p className="mt-1 text-xs text-muted-foreground" data-testid="company-endereco-atual">Em uso: {c.endereco}</p>}</div>
      <div className="sm:col-span-2"><Button onClick={() => save()} data-testid="company-save-btn-top">Salvar dados</Button></div>
      <IdentidadeVisual />
      <SobreCfg />
      <div className="hidden" data-testid="company-logo-card">
        <p className="font-semibold">{comMarca("Logotipo da LUH", nomeMarca())}</p>
        <p className="mb-3 text-xs text-muted-foreground">Sai no topo das simulações impressas (Imprimir/PDF e link do cliente) e dos documentos gerados da proposta (pré-contrato e registro de assinaturas). PNG, JPG ou WEBP, até 3 MB; fundo transparente fica melhor.</p>
        <div className="flex flex-wrap items-center gap-4">
          {c.logo_id ? <img src={fileUrl(c.logo_id)} alt={comMarca("Logotipo LUH", nomeMarca())} className="h-16 max-w-[220px] rounded border bg-white object-contain p-1" data-testid="company-logo-preview" /> : <span className="text-sm text-muted-foreground" data-testid="company-logo-vazio">Nenhum logotipo enviado</span>}
          <label className="cursor-pointer rounded-full border px-4 py-1.5 text-sm font-semibold text-primary hover:bg-primary/5" data-testid="company-logo-enviar">{c.logo_id ? "Trocar logotipo" : "Enviar logotipo"}<input type="file" accept="image/png,image/jpeg,image/webp" className="hidden" onChange={(e) => e.target.files[0] && logo(e.target.files[0])} data-testid="company-logo-input" /></label>
          {c.logo_id && <Button variant="ghost" size="sm" onClick={remover} data-testid="company-logo-remover">Remover</Button>}
        </div>
      </div>
      <div className="sm:col-span-2"><Button onClick={() => save()} data-testid="company-save-btn">Salvar</Button></div>
    </Card>
  );
}

function Permissoes() {
  const { meta } = useAuth();
  const [p, setP, save, reload] = useSetting("permissions");
  const [users, setUsers] = useState([]);
  const [levar, setLevar] = useState(null);
  const [busca, setBusca] = useState("");
  const [filtro, setFiltro] = useState({ perfil: "", modo: "" });
  useEffect(() => { api.get("/users").then((r) => setUsers(r.data)).catch(() => {}); }, []);
  if (!p || !meta) return null;
  const perfis = p.perfis || [];
  const toggle = (role, perm) => {
    const cur = new Set(p.roles[role] || []);
    cur.has(perm) ? cur.delete(perm) : cur.add(perm);
    setP({ ...p, roles: { ...p.roles, [role]: [...cur] } });
  };
  const toggleP = (pid, perm) => setP({ ...p, perfis: perfis.map((x) => x.id !== pid ? x : { ...x, permissions: x.permissions.includes(perm) ? x.permissions.filter((y) => y !== perm) : [...x.permissions, perm] }) });
  const recarregar = () => (reload ? reload() : window.location.reload());
  const excluir = async (x) => { if (!window.confirm(`Excluir o perfil ${x.nome}?`)) return; try { await api.delete(`/perfis-acesso/${x.id}`); toast.success("Perfil excluído"); recarregar(); } catch (e) { toast.error(errMsg(e)); } };
  const roles = meta.roles;
  const t = normBusca(busca).trim();
  const tem = (k) => (filtro.perfil ? ((p.roles[filtro.perfil] || perfis.find((x) => x.id === filtro.perfil)?.permissions || []).includes(k)) : true);
  const linhas = Object.entries(meta.permissions).filter(([k, label]) => (!t || normBusca(`${label} ${k} ${grupoPerm(k)}`).includes(t))
    && (!filtro.perfil || !filtro.modo || (filtro.modo === "sim" ? tem(k) : !tem(k))));
  return (
    <Card className="overflow-x-auto p-0">
      <div className="flex flex-wrap items-end gap-2 p-4" data-testid="perm-busca-bar">
        <input className="h-9 w-64 rounded-md border px-3 text-sm" placeholder="Buscar função/permissão (ex.: roleta)" value={busca} onChange={(e) => setBusca(e.target.value)} data-testid="perm-busca" />
        <select className="h-9 rounded-md border px-2 text-sm" value={filtro.perfil} onChange={(e) => setFiltro({ ...filtro, perfil: e.target.value })} data-testid="perm-filtro-perfil">
          <option value="">Perfil…</option>{roles.map((r) => <option key={r} value={r}>{meta.role_label[r]}</option>)}{perfis.map((x) => <option key={x.id} value={x.id}>{x.nome}</option>)}</select>
        <select className="h-9 rounded-md border px-2 text-sm" value={filtro.modo} disabled={!filtro.perfil} onChange={(e) => setFiltro({ ...filtro, modo: e.target.value })} data-testid="perm-filtro-modo">
          <option value="">Todas</option><option value="sim">Mostrar somente as permitidas</option><option value="nao">Somente as não permitidas</option></select>
        <span className="text-xs text-muted-foreground" data-testid="perm-busca-qtd">{linhas.length} de {Object.keys(meta.permissions).length} funções</span>
      </div>
      <table className="w-full text-sm" data-testid="perm-matrix">
        <thead className="bg-secondary/60 text-xs uppercase text-muted-foreground">
          <tr><th className="px-4 py-3 text-left">Tela / ação</th>{roles.map((r) => <th key={r} className="px-3 py-3">{meta.role_label[r]}{!["ADMIN", "GERENTE_ADM"].includes(r) && <ClonarPerfilBtn origem={r} nome={meta.role_label[r]} onDone={recarregar} />}</th>)}
            {perfis.map((x) => <th key={x.id} className="bg-sky-50 px-3 py-3" data-testid={`perfil-custom-${x.id}`}>{x.nome}<ClonarPerfilBtn origem={x.id} nome={x.nome} onDone={recarregar} />
              <div className="mt-1 flex justify-center gap-1 normal-case"><button className="text-[10px] text-primary underline" onClick={() => setLevar({ id: x.id, nome: x.nome })} data-testid={`perfil-levar-${x.id}`}>levar p/ usuário →</button><button className="text-[10px] text-red-600 underline" onClick={() => excluir(x)} data-testid={`perfil-excluir-${x.id}`}>excluir</button></div></th>)}</tr>
        </thead>
        <tbody>
          {!linhas.length && <tr><td className="px-4 py-3 text-sm text-muted-foreground" colSpan={99} data-testid="perm-busca-vazio">Nenhuma função encontrada</td></tr>}
          {linhas.map(([k, label]) => (
            <tr key={k} className="border-t" data-testid={`perm-linha-${k}`}>
              <td className="px-4 py-2.5">{label}<span className="ml-2 rounded bg-secondary px-1.5 text-[10px] font-semibold uppercase text-muted-foreground">{grupoPerm(k)}</span><span className="ml-2 font-mono text-[10px] text-muted-foreground">{k}</span></td>
              {roles.map((r) => (
                <td key={r} className="px-3 py-2.5 text-center">
                  <Checkbox checked={(p.roles[r] || []).includes(k)} disabled={r === "ADMIN"} onCheckedChange={() => toggle(r, k)} data-testid={`perm-${r}-${k}`} />
                </td>
              ))}
              {perfis.map((x) => <td key={x.id} className="bg-sky-50/40 px-3 py-2.5 text-center"><Checkbox checked={x.permissions.includes(k)} onCheckedChange={() => toggleP(x.id, k)} data-testid={`perm-${x.id}-${k}`} /></td>)}
            </tr>
          ))}
        </tbody>
      </table>
      <div className="p-4"><Button onClick={() => save()} data-testid="perm-save-btn">Salvar permissões</Button>
        <p className="mt-2 text-xs text-muted-foreground">O ícone de copiar ao lado de cada perfil leva os acessos dele para um perfil NOVO (o perfil de origem não muda). "levar p/ usuário" aplica o perfil novo aos usuários escolhidos.</p></div>
      <LevarAcessoDialog key={levar?.id || "x"} origem={levar} users={users} url={levar ? `/perfis-acesso/${levar.id}/levar` : ""} onClose={() => setLevar(null)} onDone={() => api.get("/users").then((r) => setUsers(r.data))} />
    </Card>
  );
}

function Geral() {
  const [g, setG, save] = useSetting("general");
  const [r, setR, saveR] = useSetting("regions");
  if (!g || !r) return null;
  return (
    <div className="grid gap-6 lg:grid-cols-2">
      <Card className="space-y-4">
        <h3 className="font-display font-semibold">Reservas e aprovações</h3>
        <TextField label="Limite geral de reservas simultâneas por corretor" type="number" value={g.limite_reservas_geral} onChange={(v) => setG({ ...g, limite_reservas_geral: Number(v) })} testid="general-limite-input" />
        <div className="flex items-center gap-2"><Switch checked={!!g.imovel_requer_aprovacao} onCheckedChange={(v) => setG({ ...g, imovel_requer_aprovacao: v })} data-testid="cfg-imovel-aprovacao" /><span className="text-sm">Exigir aprovação do gerente para publicar imóvel de terceiros</span></div>
        <div className="flex items-center gap-2"><Switch checked={!!g.exigir_reaprovacao_incompletos} onCheckedChange={(v) => setG({ ...g, exigir_reaprovacao_incompletos: v })} data-testid="general-reaprovacao" /><span className="text-sm">Usuários ativos que completarem o cadastro precisam de nova aprovação</span></div>
        <Button onClick={() => save()} data-testid="general-save-btn">Salvar</Button>
      </Card>
      <Card className="space-y-4">
        <h3 className="font-display font-semibold">Regiões de atuação</h3>
        <textarea className="min-h-40 w-full rounded-md border p-3 text-sm" value={r.items.join("\n")} onChange={(e) => setR({ ...r, items: e.target.value.split("\n") })} data-testid="regions-textarea" />
        <p className="text-xs text-muted-foreground">Uma região por linha.</p>
        <Button onClick={() => saveR({ items: r.items.map((x) => x.trim()).filter(Boolean) })} data-testid="regions-save-btn">Salvar regiões</Button>
      </Card>
      <SessaoCfg />
    </div>
  );
}

function SessaoCfg() {
  const [d, setD] = useState(null);
  useEffect(() => { api.get("/settings/sessao").then((r) => setD(r.data.dias)); }, []);
  if (d == null) return null;
  return (
    <Card className="space-y-4">
      <h3 className="font-display font-semibold">Sessão e acesso</h3>
      <TextField label="Prazo máximo do 'Manter conectado' (dias)" type="number" value={d} onChange={(v) => setD(v)} testid="sessao-dias-input" />
      <p className="text-xs text-muted-foreground">Depois desse prazo o usuário precisa entrar de novo com senha ou biometria. Sem "manter conectado", a sessão acaba ao fechar o navegador.</p>
      <Button onClick={async () => { try { await api.put("/settings/sessao", { dias: Number(d) }); toast.success("Prazo salvo"); } catch (e) { toast.error(errMsg(e)); } }} data-testid="sessao-save-btn">Salvar</Button>
    </Card>
  );
}

function IA() {
  const [a, setA, save] = useSetting("ai");
  if (!a) return null;
  return (
    <Card className="max-w-xl space-y-4">
      <p className="text-sm text-muted-foreground">As funções de IA (leitura de documentos, boletos e tabelas) usam o Claude (Anthropic). {a.usando_chave_universal ? <b className="text-emerald-700">Usando a chave universal Emergent.</b> : <b>Usando a chave própria da Anthropic.</b>}</p>
      <TextField label="Chave da API Anthropic (opcional)" value={a.anthropic_key} onChange={(v) => setA({ ...a, anthropic_key: v })} placeholder="sk-ant-…" testid="ai-key-input" />
      <TextField label="Modelo" value={a.model} onChange={(v) => setA({ ...a, model: v })} testid="ai-model-input" />
      <div className="flex gap-2">
        <Button onClick={() => save()} data-testid="ai-save-btn">Salvar</Button>
        {!a.usando_chave_universal && <Button variant="outline" onClick={() => save({ ...a, anthropic_key: "" })}>Voltar à chave universal</Button>}
      </div>
    </Card>
  );
}

function Estrutura() {
  const { meta } = useAuth();
  const [e, setE] = useState(null);
  const [prods, setProds] = useState([]);
  const [afet, setAfet] = useState(null);
  useEffect(() => { api.get("/config/estrutura").then((r) => setE(r.data)); api.get("/produtos").then((r) => setProds(r.data)); }, []);
  if (!e) return null;
  const s = (k) => (v) => setE({ ...e, [k]: v });
  const com = (pid, nivel, v) => setE({ ...e, comissoes_nivel: { ...e.comissoes_nivel, [pid]: { ...(e.comissoes_nivel[pid] || {}), [nivel]: v === "" ? "" : Number(v) } } });
  const niveis = [["corretor", "Corretor", true], ["supervisor", "Supervisor", e.usa_supervisor], ["gerente", "Gerente", e.usa_gerente], ["imobiliaria", "Imobiliária", true]];
  const save = async () => {
    try { await api.put("/config/estrutura", e); setAfet(null); toast.success("Estrutura salva — recarregue a página para atualizar os menus"); }
    catch (err) { const d = err.response?.data?.detail; if (err.response?.status === 409 && d?.usuarios) setAfet(d.usuarios); else toast.error(errMsg(err)); }
  };
  return (
    <div className="space-y-6" data-testid="estrutura-config">
      <Hierarquia roles={e.hierarquia} label={meta?.role_label} />
      <Card className="space-y-4">
        <h3 className="font-display font-semibold">Níveis usados pela imobiliária</h3>
        <p className="text-sm font-semibold">Gerente Administrativo / Administrador — sempre ativo, acima do Gerente</p>
        {[["usa_diretor", "Diretor (acima do gerente)"], ["usa_gerente", "Gerente"], ["usa_supervisor", "Supervisor"], ["usa_sdr", "SDR"]].map(([k, l]) => (
          <div key={k} className="flex items-center gap-2"><Switch checked={!!e[k]} onCheckedChange={s(k)} data-testid={`estrutura-${k}`} /><span className="text-sm">{l} {e[k] ? "usa" : "não usa"}</span></div>
        ))}
        <p className="text-xs text-muted-foreground">Corretor sempre ativo. Aprovações e notificações sobem para o próximo nível existente; sem SDR, roleta e solicitações de simulação ficam com o nível superior.</p>
        <TextField label="Validade da senha provisória (horas)" type="number" value={e.senha_provisoria_h} onChange={(v) => s("senha_provisoria_h")(Number(v))} testid="estrutura-senha-h" />
      </Card>
      <Card className="overflow-x-auto p-0">
        <div className="p-4"><h3 className="font-display font-semibold">Comissões por nível e produto (%)</h3>
          <div className="mt-2 flex items-center gap-2"><Switch checked={!!e.nivel_off_volta_imobiliaria} onCheckedChange={s("nivel_off_volta_imobiliaria")} data-testid="estrutura-volta-imobiliaria" /><span className="text-sm">Parte de nível desativado volta para a imobiliária</span></div></div>
        <table className="w-full text-sm"><thead className="bg-secondary/60 text-xs uppercase text-muted-foreground"><tr><th className="px-4 py-2 text-left">Produto</th>{niveis.filter((n) => n[2]).map(([k, l]) => <th key={k} className="px-3 py-2">{l}</th>)}</tr></thead>
          <tbody>{prods.map((p) => (
            <tr key={p.id} className="border-t"><td className="px-4 py-2">{p.nome}</td>
              {niveis.filter((n) => n[2]).map(([k]) => <td key={k} className="px-3 py-2"><input type="number" step="0.01" className="h-8 w-20 rounded border px-2" value={e.comissoes_nivel[p.id]?.[k] ?? ""} onChange={(ev) => com(p.id, k, ev.target.value)} data-testid={`comissao-${p.id}-${k}`} /></td>)}</tr>
          ))}</tbody></table>
      </Card>
      {afet && <Card className="border-amber-400 bg-amber-50" data-testid="estrutura-afetados"><p className="mb-2 font-semibold">Reatribua estes vínculos em Usuários antes de salvar:</p>
        {afet.map((u) => <p key={u.id} className="text-sm">{u.name} ({meta?.role_label?.[u.role]}) — {u.motivo}</p>)}</Card>}
      <Button onClick={save} data-testid="estrutura-save-btn">Salvar estrutura</Button>
    </div>
  );
}

function Mensagens() {
  const [m, setM] = useState(null);
  useEffect(() => { api.get("/config/mensagens").then((r) => setM(r.data)); }, []);
  if (!m) return null;
  return (
    <Card className="max-w-3xl space-y-4" data-testid="mensagens-config">
      <div><p className="mb-1 text-sm font-semibold">Envio de acesso por WhatsApp</p><p className="mb-1 text-xs text-muted-foreground">Variáveis: {"{NOME} {LINK_DO_SISTEMA} {EMAIL} {SENHA_PROVISORIA}"}</p>
        <textarea className="min-h-36 w-full rounded-md border p-3 text-sm" value={m.acesso_whatsapp} onChange={(e) => setM({ ...m, acesso_whatsapp: e.target.value })} data-testid="msg-acesso-textarea" /></div>
      <div><p className="mb-1 text-sm font-semibold">Envio de simulação por WhatsApp</p><p className="mb-1 text-xs text-muted-foreground">Variáveis: {"{NOME_CLIENTE} {NOME_CORRETOR} {QUADRA} {LOTE} {LOTEAMENTO} {LINK_DO_ORCAMENTO} {TELEFONE_CORRETOR} {PRIMEIRO_NOME_USUARIO} {CARGO_USUARIO}"}</p>
        <textarea className="min-h-28 w-full rounded-md border p-3 text-sm" value={m.orcamento_whatsapp} onChange={(e) => setM({ ...m, orcamento_whatsapp: e.target.value })} data-testid="msg-orcamento-textarea" /></div>
      <Button onClick={async () => { try { await api.put("/config/mensagens", m); toast.success("Mensagens salvas"); } catch (e) { toast.error(errMsg(e)); } }} data-testid="msg-save-btn">Salvar mensagens</Button>
    </Card>
  );
}

function LeadsCfg() {
  const [c, setC] = useState(null);
  const [prods, setProds] = useState([]);
  const [rols, setRols] = useState([]);
  useEffect(() => { api.get("/config/leads").then((r) => setC(r.data)); api.get("/produtos").then((r) => setProds(r.data)); api.get("/roletas").then((r) => setRols(r.data)).catch(() => {}); }, []);
  if (!c) return null;
  const s = (k) => (v) => setC({ ...c, [k]: v });
  const h = (k) => (v) => setC({ ...c, horario: { ...c.horario, [k]: v } });
  const DIAS = ["Dom", "Seg", "Ter", "Qua", "Qui", "Sex", "Sáb"];
  const save = async () => { try { await api.put("/config/leads", c); toast.success("Configurações de leads salvas"); } catch (e) { toast.error(errMsg(e)); } };
  return (
    <Card className="max-w-3xl space-y-5" data-testid="leads-config">
      <div className="flex items-center gap-2"><Switch checked={c.ia_whatsapp_ativo} onCheckedChange={s("ia_whatsapp_ativo")} data-testid="cfg-ia-whatsapp" /><span className="text-sm">Criar lead a partir do WhatsApp com IA</span></div>
      <div className="flex items-center gap-2"><Switch checked={!!c.timer_lead_proprio} onCheckedChange={s("timer_lead_proprio")} data-testid="cfg-timer-lead-proprio" /><span className="text-sm">Aplicar o timer de atendimento ao lead próprio do corretor (padrão: não aplicar; o criado pela IA sempre tem timer)</span></div>
      <div className="grid gap-3 sm:grid-cols-3">
        <TextField label="Timer padrão (minutos)" type="number" value={c.timer_min_padrao} onChange={(v) => s("timer_min_padrao")(Number(v))} testid="cfg-timer-padrao" />
        <TextField label="Aviso quando faltar (%)" type="number" value={c.aviso_pct} onChange={(v) => s("aviso_pct")(Number(v))} testid="cfg-aviso-pct" />
        <div><p className="mb-1 text-xs font-semibold">Contagem</p><select className="h-9 w-full rounded-md border px-2 text-sm" value={c.timer_modo} onChange={(e) => s("timer_modo")(e.target.value)} data-testid="cfg-timer-modo">
          <option value="corrido">Tempo corrido</option><option value="horario">Só no horário de atendimento</option></select></div>
      </div>
      {c.timer_modo === "horario" && <div className="space-y-2"><p className="text-xs font-semibold">Horário de atendimento (leads da roleta usam o horário da roleta)</p>
        <div className="flex flex-wrap items-center gap-3">{DIAS.map((d, i) => <label key={d} className="flex items-center gap-1 text-xs"><input type="checkbox" checked={c.horario.dias.includes(i)} onChange={() => h("dias")(c.horario.dias.includes(i) ? c.horario.dias.filter((x) => x !== i) : [...c.horario.dias, i])} />{d}</label>)}
          <input type="time" className="h-8 rounded border px-2" value={c.horario.hora_ini} onChange={(e) => h("hora_ini")(e.target.value)} /> às <input type="time" className="h-8 rounded border px-2" value={c.horario.hora_fim} onChange={(e) => h("hora_fim")(e.target.value)} /></div></div>}
      <div className="flex flex-wrap items-center gap-3 rounded-lg border p-3 text-sm" data-testid="cfg-noturno">
        <Switch checked={c.noturno?.ativo !== false} onCheckedChange={(v) => s("noturno")({ ...(c.noturno || {}), ativo: v })} data-testid="cfg-noturno-ativo" />
        <b>Horário noturno</b> das <input type="time" className="h-8 rounded border px-2" value={c.noturno?.inicio || "18:00"} onChange={(e) => s("noturno")({ ...(c.noturno || {}), inicio: e.target.value })} data-testid="cfg-noturno-inicio" />
        às <input type="time" className="h-8 rounded border px-2" value={c.noturno?.fim || "09:00"} onChange={(e) => s("noturno")({ ...(c.noturno || {}), fim: e.target.value })} data-testid="cfg-noturno-fim" />
        <span className="w-full text-xs text-muted-foreground">Lead atribuído no horário noturno só começa a contar no fim da janela (ex.: 09:00 do dia seguinte) e soma o tempo do lead a partir daí.</span>
      </div>
      <div><p className="mb-1 text-xs font-semibold">Timer por produto (min, vazio = padrão)</p><div className="grid gap-2 sm:grid-cols-2">{prods.map((p) => (
        <label key={p.id} className="flex items-center justify-between gap-2 text-sm">{p.nome}<input type="number" className="h-8 w-24 rounded border px-2" value={c.timer_por_produto[p.id] ?? ""} onChange={(e) => s("timer_por_produto")({ ...c.timer_por_produto, [p.id]: e.target.value })} data-testid={`cfg-timer-produto-${p.id}`} /></label>))}</div></div>
      {rols.length > 0 && <div><p className="mb-1 text-xs font-semibold">Timer por roleta (min, tem prioridade)</p><div className="grid gap-2 sm:grid-cols-2">{rols.map((r) => (
        <label key={r.id} className="flex items-center justify-between gap-2 text-sm">{r.nome}<input type="number" className="h-8 w-24 rounded border px-2" value={c.timer_por_roleta[r.id] ?? ""} onChange={(e) => s("timer_por_roleta")({ ...c.timer_por_roleta, [r.id]: e.target.value })} data-testid={`cfg-timer-roleta-${r.id}`} /></label>))}</div></div>}
      <div className="grid gap-3 sm:grid-cols-2">
        <TextField label="Simulação: novo push de reabertura após (h)" type="number" value={c.orc_reabertura_h} onChange={(v) => s("orc_reabertura_h")(Number(v))} testid="cfg-orc-reabertura" />
        <TextField label="Lembrete: link não aberto em (h, padrão 24)" type="number" min="1" value={c.orc_nao_aberto_h} onChange={(v) => s("orc_nao_aberto_h")(Number(v))} testid="cfg-orc-nao-aberto" />
      </div>
      <Button onClick={save} data-testid="cfg-leads-save">Salvar</Button>
    </Card>
  );
}

function AlertasPlantaoCfg() {
  const [c, setC] = useState(null);
  useEffect(() => { api.get("/config/alertas-plantao").then((r) => setC(r.data)); }, []);
  if (!c) return null;
  const save = async () => { try { await api.put("/config/alertas-plantao", { lembrete_min: Number(c.lembrete_min), espera_min: Number(c.espera_min) }); toast.success("Tempos dos alertas salvos"); } catch (e) { toast.error(errMsg(e)); } };
  return (
    <Card className="mt-6 max-w-3xl space-y-3" data-testid="alertas-plantao-config">
      <p className="font-semibold">Alertas do plantão e dos leads aguardando</p>
      <div className="grid gap-3 sm:grid-cols-2">
        <TextField label="Lembrar o corretor antes do plantão (min)" type="number" value={c.lembrete_min} onChange={(v) => setC({ ...c, lembrete_min: v })} testid="cfg-lembrete-min" />
        <TextField label="Alarme de lead aguardando: avisar a cada (min)" type="number" value={c.espera_min} onChange={(v) => setC({ ...c, espera_min: v })} testid="cfg-espera-min" />
      </div>
      <p className="text-xs text-muted-foreground">Enquanto o lead não for distribuído, o gerente/administrador recebe o alarme de novo a cada intervalo. Entre 5 e 240 minutos.</p>
      <Button onClick={save} data-testid="cfg-alertas-save">Salvar</Button>
    </Card>
  );
}

function DivisaoTab() {
  const [g] = useSetting("general");
  return g ? <DivisaoCfg tipos={g.imovel_tipos || []} /> : null;
}

export default function Configuracoes() {
  const { can, user } = useAuth();
  const loc = useLocation();
  const equipe = can("config.equipe") || can("config.gerenciar");
  if (!can("config.gerenciar")) return (
    <div data-testid="config-page">
      <PageHead title="Configurações" sub="Configurações da equipe." />
      <Tabs defaultValue="origens"><TabsList className="mb-4"><TabsTrigger value="origens" data-testid="tab-origens">Origens do Lead</TabsTrigger><TabsTrigger value="aniversarios" data-testid="tab-aniversarios">Aniversários da equipe</TabsTrigger><TabsTrigger value="impressao" data-testid="tab-impressao">Impressão</TabsTrigger></TabsList>
        <TabsContent value="origens"><OrigensCfg /></TabsContent><TabsContent value="aniversarios"><AniversariosCfg /></TabsContent><TabsContent value="impressao"><Card className="max-w-2xl"><AjudaImpressao /></Card></TabsContent></Tabs>
    </div>
  );
  return (
    <div data-testid="config-page">
      <PageHead title="Configurações" sub="Dados da imobiliária, permissões por perfil, parâmetros gerais e IA." />
      <Tabs key={loc.search} defaultValue={new URLSearchParams(loc.search).get("aba") || "empresa"}>
        <TabsList className="mb-4 h-auto flex-wrap">
          <TabsTrigger value="empresa" data-testid="tab-empresa">Imobiliária</TabsTrigger>
          <TabsTrigger value="site" data-testid="tab-site">Site</TabsTrigger>
          <TabsTrigger value="perm" data-testid="tab-permissoes">Permissões</TabsTrigger>
          <TabsTrigger value="geral" data-testid="tab-geral">Geral</TabsTrigger>
          <TabsTrigger value="ia" data-testid="tab-ia">IA</TabsTrigger>
          <TabsTrigger value="estrutura" data-testid="tab-estrutura">Estrutura da equipe</TabsTrigger>
          {can("avaliacoes.ver") && <TabsTrigger value="avaliacoes" data-testid="tab-avaliacoes">Avaliações</TabsTrigger>}
          {can("crm.fileiras") && <TabsTrigger value="fileiras" data-testid="tab-fileiras">Fileiras do Kanban</TabsTrigger>}
          {can("importacao.config") && <TabsTrigger value="importacao" data-testid="tab-importacao">Importação e termômetro</TabsTrigger>}
          {can("chaves.config") && <TabsTrigger value="chaves" data-testid="tab-chaves">Controle de chaves e materiais</TabsTrigger>}
          <TabsTrigger value="seguranca" data-testid="tab-seguranca">Segurança/Sessões</TabsTrigger>
          <TabsTrigger value="mensagens" data-testid="tab-mensagens">Mensagens WhatsApp</TabsTrigger>
          <TabsTrigger value="leads" data-testid="tab-leads-cfg">Leads e timer</TabsTrigger>
          <TabsTrigger value="comissao" data-testid="tab-divisao">Divisão da comissão</TabsTrigger>
          <TabsTrigger value="regional" data-testid="tab-regional">Regional</TabsTrigger>
          <TabsTrigger value="sessoes" data-testid="tab-sessoes">Sessões</TabsTrigger>
          <TabsTrigger value="impressao" data-testid="tab-impressao">Impressão</TabsTrigger>
          <TabsTrigger value="erros_escala" data-testid="tab-erros-escala">Log de erros – Escalas</TabsTrigger>
          {can("modelos_doc.editar") && <TabsTrigger value="modelos" data-testid="tab-modelos-doc">Modelos de documentos</TabsTrigger>}
          {(can("followup.config") || can("followup.equipe") || can("followup.canais_config")) && <TabsTrigger value="followup" data-testid="tab-followup-padrao">Follow-up padrão</TabsTrigger>}
          {equipe && <TabsTrigger value="origens" data-testid="tab-origens">Origens do Lead</TabsTrigger>}
          {equipe && <TabsTrigger value="aniversarios" data-testid="tab-aniversarios">Aniversários da equipe</TabsTrigger>}
          {["GERENTE_ADM", "DIRETOR", "ADMIN"].includes(user?.role) && <TabsTrigger value="aval_opcoes" data-testid="tab-aval-opcoes">Avaliação – Opções</TabsTrigger>}
          {can("interesses.gerenciar") && <TabsTrigger value="interesses" data-testid="tab-interesses">Interesses (filtros do kanban)</TabsTrigger>}
          {user?.role === "ADMIN" && <TabsTrigger value="diag_datas" data-testid="tab-diag-datas">Diagnóstico de datas</TabsTrigger>}
          {can("roleta.escala_config") && <TabsTrigger value="roleta_escala" data-testid="tab-roleta-escala">Roleta ligada à escala</TabsTrigger>}
        </TabsList>
        <TabsContent value="roleta_escala"><EscalaRoletaCfg /></TabsContent>
        <TabsContent value="site"><SiteCfg /></TabsContent>
        <TabsContent value="origens"><OrigensCfg /></TabsContent>
        <TabsContent value="followup">{(can("followup.config") || can("followup.equipe")) && <FollowupPadraoCfg />}<FuCanaisCfg /></TabsContent>
        <TabsContent value="avaliacoes"><AvalCfg /></TabsContent>
        <TabsContent value="fileiras"><FileirasCfg /></TabsContent>
        <TabsContent value="importacao"><ImportacaoCfg /></TabsContent>
        <TabsContent value="chaves"><ChavesCfg /></TabsContent>
        <TabsContent value="seguranca"><SessoesRegra /></TabsContent>
        <TabsContent value="aniversarios"><AniversariosCfg /></TabsContent>
        <TabsContent value="leads"><LeadsCfg /><AlertasPlantaoCfg /></TabsContent>
        <TabsContent value="comissao"><DivisaoTab /></TabsContent>
        <TabsContent value="regional"><RegionalCfg /></TabsContent>
        <TabsContent value="sessoes"><div className="space-y-6"><SessaoUnicaCfg /><SessoesAtivas /></div></TabsContent>
        <TabsContent value="estrutura"><Estrutura /></TabsContent>
        <TabsContent value="mensagens"><Mensagens /><MensagensRodada2 /></TabsContent>
        <TabsContent value="empresa"><Empresa /></TabsContent>
        <TabsContent value="perm"><Permissoes /></TabsContent>
        <TabsContent value="geral"><Geral /></TabsContent>
        <TabsContent value="ia"><IA /></TabsContent>
        <TabsContent value="impressao"><Card className="max-w-2xl"><AjudaImpressao /></Card></TabsContent>
        <TabsContent value="modelos"><ModelosDoc /></TabsContent>
        <TabsContent value="erros_escala"><LogErrosEscala /></TabsContent>
        <TabsContent value="diag_datas"><DiagnosticoDatas /></TabsContent>
        <TabsContent value="interesses"><InteressesCfg /></TabsContent>
        <TabsContent value="aval_opcoes"><OpcoesAvaliacaoCfg /></TabsContent>
      </Tabs>
    </div>
  );
}

import { useEffect, useState } from "react";
import { toast } from "sonner";
import { Copy, Plug, Trash2 } from "lucide-react";
import { api, errMsg, fmtDateTime } from "@/lib/api";
import { useAuth } from "@/context/Auth";
import { PageHead, Card, NativeSelect } from "@/components/Kit";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";

const GUIA = [
  { t: "1. Base (vale para todos os canais da Meta)", p: [
    "Converta o Instagram da imobiliária em conta PROFISSIONAL (Empresa): Instagram → Configurações → Tipo de conta e ferramentas → Mudar para conta profissional.",
    "Ligue o Instagram à PÁGINA do Facebook da imobiliária: na Página → Configurações → Contas vinculadas → Instagram → Conectar.",
    "Tenha um Portfólio Empresarial (business.facebook.com) com a Página e o Instagram dentro dele, e você como administrador.",
    "Inicie a VERIFICAÇÃO DA EMPRESA (Configurações do Portfólio → Central de segurança → Verificação): CNPJ, endereço e telefone/domínio iguais aos do cartão CNPJ. A Meta exige a verificação para o acesso avançado e para deixar o app Live com essas permissões.",
  ] },
  { t: "2. Criar o app no painel de desenvolvedores", p: [
    "Acesse developers.facebook.com → Meus apps → Criar app → tipo \"Empresa\" (Business), ligado ao Portfólio da imobiliária.",
    "Em Configurações do app → Básico: preencha o e-mail de contato e a URL da Política de Privacidade (abaixo). Em \"Exclusão de dados\" escolha \"URL de retorno de chamada\" e cole a URL de exclusão (abaixo).",
    "Copie a \"Chave secreta do app\" (App Secret) e me envie pelo pop-up seguro de chaves do Emergent (META_APP_SECRET). Nunca mande por WhatsApp ou e-mail.",
  ] },
  { t: "3. Webhook (endereço para a Meta enviar os leads e mensagens)", p: [
    "No app → Produtos → Webhooks: escolha o objeto \"Page\" (para formulários) e \"Instagram\" (para o Direct).",
    "URL de retorno de chamada: a URL do webhook abaixo. Token de verificação: o token mostrado abaixo (só o Administrador vê).",
    "Assine os campos: Page → leadgen. Instagram → messages, messaging_postbacks, messaging_referrals.",
  ] },
  { t: "4. Formulários de anúncio (Lead Ads) – Etapa 3", p: [
    "Permissões: leads_retrieval, pages_manage_metadata, pages_show_list, pages_read_engagement, pages_manage_ads, business_management.",
    "Gere um token de acesso da PÁGINA de longa duração (Usuário do sistema no Portfólio → Gerar token, com essas permissões) e me envie pelo pop-up seguro (META_PAGE_ACCESS_TOKEN).",
    "No Portfólio → Integrações → Acesso a leads: libere o app para receber os leads da Página.",
    "Teste com a Ferramenta de teste de anúncios de cadastro (developers.facebook.com/tools/lead-ads-testing) antes de anunciar.",
  ] },
  { t: "5. Instagram Direct – Etapa 4", p: [
    "Adicione o produto \"Instagram\" ao app (API do Instagram com login do Instagram).",
    "Permissões: instagram_business_basic e instagram_business_manage_messages (Acesso Avançado → exige revisão do app).",
    "Gere o token da conta profissional do Instagram e me envie pelo pop-up seguro (META_IG_ACCESS_TOKEN).",
    "No Instagram (app) → Configurações → Mensagens e respostas → Controles de mensagens → Ferramentas conectadas: ative \"Permitir acesso às mensagens\".",
    "Revisão do app: para cada permissão, descrição do uso + vídeo da tela mostrando o lead chegando e a resposta pelo Imobi360. A marcação \"atendente humano\" (resposta em até 7 dias) é pedida nessa mesma revisão.",
  ] },
  { t: "6. Deixar o app \"Live\"", p: [
    "Com a verificação da empresa e a revisão aprovadas, mude o app de \"Desenvolvimento\" para \"Live\" (Publicado). Em desenvolvimento só chegam eventos de quem tem papel no app (administrador/testador).",
  ] },
  { t: "7. WhatsApp – Link de contato (Etapa 2) e Número central (Etapa 5)", p: [
    "Link de contato: não precisa de nada na Meta (custo zero). Informe abaixo o número central da imobiliária.",
    "Número central (coexistência): será verificado na Etapa 5 – nada para fazer agora e nada será contratado sem sua autorização.",
  ] },
];

function Copiar({ v, testid }) {
  return <button onClick={() => { navigator.clipboard.writeText(v); toast.success("Copiado"); }} title="Copiar" aria-label="Copiar" data-testid={testid}><Copy className="inline h-3.5 w-3.5" /></button>;
}

function Mapeamentos() {
  const [d, setD] = useState(null);
  const [prods, setProds] = useState([]);
  const [f, setF] = useState({ canal: "qualquer", tipo: "formulario", chave: "", nome: "", produto_id: "" });
  const load = () => api.get("/captacao/mapeamentos").then((r) => setD(r.data));
  useEffect(() => { load(); api.get("/produtos").then((r) => setProds(r.data)); }, []);
  const salvar = async () => { try { await api.post("/captacao/mapeamentos", f); toast.success("Mapeamento criado"); setF({ ...f, chave: "", nome: "" }); load(); } catch (e) { toast.error(errMsg(e)); } };
  const excluir = async (id) => { if (!window.confirm("Excluir este mapeamento?")) return; await api.delete(`/captacao/mapeamentos/${id}`); load(); };
  if (!d) return null;
  return (
    <Card className="mt-4 space-y-3" data-testid="captacao-mapeamentos">
      <h3 className="font-display font-semibold">Mapeamento de origem</h3>
      <p className="text-xs text-muted-foreground">Ligue cada formulário, campanha, anúncio, link ou código a um produto. Sem mapeamento o lead vai para a Triagem SDR.</p>
      <div className="flex flex-wrap items-end gap-2">
        <NativeSelect className="w-44" label="Canal" value={f.canal} allowEmpty={false} onChange={(v) => setF({ ...f, canal: v })} options={[{ value: "qualquer", label: "Qualquer canal" }, ...Object.entries(d.canais).map(([k, v]) => ({ value: k, label: v }))]} testid="map-canal" />
        <NativeSelect className="w-48" label="Tipo" value={f.tipo} allowEmpty={false} onChange={(v) => setF({ ...f, tipo: v })} options={Object.entries(d.tipos).map(([k, v]) => ({ value: k, label: v }))} testid="map-tipo" />
        <label className="text-xs">ID ou nome na Meta<Input className="w-48" value={f.chave} onChange={(e) => setF({ ...f, chave: e.target.value })} data-testid="map-chave" /></label>
        <label className="text-xs">Nome para exibir<Input className="w-48" value={f.nome} onChange={(e) => setF({ ...f, nome: e.target.value })} data-testid="map-nome" /></label>
        <NativeSelect className="w-48" label="Produto/interesse" value={f.produto_id} onChange={(v) => setF({ ...f, produto_id: v })} options={prods.map((p) => ({ value: p.id, label: p.nome }))} testid="map-produto" />
        <Button onClick={salvar} disabled={!f.chave.trim() || !f.produto_id} data-testid="map-salvar">Adicionar</Button>
      </div>
      <table className="w-full text-xs" data-testid="map-lista"><thead className="bg-secondary/60 text-left"><tr>{["Canal", "Tipo", "Origem", "Produto", "Criado", ""].map((h) => <th key={h} className="px-2 py-1">{h}</th>)}</tr></thead>
        <tbody>{d.itens.map((m) => <tr key={m.id} className="border-t" data-testid={`map-${m.id}`}><td className="px-2 py-1">{d.canais[m.canal] || "Qualquer"}</td><td className="px-2">{d.tipos[m.tipo]}</td><td className="px-2">{m.nome} <span className="text-muted-foreground">({m.chave})</span></td><td className="px-2">{m.produto_nome}</td><td className="px-2">{m.created_by_nome}{m.via === "triagem" ? " · pela triagem" : ""}</td>
          <td className="px-2"><button onClick={() => excluir(m.id)} aria-label="Excluir" data-testid={`map-excluir-${m.id}`}><Trash2 className="h-3.5 w-3.5 text-red-600" /></button></td></tr>)}
          {!d.itens.length && <tr><td colSpan={6} className="px-2 py-2 text-muted-foreground">Nenhum mapeamento.</td></tr>}</tbody></table>
    </Card>);
}

export default function CaptacaoIntegracoes() {
  const { can } = useAuth();
  const [d, setD] = useState(null);
  const [c, setC] = useState({ triagem_min: 15, numero_central: "" });
  const load = () => api.get("/captacao/status").then((r) => { setD(r.data); setC({ triagem_min: r.data.triagem_min, numero_central: r.data.numero_central }); });
  useEffect(() => { load(); }, []);
  const testar = async (canal, simular) => {
    try {
      const { data } = await api.post(`/captacao/testar/${canal}`, { simular });
      toast[data.conectado || data.simulacao ? "success" : "warning"](data.simulacao ? `Lead de TESTE criado (${data.simulacao.triagem ? "Triagem SDR" : data.simulacao.duplicado ? "já existia" : data.simulacao.roleta || "aguardando"}). ${data.detalhe}` : data.detalhe);
      load();
    } catch (e) { toast.error(errMsg(e)); }
  };
  const salvar = () => api.put("/captacao/config", { triagem_min: Number(c.triagem_min), numero_central: c.numero_central }).then(() => { toast.success("Configuração salva"); load(); }).catch((e) => toast.error(errMsg(e)));
  if (!d) return null;
  return (
    <div data-testid="captacao-integracoes-page">
      <PageHead title="Integrações – Captação (Instagram e WhatsApp)" sub="Status de cada canal, mapeamento de origem e o passo a passo do que fazer na Meta." />
      <div className="grid gap-3 md:grid-cols-2">
        {d.canais.map((x) => (
          <Card key={x.canal} className="space-y-1 text-sm" data-testid={`canal-${x.canal}`}>
            <p className="flex items-center gap-2 font-semibold"><Plug className="h-4 w-4" />{x.nome}
              <span className={`rounded-full px-2 py-0.5 text-[11px] ${x.conectado ? "bg-emerald-100 text-emerald-800" : "bg-stone-200 text-stone-700"}`} data-testid={`canal-status-${x.canal}`}>{x.conectado ? "conectado" : "desconectado"}</span></p>
            <p className="text-xs text-muted-foreground" data-testid={`canal-detalhe-${x.canal}`}>{x.detalhe}</p>
            <p className="text-xs">Último lead: <b>{x.ultimo_lead_em ? fmtDateTime(x.ultimo_lead_em) : "nenhum"}</b> · última mensagem: <b>{x.ultima_mensagem_em ? fmtDateTime(x.ultima_mensagem_em) : "nenhuma"}</b> · leads em 30 dias: <b>{x.leads_30d}</b></p>
            {!!x.erros.length && <ul className="text-xs text-red-700" data-testid={`canal-erros-${x.canal}`}>{x.erros.map((e) => <li key={e.id}>{fmtDateTime(e.em)} – {e.texto}</li>)}</ul>}
            <div className="flex gap-2 pt-1">
              <Button size="sm" variant="outline" onClick={() => testar(x.canal, false)} data-testid={`canal-testar-${x.canal}`}>Testar</Button>
              <Button size="sm" variant="ghost" onClick={() => testar(x.canal, true)} data-testid={`canal-simular-${x.canal}`}>Simular lead de TESTE</Button>
            </div>
          </Card>))}
      </div>
      <Card className="mt-4 space-y-2 text-sm" data-testid="captacao-config">
        <h3 className="font-display font-semibold">Endereços para cadastrar na Meta</h3>
        <p className="break-all">URL do webhook: <b data-testid="captacao-webhook-url">{d.webhook_url}</b> <Copiar v={d.webhook_url} testid="copiar-webhook" /></p>
        {d.verify_token && <p className="break-all">Token de verificação: <b data-testid="captacao-verify-token">{d.verify_token}</b> <Copiar v={d.verify_token} testid="copiar-token" /></p>}
        <p className="break-all">URL de exclusão de dados (LGPD): <b data-testid="captacao-exclusao-url">{d.exclusao_url}</b> <Copiar v={d.exclusao_url} testid="copiar-exclusao" /></p>
        <p className="break-all">Política de privacidade: <b>{d.privacidade_url}</b> <Copiar v={d.privacidade_url} testid="copiar-privacidade" /></p>
        <p className="text-xs">Chaves da Meta (guardadas como segredo, nunca no código): App Secret {d.credenciais.app_secret ? "✓" : "—"} · Token da Página {d.credenciais.page_token ? "✓" : "—"} · Token do Instagram {d.credenciais.ig_token ? "✓" : "—"}</p>
        <div className="flex flex-wrap items-end gap-2 border-t pt-2">
          <label className="text-xs">Avisar gerentes se a triagem ficar sem ação por (min)<Input className="w-24" type="number" min={5} value={c.triagem_min} onChange={(e) => setC({ ...c, triagem_min: e.target.value })} data-testid="captacao-triagem-min" /></label>
          <label className="text-xs">Número central da imobiliária (WhatsApp)<Input className="w-48" value={c.numero_central} onChange={(e) => setC({ ...c, numero_central: e.target.value })} data-testid="captacao-numero-central" /></label>
          <Button onClick={salvar} data-testid="captacao-config-salvar">Salvar</Button>
        </div>
      </Card>
      {can("captacao.mapeamento") && <Mapeamentos />}
      <Card className="mt-4 space-y-3" data-testid="captacao-guia">
        <h3 className="font-display font-semibold">Passo a passo – o que fazer na Meta</h3>
        {GUIA.map((g) => <div key={g.t}><p className="text-sm font-semibold">{g.t}</p><ol className="list-decimal space-y-1 pl-5 text-sm">{g.p.map((x) => <li key={x}>{x}</li>)}</ol></div>)}
      </Card>
      <Card className="mt-4 overflow-x-auto p-0">
        <h3 className="p-4 font-display font-semibold">Log da captação</h3>
        <table className="w-full text-xs" data-testid="captacao-log"><tbody>{d.log.map((l) => <tr key={l.id} className="border-t"><td className="px-3 py-1">{fmtDateTime(l.em)}</td><td className="px-3">{l.canal}</td><td className="px-3">{l.tipo}</td><td className="px-3">{l.texto}</td></tr>)}</tbody></table>
      </Card>
    </div>);
}

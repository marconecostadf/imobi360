import { useEffect, useState } from "react";
import { toast } from "sonner";
import { Download, Save, History } from "lucide-react";
import { Link, useNavigate } from "react-router-dom";
import LeadDetail from "@/components/LeadDetail";
import { Checkbox } from "@/components/ui/checkbox";
import { Input } from "@/components/ui/input";
import { maskPhone, waNum } from "@/lib/api";
import { DateInput } from "@/components/Inputs";
import { api, errMsg } from "@/lib/api";
import { useAuth } from "@/context/Auth";
import { PageHead, Card, TextField, NativeSelect, Field, Empty } from "@/components/Kit";
import { LimparFiltros } from "@/components/LimparFiltros";
import { Button } from "@/components/ui/button";
import { Switch } from "@/components/ui/switch";

export const FILTROS = {
  clientes: [["papel", "Papel", [["cliente", "Cliente"], ["proprietario", "Proprietário"], ["ambos", "Ambos"]]], ["produto", "Produto de interesse", "loteamentos"], ["corretor_id", "Corretor", "corretores"],
    ["cidade", "Cidade"], ["bairro", "Bairro"], ["estado_civil", "Estado civil"], ["de", "Cadastro de", "date"], ["ate", "Cadastro até", "date"],
    ["mes_aniversario", "Mês de aniversário", Array.from({ length: 12 }, (_, i) => [String(i + 1), String(i + 1).padStart(2, "0")])], ["documentos", "Documentos", [["completo", "Completo"], ["pendente", "Pendente"]]],
    ["comprou", "Comprou", [["sim", "Sim"], ["nao", "Não"]]], ["comprou_loteamento", "Comprou o loteamento", "loteamentos"], ["aceita_promocional", "Aceita promocionais", [["sim", "Sim"], ["nao", "Não"]]]],
  leads: [["status", "Status", [["novo", "Novo"], ["atribuido", "Atribuído"], ["em_atendimento", "Em atendimento"], ["agendado", "Agendado"], ["convertido", "Convertido"], ["perdido", "Perdido/Encerrado"]]],
    ["motivo", "Motivo de encerramento"], ["produto", "Produto", "loteamentos"], ["tipo_imovel", "Tipo de imóvel"], ["origem", "Origem"], ["corretor_id", "Corretor", "corretores"], ["sdr_id", "SDR", "corretores"],
    ["roleta", "Roleta"], ["crm_etapa", "Situação no CRM"], ["termometro", "Termômetro", [["frio", "Frio"], ["morno", "Morno"], ["quente", "Quente"], ["nao_avaliado", "Não avaliado"]]], ["de", "Entrada de", "date"], ["ate", "Entrada até", "date"], ["timer_vencido", "Timer vencido", [["sim", "Sim"], ["nao", "Não"]]]],
};

export default function Extracao({ base }) {
  const { user } = useAuth();
  const [cols, setCols] = useState([]);
  const [sel, setSel] = useState([]);
  const [f, setF] = useState({});
  const [masc, setMasc] = useState(true);
  const [obrig, setObrig] = useState(true);
  const [prev, setPrev] = useState(null);
  const [modelos, setModelos] = useState([]);
  const [nomeModelo, setNomeModelo] = useState("");
  const [opts, setOpts] = useState({ corretores: [], loteamentos: [] });
  const [q, setQ] = useState("");
  const [ordem, setOrdem] = useState("");
  const [page, setPage] = useState(1);
  const [marc, setMarc] = useState([]);
  const [lead, setLead] = useState(null);
  const nav = useNavigate();
  const loadModelos = () => api.get(`/extracao/${base}/modelos`).then((r) => setModelos(r.data));
  useEffect(() => {
    setF({}); setPrev(null);
    api.get(`/extracao/${base}/colunas`).then((r) => { setCols(r.data.colunas); setSel(r.data.colunas.map((c) => c.id)); setObrig(r.data.mascarar_obrigatorio); });
    loadModelos();
    api.get("/users/options").then((r) => setOpts((o) => ({ ...o, corretores: r.data.map((u) => [u.id, u.name]) }))).catch(() => {});
    api.get("/loteamentos").then((r) => setOpts((o) => ({ ...o, loteamentos: r.data.map((l) => [l.id, l.nome]) }))).catch(() => {});
  }, [base]); // eslint-disable-line react-hooks/exhaustive-deps
  const body = (formato, ids = []) => ({ filtros: Object.fromEntries(Object.entries(f).filter(([, v]) => v)), colunas: sel, mascarar: obrig || masc, formato, q, ordem, page, limit: 50, ids });
  const preview = () => api.post(`/extracao/${base}/preview`, body()).then((r) => setPrev(r.data)).catch((e) => toast.error(errMsg(e)));
  useEffect(() => { if (!sel.length) return; const t = setTimeout(preview, 300); return () => clearTimeout(t); }, [f, sel, q, ordem, page, masc]); // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => { setPage(1); setMarc([]); }, [f, q]);
  const abrir = (r) => (base === "leads" ? setLead(r._id) : nav(`/clientes/${r._id}`));
  const ordenar = (c) => setOrdem(ordem === c ? `-${c}` : c);
  const pags = prev ? Math.max(1, Math.ceil(prev.total / 50)) : 1;
  const exportar = async (formato) => {
    try {
      const r = await api.post(`/extracao/${base}/exportar`, body(formato, marc), { responseType: "blob" });
      const a = document.createElement("a");
      a.href = URL.createObjectURL(r.data); a.download = `extracao_${base}.${formato}`; a.click();
      toast.success("Extração gerada e registrada no histórico");
    } catch (e) { toast.error(errMsg(e)); }
  };
  const mover = (id, d) => { const i = sel.indexOf(id); const j = i + d; if (i < 0 || j < 0 || j >= sel.length) return; const n = [...sel]; [n[i], n[j]] = [n[j], n[i]]; setSel(n); };
  const label = (id) => cols.find((c) => c.id === id)?.label;
  return (
    <div data-testid={`extracao-${base}-page`}>
      <PageHead title={base === "clientes" ? "Extração de Clientes" : "Extração de Leads"} sub={`Escolha filtros e colunas, pré-visualize e exporte em Excel, CSV ou PDF. ${user.role === "ADMIN" ? "Você extrai toda a base." : "Somente a base que você pode ver."}`} />
      <Card className="mb-4">
        <div className="grid gap-3 sm:grid-cols-3 lg:grid-cols-4" data-testid="extracao-filtros">
          {FILTROS[base].map(([k, l, o]) => (o === "date" ? <Field key={k} label={l}><DateInput value={f[k] || ""} onChange={(v) => setF({ ...f, [k]: v })} testid={`ext-filtro-${k}`} /></Field>
            : o ? <NativeSelect key={k} label={l} value={f[k] || ""} onChange={(v) => setF({ ...f, [k]: v })} placeholder="Todos" options={(Array.isArray(o) ? o : opts[o]).map(([value, label2]) => ({ value, label: label2 }))} testid={`ext-filtro-${k}`} />
              : <TextField key={k} label={l} value={f[k] || ""} onChange={(v) => setF({ ...f, [k]: v })} testid={`ext-filtro-${k}`} />))}
        </div>
        <div className="mt-3 flex flex-wrap items-center gap-3">
          <LimparFiltros testid="ext-limpar-filtros" ativo={Object.values(f).some(Boolean)} onClick={() => setF({})} />
          <label className="flex items-center gap-2 text-sm"><Switch checked={obrig || masc} disabled={obrig} onCheckedChange={setMasc} data-testid="ext-mascarar" />Mascarar CPF/documentos{obrig ? " (obrigatório para o seu perfil)" : ""}</label>
        </div>
      </Card>
      <Card className="mb-4">
        <p className="mb-2 text-sm font-semibold">Colunas (marque e ordene)</p>
        <div className="flex flex-wrap gap-1" data-testid="ext-colunas">{cols.map((c) => <button key={c.id} type="button" onClick={() => setSel(sel.includes(c.id) ? sel.filter((x) => x !== c.id) : [...sel, c.id])} className={`rounded-full border px-2 py-0.5 text-xs ${sel.includes(c.id) ? "bg-primary text-white" : ""}`} data-testid={`ext-col-${c.id}`}>{c.label}</button>)}</div>
        <div className="mt-2 flex flex-wrap gap-1 text-xs" data-testid="ext-ordem">{sel.map((id, i) => <span key={id} className="rounded bg-secondary px-1">{i + 1}. {label(id)} <button type="button" onClick={() => mover(id, -1)}>◀</button><button type="button" onClick={() => mover(id, 1)}>▶</button></span>)}</div>
        <div className="mt-3 flex flex-wrap items-end gap-2">
          <NativeSelect label="Modelos salvos" value="" onChange={(v) => { const m = modelos.find((x) => x.id === v); if (m) { setF(m.filtros); setSel(m.colunas); } }} placeholder="Carregar modelo" options={modelos.map((m) => ({ value: m.id, label: m.nome }))} testid="ext-modelo-carregar" />
          <TextField label="Nome do modelo" value={nomeModelo} onChange={setNomeModelo} testid="ext-modelo-nome" />
          <Button variant="outline" onClick={() => api.post(`/extracao/${base}/modelos`, { nome: nomeModelo, filtros: f, colunas: sel }).then(() => { toast.success("Modelo salvo"); setNomeModelo(""); loadModelos(); }).catch((e) => toast.error(errMsg(e)))} data-testid="ext-modelo-salvar"><Save className="mr-1 h-4 w-4" />Salvar modelo</Button>
        </div>
      </Card>
      <div className="mb-4 flex flex-wrap gap-2">
        <Input className="w-64" placeholder="Busca rápida: nome, telefone ou CPF" value={q} onChange={(e) => setQ(e.target.value)} data-testid="ext-busca" />
        <Button asChild variant="ghost" data-testid="ext-historico-link"><Link to="/extracao"><History className="mr-1 h-4 w-4" />Histórico</Link></Button>
        {["xlsx", "csv", "pdf"].map((fm) => <Button key={fm} variant="outline" onClick={() => exportar(fm)} data-testid={`ext-exportar-${fm}`}><Download className="mr-1 h-4 w-4" />{fm === "xlsx" ? "Excel" : fm.toUpperCase()}{marc.length ? ` (${marc.length} selec.)` : ""}</Button>)}
      </div>
      {prev && (prev.total === 0 ? <Empty>Nenhum registro com estes filtros.</Empty> : (
        <Card className="overflow-x-auto p-0" data-testid="ext-preview-tabela">
          <div className="flex items-center justify-between p-3 text-sm">
            <p className="font-semibold" data-testid="ext-total">{prev.total} {base === "leads" ? "leads" : "clientes"} encontrados</p>
            <div className="flex items-center gap-2"><Button size="sm" variant="outline" disabled={page <= 1} onClick={() => setPage(page - 1)} data-testid="ext-pag-anterior">Anterior</Button><span>{page}/{pags}</span><Button size="sm" variant="outline" disabled={page >= pags} onClick={() => setPage(page + 1)} data-testid="ext-pag-proxima">Próxima</Button></div>
          </div>
          <table className="w-full text-xs"><thead className="bg-secondary/60"><tr>
            <th className="px-2 py-1"><Checkbox checked={prev.linhas.length > 0 && prev.linhas.every((r) => marc.includes(r._id))} onCheckedChange={(c) => setMarc(c ? [...new Set([...marc, ...prev.linhas.map((r) => r._id)])] : marc.filter((x) => !prev.linhas.some((r) => r._id === x)))} data-testid="ext-sel-todos" /></th>
            {prev.colunas.map((c) => <th key={c.id} className="cursor-pointer px-2 py-1 text-left hover:underline" onClick={() => ordenar(c.id)} data-testid={`ext-ord-${c.id}`}>{c.label}{ordem === c.id ? " ▲" : ordem === `-${c.id}` ? " ▼" : ""}</th>)}</tr></thead>
            <tbody>{prev.linhas.map((r, i) => <tr key={r._id} className="cursor-pointer border-t hover:bg-secondary/40" onClick={() => abrir(r)} data-testid={`ext-linha-${i}`}>
              <td className="px-2 py-1" onClick={(e) => e.stopPropagation()}><Checkbox checked={marc.includes(r._id)} onCheckedChange={(c) => setMarc(c ? [...marc, r._id] : marc.filter((x) => x !== r._id))} data-testid={`ext-sel-${i}`} /></td>
              {prev.colunas.map((c) => <td key={c.id} className="px-2 py-1">{c.id === "telefone" && r.telefone ? <span className="whitespace-nowrap">{maskPhone(r.telefone)} <a href={`https://wa.me/${waNum(r.telefone)}`} target="_blank" rel="noreferrer" onClick={(e) => e.stopPropagation()} className="font-bold text-[#1fa855]" data-testid={`ext-whats-${i}`}>WhatsApp</a></span> : String(r[c.id] ?? "")}</td>)}</tr>)}</tbody></table>
        </Card>
      ))}
      <LeadDetail id={lead} onClose={() => setLead(null)} onChange={preview} />
    </div>
  );
}

import { useEffect, useState } from "react";
import { toast } from "sonner";
import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { api, errMsg, fmtDateTime, BASE } from "@/lib/api";
import { getToken } from "@/lib/session";
import { useAuth } from "@/context/Auth";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import { Card, TextField, NativeSelect, Empty } from "@/components/Kit";
import { DateField } from "@/components/Inputs";
import { Alterado, AlterarAndamentoBtn } from "@/components/Andamento";

let CACHE = null;
export const useFuCfg = () => {
  const [c, setC] = useState(CACHE);
  useEffect(() => { if (!CACHE) api.get("/config/fu-canais").then((r) => { CACHE = r.data; setC(r.data); }).catch(() => {}); }, []);
  return c;
};

// Campos obrigatórios CANAL UTILIZADO + RESULTADO DO CONTATO
export function CanalResultado({ canal, setCanal, resultado, setResultado, prefix, semResultado }) {
  const c = useFuCfg();
  if (!c) return null;
  return (
    <div className="grid gap-2 sm:grid-cols-2" data-testid={`${prefix}-canal-resultado`}>
      <NativeSelect label="CANAL UTILIZADO *" value={canal} onChange={setCanal} placeholder="Escolha o canal…" options={c.canais.map((x) => ({ value: x.id, label: x.nome }))} testid={`${prefix}-canal`} />
      {!semResultado && <NativeSelect label="RESULTADO DO CONTATO *" value={resultado} onChange={setResultado} placeholder="Escolha o resultado…" options={c.resultados.map((x) => ({ value: x.id, label: x.nome }))} testid={`${prefix}-resultado`} />}
    </div>
  );
}

export function ContatosLead({ lid, rev, onDone }) {
  const c = useFuCfg();
  const [l, setL] = useState([]);
  const [ed, setEd] = useState(null);
  const load = () => api.get(`/crm/leads/${lid}/fu-contatos`).then((r) => setL(r.data)).catch(() => {});
  useEffect(() => { load(); }, [lid, rev]); // eslint-disable-line
  if (!l.length || !c) return null;
  const salvar = () => api.put(`/fu-contatos/${ed.id}/resultado`, { resultado: ed.resultado, texto: ed.texto || "" }).then(() => { toast.success("Resultado atualizado"); setEd(null); load(); }).catch((e) => toast.error(errMsg(e)));
  return (
    <Card className="space-y-1 p-4" data-testid="fu-contatos-lead">
      <h4 className="font-semibold">Contatos registrados (canal e resultado)</h4>
      {l.map((x) => (
        <div key={x.id} className="border-b py-1 text-xs" data-testid={`fu-contato-${x.id}`}>
          <b>{fmtDateTime(x.em)}</b> · {x.por} · <span data-testid={`fu-contato-canal-${x.id}`}>{x.canal_nome}</span> · <span className="font-semibold" data-testid={`fu-contato-resultado-${x.id}`}>{x.resultado_nome}</span>{x.texto ? ` · ${x.texto}` : ""}{x.atrasado ? " · fora do prazo" : ""}<Alterado em={x.alterado_em} />
          <AlterarAndamentoBtn lid={lid} tipo="contato" reg={x} onDone={() => { load(); onDone?.(); }} />
          {(x.atualizacoes || []).map((u, i) => <p key={i} className="ml-3 text-muted-foreground">Atualizado em {fmtDateTime(u.em)} por {u.por}: {u.de} → {u.para}{u.texto ? ` (${u.texto})` : ""}</p>)}
          {x.canal === "whatsapp" && (ed?.id === x.id ? (
            <div className="mt-1 flex flex-wrap items-end gap-2">
              <NativeSelect label="Novo resultado" value={ed.resultado} onChange={(v) => setEd({ ...ed, resultado: v })} options={c.resultados.map((r) => ({ value: r.id, label: r.nome }))} testid={`fu-contato-novo-${x.id}`} />
              <TextField label="Anotação" value={ed.texto || ""} onChange={(v) => setEd({ ...ed, texto: v })} testid={`fu-contato-nota-${x.id}`} />
              <Button size="sm" onClick={salvar} data-testid={`fu-contato-salvar-${x.id}`}>Salvar</Button>
            </div>) : <Button size="sm" variant="ghost" className="ml-1 h-6 px-2 text-[11px]" onClick={() => setEd({ id: x.id, resultado: x.resultado })} data-testid={`fu-contato-atualizar-${x.id}`}>Atualizar resultado</Button>)}
        </div>
      ))}
    </Card>
  );
}

export function FuCanaisCfg() {
  const { can } = useAuth();
  const [c, setC] = useState(null);
  useEffect(() => { api.get("/config/fu-canais").then((r) => setC(r.data)).catch(() => {}); }, []);
  if (!c) return null;
  const pode = can("followup.canais_config");
  const salvar = () => api.put("/config/fu-canais", c).then((r) => { CACHE = r.data; setC(r.data); toast.success("Listas salvas"); }).catch((e) => toast.error(errMsg(e)));
  const Lista = ({ k, titulo, efetivo }) => (
    <div className="space-y-1" data-testid={`fu-cfg-${k}`}><p className="text-sm font-semibold">{titulo}</p>
      {c[k].map((x, i) => (
        <div key={x.id || i} className="flex items-center gap-2">
          <input className="flex-1 rounded border px-2 py-1 text-sm" value={x.nome} disabled={!pode} onChange={(e) => setC({ ...c, [k]: c[k].map((y, j) => (j === i ? { ...y, nome: e.target.value } : y)) })} data-testid={`fu-cfg-${k}-${i}`} />
          {efetivo && <label className="flex items-center gap-1 text-xs"><Checkbox checked={!!x.efetivo} disabled={!pode || x.id === "nao_atendeu"} onCheckedChange={(v) => setC({ ...c, [k]: c[k].map((y, j) => (j === i ? { ...y, efetivo: !!v } : y)) })} />conta como contato efetivo</label>}
          {pode && !["ligacao", "whatsapp", "nao_atendeu", "conversou"].includes(x.id) && <Button size="sm" variant="ghost" className="text-red-600" onClick={() => setC({ ...c, [k]: c[k].filter((_, j) => j !== i) })} data-testid={`fu-cfg-${k}-rm-${i}`}>Remover</Button>}
        </div>))}
      {pode && <Button size="sm" variant="outline" onClick={() => setC({ ...c, [k]: [...c[k], { nome: "", efetivo: true }] })} data-testid={`fu-cfg-${k}-add`}>Incluir</Button>}
    </div>
  );
  return (
    <Card className="mt-4 space-y-4 p-4" data-testid="fu-canais-cfg">
      <p className="font-semibold">Canais e resultados do follow-up</p>
      <div className="grid gap-4 md:grid-cols-2">{Lista({ k: "canais", titulo: "Canais utilizados" })}{Lista({ k: "resultados", titulo: "Resultados do contato", efetivo: true })}</div>
      <TextField label="Conversão: considerar visita/simulação/venda nos X dias seguintes" type="number" value={c.dias_conversao} onChange={(v) => setC({ ...c, dias_conversao: Number(v) || 30 })} testid="fu-cfg-dias" />
      {pode && <Button onClick={salvar} data-testid="fu-cfg-salvar">Salvar listas</Button>}
    </Card>
  );
}

const authUrl = (p) => `${BASE}/api${p}${p.includes("?") ? "&" : "?"}auth=${getToken()}`;
const CORES = ["#0f766e", "#16a34a", "#f59e0b", "#6366f1", "#e11d48"];
const TERMOS = [["frio", "Frio"], ["morno", "Morno"], ["quente", "Quente"], ["nao_avaliado", "Não avaliado"]];

export function Efetividade() {
  const [f, setF] = useState({ de: "", ate: "", corretor_id: "", canal: "", produto_id: "", interesse_id: "", equipe: "", origem: "", termometro: "" });
  const [d, setD] = useState(null);
  useEffect(() => { api.get("/followups/efetividade", { params: Object.fromEntries(Object.entries(f).filter(([, v]) => v)) }).then((r) => setD(r.data)).catch((e) => toast.error(errMsg(e))); }, [f]);
  if (!d) return null;
  const ks = Object.keys(d.por_canal);
  const S = (k, l, opts) => <NativeSelect label={l} value={f[k]} onChange={(v) => setF({ ...f, [k]: v })} placeholder="Todos" options={opts} testid={`efe-f-${k}`} />;
  const qs = new URLSearchParams(Object.entries(f).filter(([, v]) => v)).toString();
  const graf = (campo) => d.por_corretor.map((r) => ({ nome: r.corretor_nome, ...Object.fromEntries(ks.map((k) => [d.canais[k], r.canais[k]?.[campo] ?? 0])) }));
  return (
    <div className="space-y-4" data-testid="efetividade">
      <div className="flex flex-wrap items-center gap-2"><h3 className="font-display text-lg font-bold">Efetividade do follow-up</h3>
        <span className="text-xs text-muted-foreground" data-testid="efe-escopo">{d.escopo === "proprio" ? "Seus números" : "Equipe/empresa"} · {d.de.split("-").reverse().join("/")} a {d.ate.split("-").reverse().join("/")} · conversão em {d.dias_conversao} dias</span>
        <a className="ml-auto" href={authUrl(`/followups/efetividade/exportar?formato=xlsx&${qs}`)} data-testid="efe-excel"><Button size="sm" variant="outline">Excel</Button></a>
        <a href={authUrl(`/followups/efetividade/exportar?formato=pdf&${qs}`)} data-testid="efe-pdf"><Button size="sm" variant="outline">PDF</Button></a></div>
      <Card className="grid gap-2 p-3 md:grid-cols-4">
        <DateField label="De" value={f.de} onChange={(v) => setF({ ...f, de: v })} testid="efe-f-de" />
        <DateField label="Até" value={f.ate} onChange={(v) => setF({ ...f, ate: v })} testid="efe-f-ate" />
        {S("canal", "Canal", Object.entries(d.canais).map(([value, label]) => ({ value, label })))}
        {d.escopo === "equipe" && S("corretor_id", "Corretor", d.opcoes.corretores.map(([value, label]) => ({ value, label })))}
        {d.escopo === "equipe" && S("equipe", "Equipe (gestor)", d.opcoes.equipes.map(([value, label]) => ({ value, label })))}
        {S("produto_id", "Produto", d.opcoes.produtos.map(([value, label]) => ({ value, label })))}
        {S("interesse_id", "Interesse", (d.opcoes.interesses || []).map(([value, label]) => ({ value, label })))}
        {S("origem", "Origem do lead", d.opcoes.origens.map((o) => ({ value: o, label: o })))}
        {S("termometro", "Termômetro (no contato)", TERMOS.map(([value, label]) => ({ value, label })))}
      </Card>
      {d.total === 0 ? <Empty>Nenhum contato registrado no período.</Empty> : <>
        <div className="grid gap-3 md:grid-cols-2" data-testid="efe-canais">
          {ks.map((k) => { const v = d.por_canal[k]; return (
            <Card key={k} className="space-y-1 p-4 text-sm" data-testid={`efe-canal-${k}`}>
              <p className="font-display text-base font-bold">{d.canais[k]} <span className="text-xs font-normal text-muted-foreground">{v.total} contatos · {v.pct_uso}% de uso</span></p>
              <p data-testid={`efe-canal-${k}-efetivo`}>Contato efetivo: <b>{v.taxa_efetivo}%</b> ({v.efetivos}/{v.total})</p>
              <p data-testid={`efe-canal-${k}-conv`}>Conversão: visitas {v.visitas} · simulações {v.orcamentos} · vendas {v.vendas} · <b>{v.taxa_conversao}%</b></p>
              <p>No prazo {v.no_prazo} × atrasados {v.atrasados}</p>
              <p>Termômetro após o contato: subiu {v.termo_subiu} · desceu {v.termo_desceu}</p>
            </Card>); })}
        </div>
        <div className="grid gap-3 lg:grid-cols-2">
          {[["total", "Contatos por canal"], ["taxa_efetivo", "Taxa de contato efetivo (%)"], ["taxa_conversao", "Conversão (%)"]].map(([campo, t]) => (
            <Card key={campo} className="p-3" data-testid={`efe-graf-${campo}`}><p className="mb-2 text-sm font-semibold">{t} – ligação × WhatsApp por corretor</p>
              <div className="h-60"><ResponsiveContainer><BarChart data={[{ nome: "EQUIPE", ...Object.fromEntries(ks.map((k) => [d.canais[k], d.por_canal[k][campo]])) }, ...graf(campo)]}>
                <CartesianGrid strokeDasharray="3 3" /><XAxis dataKey="nome" tick={{ fontSize: 10 }} /><YAxis tick={{ fontSize: 10 }} /><Tooltip /><Legend />
                {ks.map((k, i) => <Bar key={k} dataKey={d.canais[k]} fill={CORES[i % CORES.length]} />)}</BarChart></ResponsiveContainer></div></Card>))}
          <Card className="p-3" data-testid="efe-ranking"><p className="mb-2 text-sm font-semibold">Ranking por canal</p>
            {ks.map((k) => <div key={k} className="mb-2 text-xs"><b>{d.canais[k]}</b>
              <div className="grid grid-cols-2 gap-2"><div><p className="font-semibold">Contato efetivo</p>{d.ranking[k].efetivo.map((r, i) => <p key={r.corretor_nome} data-testid={`efe-rank-${k}-ef-${i}`}>{i + 1}. {r.corretor_nome} – {r.valor}% ({r.total})</p>)}</div>
                <div><p className="font-semibold">Conversão</p>{d.ranking[k].conversao.map((r, i) => <p key={r.corretor_nome} data-testid={`efe-rank-${k}-cv-${i}`}>{i + 1}. {r.corretor_nome} – {r.valor}%</p>)}</div></div></div>)}</Card>
        </div>
      </>}
    </div>
  );
}

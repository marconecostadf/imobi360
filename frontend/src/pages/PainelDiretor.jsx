import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { toast } from "sonner";
import { Bar, BarChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { FileSpreadsheet, FileText } from "lucide-react";
import { api, errMsg, fmtDateTime } from "@/lib/api";
import { PageHead, Card, Empty, NativeSelect } from "@/components/Kit";
import { DateField } from "@/components/Inputs";
import { Button } from "@/components/ui/button";
import { LeadsPeriodo } from "@/components/LeadsPeriodo";
import { Dialog, DialogContent, DialogHeader, DialogTitle } from "@/components/ui/dialog";

const pct = (v) => (v == null ? "—" : `${String(v).replace(".", ",")}%`);

function Num({ v, onClick, testid }) {
  return <button onClick={onClick} className="font-display text-2xl font-bold text-primary underline-offset-4 hover:underline" data-testid={testid}>{v}</button>;
}

function ListaLeads({ alvo, f, onClose }) {
  const [ls, setLs] = useState(null);
  useEffect(() => { api.get("/painel-diretor/leads", { params: { ...f, etapa: alvo.etapa } }).then((r) => setLs(r.data)).catch((e) => { toast.error(errMsg(e)); setLs([]); }); }, [alvo]); // eslint-disable-line
  return (
    <Dialog open onOpenChange={(o) => !o && onClose()}>
      <DialogContent className="max-h-[80vh] overflow-y-auto sm:max-w-2xl" data-testid="painel-lista-leads">
        <DialogHeader><DialogTitle>{alvo.titulo} ({ls ? ls.length : "…"})</DialogTitle></DialogHeader>
        {ls && !ls.length && <p className="text-sm text-muted-foreground">Nenhum lead.</p>}
        <table className="w-full text-sm">
          <tbody>{(ls || []).map((x) => (
            <tr key={x.id} className="border-t" data-testid={`painel-lead-${x.id}`}>
              <td className="py-1.5"><Link to={`/leads?lead=${x.id}`} className="font-semibold hover:underline">{x.nome}</Link></td>
              <td className="text-muted-foreground">{x.corretor_nome || "—"}</td><td className="text-muted-foreground">{x.origem}</td><td className="text-xs text-muted-foreground">{fmtDateTime(x.created_at)}</td>
            </tr>))}</tbody>
        </table>
      </DialogContent>
    </Dialog>
  );
}

const baixar = async (formato, f) => {
  try {
    const r = await api.get("/painel-diretor/exportar", { params: { ...f, formato }, responseType: "blob" });
    const a = document.createElement("a"); a.href = URL.createObjectURL(r.data); a.download = `painel-diretor.${formato}`; a.click();
  } catch (e) { toast.error(errMsg(e)); }
};

export default function PainelDiretor() {
  const [f, setF] = useState({ de: "", ate: "", produto: "", corretor: "", gerente: "", origem: "", interesse: "" });
  const [op, setOp] = useState(null);
  const [d, setD] = useState(null);
  const [alvo, setAlvo] = useState(null);
  useEffect(() => { api.get("/painel-diretor/filtros").then((r) => setOp(r.data)).catch(() => {}); }, []);
  const [erro, setErro] = useState("");
  useEffect(() => { api.get("/painel-diretor", { params: f }).then((r) => { setD(r.data); setErro(""); }).catch((e) => setErro(errMsg(e))); }, [f]);
  const s = (k) => (v) => setF({ ...f, [k]: v });
  const abrir = (etapa, titulo) => setAlvo({ etapa, titulo });
  if (erro && !d) return <div data-testid="painel-diretor-page"><PageHead title="Painel do Diretor" /><Empty>{erro}</Empty></div>;
  if (!d) return <div data-testid="painel-diretor-page"><PageHead title="Painel do Diretor" sub="Carregando…" /></div>;
  return (
    <div data-testid="painel-diretor-page">
      {erro && <p className="mb-3 rounded-lg bg-red-50 p-2 text-sm text-red-700" data-testid="painel-erro">{erro}</p>}
      <PageHead title="Painel do Diretor" sub={d.escopo === "empresa" ? "Funil de vendas da empresa (sem registros TESTE)." : "Funil de vendas da sua equipe (sem registros TESTE)."}>
        <Button variant="outline" className="rounded-full" onClick={() => baixar("xlsx", f)} data-testid="painel-exportar-xlsx"><FileSpreadsheet className="mr-1 h-4 w-4" />Excel</Button>
        <Button variant="outline" className="rounded-full" onClick={() => baixar("pdf", f)} data-testid="painel-exportar-pdf"><FileText className="mr-1 h-4 w-4" />PDF</Button>
      </PageHead>
      {op && <Card className="mb-4 flex flex-wrap items-end gap-3" data-testid="painel-filtros">
        <DateField className="w-40" label="De" value={f.de} onChange={s("de")} testid="painel-filtro-de" />
        <DateField className="w-40" label="Até" value={f.ate} onChange={s("ate")} testid="painel-filtro-ate" />
        <NativeSelect className="w-48" label="Produto" value={f.produto} onChange={s("produto")} placeholder="Todos" options={op.produtos.map((p) => ({ value: p.id, label: p.nome }))} testid="painel-filtro-produto" />
        <NativeSelect className="w-48" label="Interesse" value={f.interesse} onChange={s("interesse")} placeholder="Todos" options={(op.interesses || []).map((p) => ({ value: p.id, label: p.nome }))} testid="painel-filtro-interesse" />
        <NativeSelect className="w-48" label="Corretor" value={f.corretor} onChange={s("corretor")} placeholder="Todos" options={op.corretores.map((u) => ({ value: u.id, label: u.name }))} testid="painel-filtro-corretor" />
        {!!op.gerentes.length && <NativeSelect className="w-48" label="Equipe/gerente" value={f.gerente} onChange={s("gerente")} placeholder="Todas" options={op.gerentes.map((u) => ({ value: u.id, label: u.name }))} testid="painel-filtro-gerente" />}
        <NativeSelect className="w-44" label="Origem" value={f.origem} onChange={s("origem")} placeholder="Todas" options={op.origens.map((o) => ({ value: o, label: o }))} testid="painel-filtro-origem" />
      </Card>}
      <div className="mb-4 grid gap-3 sm:grid-cols-4 lg:grid-cols-7" data-testid="painel-funil">
        {d.funil.map((e, i) => (
          <Card key={e.etapa} className="p-4" data-testid={`funil-${e.etapa}`}>
            <p className="text-xs font-semibold uppercase text-muted-foreground">{e.label}</p>
            <Num v={e.n} onClick={() => abrir(e.etapa, e.label)} testid={`funil-n-${e.etapa}`} />
            {i > 0 && <p className="text-xs text-muted-foreground" data-testid={`funil-taxa-${e.etapa}`}>{pct(e.taxa)} da etapa anterior</p>}
          </Card>
        ))}
      </div>
      <Card className="mb-4 h-64 p-4">
        <ResponsiveContainer width="100%" height="100%"><BarChart data={d.funil} margin={{ left: -20 }}><XAxis dataKey="label" tick={{ fontSize: 11 }} /><YAxis allowDecimals={false} /><Tooltip /><Bar dataKey="n" fill="#166534" radius={[4, 4, 0, 0]} /></BarChart></ResponsiveContainer>
      </Card>
      <div className="mb-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        {[["sem_contato", "Leads sem contato", d.sem_contato], ["followups_vencidos", "Follow-ups vencidos", d.followups_vencidos], ["roleta", "Leads por roleta", d.por_roleta], ["plantao", "Leads por plantão", d.por_plantao]].map(([k, l, v]) => (
          <Card key={k} className="p-4" data-testid={`ind-${k}`}><p className="text-xs font-semibold uppercase text-muted-foreground">{l}</p><Num v={v} onClick={() => abrir(k, l)} testid={`ind-n-${k}`} /></Card>
        ))}
      </div>
      <div className="mb-4 grid gap-4 lg:grid-cols-2">
        <Card className="p-4" data-testid="painel-tempos"><p className="mb-2 font-semibold">Tempo médio entre etapas</p>
          <table className="w-full text-sm"><tbody>{d.tempos.map((t) => <tr key={t.de} className="border-t"><td className="py-1">{t.de} → {t.para}</td><td className="text-right font-semibold">{t.dias == null ? "—" : t.horas < 24 ? `${String(t.horas).replace(".", ",")} hora(s)` : `${String(t.dias).replace(".", ",")} dia(s)`}</td></tr>)}</tbody></table></Card>
        <Card className="p-4" data-testid="painel-canais"><p className="mb-2 font-semibold">Efetividade do follow-up por canal</p>
          {!d.efetividade_canal.length ? <p className="text-sm text-muted-foreground">Sem follow-ups no período.</p> : <table className="w-full text-sm"><tbody>{d.efetividade_canal.map((c) => <tr key={c.canal} className="border-t"><td className="py-1">{c.canal}</td><td>{c.leads} lead(s) · {c.agendaram} agendaram</td><td className="text-right font-semibold">{pct(c.efetividade)}</td></tr>)}</tbody></table>}
          <p className="mt-3 font-semibold">Visitas</p>
          <p className="text-sm" data-testid="painel-comparecimento">Compareceram {d.comparecimento.compareceu} × não compareceram {d.comparecimento.nao_compareceu} ({pct(d.comparecimento.taxa)})</p>
          <p className="mt-3 font-semibold">Avaliações → captações → imóveis vendidos</p>
          <p className="text-sm" data-testid="painel-avaliacoes">{d.avaliacoes.avaliacoes} → {d.avaliacoes.captacoes} → {d.avaliacoes.vendidos}</p>
        </Card>
      </div>
      <Card className="overflow-x-auto p-0" data-testid="painel-ranking">
        <p className="p-4 pb-0 font-semibold">Ranking de corretores por conversão</p>
        {!d.ranking.length ? <Empty>Sem leads no período.</Empty> : (
          <table className="w-full text-sm"><thead className="text-left text-xs uppercase text-muted-foreground"><tr><th className="p-2">#</th><th className="p-2">Corretor</th><th className="p-2">Leads</th><th className="p-2">Visitas</th><th className="p-2">Vendas</th><th className="p-2">Conversão</th></tr></thead>
            <tbody>{d.ranking.map((r, i) => (
              <tr key={r.corretor_id || i} className="border-t" data-testid={`ranking-${r.corretor_id || "sem"}`}><td className="p-2">{i + 1}</td><td className="p-2 font-semibold">{r.corretor}</td>
                <td className="p-2"><button className="underline" data-testid={`ranking-leads-${r.corretor_id || "sem"}`} onClick={() => abrir(`corretor:${r.corretor_id || "-"}`, `Leads de ${r.corretor}`)}>{r.leads}</button></td><td className="p-2">{r.visitas}</td><td className="p-2">{r.vendas}</td><td className="p-2 font-bold">{pct(r.conversao)}</td></tr>))}</tbody></table>)}
      </Card>
      {alvo && <ListaLeads alvo={alvo} f={f} onClose={() => setAlvo(null)} />}
      <LeadsPeriodo />
    </div>
  );
}

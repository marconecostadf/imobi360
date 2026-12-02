import { LimparFiltros } from "@/components/LimparFiltros";
import { useEffect, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { toast } from "sonner";
import { Calculator, MessageCircle, FileDown, Clock } from "lucide-react";
import { api, errMsg, fmtDateTime, maskPhone, openBlob } from "@/lib/api";
import { useAuth } from "@/context/Auth";
import { PageHead, Card, Empty, NativeSelect, Field } from "@/components/Kit";
import { DateInput } from "@/components/Inputs";
import { fillMsg, waUrl, getMensagens } from "@/components/WhatsAcesso";
import { LinksPainel } from "@/components/EnvioOrcamento";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
import { Sheet, SheetContent, SheetHeader, SheetTitle } from "@/components/ui/sheet";

const ST = {
  nova: { label: "Nova", cls: "border-amber-400 bg-amber-50" },
  em_elaboracao: { label: "Em elaboração", cls: "border-sky-400 bg-sky-50" },
  enviada: { label: "Enviada", cls: "border-emerald-500 bg-emerald-50" },
  cancelada: { label: "Cancelada", cls: "border-stone-300 bg-stone-100 opacity-70" },
};
const atrasada = (s) => ["nova", "em_elaboracao"].includes(s.status) && s.prazo_retorno && s.prazo_retorno < new Date().toISOString();

function Envio({ s, o, reload }) {
  const [txt, setTxt] = useState("");
  const [para, setPara] = useState(null);
  const abrir = async (alvo) => {
    const m = await getMensagens();
    setPara(alvo);
    setTxt(fillMsg(m.orcamento_whatsapp, { NOME_CLIENTE: s.cliente_nome.split(" ")[0], NOME_CORRETOR: s.corretor_nome, QUADRA: o.quadra, LOTE: o.lote, LOTEAMENTO: s.loteamento_nome,
      LINK_DO_ORCAMENTO: "{LINK_DO_ORCAMENTO}", TELEFONE_CORRETOR: maskPhone(s.corretor_phone) }));
  };
  const enviar = async () => {
    const numero = para === "cliente" ? s.cliente_telefone : s.corretor_phone;
    try {
      const { data } = await api.post(`/solicitacoes/${s.id}/envio`, { orcamento_id: o.id, para, numero });
      window.open(waUrl(numero, txt.split("{LINK_DO_ORCAMENTO}").join(data.url)), "_blank");
      toast.success("WhatsApp aberto — é só clicar em enviar"); setPara(null); reload();
    } catch (e) { toast.error(errMsg(e)); }
  };
  return (
    <div className="rounded-lg border p-3" data-testid={`sol-orc-${o.numero}`}>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="text-sm font-semibold">Simulação #{o.numero} · {o.quadra}/{o.lote} {o.status !== "valido" && <span className="text-xs text-amber-700">(aguardando aprovação de desconto)</span>}</p>
        <div className="flex gap-1">
          <Button size="sm" variant="ghost" onClick={() => openBlob(`/imprimir/orcamento/${o.id}`, true)} title="PDF" aria-label="PDF" data-testid={`sol-orc-pdf-${o.numero}`}><FileDown className="h-4 w-4" /></Button>
          <Button size="sm" className="bg-[#1fa855] hover:bg-[#168a45]" disabled={o.status !== "valido" || !s.cliente_telefone} onClick={() => abrir("cliente")} data-testid={`sol-whats-cliente-${o.numero}`}><MessageCircle className="mr-1 h-4 w-4" />Enviar por WhatsApp</Button>
          <Button size="sm" variant="outline" disabled={o.status !== "valido" || !s.corretor_phone} onClick={() => abrir("corretor")} data-testid={`sol-whats-corretor-${o.numero}`}>Ao corretor</Button>
        </div>
      </div>
      {para && (
        <div className="mt-2 space-y-2">
          <p className="text-xs text-muted-foreground">Para {para === "cliente" ? `${s.cliente_nome} (${maskPhone(s.cliente_telefone)})` : `${s.corretor_nome} (${maskPhone(s.corretor_phone)})`} — edite se quiser:</p>
          <Textarea rows={5} value={txt} onChange={(e) => setTxt(e.target.value)} data-testid="sol-whats-texto" />
          <Button size="sm" onClick={enviar} data-testid="sol-whats-abrir">Abrir WhatsApp</Button>
        </div>
      )}
    </div>
  );
}

function Detalhe({ id, onClose, onChange }) {
  const nav = useNavigate();
  const { can, user } = useAuth();
  const [s, setS] = useState(null);
  const load = () => api.get(`/solicitacoes/${id}`).then((r) => setS(r.data)).catch((e) => toast.error(errMsg(e)));
  useEffect(() => { id && load(); }, [id]); // eslint-disable-line
  const reload = () => { load(); onChange(); };
  const status = async (st) => { try { await api.post(`/solicitacoes/${id}/status`, { status: st }); reload(); } catch (e) { toast.error(errMsg(e)); } };
  const atende = can("solicitacoes.atender");
  return (
    <Sheet open={!!id} onOpenChange={onClose}>
      <SheetContent className="w-full overflow-y-auto sm:max-w-xl" data-testid="sol-detail-sheet">
        {s && (
          <div className="space-y-5">
            <SheetHeader><SheetTitle className="font-display text-2xl">#{s.numero} · {s.cliente_nome}</SheetTitle></SheetHeader>
            <span className={`rounded-full border px-3 py-1 text-xs font-bold ${ST[s.status].cls}`} data-testid="sol-detail-status">{ST[s.status].label}</span>
            <dl className="grid grid-cols-2 gap-3 text-sm">
              {[["Corretor", `${s.corretor_nome} · ${maskPhone(s.corretor_phone)}`], ["Cliente", maskPhone(s.cliente_telefone) || "-"], ["Loteamento", s.loteamento_nome], ["Lotes", s.lotes.map((l) => `${l.quadra}/${l.lote}`).join(", ")],
                ["Entrada", s.condicao.entrada || "-"], ["Prazo", s.condicao.prazo || "-"], ["Retorno até", s.prazo_retorno ? fmtDateTime(s.prazo_retorno) : "-"], ["SDR", s.sdr_nome || "Fila"]].map(([k, v]) => (
                <div key={k}><dt className="text-xs uppercase text-muted-foreground">{k}</dt><dd className="font-medium">{v}</dd></div>
              ))}
              {s.condicao.observacoes && <div className="col-span-2"><dt className="text-xs uppercase text-muted-foreground">Observações</dt><dd>{s.condicao.observacoes}</dd></div>}
            </dl>
            <div className="flex flex-wrap gap-2">
              {atende && s.status === "nova" && <Button size="sm" variant="outline" onClick={() => status("em_elaboracao")} data-testid="sol-assumir-btn">Assumir</Button>}
              {atende && !["enviada", "cancelada"].includes(s.status) && s.lote_ids.map((lid) => {
                const l = s.lotes.find((x) => x.id === lid);
                return <Button key={lid} size="sm" onClick={() => nav(`/orcamento/novo?sol=${s.id}&lote=${lid}`)} data-testid={`sol-montar-${lid}`}><Calculator className="mr-1 h-4 w-4" />Montar simulação {l.quadra}/{l.lote}</Button>;
              })}
              {!["enviada", "cancelada"].includes(s.status) && (atende || s.corretor_id === user.id) && <Button size="sm" variant="ghost" className="text-red-700" onClick={() => status("cancelada")} data-testid="sol-cancelar-btn">Cancelar</Button>}
            </div>
            {s.lote_ids.length > 1 && atende && <p className="text-xs text-muted-foreground">Mais de um lote: monte uma simulação por lote e envie-os juntos para o cliente comparar.</p>}
            {s.orcamentos.length > 0 && <section className="space-y-2"><h4 className="font-display font-semibold">Simulações</h4>{s.orcamentos.map((o) => (atende ? <Envio key={o.id} s={s} o={o} reload={reload} /> : (
              <Button key={o.id} variant="outline" size="sm" onClick={() => nav(`/orcamentos/${o.id}`)}>Simulação #{o.numero} · {o.quadra}/{o.lote}</Button>
            )))}</section>}
            <section><h4 className="mb-2 font-display font-semibold">Histórico</h4>
              <ol className="space-y-1.5 border-l pl-4 text-xs" data-testid="sol-historico">{[...s.historico].reverse().map((h, i) => <li key={i}><span className="text-muted-foreground">{fmtDateTime(h.data)} · {h.usuario}:</span> {h.descricao}</li>)}</ol>
            </section>
          </div>
        )}
      </SheetContent>
    </Sheet>
  );
}

function Painel() {
  const [p, setP] = useState(null);
  useEffect(() => { api.get("/solicitacoes-painel").then((r) => setP(r.data)).catch(() => {}); }, []);
  if (!p) return null;
  const Lista = ({ t, d }) => <Card className="p-4"><p className="mb-2 text-[11px] font-semibold uppercase text-muted-foreground">{t}</p>{Object.entries(d).map(([k, v]) => <p key={k} className="flex justify-between text-sm"><span>{k}</span><b className="tabular">{v}</b></p>)}{!Object.keys(d).length && <p className="text-sm text-muted-foreground">—</p>}</Card>;
  return (
    <div className="mb-6 grid gap-3 md:grid-cols-4" data-testid="sol-painel">
      <Card className="p-4"><p className="text-[11px] font-semibold uppercase text-muted-foreground">Tempo médio de atendimento</p><p className="font-display text-2xl font-bold" data-testid="sol-tempo-medio">{p.tempo_medio_min == null ? "-" : `${p.tempo_medio_min.toLocaleString("pt-BR")} min`}</p></Card>
      <Card className={`p-4 ${p.atrasadas ? "border-red-400 bg-red-50" : ""}`}><p className="text-[11px] font-semibold uppercase text-muted-foreground">Pendentes fora do prazo</p><p className="font-display text-2xl font-bold" data-testid="sol-atrasadas">{p.atrasadas}</p></Card>
      <Lista t="Por SDR" d={p.por_sdr} />
      <Lista t="Por corretor" d={p.por_corretor} />
    </div>
  );
}

export default function Solicitacoes() {
  const { can } = useAuth();
  const [sp] = useSearchParams();
  const [items, setItems] = useState([]);
  const [open, setOpen] = useState(sp.get("abrir"));
  const [f, setF] = useState({ corretor_id: "", loteamento_id: "", de: "", ate: "" });
  const [tick, setTick] = useState(0);
  useEffect(() => { api.get("/solicitacoes", { params: Object.fromEntries(Object.entries(f).filter(([, v]) => v)) }).then((r) => setItems(r.data)); }, [f, tick]);
  const atende = can("solicitacoes.atender");
  const cors = [...new Map(items.map((s) => [s.corretor_id, s.corretor_nome])).entries()];
  const lots = [...new Map(items.map((s) => [s.loteamento_id, s.loteamento_nome])).entries()];
  return (
    <div data-testid="solicitacoes-page">
      <PageHead title="Solicitações de simulação" sub={atende ? "Pedidos dos corretores: monte a simulação e envie ao cliente pelo WhatsApp." : "Seus pedidos de simulação ao SDR."} />
      {atende && <Painel key={tick} />}
      {atende && <LinksPainel />}
      <Card className="mb-4 grid grid-cols-2 gap-3 p-4 md:grid-cols-4">
        {atende && <NativeSelect label="Corretor" value={f.corretor_id} onChange={(v) => setF({ ...f, corretor_id: v })} options={cors.map(([value, label]) => ({ value, label }))} placeholder="Todos" testid="sol-filtro-corretor" />}
        <NativeSelect label="Loteamento" value={f.loteamento_id} onChange={(v) => setF({ ...f, loteamento_id: v })} options={lots.map(([value, label]) => ({ value, label }))} placeholder="Todos" testid="sol-filtro-loteamento" />
        <Field label="De"><DateInput value={f.de} onChange={(v) => setF({ ...f, de: v })} testid="sol-filtro-de" /></Field>
        <Field label="Até"><DateInput value={f.ate} onChange={(v) => setF({ ...f, ate: v })} testid="sol-filtro-ate" /></Field>
        <LimparFiltros testid="sol-limpar-filtros" ativo={Object.values(f).some(Boolean)} onClick={() => setF(Object.fromEntries(Object.keys(f).map((k) => [k, ""])))} />
      </Card>
      <div className="grid gap-4 lg:grid-cols-4">
        {Object.entries(ST).map(([k, st]) => {
          const col = items.filter((s) => s.status === k);
          return (
            <div key={k} data-testid={`sol-coluna-${k}`}>
              <p className="mb-2 text-xs font-bold uppercase tracking-wide text-muted-foreground">{st.label} · {col.length}</p>
              <div className="space-y-2">
                {col.map((s) => (
                  <button key={s.id} onClick={() => setOpen(s.id)} className={`tile w-full rounded-xl border-2 p-3 text-left ${st.cls}`} data-testid={`sol-card-${s.numero}`}>
                    <p className="font-semibold">#{s.numero} · {s.cliente_nome}</p>
                    <p className="text-xs">{s.loteamento_nome} · {s.lotes.map((l) => `${l.quadra}/${l.lote}`).join(", ")}</p>
                    <p className="mt-1 text-[11px] text-muted-foreground">{s.corretor_nome} · {fmtDateTime(s.created_at)}</p>
                    {atrasada(s) && <p className="mt-1 flex items-center gap-1 text-[11px] font-bold text-red-700"><Clock className="h-3 w-3" />Fora do prazo</p>}
                  </button>
                ))}
                {!col.length && <Empty>—</Empty>}
              </div>
            </div>
          );
        })}
      </div>
      <Detalhe id={open} onClose={() => setOpen(null)} onChange={() => setTick((t) => t + 1)} />
    </div>
  );
}

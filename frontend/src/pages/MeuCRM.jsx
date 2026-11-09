import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { toast } from "sonner";
import { Phone, MessageCircle, Settings2, Archive } from "lucide-react";
import { api, errMsg, maskPhone, fmtDateTime, digits } from "@/lib/api";
import { useAuth } from "@/context/Auth";
import { PageHead, Card, TextField, NativeSelect, Empty } from "@/components/Kit";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter } from "@/components/ui/dialog";
import LeadTimer from "@/components/LeadTimer";

const COR = { verde: "bg-emerald-500", amarelo: "bg-amber-400", vermelho: "bg-red-500" };
const CANAIS = [["ligacao", "Ligação"], ["whatsapp", "WhatsApp"], ["email", "E-mail"], ["visita", "Visita"]];
const local = (iso) => (iso ? new Date(new Date(iso).getTime() - new Date().getTimezoneOffset() * 6e4).toISOString().slice(0, 16) : "");

function CardLead({ ld, onOpen, onDrag }) {
  return (
    <div draggable onDragStart={(e) => { e.dataTransfer.setData("lead", ld.id); onDrag?.(ld.id); }} onClick={() => onOpen(ld)}
      className="cursor-pointer rounded-xl border bg-white p-3 text-sm shadow-sm transition-shadow hover:shadow-md" data-testid={`crm-card-${ld.id}`}>
      <div className="flex items-start justify-between gap-2">
        <p className="font-semibold leading-tight">{ld.nome}</p>
        {ld.followup_cor && <span className={`mt-1 h-2.5 w-2.5 shrink-0 rounded-full ${COR[ld.followup_cor]}`} title="Próximo follow-up" data-testid={`crm-fu-cor-${ld.id}`} />}
      </div>
      <p className="tabular text-xs text-muted-foreground">{maskPhone(ld.telefone)}</p>
      <p className="mt-1 text-xs">{ld.produto?.nome}{ld.tipo_imovel ? ` · ${ld.tipo_imovel}` : ""}</p>
      <p className="mt-1 text-[11px] text-muted-foreground">Último contato: {ld.ultimo_contato ? fmtDateTime(ld.ultimo_contato) : "—"}</p>
      <p className="text-[11px] text-muted-foreground">Próximo follow-up: {ld.proximo_followup ? fmtDateTime(ld.proximo_followup) : "—"}</p>
      {ld.corretor_nome && <p className="text-[11px] text-muted-foreground">{ld.corretor_nome}</p>}
      {ld.timer_restante_s != null && <div className="mt-1"><LeadTimer l={ld} testid={`crm-timer-${ld.id}`} /></div>}
    </div>
  );
}

function Detalhe({ ld, cfg, onClose, reload }) {
  const nav = useNavigate();
  const [nota, setNota] = useState("");
  const [perfil, setPerfil] = useState(ld.perfil_cliente || {});
  const [tipoIm, setTipoIm] = useState(ld.tipo_imovel || "");
  const [canal, setCanal] = useState("whatsapp");
  const [ctxt, setCtxt] = useState("");
  const [prox, setProx] = useState("");
  const [fu, setFu] = useState(local(ld.proximo_followup));
  const [vis, setVis] = useState({ inicio: "", local: ld.produto?.nome || "" });
  const [enc, setEnc] = useState({ motivo: "", texto: "" });
  const [full, setFull] = useState(null);
  useEffect(() => { api.get(`/leads/${ld.id}`).then((r) => setFull(r.data)).catch(() => {}); }, [ld.id]);
  const run = async (fn, ok) => { try { await fn(); toast.success(ok); reload(); api.get(`/leads/${ld.id}`).then((r) => setFull(r.data)).catch(() => {}); return true; } catch (e) { toast.error(errMsg(e)); return false; } };
  const tel = digits(ld.telefone);
  return (
    <Dialog open onOpenChange={onClose}>
      <DialogContent className="max-h-[90vh] max-w-3xl overflow-y-auto" data-testid="crm-detalhe">
        <DialogHeader><DialogTitle>{ld.nome} · {cfg.colunas.find((c) => c.id === (full?.crm_etapa || ld.crm_etapa))?.nome}</DialogTitle></DialogHeader>
        <div className="flex flex-wrap gap-2">
          <Button size="sm" variant="outline" asChild><a href={`tel:${tel}`} data-testid="crm-ligar"><Phone className="mr-1 h-4 w-4" />Ligar</a></Button>
          <Button size="sm" variant="outline" asChild><a href={`https://wa.me/55${tel}`} target="_blank" rel="noreferrer" data-testid="crm-whatsapp"><MessageCircle className="mr-1 h-4 w-4" />WhatsApp</a></Button>
          <Button size="sm" variant="outline" onClick={() => nav(`/orcamento/novo${ld.cliente_id ? `?cli=${ld.cliente_id}` : ""}`)} data-testid="crm-novo-orcamento">Novo orçamento</Button>
          <Button size="sm" variant="outline" onClick={() => nav(`/solicitacoes?lead=${ld.id}`)} data-testid="crm-solicitar-sdr">Solicitar orçamento ao SDR</Button>
          {!ld.cliente_id && <Button size="sm" variant="outline" onClick={() => nav(`/pessoas/novo?papel=cliente&lead=${ld.id}`)} data-testid="crm-converter">Converter em cliente</Button>}
          <NativeSelect className="w-44" label="" value={ld.crm_etapa} onChange={(v) => run(() => api.post(`/crm/leads/${ld.id}/etapa`, { etapa: v }), "Situação alterada").then(onClose)} options={cfg.colunas.map((c) => ({ value: c.id, label: c.nome }))} testid="crm-etapa-select" />
        </div>
        <div className="grid gap-4 md:grid-cols-2">
          <Card className="space-y-2 p-4">
            <h4 className="font-semibold">Follow-up</h4>
            <div className="grid gap-2 sm:grid-cols-2"><NativeSelect label="Canal" value={canal} onChange={setCanal} options={CANAIS.map(([v, l]) => ({ value: v, label: l }))} testid="crm-canal" />
              <TextField label="Próximo (opcional)" type="datetime-local" value={prox} onChange={setProx} testid="crm-proximo" /></div>
            <TextField label="O que foi conversado" value={ctxt} onChange={setCtxt} testid="crm-contato-texto" />
            <Button size="sm" onClick={() => run(() => api.post(`/crm/leads/${ld.id}/contato`, { canal, texto: ctxt, proximo: prox ? new Date(prox).toISOString() : null }), "Contato registrado")} data-testid="crm-registrar-contato">Registrar contato</Button>
            <div className="flex items-end gap-2"><TextField className="flex-1" label="Ajustar próximo follow-up" type="datetime-local" value={fu} onChange={setFu} testid="crm-ajustar-fu" />
              <Button size="sm" variant="outline" onClick={() => run(() => api.post(`/crm/leads/${ld.id}/followup`, { data: fu ? new Date(fu).toISOString() : null }), "Follow-up ajustado")} data-testid="crm-salvar-fu">Salvar</Button></div>
          </Card>
          <Card className="space-y-2 p-4">
            <h4 className="font-semibold">Agendar visita</h4>
            <TextField label="Data e horário" type="datetime-local" value={vis.inicio} onChange={(v) => setVis({ ...vis, inicio: v })} testid="crm-visita-inicio" />
            <TextField label="Local/produto" value={vis.local} onChange={(v) => setVis({ ...vis, local: v })} testid="crm-visita-local" />
            <Button size="sm" disabled={!vis.inicio} onClick={() => run(() => api.post(`/crm/leads/${ld.id}/visita`, { inicio: new Date(vis.inicio).toISOString(), local: vis.local }), "Visita agendada — imobiliária notificada")} data-testid="crm-agendar-visita">Agendar visita</Button>
            {(full?.agendamentos || []).filter((a) => a.tipo === "visita").slice(0, 3).map((a) => <p key={a.id} className="text-xs text-muted-foreground">{fmtDateTime(a.inicio)} · {a.status}</p>)}
          </Card>
          <Card className="space-y-2 p-4">
            <h4 className="font-semibold">Anotações e perfil do cliente</h4>
            <div className="grid grid-cols-2 gap-2">
              {[["renda", "Renda aprox."], ["entrada", "Entrada disponível"], ["regiao", "Região"], ["finalidade", "Finalidade"]].map(([k, l]) => <TextField key={k} label={l} value={perfil[k] || ""} onChange={(v) => setPerfil({ ...perfil, [k]: v })} testid={`crm-perfil-${k}`} />)}
              <NativeSelect label="Tipo de imóvel de interesse" value={tipoIm} onChange={setTipoIm} options={cfg.tipos_imovel} testid="crm-tipo-imovel" />
            </div>
            <TextField label="Nova anotação" value={nota} onChange={setNota} testid="crm-nota" />
            <Button size="sm" onClick={() => run(() => api.post(`/crm/leads/${ld.id}/anotacao`, { texto: nota, perfil, tipo_imovel: tipoIm }), "Anotação salva").then((ok) => ok && setNota(""))} data-testid="crm-salvar-nota">Salvar anotação/perfil</Button>
            <div className="max-h-32 space-y-1 overflow-auto">{[...(full?.observacoes || [])].reverse().map((o) => <p key={o.id} className="text-xs"><b>{fmtDateTime(o.data)}</b> {o.texto}</p>)}</div>
          </Card>
          <Card className="space-y-2 p-4">
            <h4 className="font-semibold">Encerrar atendimento</h4>
            <NativeSelect label="Motivo (obrigatório)" value={enc.motivo} onChange={(v) => setEnc({ ...enc, motivo: v })} options={cfg.motivos} testid="crm-motivo" />
            {enc.motivo === "Outro" && <TextField label="Descreva o motivo" value={enc.texto} onChange={(v) => setEnc({ ...enc, texto: v })} testid="crm-motivo-texto" />}
            <Button size="sm" variant="destructive" disabled={!enc.motivo} onClick={() => run(() => api.post(`/crm/leads/${ld.id}/encerrar`, enc), "Lead encerrado").then((ok) => ok && onClose())} data-testid="crm-encerrar">Encerrar</Button>
            <h4 className="pt-2 font-semibold">Histórico</h4>
            <div className="max-h-32 space-y-1 overflow-auto">{[...(full?.historico || [])].reverse().map((h, i) => <p key={i} className="text-xs"><b>{fmtDateTime(h.data)}</b> {h.descricao}</p>)}</div>
          </Card>
        </div>
      </DialogContent>
    </Dialog>
  );
}

function Encerrados({ cfg, corretores }) {
  const [f, setF] = useState({ motivo: "", corretor_id: "", de: "", ate: "" });
  const [d, setD] = useState({ leads: [], painel: [] });
  const [re, setRe] = useState(null);
  const load = () => api.get("/crm/encerrados", { params: Object.fromEntries(Object.entries(f).filter(([, v]) => v)) }).then((r) => setD(r.data));
  useEffect(() => { load(); }, [JSON.stringify(f)]); // eslint-disable-line
  const reativar = async (body) => {
    try {
      const { data } = await api.post(`/crm/leads/${re.id}/reativar`, body);
      toast.success(data.roleta ? `Reativado e enviado à roleta ${data.roleta}` : "Lead reativado"); setRe(null); load();
    } catch (e) {
      const det = e.response?.data?.detail;
      if (det?.code === "produto_nao_atendido" && window.confirm(`${det.message}. Atribuir mesmo assim?`)) return reativar({ ...body, confirmar_excecao: true });
      toast.error(errMsg(e));
    }
  };
  return (
    <div className="space-y-4" data-testid="crm-encerrados">
      <div className="flex flex-wrap gap-2">
        <NativeSelect className="w-56" label="Motivo" value={f.motivo} onChange={(v) => setF({ ...f, motivo: v })} options={cfg.motivos} placeholder="Todos" testid="enc-filtro-motivo" />
        <NativeSelect className="w-56" label="Corretor" value={f.corretor_id} onChange={(v) => setF({ ...f, corretor_id: v })} options={corretores.map((c) => ({ value: c.id, label: c.name }))} placeholder="Todos" testid="enc-filtro-corretor" />
        <TextField label="De" type="date" value={f.de} onChange={(v) => setF({ ...f, de: v })} testid="enc-de" />
        <TextField label="Até" type="date" value={f.ate} onChange={(v) => setF({ ...f, ate: v })} testid="enc-ate" />
      </div>
      <Card className="overflow-x-auto p-0" data-testid="enc-painel">
        <table className="w-full text-sm"><thead className="bg-secondary/60 text-left text-xs uppercase"><tr><th className="px-3 py-2">Corretor</th><th className="px-3 py-2">Total</th><th className="px-3 py-2">Motivos</th></tr></thead>
          <tbody>{d.painel.map((r) => <tr key={r.corretor_nome} className="border-t"><td className="px-3 py-2">{r.corretor_nome}</td><td className="px-3 py-2">{r.total}</td><td className="px-3 py-2 text-xs">{Object.entries(r.motivos).map(([m, n]) => `${m}: ${n}`).join(" · ")}</td></tr>)}</tbody></table>
      </Card>
      {d.leads.length === 0 ? <Empty>Nenhum lead encerrado.</Empty> : d.leads.map((ld) => (
        <Card key={ld.id} className="flex flex-wrap items-center justify-between gap-2 p-3 text-sm" data-testid={`enc-lead-${ld.id}`}>
          <div><b>{ld.nome}</b> · {ld.produto?.nome}<p className="text-xs text-muted-foreground">{ld.encerrado.motivo}{ld.encerrado.texto ? ` — ${ld.encerrado.texto}` : ""} · {fmtDateTime(ld.encerrado.em)} · {ld.encerrado.por_nome}</p></div>
          <Button size="sm" variant="outline" onClick={() => setRe(ld)} data-testid={`enc-reativar-${ld.id}`}>Reativar</Button>
        </Card>
      ))}
      <Dialog open={!!re} onOpenChange={() => setRe(null)}>
        <DialogContent data-testid="enc-reativar-dialog">
          <DialogHeader><DialogTitle>Reativar {re?.nome}</DialogTitle></DialogHeader>
          <NativeSelect label="Atribuir ao corretor" value={re?._c || ""} onChange={(v) => setRe({ ...re, _c: v })} options={corretores.map((c) => ({ value: c.id, label: c.name }))} testid="enc-reativar-corretor" />
          <DialogFooter>
            <Button variant="outline" onClick={() => reativar({ roleta: true })} data-testid="enc-reativar-roleta">Enviar à roleta</Button>
            <Button disabled={!re?._c} onClick={() => reativar({ corretor_id: re._c })} data-testid="enc-reativar-atribuir">Atribuir</Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}

function ConfigCRM({ cfg, onClose }) {
  const [c, setC] = useState({ ...cfg, motivosTxt: cfg.motivos.join("\n") });
  const save = async () => {
    try { await api.put("/crm/config", { ...c, motivos: c.motivosTxt.split("\n") }); toast.success("Configuração do CRM salva"); onClose(true); } catch (e) { toast.error(errMsg(e)); }
  };
  return (
    <Dialog open onOpenChange={() => onClose(false)}>
      <DialogContent className="max-h-[90vh] max-w-2xl overflow-y-auto" data-testid="crm-config-dialog">
        <DialogHeader><DialogTitle>Configurar CRM</DialogTitle></DialogHeader>
        <p className="text-xs font-semibold uppercase text-muted-foreground">Colunas e prazo de follow-up (dias)</p>
        {c.colunas.map((col, i) => (
          <div key={col.id} className="flex gap-2">
            <TextField className="flex-1" label="" value={col.nome} onChange={(v) => setC({ ...c, colunas: c.colunas.map((x, j) => (j === i ? { ...x, nome: v } : x)) })} testid={`crm-cfg-coluna-${i}`} />
            <TextField className="w-28" label="" type="number" value={c.prazos[col.id] ?? ""} onChange={(v) => setC({ ...c, prazos: { ...c.prazos, [col.id]: v } })} testid={`crm-cfg-prazo-${col.id}`} />
          </div>
        ))}
        <Button size="sm" variant="outline" onClick={() => setC({ ...c, colunas: [...c.colunas, { id: "", nome: "Nova coluna" }] })} data-testid="crm-cfg-add-coluna">Adicionar coluna</Button>
        <label className="text-xs font-semibold uppercase text-muted-foreground">Motivos de encerramento (um por linha)</label>
        <textarea className="min-h-32 rounded-md border p-2 text-sm" value={c.motivosTxt} onChange={(e) => setC({ ...c, motivosTxt: e.target.value })} data-testid="crm-cfg-motivos" />
        <div className="grid grid-cols-2 gap-2">
          <TextField label="Lembrete de visita no dia anterior (hora)" value={c.visita_dia_anterior_hora} onChange={(v) => setC({ ...c, visita_dia_anterior_hora: v })} testid="crm-cfg-vespera" />
          <TextField label="Lembrete de visita (horas antes)" type="number" value={c.visita_horas_antes} onChange={(v) => setC({ ...c, visita_horas_antes: v })} testid="crm-cfg-horas" />
          <TextField label="Antecipar follow-ups no plantão (até X dias)" type="number" value={c.antecipar_plantao_dias} onChange={(v) => setC({ ...c, antecipar_plantao_dias: v })} testid="crm-cfg-antecipar" />
          <TextField label="Avisar gerente após X dias de atraso" type="number" value={c.atraso_gerente_dias} onChange={(v) => setC({ ...c, atraso_gerente_dias: v })} testid="crm-cfg-atraso" />
        </div>
        <DialogFooter><Button onClick={save} data-testid="crm-cfg-salvar">Salvar</Button></DialogFooter>
      </DialogContent>
    </Dialog>
  );
}

function ResumoDia({ corr, abrir, versao }) {
  const [r, setR] = useState(null);
  const chave = `crm-resumo-${new Date().toISOString().slice(0, 10)}`;
  const [aberto, setAberto] = useState(() => localStorage.getItem(chave) !== "fechado");
  useEffect(() => { api.get("/crm/resumo-dia", { params: corr ? { corretor_id: corr } : {} }).then((x) => setR(x.data)).catch(() => {}); }, [corr, versao]);
  if (!r) return null;
  const tot = r.followups_hoje.length + r.atrasados.length + r.visitas_hoje.length;
  const toggle = () => { localStorage.setItem(chave, aberto ? "fechado" : "aberto"); setAberto(!aberto); };
  const hora = (s) => new Date(s).toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit", timeZone: "America/Sao_Paulo" });
  const Col = ({ titulo, cor, itens, render, testid }) => (
    <div className="min-w-0" data-testid={testid}>
      <p className={`mb-2 text-xs font-semibold uppercase tracking-wide ${cor}`}>{titulo} ({itens.length})</p>
      {itens.length === 0 ? <p className="text-xs text-muted-foreground">Nada por aqui.</p> : (
        <div className="max-h-48 space-y-1 overflow-auto">{itens.map(render)}</div>
      )}
    </div>
  );
  const Item = ({ id, children, testid }) => (
    <button type="button" onClick={() => abrir(id)} className="block w-full truncate rounded-lg px-2 py-1 text-left text-sm hover:bg-secondary" data-testid={testid}>{children}</button>
  );
  return (
    <Card className="mb-4 p-4" data-testid="crm-resumo-dia">
      <div className="flex items-center justify-between gap-2">
        <p className="font-display font-semibold">Resumo do dia · {new Date(r.data + "T12:00").toLocaleDateString("pt-BR", { weekday: "long", day: "2-digit", month: "2-digit" })}
          <span className="ml-2 text-sm font-normal text-muted-foreground" data-testid="crm-resumo-total">{tot === 0 ? "tudo em dia" : `${tot} item(ns)`}</span></p>
        <Button size="sm" variant="ghost" onClick={toggle} data-testid="crm-resumo-toggle">{aberto ? "Ocultar" : "Mostrar"}</Button>
      </div>
      {aberto && (
        <div className="mt-3 grid gap-4 md:grid-cols-3">
          <Col titulo="Atrasados" cor="text-red-700" itens={r.atrasados} testid="crm-resumo-atrasados"
            render={(x) => <Item key={x.id} id={x.id} testid={`resumo-atrasado-${x.id}`}><span className="mr-1 inline-block h-2 w-2 rounded-full bg-red-500" />{x.nome} · {x.dias_atraso} dia(s){x.corretor_nome && corr === "" ? ` · ${x.corretor_nome}` : ""}</Item>} />
          <Col titulo="Follow-ups de hoje" cor="text-amber-700" itens={r.followups_hoje} testid="crm-resumo-hoje"
            render={(x) => <Item key={x.id} id={x.id} testid={`resumo-hoje-${x.id}`}><span className="mr-1 inline-block h-2 w-2 rounded-full bg-amber-400" />{hora(x.proximo_followup)} · {x.nome} · {x.produto?.nome}</Item>} />
          <Col titulo="Visitas de hoje" cor="text-emerald-700" itens={r.visitas_hoje} testid="crm-resumo-visitas"
            render={(x) => <Item key={x.id} id={x.lead_id} testid={`resumo-visita-${x.id}`}><span className="mr-1 inline-block h-2 w-2 rounded-full bg-emerald-500" />{hora(x.inicio)} · {x.lead_nome} · {x.local || x.produto_nome}</Item>} />
        </div>
      )}
    </Card>
  );
}

export default function MeuCRM() {
  const { can, user } = useAuth();
  const [d, setD] = useState(null);
  const [aba, setAba] = useState("kanban");
  const [sel, setSel] = useState(null);
  const [corr, setCorr] = useState("");
  const [corretores, setCorretores] = useState([]);
  const [cfgOpen, setCfgOpen] = useState(false);
  const [tipos, setTipos] = useState([]);
  const equipe = can("leads.gerenciar") && user.role !== "SDR";
  const load = () => api.get("/crm", { params: corr ? { corretor_id: corr } : {} }).then((r) => setD(r.data)).catch((e) => toast.error(errMsg(e)));
  useEffect(() => { load(); }, [corr, aba]); // eslint-disable-line
  useEffect(() => {
    api.get("/crm/config").then((r) => setTipos(r.data.tipos_imovel));
    if (can("leads.gerenciar")) api.get("/leads-corretores").then((r) => setCorretores(r.data)).catch(() => {});
  }, []); // eslint-disable-line
  const mover = async (lid, etapa) => {
    const ld = d.leads.find((x) => x.id === lid);
    if (!ld || ld.crm_etapa === etapa) return;
    setD((x) => ({ ...x, leads: x.leads.map((l) => (l.id === lid ? { ...l, crm_etapa: etapa } : l)) }));
    try { await api.post(`/crm/leads/${lid}/etapa`, { etapa }); load(); } catch (e) { toast.error(errMsg(e)); load(); }
  };
  if (!d) return null;
  const cfg = { ...d.config, tipos_imovel: tipos };
  return (
    <div data-testid="meu-crm-page">
      <PageHead title="Meu CRM" sub="Arraste as caixinhas entre as situações (no celular, toque e escolha a situação). Verde: no prazo · Amarelo: vence hoje · Vermelho: atrasado.">
        {equipe && <NativeSelect className="w-56" label="" value={corr} onChange={setCorr} options={corretores.map((c) => ({ value: c.id, label: c.name }))} placeholder="Toda a equipe" testid="crm-filtro-corretor" />}
        {can("leads.gerenciar") && <Button variant={aba === "encerrados" ? "default" : "outline"} className="rounded-full" onClick={() => setAba(aba === "encerrados" ? "kanban" : "encerrados")} data-testid="crm-aba-encerrados"><Archive className="mr-1 h-4 w-4" />Encerrados</Button>}
        {can("config.gerenciar") && <Button variant="outline" className="rounded-full" onClick={() => setCfgOpen(true)} data-testid="crm-config-btn"><Settings2 className="mr-1 h-4 w-4" />Configurar</Button>}
      </PageHead>
      {aba === "encerrados" ? <Encerrados cfg={cfg} corretores={corretores} /> : (
        <>
        <ResumoDia corr={corr} versao={JSON.stringify(d.leads.map((l) => [l.id, l.proximo_followup, l.crm_etapa]))} abrir={(lid) => { const ld = d.leads.find((x) => x.id === lid); if (ld) setSel(ld); else toast.info("Lead fora do quadro atual"); }} />
        <div className="flex gap-3 overflow-x-auto pb-4" data-testid="crm-kanban">
          {cfg.colunas.map((col) => {
            const items = d.leads.filter((l) => l.crm_etapa === col.id);
            return (
              <div key={col.id} onDragOver={(e) => e.preventDefault()} onDrop={(e) => mover(e.dataTransfer.getData("lead"), col.id)}
                className="w-60 shrink-0 rounded-2xl bg-secondary/50 p-2 xl:w-auto xl:min-w-[11rem] xl:flex-1" data-testid={`crm-coluna-${col.id}`}>
                <p className="mb-2 px-1 text-xs font-semibold uppercase tracking-wide text-muted-foreground">{col.nome} <span className="ml-1">({items.length})</span></p>
                <div className="space-y-2">{items.map((ld) => <CardLead key={ld.id} ld={ld} onOpen={setSel} />)}</div>
              </div>
            );
          })}
        </div>
        </>
      )}
      {sel && <Detalhe ld={sel} cfg={cfg} onClose={() => { setSel(null); load(); }} reload={load} />}
      {cfgOpen && <ConfigCRM cfg={cfg} onClose={(ok) => { setCfgOpen(false); if (ok) load(); }} />}
    </div>
  );
}

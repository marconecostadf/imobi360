import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { ClipboardList } from "lucide-react";
import { Pendencias, Descartadas, Aprovadas, useTicketsResumo } from "@/components/AvalTickets";
import { toast } from "sonner";
import { api, errMsg, fmtDateTime, brl } from "@/lib/api";
import { useAuth } from "@/context/Auth";
import { PageHead, Card, TextField, NativeSelect, Empty } from "@/components/Kit";
import { DateField } from "@/components/Inputs";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter } from "@/components/ui/dialog";

const SIT = { agendada: "Agendada", confirmada: "Confirmada", realizada: "Realizada", reagendada: "Reagendada", cancelada: "Cancelada" };
const ST_CV = { aguardando: "Aguardando resposta", confirmado: "Confirmado", recusado: "Recusado" };
const TIPOS = ["lote", "casa", "apartamento", "chácara", "comercial", "outros"];
const NOVO = { proprietario: { nome: "", telefone: "", email: "" }, imovel: { tipo: "casa", situacao: "quitado" }, inicio: "", duracao_min: 60, convocar: false, convocados: [], mensagem: "" };

function Form({ a, onClose }) {
  const [f, setF] = useState(a ? { ...a, inicio: a.inicio ? new Date(a.inicio).toLocaleString("sv").slice(0, 16) : "", convocar: false, convocados: [] } : NOVO);
  const [sup, setSup] = useState([]);
  useEffect(() => { api.get("/avaliacoes/superiores").then((r) => setSup(r.data)).catch(() => {}); }, []);
  const P = (k) => (v) => setF({ ...f, proprietario: { ...f.proprietario, [k]: v } });
  const I = (k) => (v) => setF({ ...f, imovel: { ...f.imovel, [k]: v } });
  const cep = async (v) => { I("cep")(v); const d = v.replace(/\D/g, ""); if (d.length === 8) { try { const r = await fetch(`https://viacep.com.br/ws/${d}/json/`).then((x) => x.json()); if (!r.erro) setF((x) => ({ ...x, imovel: { ...x.imovel, cep: v, logradouro: r.logradouro, bairro: r.bairro, cidade: r.localidade, uf: r.uf } })); } catch { /* offline */ } } };
  const salvar = async () => { try { const body = { ...f, inicio: new Date(f.inicio).toISOString() }; a ? await api.put(`/avaliacoes/${a.id}`, body) : await api.post("/avaliacoes", body); toast.success("Avaliação salva"); onClose(true); } catch (e) { toast.error(errMsg(e)); } };
  const T = (l, k, o = {}) => <TextField label={l} value={f.imovel[k] ?? ""} onChange={I(k)} testid={`aval-${k}`} {...o} />;
  return (
    <Dialog open onOpenChange={() => onClose(false)}><DialogContent className="max-h-[90vh] max-w-3xl overflow-y-auto" data-testid="aval-form">
      <DialogHeader><DialogTitle>{a ? "Editar avaliação" : "Agendar avaliação"}</DialogTitle></DialogHeader>
      <p className="font-semibold">Proprietário/solicitante</p>
      <div className="grid gap-2 sm:grid-cols-3"><TextField label="Nome" value={f.proprietario.nome} onChange={P("nome")} testid="aval-prop-nome" />
        <TextField label="Telefone/WhatsApp (+55…)" value={f.proprietario.telefone} onChange={P("telefone")} testid="aval-prop-telefone" />
        <TextField label="E-mail (opcional)" value={f.proprietario.email} onChange={P("email")} testid="aval-prop-email" /></div>
      <p className="font-semibold">Imóvel</p>
      <div className="grid gap-2 sm:grid-cols-4">
        <NativeSelect label="Tipo" value={f.imovel.tipo} onChange={I("tipo")} options={TIPOS.map((t) => ({ value: t, label: t }))} testid="aval-tipo" />
        {T("CEP", "cep", { onChange: cep })}{T("Logradouro", "logradouro")}{T("Número", "numero")}{T("Bairro", "bairro")}{T("Cidade", "cidade")}{T("UF", "uf")}
        {T("Condomínio/empreendimento", "condominio")}{T("Quadra", "quadra")}{T("Lote/unidade", "lote")}{T("Área terreno (m²)", "area_terreno")}{T("Área construída (m²)", "area_construida")}
        {T("Quartos", "quartos")}{T("Suítes", "suites")}{T("Vagas", "vagas")}
        <NativeSelect label="Situação" value={f.imovel.situacao} onChange={I("situacao")} options={[["quitado", "Quitado"], ["financiado", "Financiado"], ["agio", "Ágio"]].map(([v, l]) => ({ value: v, label: l }))} testid="aval-situacao" />
        {T("Valor pretendido (R$)", "valor_pretendido")}</div>
      <TextField label="Observações" value={f.imovel.observacoes || ""} onChange={I("observacoes")} testid="aval-obs" />
      <p className="font-semibold">Agendamento</p>
      <div className="grid gap-2 sm:grid-cols-3"><DateField label="Data (dd/mm/aaaa)" value={(f.inicio || "").slice(0, 10)} onChange={(v) => setF({ ...f, inicio: `${v}T${(f.inicio || "").slice(11, 16) || "09:00"}` })} testid="aval-inicio" />
        <TextField label="Hora (hh:mm)" value={(f.inicio || "").slice(11, 16)} placeholder="hh:mm" onChange={(v) => { const d = v.replace(/\D/g, "").slice(0, 4); setF({ ...f, inicio: `${(f.inicio || "").slice(0, 10)}T${d.length > 2 ? `${d.slice(0, 2)}:${d.slice(2)}` : d}` }); }} testid="aval-hora" />
        <TextField label="Duração (min)" type="number" value={f.duracao_min} onChange={(v) => setF({ ...f, duracao_min: Number(v) })} testid="aval-duracao" /></div>
      <label className="flex items-center gap-2 font-semibold"><Checkbox checked={f.convocar} onCheckedChange={(v) => setF({ ...f, convocar: !!v })} data-testid="aval-convocar" />CONVOCAR SUPERIOR PARA ACOMPANHAR</label>
      {f.convocar && <div className="space-y-1 rounded-lg border p-2">{sup.map((s) => <label key={s.id} className="flex items-center gap-2 text-sm"><Checkbox checked={f.convocados.includes(s.id)} onCheckedChange={() => setF({ ...f, convocados: f.convocados.includes(s.id) ? f.convocados.filter((x) => x !== s.id) : [...f.convocados, s.id] })} data-testid={`aval-sup-${s.id}`} />{s.name} · {s.cargo}</label>)}
        <TextField label="Mensagem (opcional)" value={f.mensagem} onChange={(v) => setF({ ...f, mensagem: v })} testid="aval-mensagem" /></div>}
      <DialogFooter><Button onClick={salvar} data-testid="aval-salvar">Salvar</Button></DialogFooter>
    </DialogContent></Dialog>
  );
}

function Detalhe({ a, onClose, user }) {
  const [r, setR] = useState({ valor_avaliado: "", parecer: "", motivo: "" });
  const run = async (url, body, msg) => { try { const res = await api.post(`/avaliacoes/${a.id}/${url}`, body); toast.success(msg); onClose(true, res.data); } catch (e) { toast.error(errMsg(e)); } };
  const eu = a.convocados.find((c) => c.user_id === user.id);
  const end = [a.imovel.logradouro, a.imovel.numero, a.imovel.bairro, a.imovel.cidade, a.imovel.uf].filter(Boolean).join(", ");
  return (
    <Dialog open onOpenChange={() => onClose(false)}><DialogContent className="max-w-2xl" data-testid="aval-detalhe">
      <DialogHeader><DialogTitle>Avaliação · {SIT[a.situacao]} · {fmtDateTime(a.inicio)}</DialogTitle></DialogHeader>
      <Button className="w-fit rounded-full" onClick={() => { window.location.href = `/avaliacoes/${a.id}/ficha`; }} data-testid="aval-detalhe-avaliar"><ClipboardList className="mr-1 h-4 w-4" />{a.ficha_status === "concluida" ? "VER FICHA DE AVALIAÇÃO" : "AVALIAR"}</Button>
      <p className="text-sm">{a.proprietario.nome} · {a.proprietario.telefone} · {a.imovel.tipo} · <a className="text-primary underline" target="_blank" rel="noreferrer" href={`https://www.google.com/maps/search/?api=1&query=${encodeURIComponent(end)}`} data-testid="aval-mapa">{end || "sem endereço"}</a></p>
      <p className="text-sm">Corretor: {a.corretor_nome}{a.valor_avaliado ? ` · Valor avaliado ${brl(a.valor_avaliado)}` : ""}{a.parecer ? ` · Parecer: ${a.parecer}` : ""}</p>
      {a.convocados.map((c) => <p key={c.user_id} className="text-sm" data-testid={`aval-cv-${c.user_id}`}>{c.nome}: <b>{ST_CV[c.status]}</b>{c.motivo ? ` (${c.motivo})` : ""}{c.parecer ? ` · Parecer: ${c.parecer}` : ""}</p>)}
      {eu?.status === "aguardando" && <div className="flex flex-wrap gap-2"><Button onClick={() => run("resposta", { aceitar: true }, "Acompanhamento confirmado")} data-testid="aval-aceitar">ACEITAR</Button>
        <TextField label="Motivo da recusa (opcional)" value={r.motivo} onChange={(v) => setR({ ...r, motivo: v })} testid="aval-recusa-motivo" />
        <Button variant="outline" onClick={() => run("resposta", { aceitar: false, motivo: r.motivo }, "Recusa registrada")} data-testid="aval-recusar">RECUSAR</Button></div>}
      {a.situacao !== "realizada" && a.situacao !== "cancelada" && <div className="flex flex-wrap items-end gap-2 border-t pt-2">
        <Button variant="outline" onClick={() => run("situacao", { situacao: "confirmada" }, "Confirmada")} data-testid="aval-confirmar">Confirmada</Button>
        <TextField label="Valor avaliado" value={r.valor_avaliado} onChange={(v) => setR({ ...r, valor_avaliado: v })} testid="aval-valor" />
        <TextField label="Parecer" value={r.parecer} onChange={(v) => setR({ ...r, parecer: v })} testid="aval-parecer" />
        <Button onClick={() => run("situacao", { situacao: "realizada", valor_avaliado: Number(String(r.valor_avaliado).replace(/\./g, "").replace(",", ".")) || null, parecer: r.parecer }, "Realizada")} data-testid="aval-realizada">Realizada</Button>
        <TextField label="Motivo do cancelamento" value={r.motivo} onChange={(v) => setR({ ...r, motivo: v })} testid="aval-cancel-motivo" />
        <Button variant="destructive" onClick={() => run("situacao", { situacao: "cancelada", motivo: r.motivo }, "Cancelada")} data-testid="aval-cancelar">Cancelar</Button></div>}
      {a.situacao === "realizada" && <div className="flex flex-wrap items-end gap-2 border-t pt-2">
        <TextField label="Meu parecer" value={r.parecer} onChange={(v) => setR({ ...r, parecer: v })} testid="aval-meu-parecer" />
        <Button variant="outline" onClick={() => run("parecer", { parecer: r.parecer }, "Parecer registrado")} data-testid="aval-parecer-salvar">Registrar parecer</Button>
        <Button onClick={() => api.post(`/avaliacoes/${a.id}/captacao`).then((x) => { toast.success("Captação criada"); window.location.href = `/imoveis/${x.data.imovel_id}`; }).catch((e) => toast.error(errMsg(e)))} data-testid="aval-captacao">CONVERTER EM CAPTAÇÃO</Button></div>}
    </DialogContent></Dialog>
  );
}

export default function Avaliacoes() {
  const { user } = useAuth();
  const [itens, setItens] = useState([]);
  const [fl, setFl] = useState({ situacao: "", de: "", ate: "", corretor_id: "", com_superior: false });
  const [form, setForm] = useState(null);
  const [det, setDet] = useState(null);
  const [cal, setCal] = useState(false);
  const [escolher, setEscolher] = useState(false);
  const nav = useNavigate();
  const [aba, setAba] = useState(new URLSearchParams(window.location.search).get("aba") || "lista");
  const rs = useTicketsResumo();
  const [nPend, setNPend] = useState(null);
  const load = () => api.get("/avaliacoes", { params: Object.fromEntries(Object.entries(fl).filter(([, v]) => v)) }).then((r) => {
    setItens(r.data); const id = new URLSearchParams(window.location.search).get("id"); if (id && !det) { const x = r.data.find((a) => a.id === id); if (x) setDet(x); } }).catch((e) => toast.error(errMsg(e)));
  useEffect(() => { load(); }, [fl]); // eslint-disable-line
  const dias = [...new Set(itens.map((a) => new Date(a.inicio).toLocaleDateString("pt-BR")))];
  const linha = (a) => (
    <div key={a.id} className="flex items-stretch gap-2">
    <button onClick={() => setDet(a)} className={`block w-full rounded-lg border p-3 text-left text-sm ${a.convocado_por_mim ? "border-2 border-amber-500 bg-amber-50" : ""}`} data-testid={`aval-item-${a.id}`}>
      <b>{fmtDateTime(a.inicio)}</b> · {SIT[a.situacao]} · {[a.imovel.tipo, [a.imovel.bairro, a.imovel.cidade].filter(Boolean).join(" "), a.proprietario.nome].filter(Boolean).join(" · ")} · {a.corretor_nome}{a.convocados.length ? ` · ${a.convocados.length} superior(es)` : ""}{a.convocado_por_mim ? " · você foi convocado" : ""}{a.ficha_status === "concluida" ? " · ficha concluída" : ""}
    </button>
    {a.situacao !== "cancelada" && <Button variant="outline" className="h-auto shrink-0" onClick={() => nav(`/avaliacoes/${a.id}/ficha`)} data-testid={`aval-avaliar-${a.id}`}><ClipboardList className="mr-1 h-4 w-4" />AVALIAR</Button>}
    </div>);
  return (
    <div data-testid="avaliacoes-page">
      <PageHead title="Avaliações" sub="Agendamentos de avaliação de imóvel, com acompanhamento de superior.">
        <Button variant="outline" className="rounded-full" onClick={() => setCal(!cal)} data-testid="aval-toggle-cal">{cal ? "Lista" : "Calendário"}</Button>
        <Button className="rounded-full" onClick={() => setForm("novo")} data-testid="aval-novo">Agendar avaliação</Button>
        <Button className="rounded-full bg-amber-600 hover:bg-amber-700" onClick={() => setEscolher(true)} data-testid="aval-avaliar-btn"><ClipboardList className="mr-1 h-4 w-4" />AVALIAR</Button>
      </PageHead>
      <div className="mb-4 flex flex-wrap gap-2" data-testid="aval-abas">
        {[["lista", "Avaliações"], ["pendencias", `Pendências – preço a estudar (${nPend ?? rs.abertos})`], ["descartadas", "Descartadas"], ["aprovadas", "Aprovadas como captação"]].map(([k, l]) => (
          <button key={k} onClick={() => setAba(k)} className={`rounded-full border px-4 py-1.5 text-sm font-semibold ${aba === k ? "bg-primary text-primary-foreground" : "bg-card"} ${k === "pendencias" && rs.atrasados ? "border-red-500" : ""}`} data-testid={`aval-aba-${k}`}>{l}</button>))}
      </div>
      {aba === "pendencias" && <Pendencias onCount={setNPend} />}
      {aba === "descartadas" && <Descartadas />}
      {aba === "aprovadas" && <Aprovadas />}
      {aba === "lista" && <>
      <Card className="mb-4 flex flex-wrap items-end gap-2">
        <NativeSelect label="Situação" value={fl.situacao} onChange={(v) => setFl({ ...fl, situacao: v })} options={Object.entries(SIT).map(([v, l]) => ({ value: v, label: l }))} placeholder="Todas" testid="aval-f-situacao" />
        <DateField label="De" value={fl.de} onChange={(v) => setFl({ ...fl, de: v })} testid="aval-f-de" /><DateField label="Até" value={fl.ate} onChange={(v) => setFl({ ...fl, ate: v })} testid="aval-f-ate" />
        <label className="flex items-center gap-2 pb-2 text-sm"><Checkbox checked={fl.com_superior} onCheckedChange={(v) => setFl({ ...fl, com_superior: !!v })} data-testid="aval-f-superior" />Com acompanhamento de superior</label>
      </Card>
      {!itens.length ? <Empty>Nenhuma avaliação.</Empty> : cal ? dias.map((d) => <Card key={d} className="mb-2" data-testid={`aval-dia-${d}`}><p className="mb-1 font-semibold">{d}</p><div className="space-y-1">{itens.filter((a) => new Date(a.inicio).toLocaleDateString("pt-BR") === d).map(linha)}</div></Card>)
        : <div className="space-y-2">{[...itens].sort((a, b) => b.convocado_por_mim - a.convocado_por_mim).map(linha)}</div>}
      </>}
      <Dialog open={escolher} onOpenChange={setEscolher}><DialogContent className="max-w-lg" data-testid="aval-escolher"><DialogHeader><DialogTitle>Qual avaliação você vai fazer?</DialogTitle></DialogHeader>
        <div className="max-h-[60vh] space-y-1 overflow-auto">{itens.filter((a) => a.situacao !== "cancelada").map((a) => <button key={a.id} onClick={() => nav(`/avaliacoes/${a.id}/ficha`)} className="block w-full rounded-lg border p-2 text-left text-sm hover:bg-secondary" data-testid={`aval-escolher-${a.id}`}><b>{a.proprietario.nome}</b> · {fmtDateTime(a.inicio)} · {SIT[a.situacao]}{a.ficha_status === "concluida" ? " · ficha concluída" : ""}</button>)}
          {!itens.some((a) => a.situacao !== "cancelada") && <p className="text-sm text-muted-foreground">Nenhuma avaliação agendada. Use "Agendar avaliação" primeiro.</p>}</div></DialogContent></Dialog>
      {form && <Form a={form === "novo" ? null : form} onClose={(ok) => { setForm(null); if (ok) load(); }} />}
      {det && <Detalhe a={det} user={user} onClose={(ok, novo) => { setDet(ok && novo ? novo : null); if (ok) load(); }} />}
    </div>
  );
}

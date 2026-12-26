import { useEffect, useRef, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { toast } from "sonner";
import { Camera, KeyRound, Eye, Send, Undo2 } from "lucide-react";
import { api, errMsg, fmtDateTime, BASE, toE164 } from "@/lib/api";
import { getToken } from "@/lib/session";
import { useAuth } from "@/context/Auth";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import { Dialog, DialogContent, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { PageHead, Card, TextField, NativeSelect, Empty } from "@/components/Kit";
import { DateField } from "@/components/Inputs";
import { MatCadastro, MatDevolver, MatHistorico, MatPainel, MatRetirar, MatRetiradaFeita, MatTransferir } from "@/components/Materiais";

const SIT_CLS = { aguardando: "bg-amber-100 text-amber-900", confirmada: "bg-sky-100 text-sky-900", atrasada: "bg-red-600 text-white", devolvida: "bg-emerald-100 text-emerald-900", devolvida_pendencia: "bg-orange-100 text-orange-900" };
const MOTIVOS = ["visita", "vistoria", "avaliação", "manutenção", "outro"];
const authUrl = (p) => `${BASE}/api${p}?auth=${getToken()}`;
const itensTxt = (i) => [i.chaves || !(i.tags || i.controles) ? `${i.chaves} chave(s)` : "", i.tags ? `${i.tags} tag(s)` : "", i.controles ? `${i.controles} controle(s)` : ""].filter(Boolean).join(", ");
const resta = (prazo) => { const m = Math.round((new Date(prazo) - Date.now()) / 60000); const a = Math.abs(m); const t = a >= 1440 ? `${Math.floor(a / 1440)}d ${Math.floor((a % 1440) / 60)}h` : `${Math.floor(a / 60)}h ${a % 60}min`; return m >= 0 ? `faltam ${t}` : `atraso de ${t}`; };

export function SitBadge({ s, rot, testid }) { return <span className={`rounded-full px-2 py-0.5 text-[11px] font-semibold ${SIT_CLS[s]}`} data-testid={testid}>{rot}</span>; }

// Câmera ao vivo (não aceita arquivo da galeria).
export function Selfie({ onFoto, label = "6. SELFIE OBRIGATÓRIA (câmera)" }) {
  const v = useRef(null);
  const [on, setOn] = useState(false);
  const [prev, setPrev] = useState(null);
  const abrir = async () => {
    try { const s = await navigator.mediaDevices.getUserMedia({ video: { facingMode: "user" } }); v.current.srcObject = s; await v.current.play(); setOn(true); } catch { toast.error("Não foi possível abrir a câmera: permita o acesso"); }
  };
  const tirar = () => {
    const c = document.createElement("canvas"); c.width = v.current.videoWidth; c.height = v.current.videoHeight; c.getContext("2d").drawImage(v.current, 0, 0);
    c.toBlob((b) => { setPrev(URL.createObjectURL(b)); onFoto(b); v.current.srcObject.getTracks().forEach((t) => t.stop()); setOn(false); }, "image/jpeg", 0.8);
  };
  return (
    <div className="space-y-2" data-testid="chaves-selfie">
      <p className="text-xs font-semibold">{label}</p>
      <video ref={v} className={`h-48 rounded bg-black ${on ? "" : "hidden"}`} playsInline muted />
      {prev && !on && <img src={prev} alt="selfie" className="h-32 rounded" data-testid="chaves-selfie-previa" />}
      <div className="flex gap-2">{!on ? <Button type="button" variant="outline" onClick={abrir} data-testid="chaves-selfie-abrir"><Camera className="mr-1 h-4 w-4" />{prev ? "Tirar outra" : "Abrir câmera"}</Button>
        : <Button type="button" onClick={tirar} data-testid="chaves-selfie-tirar">Tirar selfie</Button>}</div>
    </div>
  );
}

function Retirar({ cfg, onFeito }) {
  const { user } = useAuth();
  const [q, setQ] = useState("");
  const [kits, setKits] = useState([]);
  const [kit, setKit] = useState(null);
  const [cors, setCors] = useState([]);
  const [f, setF] = useState({ tipo: "corretor", corretor_id: "", cliente: { nome: "", cpf: "", telefone: "" }, motivo: "visita", motivo_obs: "", prazo_h: cfg.prazo_padrao_h });
  const [itens, setItens] = useState(null);
  const [foto, setFoto] = useState(null);
  const [busy, setBusy] = useState(false);
  useEffect(() => { api.get("/chaves/kits", { params: { q, disponiveis: true } }).then((r) => setKits(r.data)).catch(() => {}); }, [q]);
  useEffect(() => { if (cfg.responsavel) api.get("/chaves/corretores").then((r) => setCors(r.data)).catch(() => {}); }, [cfg.responsavel]);
  const escolher = (k) => { setKit(k); setItens({ chaves: k.qtd_chaves, tags: k.qtd_tag, controles: k.qtd_controle, enviar_senhas: k.tem_senhas }); };
  const limite = new Date(Date.now() + Number(f.prazo_h || 0) * 36e5);
  const salvar = async () => {
    if (!foto) return toast.error("Tire a selfie pela câmera");
    const fd = new FormData();
    fd.append("dados", JSON.stringify({ ...f, kit_id: kit.id, itens, selfie_origem: "camera", cliente: f.tipo === "cliente" ? { ...f.cliente, telefone: f.cliente.telefone.startsWith("+") ? f.cliente.telefone : toE164(f.cliente.telefone) || f.cliente.telefone } : null }));
    fd.append("selfie", foto, "selfie.jpg");
    setBusy(true);
    try { const { data } = await api.post("/chaves/retiradas", fd); toast.success("Retirada registrada: aguardando confirmação"); setKit(null); setFoto(null); onFeito(data); } catch (e) { toast.error(errMsg(e)); } finally { setBusy(false); }
  };
  if (!kit) return (
    <Card className="space-y-2 p-4"><p className="text-xs font-semibold">1. Imóvel (somente kits disponíveis)</p>
      <TextField label="Buscar por endereço, código ou proprietário" value={q} onChange={setQ} testid="chaves-busca-imovel" />
      {!kits.length ? <Empty>Nenhum kit disponível.</Empty> : kits.map((k) => <button key={k.id} onClick={() => escolher(k)} className="block w-full rounded border p-2 text-left text-sm hover:bg-secondary" data-testid={`chaves-kit-op-${k.id}`}>
        <b>{k.imovel_nome}</b> · kit {k.codigo}{k.proprietario ? ` · ${k.proprietario}` : ""}<span className="block text-xs text-muted-foreground">{itensTxt({ chaves: k.qtd_chaves, tags: k.qtd_tag, controles: k.qtd_controle })}{k.tem_senhas ? ` · ${k.senhas.length} senha(s)` : ""} · {k.local_guarda}</span></button>)}
    </Card>);
  return (
    <Card className="space-y-4 p-4" data-testid="chaves-retirar-form">
      <p className="text-sm"><b>{kit.imovel_nome}</b> · kit {kit.codigo} <button className="ml-2 text-xs underline" onClick={() => setKit(null)} data-testid="chaves-trocar-imovel">trocar</button></p>
      <div className="space-y-2"><p className="text-xs font-semibold">2. Quem está retirando</p>
        <div className="flex gap-2">{[["corretor", "Corretor"], ["cliente", "Cliente/terceiro"]].map(([v, l]) => <Button key={v} size="sm" variant={f.tipo === v ? "default" : "outline"} onClick={() => setF({ ...f, tipo: v })} data-testid={`chaves-tipo-${v}`}>{l}</Button>)}</div>
        {cfg.responsavel && <NativeSelect className="max-w-sm" label={f.tipo === "cliente" ? "Corretor responsável" : "Corretor"} value={f.corretor_id} onChange={(v) => setF({ ...f, corretor_id: v })} placeholder={`${user.name} (eu)`} options={cors.map((c) => ({ value: c.id, label: c.name }))} testid="chaves-corretor" />}
        {f.tipo === "cliente" && <div className="grid gap-2 md:grid-cols-3">
          <TextField label="Nome *" value={f.cliente.nome} onChange={(v) => setF({ ...f, cliente: { ...f.cliente, nome: v } })} testid="chaves-cliente-nome" />
          <TextField label="CPF (opcional)" value={f.cliente.cpf} onChange={(v) => setF({ ...f, cliente: { ...f.cliente, cpf: v } })} testid="chaves-cliente-cpf" />
          <TextField label="Telefone/WhatsApp * (com DDD ou +DDI)" value={f.cliente.telefone} onChange={(v) => setF({ ...f, cliente: { ...f.cliente, telefone: v } })} testid="chaves-cliente-telefone" /></div>}
      </div>
      <div className="space-y-2"><p className="text-xs font-semibold">3. Itens retirados</p>
        <div className="grid grid-cols-3 gap-2 md:w-1/2">
          <TextField label={`Chaves (de ${kit.qtd_chaves})`} type="number" value={itens.chaves} onChange={(v) => setItens({ ...itens, chaves: Number(v) })} testid="chaves-itens-chaves" />
          {kit.tem_tag && <TextField label={`Tags (de ${kit.qtd_tag})`} type="number" value={itens.tags} onChange={(v) => setItens({ ...itens, tags: Number(v) })} testid="chaves-itens-tags" />}
          {kit.tem_controle && <TextField label={`Controles (de ${kit.qtd_controle})`} type="number" value={itens.controles} onChange={(v) => setItens({ ...itens, controles: Number(v) })} testid="chaves-itens-controles" />}
        </div>
        {kit.tem_senhas && <label className="flex items-center gap-2 text-sm"><Checkbox checked={itens.enviar_senhas} onCheckedChange={(c) => setItens({ ...itens, enviar_senhas: !!c })} data-testid="chaves-enviar-senhas" />Enviar as senhas de acesso por WhatsApp (somente após a confirmação)</label>}
      </div>
      <div className="grid gap-2 md:grid-cols-3">
        <NativeSelect label="4. Motivo" value={f.motivo} onChange={(v) => setF({ ...f, motivo: v })} options={MOTIVOS.map((m) => ({ value: m, label: m }))} testid="chaves-motivo" />
        <TextField label="Lead/visita vinculada (opcional)" value={f.motivo_obs} onChange={(v) => setF({ ...f, motivo_obs: v })} testid="chaves-motivo-obs" />
        <div><TextField label={`5. Prazo de devolução (horas, máx. ${cfg.prazo_max_h})`} type="number" value={f.prazo_h} onChange={(v) => setF({ ...f, prazo_h: v })} testid="chaves-prazo" />
          <p className="text-xs text-muted-foreground" data-testid="chaves-prazo-limite">Devolver até {limite.toLocaleString("pt-BR", { dateStyle: "short", timeStyle: "short" })}</p></div>
      </div>
      <Selfie onFoto={setFoto} />
      <Button onClick={salvar} disabled={busy} data-testid="chaves-retirar-salvar">Registrar retirada</Button>
    </Card>
  );
}

function Mensagens({ r, reload }) {
  const abrir = async (m) => {
    const w = window.open("about:blank", "_blank");
    try { const { data } = await api.post(`/chaves/retiradas/${r.id}/mensagens/${m.id}/abrir`); if (w) w.location.href = data.url; else window.location.href = data.url; reload(); } catch (e) { w?.close(); toast.error(errMsg(e)); }
  };
  const ROT = { confirmacao: "Confirmação (link)", senhas: "Senhas de acesso", lembrete: "Lembrete", cobranca: "Cobrança", devolucao: "Devolução registrada" };
  return <div className="space-y-1" data-testid="chaves-mensagens">{(r.mensagens || []).map((m) => (
    <div key={m.id} className="flex flex-wrap items-center justify-between gap-2 rounded border p-2 text-xs" data-testid={`chaves-msg-${m.id}`}>
      <span><b>{ROT[m.tipo]}</b> · {fmtDateTime(m.criada_em)} · {m.para} · {m.enviada_em ? `enviada ${fmtDateTime(m.enviada_em)} por ${m.enviada_por}` : <b className="text-amber-700">pendente de envio</b>}
        {m.texto && <span className="block whitespace-pre-wrap text-muted-foreground">{m.texto}</span>}{m.tipo === "senhas" && <span className="block text-muted-foreground">(conteúdo protegido)</span>}</span>
      <Button size="sm" variant={m.enviada_em ? "outline" : "default"} onClick={() => abrir(m)} data-testid={`chaves-msg-enviar-${m.id}`}><Send className="mr-1 h-3 w-3" />Enviar pelo WhatsApp</Button>
    </div>))}</div>;
}

export function DetalheRetirada({ id, onClose, onChange }) {
  const [r, setR] = useState(null);
  const load = () => api.get(`/chaves/retiradas/${id}`).then((x) => setR(x.data)).catch((e) => toast.error(errMsg(e)));
  useEffect(() => { load(); }, [id]); // eslint-disable-line
  return (
    <Dialog open onOpenChange={onClose}><DialogContent className="max-h-[90vh] max-w-3xl overflow-y-auto" data-testid="chaves-detalhe">
      {r && <><DialogHeader><DialogTitle>{r.imovel_nome}</DialogTitle></DialogHeader>
        <p className="text-sm"><SitBadge s={r.situacao} rot={r.situacao_rotulo} testid="chaves-detalhe-situacao" /> · {r.tipo === "cliente" ? `Cliente ${r.retirante_nome} (corretor ${r.corretor_nome})` : r.retirante_nome} · {r.telefone_e164}</p>
        <p className="text-sm">Itens: {itensTxt(r.itens)}{r.itens.enviar_senhas ? " · senhas por WhatsApp" : ""} · motivo {r.motivo} · retirada {fmtDateTime(r.retirada_em)} · prazo {fmtDateTime(r.prazo)}{r.confirmada_em ? ` · confirmada ${fmtDateTime(r.confirmada_em)}` : ""}</p>
        {r.pendencias && <p className="text-sm font-semibold text-orange-700" data-testid="chaves-detalhe-pendencias">Pendente: {itensTxt(r.pendencias)}</p>}
        {r.devolucao && <p className="text-sm">Devolução: {fmtDateTime(r.devolucao.em)} por {r.devolucao.por} · {itensTxt(r.devolucao.itens)}{r.devolucao.atraso_min ? ` · atraso ${Math.floor(r.devolucao.atraso_min / 60)}h ${r.devolucao.atraso_min % 60}min` : " · no prazo"}</p>}
        {r.tem_selfie && <img src={authUrl(`/chaves/retiradas/${r.id}/selfie`)} alt="selfie" className="h-40 rounded" data-testid="chaves-detalhe-selfie" />}
        <Mensagens r={r} reload={() => { load(); onChange?.(); }} />
        {r.visualizacoes?.length > 0 && <p className="text-xs" data-testid="chaves-detalhe-visualizacoes">Senhas visualizadas: {r.visualizacoes.map((v) => `${v.descricao} por ${v.por} em ${fmtDateTime(v.em)}`).join("; ")}</p>}
      </>}
    </DialogContent></Dialog>
  );
}

function Devolver({ r, onClose, onFeito }) {
  const base = r.pendencias || r.itens;
  const [f, setF] = useState({ chaves: base.chaves, tags: base.tags, controles: base.controles, observacao: "" });
  const [res, setRes] = useState(null);
  const salvar = async () => { try { const { data } = await api.post(`/chaves/retiradas/${r.id}/devolver`, f); setRes(data); onFeito(); } catch (e) { toast.error(errMsg(e)); } };
  return (
    <Dialog open onOpenChange={onClose}><DialogContent data-testid="chaves-devolver-dialog"><DialogHeader><DialogTitle>Devolver · {r.imovel_nome}</DialogTitle></DialogHeader>
      {!res ? <>
        <p className="text-sm">Retirado{r.pendencias ? " (pendente)" : ""}: {itensTxt(base)}</p>
        <div className="grid grid-cols-3 gap-2">{[["chaves", "Chaves"], ["tags", "Tags"], ["controles", "Controles"]].map(([k, l]) => <TextField key={k} label={`${l} devolvidas`} type="number" value={f[k]} onChange={(v) => setF({ ...f, [k]: Number(v) })} testid={`chaves-dev-${k}`} />)}</div>
        <TextField label="Observação" value={f.observacao} onChange={(v) => setF({ ...f, observacao: v })} testid="chaves-dev-obs" />
        <Button onClick={salvar} data-testid="chaves-dev-salvar"><Undo2 className="mr-1 h-4 w-4" />Registrar devolução</Button>
      </> : <div className="space-y-2" data-testid="chaves-dev-resultado"><p className="font-semibold">{res.situacao_rotulo}{res.pendencias ? ` – falta: ${itensTxt(res.pendencias)}` : ""}</p>
        {res.atraso_min > 0 && <p className="text-sm">Atraso: {Math.floor(res.atraso_min / 60)}h {res.atraso_min % 60}min</p>}
        {res.alerta_senhas && <p className="rounded bg-amber-100 p-2 text-sm font-semibold text-amber-900" data-testid="chaves-dev-alerta-senhas">{res.alerta_senhas}</p>}
        <p className="text-xs text-muted-foreground">A mensagem "Devolução registrada" ficou pronta no detalhe da retirada para "Enviar pelo WhatsApp".</p></div>}
    </DialogContent></Dialog>
  );
}

function Lista({ itens, resp, reload, abrir, testid }) {
  const [dev, setDev] = useState(null);
  const cobrar = async (r) => { try { await api.post(`/chaves/retiradas/${r.id}/cobrar`); toast.success("Cobrança pronta: envie pelo WhatsApp no detalhe"); abrir(r.id); } catch (e) { toast.error(errMsg(e)); } };
  if (!itens.length) return <Empty>Nenhuma retirada.</Empty>;
  return (<div className="overflow-x-auto"><table className="w-full text-sm" data-testid={testid}>
    <thead><tr className="bg-secondary text-left text-xs">{["Imóvel", "Quem retirou", "Itens", "Prazo", "Situação", "Ações"].map((h) => <th key={h} className="p-2">{h}</th>)}</tr></thead>
    <tbody>{itens.map((r) => { const at = r.situacao === "atrasada"; return (
      <tr key={r.id} className={`border-t ${at ? "bg-red-50 text-red-800" : ""}`} data-testid={`chaves-ret-${r.id}`}>
        <td className="p-2">{r.imovel_nome}<span className="block text-xs text-muted-foreground">kit {r.kit_codigo}</span></td>
        <td className="p-2">{r.retirante_nome}{r.tipo === "cliente" && <span className="block text-xs">cliente · corretor {r.corretor_nome}</span>}</td>
        <td className="p-2 text-xs">{itensTxt(r.pendencias || r.itens)}</td>
        <td className="p-2 text-xs">{fmtDateTime(r.prazo)}{["aguardando", "confirmada", "atrasada"].includes(r.situacao) && <b className="block">{resta(r.prazo)}</b>}</td>
        <td className="p-2"><SitBadge s={r.situacao} rot={r.situacao_rotulo} testid={`chaves-ret-sit-${r.id}`} /></td>
        <td className="space-x-1 whitespace-nowrap p-2">
          <Button size="sm" variant="outline" onClick={() => abrir(r.id)} data-testid={`chaves-ret-ver-${r.id}`}><Eye className="mr-1 h-3 w-3" />Ver / selfie</Button>
          {resp && !["devolvida"].includes(r.situacao) && <Button size="sm" onClick={() => setDev(r)} data-testid={`chaves-ret-devolver-${r.id}`}>Devolver</Button>}
          {resp && ["atrasada", "devolvida_pendencia"].includes(r.situacao) && <Button size="sm" variant="outline" onClick={() => cobrar(r)} data-testid={`chaves-ret-cobrar-${r.id}`}>Enviar cobrança agora</Button>}
        </td></tr>); })}</tbody></table>
    {dev && <Devolver r={dev} onClose={() => setDev(null)} onFeito={reload} />}</div>);
}

function Painel({ cfg, abrir, rev }) {
  const [d, setD] = useState(null);
  const load = () => api.get("/chaves/painel").then((r) => setD(r.data)).catch(() => {});
  useEffect(() => { load(); const t = setInterval(load, 60000); return () => clearInterval(t); }, [rev]); // eslint-disable-line
  if (!d) return null;
  const C = [["disponiveis", "Disponíveis", "text-emerald-700"], ["retirados", "Retirados", "text-sky-700"], ["aguardando", "Aguardando confirmação", "text-amber-700"], ["atrasados", "Atrasados", "text-red-700"], ["pendencia", "Com pendência", "text-orange-700"]];
  return (<div className="space-y-4">
    <div className="grid grid-cols-2 gap-3 md:grid-cols-5">{C.map(([k, l, c]) => <Card key={k} className="p-4" data-testid={`chaves-total-${k}`}><p className="text-xs text-muted-foreground">{l}</p><p className={`font-display text-3xl font-bold ${c}`}>{d.totais[k]}</p></Card>)}</div>
    <Lista itens={d.abertas} resp={cfg.responsavel} reload={load} abrir={abrir} testid="chaves-abertas" />
  </div>);
}

function Historico({ cfg, abrir }) {
  const [f, setF] = useState({ q: "", situacao: "", de: "", ate: "" });
  const [itens, setItens] = useState([]);
  const load = () => api.get("/chaves/retiradas", { params: f }).then((r) => setItens(r.data)).catch(() => {});
  useEffect(() => { load(); }, [f]); // eslint-disable-line
  return (<div className="space-y-3">
    <div className="grid gap-2 md:grid-cols-4">
      <TextField label="Imóvel / corretor / cliente" value={f.q} onChange={(v) => setF({ ...f, q: v })} testid="chaves-hist-busca" />
      <NativeSelect label="Situação" value={f.situacao} onChange={(v) => setF({ ...f, situacao: v })} placeholder="Todas" options={Object.entries({ aguardando: "Aguardando confirmação", confirmada: "Retirada confirmada", atrasada: "Atrasada", devolvida: "Devolvida", devolvida_pendencia: "Devolvida com pendência" }).map(([value, label]) => ({ value, label }))} testid="chaves-hist-situacao" />
      <DateField label="De" value={f.de} onChange={(v) => setF({ ...f, de: v })} testid="chaves-hist-de" />
      <DateField label="Até" value={f.ate} onChange={(v) => setF({ ...f, ate: v })} testid="chaves-hist-ate" />
    </div>
    <Lista itens={itens} resp={cfg.responsavel} reload={load} abrir={abrir} testid="chaves-historico" />
  </div>);
}

function KitForm({ kit, onClose, onSaved }) {
  const [imvs, setImvs] = useState([]);
  const [f, setF] = useState(kit ? { ...kit, senhas: kit.senhas.map((s) => ({ id: s.id, descricao: s.descricao, senha: "" })) } : { imovel_id: "", codigo: "", local_guarda: "", qtd_chaves: 1, tem_tag: false, qtd_tag: 0, tem_controle: false, qtd_controle: 0, tem_senhas: false, senhas: [], observacoes: "" });
  useEffect(() => { api.get("/chaves/imoveis").then((r) => setImvs(r.data)); }, []);
  const salvar = async () => { try { kit ? await api.put(`/chaves/kits/${kit.id}`, f) : await api.post("/chaves/kits", f); toast.success("Kit salvo"); onSaved(); } catch (e) { toast.error(errMsg(e)); } };
  const foto = async (file) => { const fd = new FormData(); fd.append("file", file); try { const { data } = await api.post("/chaves/fotos", fd); setF({ ...f, foto_id: data.id }); } catch (e) { toast.error(errMsg(e)); } };
  return (
    <Dialog open onOpenChange={onClose}><DialogContent className="max-h-[90vh] max-w-2xl overflow-y-auto" data-testid="chaves-kit-form"><DialogHeader><DialogTitle>Kit de acesso</DialogTitle></DialogHeader>
      <NativeSelect label="Imóvel" value={f.imovel_id} onChange={(v) => setF({ ...f, imovel_id: v })} options={imvs.filter((i) => !i.tem_kit || i.id === kit?.imovel_id).map((i) => ({ value: i.id, label: i.nome }))} testid="chaves-kit-imovel" disabled={!!kit} />
      <div className="grid gap-2 md:grid-cols-3">
        <TextField label="Molho/kit (código)" value={f.codigo} onChange={(v) => setF({ ...f, codigo: v })} testid="chaves-kit-codigo" />
        <TextField label="Local de guarda" value={f.local_guarda} onChange={(v) => setF({ ...f, local_guarda: v })} testid="chaves-kit-local" />
        <TextField label="Quantidade de chaves" type="number" value={f.qtd_chaves} onChange={(v) => setF({ ...f, qtd_chaves: Number(v) })} testid="chaves-kit-qtd" />
      </div>
      {[["tag", "TAG de acesso"], ["controle", "Controle de portão"]].map(([k, l]) => <div key={k} className="flex items-center gap-3">
        <label className="flex w-48 items-center gap-2 text-sm"><Checkbox checked={f[`tem_${k}`]} onCheckedChange={(c) => setF({ ...f, [`tem_${k}`]: !!c, [`qtd_${k}`]: c ? f[`qtd_${k}`] || 1 : 0 })} data-testid={`chaves-kit-tem-${k}`} />{l}</label>
        {f[`tem_${k}`] && <TextField className="w-28" label="Quantidade" type="number" value={f[`qtd_${k}`]} onChange={(v) => setF({ ...f, [`qtd_${k}`]: Number(v) })} testid={`chaves-kit-qtd-${k}`} />}</div>)}
      <label className="flex items-center gap-2 text-sm"><Checkbox checked={f.tem_senhas} onCheckedChange={(c) => setF({ ...f, tem_senhas: !!c })} data-testid="chaves-kit-tem-senhas" />Senhas de acesso</label>
      {f.tem_senhas && <div className="space-y-2">{f.senhas.map((s, i) => <div key={i} className="flex gap-2">
        <TextField className="flex-1" label="Descrição (ex.: fechadura, portão, alarme)" value={s.descricao} onChange={(v) => setF({ ...f, senhas: f.senhas.map((x, j) => (j === i ? { ...x, descricao: v } : x)) })} testid={`chaves-kit-senha-desc-${i}`} />
        <TextField className="w-40" type="password" label={s.id ? "Nova senha (vazio = manter)" : "Senha"} value={s.senha} onChange={(v) => setF({ ...f, senhas: f.senhas.map((x, j) => (j === i ? { ...x, senha: v } : x)) })} testid={`chaves-kit-senha-${i}`} />
        <Button variant="ghost" className="self-end" onClick={() => setF({ ...f, senhas: f.senhas.filter((_, j) => j !== i) })}>Remover</Button></div>)}
        <Button size="sm" variant="outline" onClick={() => setF({ ...f, senhas: [...f.senhas, { descricao: "", senha: "" }] })} data-testid="chaves-kit-senha-add">Incluir senha</Button></div>}
      <div><p className="text-xs font-semibold">Foto do kit (opcional)</p><input type="file" accept="image/*" onChange={(e) => e.target.files[0] && foto(e.target.files[0])} data-testid="chaves-kit-foto" />{f.foto_id && <img src={authUrl(`/chaves/fotos/${f.foto_id}`)} alt="kit" className="mt-1 h-20 rounded" />}</div>
      <TextField label="Observações" value={f.observacoes} onChange={(v) => setF({ ...f, observacoes: v })} testid="chaves-kit-obs" />
      <Button onClick={salvar} disabled={!f.imovel_id} data-testid="chaves-kit-salvar">Salvar kit</Button>
    </DialogContent></Dialog>
  );
}

function SenhaMascarada({ kit, s }) {
  const [v, setV] = useState(null);
  const revelar = async () => { try { const { data } = await api.post(`/chaves/kits/${kit.id}/senhas/${s.id}/revelar`); setV(data.senha); toast.info(`Visualização registrada: ${data.registro.por}`); setTimeout(() => setV(null), 20000); } catch (e) { toast.error(errMsg(e)); } };
  return <span className="mr-3 inline-flex items-center gap-1 text-xs" data-testid={`chaves-senha-${s.id}`}>{s.descricao}: <b className="font-mono">{v || "••••"}</b>
    {!v && <button onClick={revelar} className="text-primary underline" data-testid={`chaves-senha-revelar-${s.id}`}>revelar</button>}</span>;
}

function Cadastro() {
  const [kits, setKits] = useState([]);
  const [ed, setEd] = useState(undefined);
  const [q, setQ] = useState("");
  const load = () => api.get("/chaves/kits", { params: { q } }).then((r) => setKits(r.data)).catch(() => {});
  useEffect(() => { load(); }, [q]); // eslint-disable-line
  return (<div className="space-y-3">
    <div className="flex items-end gap-2"><TextField className="flex-1" label="Buscar" value={q} onChange={setQ} testid="chaves-kits-busca" /><Button onClick={() => setEd(null)} data-testid="chaves-kit-novo"><KeyRound className="mr-1 h-4 w-4" />Cadastrar kit</Button></div>
    {!kits.length ? <Empty>Nenhum kit cadastrado.</Empty> : kits.map((k) => <Card key={k.id} className="space-y-1 p-3" data-testid={`chaves-kit-${k.id}`}>
      <div className="flex items-center justify-between"><p className="font-semibold">{k.imovel_nome} · kit {k.codigo}</p>
        <div className="flex gap-1"><span className="rounded bg-secondary px-2 text-xs">{{ disponivel: "Disponível", retirado: "Retirado", aguardando: "Aguardando confirmação" }[k.situacao]}</span>
          <Button size="sm" variant="outline" onClick={() => setEd(k)} data-testid={`chaves-kit-editar-${k.id}`}>Editar</Button>
          <Button size="sm" variant="ghost" className="text-red-600" onClick={() => window.confirm("Excluir este kit?") && api.delete(`/chaves/kits/${k.id}`).then(load).catch((e) => toast.error(errMsg(e)))} data-testid={`chaves-kit-excluir-${k.id}`}>Excluir</Button></div></div>
      <p className="text-xs text-muted-foreground">{k.local_guarda} · {itensTxt({ chaves: k.qtd_chaves, tags: k.qtd_tag, controles: k.qtd_controle })}{k.observacoes ? ` · ${k.observacoes}` : ""}</p>
      {k.senhas.length > 0 && <div>{k.senhas.map((s) => <SenhaMascarada key={s.id} kit={k} s={s} />)}</div>}
    </Card>)}
    {ed !== undefined && <KitForm kit={ed} onClose={() => setEd(undefined)} onSaved={() => { setEd(undefined); load(); }} />}
  </div>);
}

const Tipo = ({ v, set, todos, testid }) => (
  <div className="mb-3 inline-flex rounded-full border p-0.5 text-xs" data-testid={testid}>
    {[...(todos ? [["todos", "Todos"]] : []), ["chaves", todos ? "Chaves" : "Chaves de imóvel"], ["materiais", "Materiais"]].map(([k, l]) => <button key={k} type="button" onClick={() => set(k)} className={`rounded-full px-3 py-1 font-semibold ${v === k ? "bg-primary text-white" : ""}`} data-testid={`${testid}-${k}`}>{l}</button>)}
  </div>
);

export default function Chaves() {
  const { can } = useAuth();
  const [cfg, setCfg] = useState(null);
  const [mcfg, setMcfg] = useState(null);
  const [sp] = useSearchParams();
  const [tab, setTab] = useState(sp.get("tab")?.startsWith("mat-") ? { "mat-painel": "painel", "mat-receber": "transferir", "mat-transferir": "transferir" }[sp.get("tab")] || "painel" : "painel");
  const [det, setDet] = useState(null);
  const [rev, setRev] = useState(0);
  const temCh = can("chaves.retirar") || can("chaves.controle");
  const temMat = can("materiais.retirar") || can("materiais.controle");
  const [tp, setTp] = useState({ painel: temCh && temMat ? "todos" : temCh ? "chaves" : "materiais", retirar: temCh ? "chaves" : "materiais", devolver: temCh ? "chaves" : "materiais", historico: temCh ? "chaves" : "materiais" });
  const [feita, setFeita] = useState(null);
  useEffect(() => {
    api.get("/chaves/config").then((r) => setCfg(r.data)).catch(() => setCfg({ responsavel: false }));
    api.get("/materiais/config").then((r) => setMcfg(r.data)).catch(() => setMcfg({ responsavel: false }));
    if (sp.get("retirada")) setDet(sp.get("retirada"));
  }, []); // eslint-disable-line
  if (!cfg || !mcfg) return null;
  const T = (k) => (temCh && temMat ? <Tipo v={tp[k]} set={(v) => setTp({ ...tp, [k]: v })} todos={k === "painel"} testid={`chaves-tipo-${k}`} /> : null);
  const ch = (k) => temCh && tp[k] !== "materiais";
  const mt = (k) => temMat && tp[k] !== "chaves";
  return (
    <div className="space-y-6" data-testid="chaves-page">
      <PageHead title="Chaves e Materiais" sub="Empréstimo de chaves dos imóveis e controle de materiais da imobiliária" />
      <Tabs value={tab} onValueChange={setTab}>
        <TabsList className="justify-start">
          <TabsTrigger value="painel" data-testid="chaves-tab-painel">Painel</TabsTrigger>
          <TabsTrigger value="retirar" data-testid="chaves-tab-retirar">Retirar</TabsTrigger>
          {temMat && <TabsTrigger value="transferir" data-testid="chaves-tab-transferir">Transferir material</TabsTrigger>}
          {(cfg.responsavel || mcfg.responsavel) && <TabsTrigger value="devolver" data-testid="chaves-tab-devolver">Devolver</TabsTrigger>}
          {cfg.responsavel && <TabsTrigger value="cadastro" data-testid="chaves-tab-cadastro">Cadastro de chaves dos imóveis</TabsTrigger>}
          {mcfg.responsavel && <TabsTrigger value="cadastro-mat" data-testid="chaves-tab-cadastro-mat">Cadastro de materiais</TabsTrigger>}
          <TabsTrigger value="historico" data-testid="chaves-tab-historico">Histórico</TabsTrigger>
        </TabsList>
        <TabsContent value="painel">{T("painel")}<div className="space-y-6">{ch("painel") && <Painel cfg={cfg} abrir={setDet} rev={rev} />}{mt("painel") && <MatPainel rev={rev} />}</div></TabsContent>
        <TabsContent value="retirar">{T("retirar")}{ch("retirar") ? <Retirar cfg={cfg} onFeito={(r) => { setRev(rev + 1); setTab("painel"); setDet(r.id); }} /> : <MatRetirar resp={mcfg.responsavel} onCadastrar={mcfg.responsavel ? () => setTab("cadastro-mat") : undefined} onFeito={(r) => { setRev(rev + 1); setFeita(r); }} />}</TabsContent>
        <TabsContent value="transferir"><MatTransferir resp={mcfg.responsavel} cfg={mcfg} /></TabsContent>
        <TabsContent value="devolver">{cfg.responsavel && mcfg.responsavel && T("devolver")}{cfg.responsavel && (tp.devolver !== "materiais" || !mcfg.responsavel) ? <Painel cfg={cfg} abrir={setDet} rev={rev} /> : mcfg.responsavel && <MatDevolver />}</TabsContent>
        <TabsContent value="cadastro"><Cadastro /></TabsContent>
        <TabsContent value="cadastro-mat"><MatCadastro cfg={mcfg} /></TabsContent>
        <TabsContent value="historico">{T("historico")}{ch("historico") ? <Historico cfg={cfg} abrir={setDet} /> : <MatHistorico resp={mcfg.responsavel} />}</TabsContent>
      </Tabs>
      {det && <DetalheRetirada id={det} onClose={() => setDet(null)} onChange={() => setRev(rev + 1)} />}
      {feita && <MatRetiradaFeita r={feita} onClose={() => setFeita(null)} />}
    </div>
  );
}

import { useEffect, useState } from "react";
import { toast } from "sonner";
import { ImagePlus, Send, Copy, Download, Trash2 } from "lucide-react";
import { api, errMsg, fileUrl, waNum, digits } from "@/lib/api";
import { useAuth } from "@/context/Auth";
import { abrirWhats, ehCelular, urlWeb } from "@/lib/whats";
import { avisarContato } from "@/lib/contatoLead";
import { Card, TextField, PageHead } from "@/components/Kit";
import { DateField } from "@/components/Inputs";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogHeader, DialogTitle } from "@/components/ui/dialog";

export const useInteresses = () => {
  const [l, setL] = useState([]);
  const load = () => api.get("/interesses").then((r) => setL(r.data)).catch(() => {});
  useEffect(() => { load(); }, []);
  return [l, load];
};

const Sel = ({ label, value, onChange, options, testid, placeholder }) => (
  <label className="block space-y-1 text-xs font-semibold uppercase tracking-wide text-muted-foreground">{label}
    <select className="block h-9 w-full rounded-md border bg-card px-2 text-sm normal-case text-foreground" value={value || ""} onChange={(e) => onChange(e.target.value)} data-testid={testid}>
      {placeholder !== undefined && <option value="">{placeholder}</option>}
      {options.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}
    </select></label>);

// ---------- Campo INTERESSE na ficha do lead ----------
export function InteresseCampo({ ld, onChange }) {
  const { user } = useAuth();
  const [ints] = useInteresses();
  const [cur, setCur] = useState(ld.interesse || null);
  useEffect(() => setCur(ld.interesse || null), [ld.interesse]);
  const pode = ld.corretor_id === user.id || ["GERENTE", "GERENTE_ADM", "DIRETOR", "ADMIN"].includes(user.role);
  const mudar = async (id) => {
    try {
      const { data } = await api.put(`/leads/${ld.id}/interesse`, { interesse_id: id });
      setCur(data.interesse); toast.success(`Interesse: ${data.interesse.nome}`);
      if (data.sugerir_produto && window.confirm(`Preencher o produto do lead com "${data.sugerir_produto.nome}"?`)) {
        await api.put(`/leads/${ld.id}/editar`, { produto_id: data.sugerir_produto.id }); toast.success("Produto preenchido");
      }
      onChange?.(data.interesse);
    } catch (e) { toast.error(errMsg(e)); }
  };
  return (
    <div className="flex flex-wrap items-center gap-2 rounded-lg border-2 p-2" style={{ borderColor: cur?.cor || "#e5e7eb" }} data-testid="lead-interesse-box">
      <span className="text-xs font-bold uppercase">Interesse</span>
      {pode ? <select className="h-8 rounded-md border bg-card px-2 text-sm font-semibold" value={cur?.id || ""} onChange={(e) => mudar(e.target.value)} data-testid="lead-interesse-select">
        {!cur && <option value="">Selecione…</option>}
        {ints.filter((i) => i.ativo || i.id === cur?.id).map((i) => <option key={i.id} value={i.id}>{i.nome}</option>)}</select>
        : <b data-testid="lead-interesse-valor">{cur?.nome || "—"}</b>}
      {ld.produto?.nome && <span className="text-xs text-muted-foreground">Produto: {ld.produto.nome}</span>}
    </div>);
}

// ---------- Cadastro de INTERESSES ----------
export function InteressesCfg() {
  const [ints, load] = useInteresses();
  const [n, setN] = useState({ nome: "", cor: "#0ea5e9", ordem: 500 });
  const salvar = (i, p) => api.put(`/interesses/${i.id}`, { nome: i.nome, cor: i.cor, ordem: i.ordem, ativo: i.ativo, ...p }).then(load).catch((e) => toast.error(errMsg(e)));
  const excluir = (i) => api.delete(`/interesses/${i.id}`).then(() => { toast.success("Excluído"); load(); }).catch((e) => toast.error(errMsg(e)));
  const criar = () => api.post("/interesses", n).then(() => { setN({ nome: "", cor: "#0ea5e9", ordem: 500 }); load(); }).catch((e) => toast.error(errMsg(e)));
  return (
    <Card className="max-w-3xl space-y-3" data-testid="interesses-cfg">
      <p className="text-sm text-muted-foreground">Filtros do kanban. Interesses ligados a produto são criados/desativados junto com o produto. A roleta continua usando o PRODUTO.</p>
      <table className="w-full text-sm"><thead><tr className="text-left text-xs uppercase text-muted-foreground"><th>Nome</th><th>Cor</th><th>Ordem</th><th>Ativo</th><th>Leads</th><th /></tr></thead>
        <tbody>{ints.map((i) => <tr key={i.id} className="border-t" data-testid={`interesse-linha-${i.id}`}>
          <td className="py-1 font-semibold">{i.nome}{i.produto_id && <span className="ml-1 text-[10px] text-muted-foreground">(produto)</span>}</td>
          <td><input type="color" value={i.cor || "#64748b"} onChange={(e) => salvar(i, { cor: e.target.value })} data-testid={`interesse-cor-${i.id}`} /></td>
          <td><input type="number" className="w-16 rounded border px-1" defaultValue={i.ordem} onBlur={(e) => salvar(i, { ordem: Number(e.target.value) })} data-testid={`interesse-ordem-${i.id}`} /></td>
          <td><input type="checkbox" checked={!!i.ativo} onChange={(e) => salvar(i, { ativo: e.target.checked })} data-testid={`interesse-ativo-${i.id}`} /></td>
          <td>{i.leads}</td>
          <td>{!i.produto_id && i.nome !== "OUTROS" && <button onClick={() => excluir(i)} title={i.leads ? `${i.leads} lead(s): só desativar` : "Excluir"} className="text-red-600" data-testid={`interesse-excluir-${i.id}`}><Trash2 className="h-4 w-4" /></button>}</td></tr>)}</tbody></table>
      <div className="flex flex-wrap items-end gap-2"><TextField label="Novo interesse" value={n.nome} onChange={(v) => setN({ ...n, nome: v })} testid="interesse-novo-nome" />
        <input type="color" value={n.cor} onChange={(e) => setN({ ...n, cor: e.target.value })} data-testid="interesse-novo-cor" />
        <Button size="sm" onClick={criar} disabled={!n.nome.trim()} data-testid="interesse-novo-salvar">Adicionar</Button></div>
    </Card>);
}

// ---------- FLYERS ----------
function SubirFlyer({ ints, onDone, gestor, fixoMeu }) {
  const [f, setF] = useState({ titulo: "", escopo: "meu", interesse_id: "", validade: "", file: null });
  const [busy, setBusy] = useState(false);
  const enviar = async () => {
    if (!f.file) return toast.error("Escolha a imagem (JPG ou PNG)");
    if (!f.titulo.trim()) return toast.error("Informe o título");
    const fd = new FormData(); Object.entries({ ...f, escopo: fixoMeu ? "meu" : f.escopo }).forEach(([k, v]) => k !== "file" && fd.append(k, v)); fd.append("file", f.file);
    setBusy(true);
    try { const { data } = await api.post("/flyers", fd); toast.success("Flyer salvo"); onDone?.(data); setF({ ...f, titulo: "", file: null }); } catch (e) { toast.error(errMsg(e)); } finally { setBusy(false); }
  };
  return (
    <div className="grid gap-2 rounded-lg border p-3 sm:grid-cols-5" data-testid="flyer-subir">
      <label className="flex cursor-pointer items-center gap-1 rounded-md border px-2 py-1.5 text-sm"><ImagePlus className="h-4 w-4" />{f.file ? f.file.name.slice(0, 18) : "Imagem"}
        <input type="file" accept="image/jpeg,image/png" className="hidden" onChange={(e) => setF({ ...f, file: e.target.files?.[0] || null })} data-testid="flyer-arquivo" /></label>
      <TextField label="" placeholder="Título" value={f.titulo} onChange={(v) => setF({ ...f, titulo: v })} testid="flyer-titulo" />
      <Sel label="" value={f.interesse_id} onChange={(v) => setF({ ...f, interesse_id: v })} options={ints.filter((i) => i.ativo).map((i) => ({ value: i.id, label: i.nome }))} placeholder="Interesse (opcional)" testid="flyer-interesse" />
      <DateField label="" value={f.validade} onChange={(v) => setF({ ...f, validade: v })} testid="flyer-validade" />
      <div className="flex gap-2">{gestor && !fixoMeu && <Sel label="" value={f.escopo} onChange={(v) => setF({ ...f, escopo: v })} options={[{ value: "meu", label: "Meu" }, { value: "empresa", label: "Empresa" }]} testid="flyer-escopo" />}
        <Button onClick={enviar} disabled={busy} data-testid="flyer-subir-btn">{busy ? "Enviando…" : "SUBIR FLYER"}</Button></div>
    </div>);
}

export function GaleriaFlyers({ interesseInicial = "", escolher, onEscolher }) {
  const { can } = useAuth();
  const [ints] = useInteresses();
  const [fl, setFl] = useState({ interesse_id: interesseInicial, escopo: "", estado: "ativos" });
  const [itens, setItens] = useState([]);
  const [zoom, setZoom] = useState(null);
  const load = () => api.get("/flyers", { params: Object.fromEntries(Object.entries(fl).filter(([, v]) => v)) }).then((r) => setItens(r.data)).catch((e) => toast.error(errMsg(e)));
  useEffect(() => { load(); }, [fl]); // eslint-disable-line
  const gestor = can("flyers.empresa");
  return (
    <div className="space-y-3" data-testid="flyers-galeria">
      <SubirFlyer ints={ints} gestor={gestor} fixoMeu={escolher} onDone={(x) => { load(); if (escolher) onEscolher(x); }} />
      <div className="flex flex-wrap gap-2">
        <Sel label="Interesse" value={fl.interesse_id} onChange={(v) => setFl({ ...fl, interesse_id: v })} options={ints.map((i) => ({ value: i.id, label: i.nome }))} placeholder="Todos" testid="flyers-f-interesse" />
        <Sel label="De quem" value={fl.escopo} onChange={(v) => setFl({ ...fl, escopo: v })} options={[{ value: "empresa", label: "Empresa" }, { value: "meu", label: "Meus flyers" }]} placeholder="Empresa + meus" testid="flyers-f-escopo" />
        {!escolher && <Sel label="Situação" value={fl.estado} onChange={(v) => setFl({ ...fl, estado: v })} options={[{ value: "ativos", label: "Ativos" }, { value: "vencidos", label: "Vencidos/inativos" }, { value: "todos", label: "Todos" }]} testid="flyers-f-estado" />}
      </div>
      {!itens.length && <p className="text-sm text-muted-foreground" data-testid="flyers-vazio">Nenhum flyer.</p>}
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-4 lg:grid-cols-6">
        {itens.map((x) => <div key={x.id} className="overflow-hidden rounded-lg border bg-card" data-testid={`flyer-${x.id}`}>
          <img src={fileUrl(x.file_id)} alt={x.titulo} className="aspect-square w-full cursor-zoom-in object-cover" onClick={() => setZoom(x)} data-testid={`flyer-img-${x.id}`} />
          <div className="space-y-1 p-2 text-xs"><p className="font-semibold">{x.titulo}</p>
            <p className="text-muted-foreground">{x.escopo === "empresa" ? "Empresa" : "Meu"}{x.interesse ? ` · ${x.interesse.nome}` : ""}{x.validade ? ` · até ${x.validade.split("-").reverse().join("/")}` : ""}{x.vencido ? " · VENCIDO" : ""}{!x.ativo ? " · inativo" : ""}</p>
            {escolher ? <Button size="sm" className="h-7 w-full" onClick={() => onEscolher(x)} data-testid={`flyer-escolher-${x.id}`}>Escolher</Button>
              : x.pode_editar && <div className="flex gap-1"><Button size="sm" variant="outline" className="h-6 px-2 text-[11px]" onClick={() => api.put(`/flyers/${x.id}`, { titulo: x.titulo, interesse_id: x.interesse?.id, validade: x.validade, ativo: !x.ativo }).then(load)} data-testid={`flyer-ativo-${x.id}`}>{x.ativo ? "Desativar" : "Ativar"}</Button>
                <Button size="sm" variant="outline" className="h-6 px-2 text-[11px] text-red-600" onClick={() => window.confirm("Excluir este flyer?") && api.delete(`/flyers/${x.id}`).then(load)} data-testid={`flyer-excluir-${x.id}`}>Excluir</Button></div>}
          </div></div>)}
      </div>
      <Dialog open={!!zoom} onOpenChange={() => setZoom(null)}><DialogContent className="max-w-3xl" data-testid="flyer-zoom"><DialogHeader><DialogTitle>{zoom?.titulo}</DialogTitle></DialogHeader>{zoom && <img src={fileUrl(zoom.file_id)} alt={zoom.titulo} className="max-h-[75vh] w-full object-contain" />}</DialogContent></Dialog>
    </div>);
}

export function FlyersPage() {
  return <div data-testid="flyers-page"><PageHead title="Flyers" sub="Biblioteca de imagens para o follow-up: flyers da empresa (para todos) e os seus." /><GaleriaFlyers /></div>;
}

// ---------- MENSAGENS PADRÃO ----------
function MsgForm({ m, ints, gestor, onDone, fixoMeu }) {
  const [f, setF] = useState(m || { titulo: "", texto: "", interesse_id: "", escopo: "meu", ativo: true });
  const salvar = async () => {
    try {
      const body = { ...f, interesse_id: f.interesse_id || f.interesse?.id || null, escopo: fixoMeu ? "meu" : f.escopo };
      f.id ? await api.put(`/mensagens-padrao/${f.id}`, body) : await api.post("/mensagens-padrao", body);
      toast.success("Mensagem salva"); onDone();
    } catch (e) { toast.error(errMsg(e)); }
  };
  return (
    <div className="space-y-2 rounded-lg border p-3" data-testid="msg-form">
      <TextField label="Título de impacto" value={f.titulo} onChange={(v) => setF({ ...f, titulo: v })} placeholder="🔥 ÚLTIMAS UNIDADES!" testid="msg-titulo" />
      <label className="block text-xs font-semibold uppercase text-muted-foreground">Texto<textarea rows={4} className="mt-1 w-full rounded-md border p-2 text-sm normal-case text-foreground" value={f.texto} onChange={(e) => setF({ ...f, texto: e.target.value })} data-testid="msg-texto" /></label>
      <p className="text-[11px] text-muted-foreground">Variáveis: {"{nome_cliente}"} {"{nome_corretor}"} {"{produto}"} {"{interesse}"}</p>
      <div className="flex flex-wrap items-end gap-2">
        <Sel label="Interesse" value={f.interesse_id || f.interesse?.id} onChange={(v) => setF({ ...f, interesse_id: v })} options={ints.filter((i) => i.ativo).map((i) => ({ value: i.id, label: i.nome }))} placeholder="Todos" testid="msg-interesse" />
        {gestor && !fixoMeu && !f.id && <Sel label="De quem" value={f.escopo} onChange={(v) => setF({ ...f, escopo: v })} options={[{ value: "meu", label: "Minhas frases" }, { value: "empresa", label: "Empresa" }]} testid="msg-escopo" />}
        <label className="flex items-center gap-1 pb-2 text-sm"><input type="checkbox" checked={!!f.ativo} onChange={(e) => setF({ ...f, ativo: e.target.checked })} data-testid="msg-ativo" />Ativa</label>
        <Button size="sm" onClick={salvar} data-testid="msg-salvar">Salvar</Button></div>
    </div>);
}

export function MensagensPadraoPage() {
  const { can } = useAuth();
  const [ints] = useInteresses();
  const [itens, setItens] = useState([]);
  const [ed, setEd] = useState(null);
  const load = () => api.get("/mensagens-padrao", { params: { todas: true } }).then((r) => setItens(r.data)).catch((e) => toast.error(errMsg(e)));
  useEffect(() => { load(); }, []);
  const gestor = can("flyers.empresa");
  return (
    <div data-testid="mensagens-padrao-page">
      <PageHead title="Mensagens padrão" sub="Título de impacto + texto, da empresa (para todos) e Minhas frases (só você vê)."><Button onClick={() => setEd({})} data-testid="msg-nova">Nova mensagem</Button></PageHead>
      {ed && <div className="mb-4"><MsgForm m={ed.id ? ed : null} ints={ints} gestor={gestor} onDone={() => { setEd(null); load(); }} /></div>}
      <div className="space-y-2">{itens.map((m) => <Card key={m.id} className="p-3" data-testid={`msg-${m.id}`}>
        <div className="flex flex-wrap items-start justify-between gap-2"><div><p className="font-bold">{m.titulo}</p><p className="whitespace-pre-wrap text-sm">{m.texto}</p>
          <p className="text-xs text-muted-foreground">{m.escopo === "empresa" ? "Empresa" : "Minhas frases"}{m.interesse ? ` · ${m.interesse.nome}` : ""}{!m.ativo ? " · inativa" : ""}</p></div>
          {m.pode_editar && <div className="flex gap-1"><Button size="sm" variant="outline" onClick={() => setEd(m)} data-testid={`msg-editar-${m.id}`}>Editar</Button>
            <Button size="sm" variant="outline" className="text-red-600" onClick={() => window.confirm("Excluir?") && api.delete(`/mensagens-padrao/${m.id}`).then(load)} data-testid={`msg-excluir-${m.id}`}>Excluir</Button></div>}</div></Card>)}</div>
    </div>);
}

// ---------- ENVIO DO FOLLOW-UP: 1 Flyer → 2 Texto ----------
export const preencher = (t, ld, user) => (t || "").replace(/\{nome_cliente\}/g, (ld.nome || "").split(" ")[0].replace(/^./, (c) => c.toUpperCase()).replace(/\B\w+/, (r) => r.toLowerCase()))
  .replace(/\{nome_corretor\}/g, user.nome_guerra || user.primeiro_nome || (user.name || "").split(" ")[0]).replace(/\{produto\}/g, ld.produto?.nome || "").replace(/\{interesse\}/g, ld.interesse?.nome || "");
export const montarTexto = (titulo, texto) => (titulo ? `*${titulo.trim()}*\n\n` : "") + (texto || "").trim();
const plataforma = () => (/Android/i.test(navigator.userAgent) ? "android" : ehCelular() ? "celular" : "computador");

async function blobFlyer(fl) {
  const r = await fetch(fileUrl(fl.file_id));
  if (!r.ok) throw new Error("Não foi possível baixar o flyer");
  return r.blob();
}

export function EnvioFlyer({ ld, onClose, onSent }) {
  const { user } = useAuth();
  const [passo, setPasso] = useState(0);
  const [fl, setFl] = useState(null);
  const [msgs, setMsgs] = useState([]);
  const [todas, setTodas] = useState(false);
  const [m, setM] = useState(null);
  const [titulo, setTitulo] = useState("");
  const [texto, setTexto] = useState("");
  const [galeria, setGaleria] = useState(false);
  const [salvarFrase, setSalvarFrase] = useState(false);
  const iid = ld.interesse?.id;
  useEffect(() => { api.get("/mensagens-padrao", { params: todas || !iid ? {} : { interesse_id: iid } }).then((r) => setMsgs(r.data)).catch(() => {}); }, [todas, iid]);
  const escolherMsg = (x) => { setM(x); setTitulo(preencher(x.titulo, ld, user)); setTexto(preencher(x.texto, ld, user)); };
  const final = montarTexto(titulo, texto);
  const num = waNum(digits(ld.telefone));
  const enviarFlyer = async () => {
    try {
      const b = await blobFlyer(fl);
      const file = new File([b], `${fl.titulo || "flyer"}.jpg`, { type: "image/jpeg" });
      if (ehCelular() && navigator.canShare?.({ files: [file] })) {
        await navigator.share({ files: [file] });
      } else if (!ehCelular() && window.ClipboardItem && navigator.clipboard?.write) {
        const png = await new Promise((ok) => { const img = new Image(); img.onload = () => { const c = document.createElement("canvas"); c.width = img.width; c.height = img.height; c.getContext("2d").drawImage(img, 0, 0); c.toBlob(ok, "image/png"); }; img.src = URL.createObjectURL(b); });
        await navigator.clipboard.write([new window.ClipboardItem({ "image/png": png })]);
        toast.success("Flyer copiado: cole (Ctrl+V) na conversa do cliente");
        window.open(urlWeb(num, ""), "_blank", "noopener");
      } else {
        const a = document.createElement("a"); a.href = URL.createObjectURL(b); a.download = file.name; a.click(); toast.success("Flyer baixado: anexe na conversa do cliente");
        if (ehCelular()) abrirWhats(`https://wa.me/${num}`); else window.open(urlWeb(num, ""), "_blank", "noopener");
      }
      avisarContato(ld.id, "whatsapp", onSent);
      setPasso(2);
    } catch (e) { if (e?.name !== "AbortError") toast.error(errMsg(e)); }
  };
  const enviarTexto = async () => {
    if (!final.trim()) return toast.error("Escreva ou escolha a mensagem");
    try {
      if (salvarFrase && !m) await api.post("/mensagens-padrao", { titulo: titulo || "Minha frase", texto, escopo: "meu", interesse_id: iid || null });
      await api.post(`/leads/${ld.id}/fu-envio`, { flyer_id: fl?.id || null, mensagem_id: m?.id || null, titulo, texto: final, canal: "whatsapp", plataforma: plataforma() });
      abrirWhats(`https://wa.me/${num}?text=${encodeURIComponent(final)}`);
      toast.success("Envio registrado no histórico do lead"); onSent?.(); onClose();
    } catch (e) { toast.error(errMsg(e)); }
  };
  const pc = !ehCelular();
  const Passo = ({ n, label }) => <div className={`flex-1 rounded-full px-3 py-1 text-center text-xs font-bold ${passo === n || (n === 1 && passo === 0) ? "bg-primary text-primary-foreground" : passo > n ? "bg-emerald-100 text-emerald-800" : "bg-secondary"}`} data-testid={`envio-passo-${n}`}>{n} – {label}</div>;
  return (
    <Dialog open onOpenChange={onClose}>
      <DialogContent className="max-h-[92vh] max-w-2xl overflow-y-auto" data-testid="envio-flyer">
        <DialogHeader><DialogTitle>Follow-up por WhatsApp · {ld.nome}</DialogTitle></DialogHeader>
        <div className="flex gap-2"><Passo n={1} label="Flyer" /><Passo n={2} label="Texto" /></div>
        {galeria ? <div><Button size="sm" variant="ghost" onClick={() => setGaleria(false)} data-testid="envio-galeria-voltar">← Voltar</Button><GaleriaFlyers escolher interesseInicial={iid || ""} onEscolher={(x) => { setFl(x); setGaleria(false); }} /></div> : <>
          <Card className="space-y-2 p-3"><p className="text-sm font-semibold">1) Flyer (opcional)</p>
            <div className="flex flex-wrap items-center gap-2">{fl && <img src={fileUrl(fl.file_id)} alt={fl.titulo} className="h-16 w-16 rounded object-cover" data-testid="envio-flyer-escolhido" />}
              <Button size="sm" variant="outline" onClick={() => setGaleria(true)} data-testid="envio-escolher-flyer">{fl ? "Trocar flyer" : "ESCOLHER FLYER / SUBIR AGORA"}</Button>
              {fl && <Button size="sm" variant="ghost" onClick={() => setFl(null)} data-testid="envio-sem-flyer">Sem flyer</Button>}</div></Card>
          <Card className="space-y-2 p-3"><p className="text-sm font-semibold">2) Mensagem</p>
            <div className="flex flex-wrap gap-1">{msgs.map((x) => <button key={x.id} type="button" onClick={() => escolherMsg(x)} className={`rounded-full border px-2 py-1 text-xs font-semibold ${m?.id === x.id ? "bg-primary text-primary-foreground" : "bg-card"}`} data-testid={`envio-msg-${x.id}`}>{x.titulo}</button>)}
              <button type="button" onClick={() => { setM(null); setTitulo(""); setTexto(""); }} className="rounded-full border border-dashed px-2 py-1 text-xs" data-testid="envio-escrever">ESCREVER MINHA MENSAGEM</button></div>
            {iid && <label className="flex items-center gap-1 text-xs"><input type="checkbox" checked={todas} onChange={(e) => setTodas(e.target.checked)} data-testid="envio-msgs-todas" />Ver mensagens de todos os interesses</label>}
            <TextField label="Título de impacto" value={titulo} onChange={setTitulo} testid="envio-titulo" />
            <textarea rows={4} className="w-full rounded-md border p-2 text-sm" value={texto} onChange={(e) => setTexto(e.target.value)} data-testid="envio-texto" />
            {!m && <label className="flex items-center gap-1 text-xs"><input type="checkbox" checked={salvarFrase} onChange={(e) => setSalvarFrase(e.target.checked)} data-testid="envio-salvar-frase" />Salvar em Minhas frases</label>}
          </Card>
          <Card className="space-y-2 bg-[#e5ddd5] p-3" data-testid="envio-previa"><p className="text-xs font-semibold text-muted-foreground">Prévia (como chega ao cliente)</p>
            {fl && <img src={fileUrl(fl.file_id)} alt="" className="ml-auto max-h-48 rounded-lg border-4 border-[#dcf8c6]" />}
            {final && <div className="ml-auto max-w-[85%] whitespace-pre-wrap rounded-lg bg-[#dcf8c6] p-2 text-sm" data-testid="envio-previa-texto">{titulo && <b>{titulo}</b>}{titulo && "\n\n"}{texto}</div>}</Card>
          {pc && fl && <p className="text-xs text-muted-foreground" data-testid="envio-instrucao-pc">No computador: 1 – o flyer é copiado e o WhatsApp Web abre na conversa: cole a imagem (Ctrl+V) e envie; 2 – depois clique em ENVIAR TEXTO.</p>}
          <div className="flex flex-wrap justify-end gap-2">
            {fl && passo < 2 && <Button onClick={enviarFlyer} data-testid="envio-enviar-flyer">{pc ? <Copy className="mr-1 h-4 w-4" /> : <Download className="mr-1 h-4 w-4" />}1 – ENVIAR FLYER</Button>}
            <Button onClick={enviarTexto} disabled={!!fl && passo < 2} variant={fl && passo < 2 ? "outline" : "default"} data-testid="envio-enviar-texto"><Send className="mr-1 h-4 w-4" />{fl ? "2 – " : ""}ENVIAR TEXTO</Button>
          </div></>}
      </DialogContent>
    </Dialog>);
}

// ---------- MÉTRICAS por flyer / mensagem ----------
export function MetricasFlyer() {
  const [d, setD] = useState(null);
  useEffect(() => { api.get("/followups/efetividade-flyers").then((r) => setD(r.data)).catch(() => {}); }, []);
  if (!d) return null;
  const T = ({ t, rows, id }) => <div><p className="mb-1 text-sm font-semibold">{t}</p><table className="w-full text-xs" data-testid={id}><thead><tr className="text-left text-muted-foreground"><th>Nome</th><th>Envios</th><th>Responderam (7 dias)</th><th>Avançaram de coluna (7 dias)</th></tr></thead>
    <tbody>{rows.map((x) => <tr key={x.id} className="border-t"><td>{x.nome}</td><td>{x.envios}</td><td>{x.responderam} ({x.pct_responderam}%)</td><td>{x.avancaram} ({x.pct_avancaram}%)</td></tr>)}{!rows.length && <tr><td colSpan={4} className="text-muted-foreground">Sem envios no período.</td></tr>}</tbody></table></div>;
  return <Card className="space-y-3" data-testid="metricas-flyer"><p className="font-semibold">Efetividade por flyer e por mensagem (últimos 30 dias · {d.envios} envio(s))</p><T t="Por flyer" rows={d.por_flyer} id="metricas-por-flyer" /><T t="Por mensagem (título)" rows={d.por_mensagem} id="metricas-por-mensagem" /></Card>;
}

import { useEffect, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { toast } from "sonner";
import { api, errMsg, fmtDateTime, fileUrl, maskCPF, maskPhone } from "@/lib/api";
import { PageHead, Card, Empty, TextField } from "@/components/Kit";
import { Button } from "@/components/ui/button";
import { EnviarLinkAutocadastro } from "@/components/LinkCadastro";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter } from "@/components/ui/dialog";

const ST = { enviado: "Link enviado", recebido: "Recebido – aguardando validação", devolvido: "Devolvido ao cliente", validado: "Validado", expirado: "Link expirado" };
const CANAL = { whatsapp: "WhatsApp", copiar: "link copiado" };
// Status do link: enviado → aberto → preenchido
const stLink = (a) => (a.status === "enviado" && a.aberto_em ? "Link aberto" : a.status === "recebido" ? "Preenchido – aguardando validação" : ST[a.status] || a.status);
const CAMPOS = [["nome", "Nome"], ["doc_numero", "CPF"], ["rg", "RG/CNH"], ["data_nascimento", "Nascimento"], ["estado_civil", "Estado civil"], ["regime_casamento", "Regime"], ["profissao", "Profissão"],
  ["renda", "Renda"], ["email", "E-mail"], ["whatsapp", "WhatsApp"], ["nacionalidade", "Nacionalidade"], ["naturalidade_cidade", "Naturalidade"]];

function Conferir({ id, onClose }) {
  const nav = useNavigate();
  const [a, setA] = useState(null);
  const [d, setD] = useState({});
  const [motivo, setMotivo] = useState("");
  const [dev, setDev] = useState(false);
  useEffect(() => { id && api.get(`/autocadastros/${id}`).then((r) => { setA(r.data); setD(r.data.dados || {}); }); }, [id]);
  if (!a) return null;
  const validar = async () => {
    try { const { data } = await api.post(`/autocadastros/${id}/validar`, { dados: d }); toast.success(data.existente ? "Vinculado ao cadastro existente" : "Cliente cadastrado"); nav(`/clientes/${data.pessoa_id}`); } catch (e) { toast.error(errMsg(e)); }
  };
  const devolver = async () => {
    try { const { data } = await api.post(`/autocadastros/${id}/devolver`, { motivo }); window.open(data.whatsapp_url, "_blank"); toast.success("Devolvido ao cliente"); onClose(true); } catch (e) { toast.error(errMsg(e)); }
  };
  return (
    <Dialog open onOpenChange={() => onClose(false)}>
      <DialogContent className="max-h-[90vh] max-w-2xl overflow-y-auto" data-testid="autocadastro-conferir">
        <DialogHeader><DialogTitle>Conferir cadastro — {a.dados?.nome || a.prefill?.nome}</DialogTitle></DialogHeader>
        {a.existente && <p className="rounded-lg bg-amber-50 p-2 text-sm text-amber-900" data-testid="autocadastro-existente">CPF já cadastrado ({a.existente.nome}). Ao validar, os dados serão vinculados a esse cadastro.</p>}
        <div className="grid gap-3 sm:grid-cols-2">{CAMPOS.map(([k, l]) => <TextField key={k} label={l} value={d[k] ?? ""} onChange={(v) => setD({ ...d, [k]: v })} testid={`conf-${k}`} />)}</div>
        {d.conjuge?.nome && <p className="text-sm">Cônjuge: <b>{d.conjuge.nome}</b> · CPF {maskCPF(d.conjuge.cpf)}</p>}
        {d.endereco && <p className="text-sm">Endereço: {[d.endereco.logradouro, d.endereco.numero, d.endereco.bairro, d.endereco.cidade, d.endereco.uf].filter(Boolean).join(", ")}</p>}
        <div className="space-y-1">{(a.documentos || []).map((x) => <a key={x.id} href={fileUrl(x.id)} target="_blank" rel="noreferrer" className="block text-sm text-primary underline">{x.filename}{x.sugestao?.rotulo ? ` — IA: ${x.sugestao.rotulo}` : ""}</a>)}</div>
        <div className="text-xs text-muted-foreground">{(a.historico || []).map((h, i) => <p key={i}>{fmtDateTime(h.data)} · {h.descricao} · {h.usuario}</p>)}</div>
        {dev && <TextField label="Motivo da devolução" value={motivo} onChange={setMotivo} testid="autocadastro-motivo-input" />}
        {a.status === "recebido" && <DialogFooter className="gap-2">
          {dev ? <Button variant="outline" disabled={!motivo.trim()} onClick={devolver} data-testid="autocadastro-devolver-confirmar">Devolver e avisar no WhatsApp</Button>
            : <Button variant="outline" onClick={() => setDev(true)} data-testid="autocadastro-devolver-btn">Devolver ao cliente</Button>}
          <Button onClick={validar} data-testid="autocadastro-validar-btn">Validar e cadastrar</Button>
        </DialogFooter>}
      </DialogContent>
    </Dialog>
  );
}

export default function Autocadastros() {
  const [items, setItems] = useState(null);
  const [st, setSt] = useState("recebido");
  const { id: rotaId } = useParams();
  const [open, setOpen] = useState(rotaId || null);
  useEffect(() => { if (rotaId) setOpen(rotaId); }, [rotaId]);
  const load = () => api.get("/autocadastros", { params: { status: st || undefined } }).then((r) => setItems(st === "enviado" ? r.data.filter((x) => x.status === "enviado") : r.data));
  useEffect(() => { load(); }, [st]); // eslint-disable-line
  return (
    <div data-testid="autocadastros-page">
      <PageHead title="Autocadastros" sub="Cadastros preenchidos pelos clientes no link enviado pelo WhatsApp."><EnviarLinkAutocadastro onDone={load} /></PageHead>
      <div className="mb-4 flex flex-wrap gap-2">
        {[["recebido", "Aguardando validação"], ["enviado", "Link enviado"], ["devolvido", "Devolvidos"], ["validado", "Validados"], ["", "Todos"]].map(([k, l]) => (
          <button key={k} onClick={() => setSt(k)} data-testid={`autocadastros-filtro-${k || "todos"}`} className={`rounded-full border px-3 py-1 text-xs font-semibold ${st === k ? "bg-primary text-white" : "bg-card"}`}>{l}</button>
        ))}
      </div>
      {!items ? null : !items.length ? <Empty>Nenhum cadastro aqui.</Empty> : (
        <div className="grid gap-3 md:grid-cols-2">{items.map((a) => (
          <Card key={a.id} className="flex items-center justify-between gap-3 p-4" data-testid={`autocadastro-${a.id}`}>
            <div><p className="font-semibold">{a.dados?.nome || a.prefill?.nome}</p><p className="text-xs text-muted-foreground">{a.prefill?.whatsapp ? `${maskPhone(a.prefill.whatsapp)} · ` : ""}<b data-testid={`autocadastro-status-${a.id}`}>{stLink(a)}</b> · enviado {fmtDateTime(a.created_at)} por {a.corretor_nome}{a.canal ? ` (${CANAL[a.canal] || a.canal})` : ""}{a.aberto_em ? ` · aberto ${fmtDateTime(a.aberto_em)}` : ""}{a.recebido_em ? ` · preenchido ${fmtDateTime(a.recebido_em)}` : ""}{a.validado_por ? ` · validado por ${a.validado_por}` : ""}</p></div>
            <Button size="sm" variant={a.status === "recebido" ? "default" : "outline"} onClick={() => setOpen(a.id)} data-testid={`autocadastro-abrir-${a.id}`}>{a.status === "recebido" ? "Conferir" : "Ver"}</Button>
          </Card>
        ))}</div>
      )}
      {open && <Conferir id={open} onClose={(ok) => { setOpen(null); ok && load(); }} />}
    </div>
  );
}

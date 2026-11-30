import { useEffect, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { toast } from "sonner";
import { api, errMsg, fmtDateTime, fileUrl, maskCPF, maskPhone } from "@/lib/api";
import { DateField } from "@/components/Inputs";
import { FotoAmpliada, Miniatura } from "@/components/FotoAmpliada";
import { PageHead, Card, Empty, TextField } from "@/components/Kit";
import { Button } from "@/components/ui/button";
import { EnviarLinkAutocadastro, restante } from "@/components/LinkCadastro";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter } from "@/components/ui/dialog";

const ST = { enviado: "Link enviado", recebido: "Recebido – aguardando validação", devolvido: "Devolvido ao cliente", validado: "Validado", expirado: "Link expirado", descartado: "Descartado (dados apagados)", apagado_prazo: "Apagado no prazo (sem tratamento)" };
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
  const [foto, setFoto] = useState(null);
  const [dev, setDev] = useState(false);
  const [desc, setDesc] = useState(null);
  useEffect(() => { id && api.get(`/autocadastros/${id}`).then((r) => { setA(r.data); setD(r.data.dados || {}); }); }, [id]);
  if (!a) return null;
  const descartar = async () => {
    try { await api.post(`/autocadastros/${id}/descartar`, { motivo: desc }); toast.success("Descartado – dados apagados"); onClose(true); } catch (e) { toast.error(errMsg(e)); }
  };
  const validar = async (acao) => {
    try { const { data } = await api.post(`/autocadastros/${id}/validar`, { dados: d, acao: acao || null }); toast.success(data.existente ? "Vinculado ao cadastro existente" : "Cliente cadastrado"); nav(`/clientes/${data.pessoa_id}`); } catch (e) { toast.error(errMsg(e)); }
  };
  const devolver = async () => {
    try { const { data } = await api.post(`/autocadastros/${id}/devolver`, { motivo }); window.open(data.whatsapp_url, "_blank"); toast.success("Devolvido ao cliente"); onClose(true); } catch (e) { toast.error(errMsg(e)); }
  };
  return (
    <Dialog open onOpenChange={() => onClose(false)}>
      <DialogContent className="max-h-[90vh] max-w-3xl overflow-y-auto overflow-x-hidden" onEscapeKeyDown={(e) => foto && e.preventDefault()} onInteractOutside={(e) => foto && e.preventDefault()} data-testid="autocadastro-conferir">
        <DialogHeader><DialogTitle>Conferir cadastro — {a.dados?.nome || a.prefill?.nome}</DialogTitle></DialogHeader>
        {a.diferencas?.length > 0 && <div className="rounded-lg border p-2 text-xs" data-testid="autocadastro-diferencas"><p className="font-semibold">Diferenças com o cadastro existente</p>{a.diferencas.map((x) => <p key={x.campo}>{x.campo}: <span className="line-through">{String(x.atual || "—")}</span> → <b>{String(x.recebido)}</b></p>)}</div>}
        {a.existente && !a.conflito_cpf && <p className="rounded-lg bg-amber-50 p-2 text-sm text-amber-900" data-testid="autocadastro-existente">{a.existente.por === "telefone" ? "Telefone" : "CPF"} já cadastrado ({a.existente.nome}). Ao validar, os dados serão vinculados a esse cadastro.</p>}
        {a.conflito_cpf && <div className="rounded-lg border border-red-300 bg-red-50 p-3 text-sm text-red-900" data-testid="autocadastro-conflito-cpf">
          <p className="font-semibold">Telefone já cadastrado para {a.existente.nome}, mas com outro CPF.</p>
          <p>CPF atual: <b data-testid="conflito-cpf-atual">{maskCPF(a.conflito_cpf.atual)}</b> · CPF recebido: <b data-testid="conflito-cpf-recebido">{maskCPF(a.conflito_cpf.recebido)}</b></p>
          <p className="text-xs">O CPF nunca é trocado automaticamente. Escolha abaixo.</p></div>}
        <div className="grid gap-3 sm:grid-cols-2">{CAMPOS.map(([k, l]) => (k === "data_nascimento"
          ? <DateField key={k} label={l} value={d[k] || ""} onChange={(v) => setD({ ...d, [k]: v })} max={new Date().toISOString().slice(0, 10)} testid={`conf-${k}`} />
          : <TextField key={k} label={l} value={d[k] ?? ""} onChange={(v) => setD({ ...d, [k]: v })} placeholder={k === "rg" ? "123456 SSP/DF" : undefined} testid={`conf-${k}`} />))}</div>
        {d.conjuge?.nome && <p className="text-sm">Cônjuge: <b>{d.conjuge.nome}</b> · CPF {maskCPF(d.conjuge.cpf)}</p>}
        {d.endereco && <p className="text-sm">Endereço: {[d.endereco.logradouro, d.endereco.numero, d.endereco.bairro, d.endereco.cidade, d.endereco.uf].filter(Boolean).join(", ")}</p>}
        <div className="flex flex-wrap gap-3" data-testid="conf-documentos">{(a.documentos || []).map((x) => (
          <div key={x.id} className="w-20 text-[10px]"><Miniatura src={fileUrl(x.id)} nome={x.filename} imagem={/^image\//.test(x.content_type || "") || /\.(jpe?g|png|webp|heic|heif|gif)$/i.test(x.filename || "")} onAbrir={() => setFoto(x)} testid={`conf-doc-${x.id}`} />
            <p className="truncate" title={x.filename}>{x.sugestao?.rotulo ? `IA: ${x.sugestao.rotulo}` : x.filename}</p></div>))}</div>
        {foto && <FotoAmpliada src={fileUrl(foto.id)} alt={foto.filename} onClose={() => setFoto(null)} />}
        <div className="text-xs text-muted-foreground">{(a.historico || []).map((h, i) => <p key={i}>{fmtDateTime(h.data)} · {h.descricao} · {h.usuario}</p>)}</div>
        {dev && <TextField label="Motivo da devolução" value={motivo} onChange={setMotivo} testid="autocadastro-motivo-input" />}
        {a.status === "recebido" && <DialogFooter className="flex-wrap gap-2 sm:justify-end">
          {dev ? <Button variant="outline" disabled={!motivo.trim()} onClick={devolver} data-testid="autocadastro-devolver-confirmar">Devolver e avisar no WhatsApp</Button>
            : <Button variant="outline" onClick={() => setDev(true)} data-testid="autocadastro-devolver-btn">Devolver ao cliente</Button>}
          <Button variant="outline" className="text-red-600" onClick={() => setDesc("")} data-testid="autocadastro-descartar-btn">Descartar</Button>
          {a.conflito_cpf ? <>
            <Button variant="outline" onClick={() => validar("novo")} data-testid="autocadastro-criar-novo-btn">Criar novo cliente</Button>
            <Button onClick={() => validar("atualizar")} data-testid="autocadastro-atualizar-este-btn">Atualizar este cliente (troca o CPF)</Button></>
            : <Button onClick={() => validar()} data-testid="autocadastro-validar-btn">{a.existente ? "Atualizar cliente existente" : "Converter em cliente"}</Button>}
        </DialogFooter>}
        {desc !== null && <Dialog open onOpenChange={() => setDesc(null)}>
          <DialogContent data-testid="autocadastro-descartar-dialog">
            <DialogHeader><DialogTitle>Descartar cadastro</DialogTitle></DialogHeader>
            <p className="text-sm text-red-700">Os dados e arquivos deste cadastro serão APAGADOS. No histórico fica só o registro do descarte.</p>
            <textarea className="min-h-[90px] w-full rounded-md border p-2 text-sm" placeholder="Motivo do descarte (obrigatório)" value={desc} onChange={(e) => setDesc(e.target.value)} data-testid="autocadastro-descartar-motivo" />
            <DialogFooter><Button variant="ghost" onClick={() => setDesc(null)}>Cancelar</Button>
              <Button className="bg-red-600 text-white hover:bg-red-700" disabled={!desc.trim()} onClick={descartar} data-testid="autocadastro-descartar-confirmar">Descartar e apagar dados</Button></DialogFooter>
          </DialogContent></Dialog>}
      </DialogContent>
    </Dialog>
  );
}

export default function Autocadastros() {
  const [items, setItems] = useState(null);
  const [st, setSt] = useState("recebido");
  const { id: rotaId } = useParams();
  const [open, setOpen] = useState(rotaId || null);
  const [mods, setMods] = useState({});
  useEffect(() => { api.get("/cadastro-link/campos").then((r) => setMods(Object.fromEntries(r.data.modelos.map((m) => [m.id, m.nome])))).catch(() => {}); }, []);
  useEffect(() => { if (rotaId) setOpen(rotaId); }, [rotaId]);
  const load = () => api.get("/autocadastros", { params: { status: st || undefined } }).then((r) => setItems(st === "enviado" ? r.data.filter((x) => x.status === "enviado") : r.data));
  useEffect(() => { load(); }, [st]); // eslint-disable-line
  return (
    <div data-testid="autocadastros-page">
      <PageHead title="Autocadastros" sub="Cadastros preenchidos pelos clientes no link enviado pelo WhatsApp."><EnviarLinkAutocadastro onDone={load} /></PageHead>
      <div className="mb-4 flex flex-wrap gap-2">
        {[["recebido", "Aguardando validação"], ["enviado", "Link enviado"], ["devolvido", "Devolvidos"], ["validado", "Validados"], ["descartado", "Descartados"], ["", "Todos"]].map(([k, l]) => (
          <button key={k} onClick={() => setSt(k)} data-testid={`autocadastros-filtro-${k || "todos"}`} className={`rounded-full border px-3 py-1 text-xs font-semibold ${st === k ? "bg-primary text-white" : "bg-card"}`}>{l}</button>
        ))}
      </div>
      {!items ? null : !items.length ? <Empty>Nenhum cadastro aqui.</Empty> : (
        <div className="grid gap-3 md:grid-cols-2">{items.map((a) => (
          <Card key={a.id} className="flex items-center justify-between gap-3 p-4" data-testid={`autocadastro-${a.id}`}>
            <div><p className="font-semibold">{a.dados?.nome || a.prefill?.nome}</p><p className="text-xs text-muted-foreground">{a.prefill?.whatsapp ? `${maskPhone(a.prefill.whatsapp)} · ` : ""}<b data-testid={`autocadastro-status-${a.id}`}>{stLink(a)}</b> · enviado {fmtDateTime(a.created_at)} por {a.corretor_nome}{a.canal ? ` (${CANAL[a.canal] || a.canal})` : ""}{a.aberto_em ? ` · aberto ${fmtDateTime(a.aberto_em)}` : ""}{a.recebido_em ? ` · preenchido ${fmtDateTime(a.recebido_em)}` : ""}{a.validado_por ? ` · validado por ${a.validado_por}` : ""}</p>
              <p className="mt-1 flex flex-wrap gap-1 text-[11px]" data-testid={`autocadastro-info-${a.id}`}>
                <span className="rounded bg-secondary px-1.5 py-0.5" data-testid={`autocadastro-tipo-${a.id}`}>Link de {a.tipo === "proprietario" ? "proprietário" : "cliente"}</span>
                <span className="rounded bg-secondary px-1.5 py-0.5" data-testid={`autocadastro-modelo-${a.id}`}>Modelo: {a.modelo_id ? (mods[a.modelo_id] || "modelo excluído") : "padrão do sistema"}</span>
                {["enviado", "devolvido"].includes(a.status) && <span className="rounded bg-amber-100 px-1.5 py-0.5 font-semibold text-amber-900" data-testid={`autocadastro-restante-${a.id}`}>{restante(a.expires_at)}</span>}
              </p></div>
            <Button size="sm" variant={a.status === "recebido" ? "default" : "outline"} onClick={() => setOpen(a.id)} data-testid={`autocadastro-abrir-${a.id}`}>{a.status === "recebido" ? "Conferir" : "Ver"}</Button>
          </Card>
        ))}</div>
      )}
      {open && <Conferir id={open} onClose={(ok) => { setOpen(null); ok && load(); }} />}
    </div>
  );
}

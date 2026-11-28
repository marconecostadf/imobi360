import { useState } from "react";
import { PhoneInput } from "@/components/PhoneField";
import { toast } from "sonner";
import { Sparkles, Upload, CalendarPlus } from "lucide-react";
import { api, errMsg, maskPhone, fmtAgenda, isoParaLocal, localParaIso } from "@/lib/api";
import { useOrigens } from "@/components/OrigensCfg";
import { useProdutos } from "@/components/CadastroCorretor";
import { Field } from "@/components/Kit";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter } from "@/components/ui/dialog";
import { agendar as agendarComVencidos } from "@/lib/agendaVencida";

const INFO = [["faixa_valor", "Faixa de valor"], ["entrada_disponivel", "Entrada disponível"], ["parcela_desejada", "Parcela desejada"], ["forma_pagamento", "Forma de pagamento"], ["prazo_compra", "Prazo de compra"], ["finalidade", "Finalidade"]];

export default function LeadWhatsApp({ open, onClose }) {
  const produtos = useProdutos();
  const [texto, setTexto] = useState("");
  const [files, setFiles] = useState([]);
  const [busy, setBusy] = useState(false);
  const [r, setR] = useState(null);
  const [c, setC] = useState({});
  const [criado, setCriado] = useState(null);
  const reset = () => { setTexto(""); setFiles([]); setR(null); setC({}); setCriado(null); };
  const fechar = (ok) => { reset(); onClose(ok); };
  const ler = async () => {
    setBusy(true);
    try {
      const fd = new FormData();
      fd.append("texto", texto);
      files.forEach((f) => fd.append("files", f));
      const { data } = await api.post("/leads/whatsapp/extrair", fd, { timeout: 180000 });
      setR(data);
      setC({ ...data.campos, telefone: maskPhone((data.campos.telefone || "").replace(/^55(?=\d{10,11}$)/, "")), origem: data.campos.origem || "WhatsApp" });
    } catch (e) { toast.error(errMsg(e)); }
    setBusy(false);
  };
  const s = (k) => (v) => setC((x) => ({ ...x, [k]: v }));
  const inc = (k) => (r?.campos.incertos || []).includes(k) || (["nome", "telefone", "produto_id"].includes(k) && !c[k]);
  const hl = (k) => (inc(k) ? "bg-yellow-100 border-yellow-400" : "");
  const info = Object.fromEntries(INFO.map(([k]) => [k, c[k] || ""]));
  const salvar = async () => {
    setBusy(true);
    try {
      const { data } = await api.post("/leads", { nome: c.nome, email: c.email || "", telefone: c.telefone, produto_id: c.produto_id, origem: c.origem, interesse_detalhe: c.imovel_ou_lote || "",
        info_comercial: info, observacao: [c.resumo, c.proximo_passo && `Próximo passo: ${c.proximo_passo}`].filter(Boolean).join("\n"), anexos: r.anexos, origem_ia: true });
      toast.success(data.ofertado_a ? `Lead criado e ofertado a ${data.ofertado_a}` : "Lead criado");
      if (data.corretor_id && c.proximo_passo_data) setCriado(data.id); else fechar(true);
    } catch (e) { toast.error(errMsg(e)); }
    setBusy(false);
  };
  const atualizar = async () => {
    try {
      await api.post(`/leads/${r.duplicado.id}/whatsapp-merge`, { resumo: [c.resumo, c.proximo_passo && `Próximo passo: ${c.proximo_passo}`].filter(Boolean).join("\n"), info_comercial: info, anexos: r.anexos });
      toast.success("Lead existente atualizado"); fechar(true);
    } catch (e) { toast.error(errMsg(e)); }
  };
  const agendar = async () => {
    try { await agendarComVencidos({ lead_id: criado, inicio: localParaIso(isoParaLocal(c.proximo_passo_data)), tipo: c.proximo_passo_tipo || "visita", descricao: c.proximo_passo }); toast.success("Agendamento criado"); } catch (e) { toast.error(errMsg(e)); }
    fechar(true);
  };
  return (
    <Dialog open={open} onOpenChange={() => fechar(false)}>
      <DialogContent className="max-h-[92vh] max-w-5xl overflow-y-auto" data-testid="lead-whatsapp-dialog">
        <DialogHeader><DialogTitle className="flex items-center gap-2"><Sparkles className="h-5 w-5 text-amber-500" />Criar lead a partir do WhatsApp</DialogTitle></DialogHeader>
        {criado ? (
          <div className="space-y-3" data-testid="lead-whatsapp-agendar">
            <p className="text-sm">Próximo passo sugerido: <b>{c.proximo_passo}</b> ({fmtAgenda(c.proximo_passo_data)}).</p>
            <div className="flex gap-2"><Button onClick={agendar} data-testid="lead-whatsapp-agendar-btn"><CalendarPlus className="mr-1 h-4 w-4" />Criar agendamento</Button><Button variant="ghost" onClick={() => fechar(true)}>Agora não</Button></div>
          </div>
        ) : !r ? (
          <div className="space-y-3">
            <Field label="Cole a conversa copiada do WhatsApp"><Textarea rows={10} value={texto} onChange={(e) => setTexto(e.target.value)} placeholder="[10/11/2026 14:02] Maria: Oi, vi o anúncio do Unique..." data-testid="lead-whatsapp-texto" /></Field>
            <Field label="Ou envie a conversa exportada (.txt / .zip) ou prints">
              <label className="flex cursor-pointer items-center gap-2 rounded-lg border border-dashed p-4 text-sm hover:bg-secondary/40">
                <Upload className="h-4 w-4" />{files.length ? files.map((f) => f.name).join(", ") : "Selecionar arquivos"}
                <input type="file" multiple accept=".txt,.zip,image/*" className="hidden" onChange={(e) => setFiles([...e.target.files])} data-testid="lead-whatsapp-files" />
              </label>
            </Field>
            <DialogFooter><Button onClick={ler} disabled={busy || (!texto.trim() && !files.length)} data-testid="lead-whatsapp-ler-btn">{busy ? "A IA está lendo a conversa…" : "Ler com IA"}</Button></DialogFooter>
          </div>
        ) : (
          <div className="space-y-4">
            {r.duplicado && <div className="rounded-lg border border-amber-400 bg-amber-50 p-3 text-sm" data-testid="lead-whatsapp-duplicado">
              Já existe um lead com este telefone/e-mail: <b>{r.duplicado.nome}</b>{r.duplicado.corretor_nome ? ` (${r.duplicado.corretor_nome})` : ""}.
              {r.duplicado.visivel ? <Button size="sm" className="ml-2" onClick={atualizar} data-testid="lead-whatsapp-atualizar-btn">Atualizar o lead existente</Button> : " Ele pertence a outra equipe — fale com o gestor."}
            </div>}
            <div className="grid gap-4 lg:grid-cols-2">
              <div className="space-y-2" data-testid="lead-whatsapp-conferencia">
                <p className="text-xs text-muted-foreground">Confira os dados. Campos em <span className="rounded bg-yellow-100 px-1">amarelo</span> a IA não teve certeza.</p>
                {[["nome", "Nome"], ["telefone", "Telefone/WhatsApp"], ["email", "E-mail"], ["imovel_ou_lote", "Quadra/lote ou imóvel citado"]].map(([k, l]) => (
                  <Field key={k} label={l}>{k === "telefone" ? <PhoneInput className={hl(k)} value={c[k] || ""} onChange={s(k)} testid={`ia-campo-${k}`} /> : <Input className={hl(k)} value={c[k] || ""} onChange={(e) => s(k)(k === "nome" ? e.target.value.toUpperCase() : e.target.value)} data-testid={`ia-campo-${k}`} />}</Field>
                ))}
                <Field label="Produto de interesse"><select className={`h-9 w-full rounded-md border px-2 text-sm ${hl("produto_id")}`} value={c.produto_id || ""} onChange={(e) => s("produto_id")(e.target.value)} data-testid="ia-campo-produto">
                  <option value="">Selecione…</option>{produtos.map((p) => <option key={p.id} value={p.id}>{p.nome}</option>)}</select></Field>
                <Field label="Origem"><OrigemIA cls={hl("origem")} value={c.origem || ""} onChange={s("origem")} /></Field>
                <div className="grid grid-cols-2 gap-2">{INFO.map(([k, l]) => <Field key={k} label={l}><Input className={hl(k)} value={c[k] || ""} onChange={(e) => s(k)(e.target.value)} data-testid={`ia-campo-${k}`} /></Field>)}</div>
                <Field label="Resumo (vai para as observações)"><Textarea rows={4} className={hl("resumo")} value={c.resumo || ""} onChange={(e) => s("resumo")(e.target.value)} data-testid="ia-campo-resumo" /></Field>
                <Field label="Próximo passo sugerido"><Input className={hl("proximo_passo")} value={c.proximo_passo || ""} onChange={(e) => s("proximo_passo")(e.target.value)} data-testid="ia-campo-proximo" /></Field>
                <Field label="Data/hora do próximo passo"><Input type="datetime-local" className={hl("proximo_passo_data")} value={(c.proximo_passo_data || "").slice(0, 16)} onChange={(e) => s("proximo_passo_data")(e.target.value)} data-testid="ia-campo-proximo-data" /></Field>
              </div>
              <div className="rounded-lg border bg-secondary/30 p-3" data-testid="lead-whatsapp-conversa">
                <p className="mb-2 text-xs font-semibold uppercase text-muted-foreground">Conversa</p>
                <pre className="max-h-[60vh] overflow-auto whitespace-pre-wrap text-xs">{r.conversa || "(conversa enviada em imagens)"}</pre>
                {r.anexos.length > 0 && <p className="mt-2 text-xs text-muted-foreground">Anexos: {r.anexos.map((a) => a.nome).join(", ")}</p>}
              </div>
            </div>
            <DialogFooter>
              <Button variant="ghost" onClick={() => setR(null)}>Voltar</Button>
              <Button onClick={salvar} disabled={busy || !c.nome || !c.telefone || !c.produto_id} data-testid="lead-whatsapp-salvar-btn">Confirmar e salvar lead</Button>
            </DialogFooter>
          </div>
        )}
      </DialogContent>
    </Dialog>
  );
}

function OrigemIA({ cls, value, onChange }) {
  const l = useOrigens(value);
  return <select className={`h-9 w-full rounded-md border px-2 text-sm ${cls}`} value={value} onChange={(e) => onChange(e.target.value)} data-testid="ia-campo-origem"><option value="">Selecione…</option>{l.map((o) => <option key={o} value={o}>{o}</option>)}</select>;
}

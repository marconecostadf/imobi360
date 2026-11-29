import { useState } from "react";
import { toast } from "sonner";
import { Copy, MessageCircle, Send } from "lucide-react";
import { api, errMsg, fmtDateTime } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter } from "@/components/ui/dialog";
import { TextField } from "@/components/Kit";
import { PhoneField } from "@/components/PhoneField";
import { abrirWhats } from "@/lib/whats";
import { CamposFormulario } from "@/components/CamposFormulario";

export const restante = (exp) => { const h = Math.max(0, Math.round((new Date(exp) - Date.now()) / 36e5)); return `expira em ${h}h`; };

export function LinkCadastroBtn({ leadId, produtoId, pessoaId, nome, telefone, tipo = "cliente", size = "sm", variant = "outline", testid = "enviar-link-cadastro-btn", onDone }) {
  const [busy, setBusy] = useState(false);
  const [cf, setCf] = useState(false);
  const go = async (sel) => {
    setBusy(true); setCf(false);
    try {
      const { data } = await api.post("/autocadastros", { lead_id: leadId || null, pessoa_id: pessoaId || null, nome: nome || "", telefone: telefone || "", tipo, ...sel });
      window.open(data.whatsapp_url, "_blank");
      toast.success(`Link de cadastro gerado (${restante(data.expires_at)}) — conversa do WhatsApp aberta`);
      onDone?.();
    } catch (e) { toast.error(errMsg(e)); } finally { setBusy(false); }
  };
  const falta = !leadId && !pessoaId && (!(nome || "").trim() || (telefone || "").replace(/\D/g, "").length < 10);
  return (
    <span className="inline-flex flex-col gap-1">
      <CamposFormulario open={cf} tipo={tipo} produtoId={produtoId} onClose={() => setCf(false)} onConfirm={go} />
      <Button size={size} variant={variant} disabled={busy || falta} onClick={() => setCf(true)} data-testid={testid}><MessageCircle className="mr-1 h-4 w-4" />Enviar link de cadastro pelo WhatsApp</Button>
      {falta && <span className="text-xs text-muted-foreground" data-testid={`${testid}-dica`}>Preencha o nome e o WhatsApp do cliente para habilitar o envio.</span>}
    </span>
  );
}

// "ENVIAR LINK DO AUTOCADASTRO" (tela Autocadastros): mesmo link/mensagem do LinkCadastroBtn, com Copiar link e WhatsApp
export function EnviarLinkAutocadastro({ onDone }) {
  const [open, setOpen] = useState(false);
  const [nome, setNome] = useState("");
  const [tel, setTel] = useState("");
  const [res, setRes] = useState(null);
  const [busy, setBusy] = useState(false);
  const [sel, setSel] = useState(null);
  const [cf, setCf] = useState(false);
  const telOk = tel.replace(/\D/g, "").length >= 10;
  const telParcial = tel.replace(/\D/g, "").length > 3 && !telOk;
  const fechar = () => { setOpen(false); setNome(""); setTel(""); setRes(null); setSel(null); };
  const gerar = async (canal) => {
    setBusy(true);
    try {
      const { data } = await api.post("/autocadastros", { nome, telefone: telOk ? tel : "", canal, origem: "tela_autocadastro", ...(sel || {}) });
      setRes(data);
      if (canal === "whatsapp") { abrirWhats(data.whatsapp_url); toast.success("Link de cadastro gerado — conversa do WhatsApp aberta"); }
      else { await navigator.clipboard.writeText(data.link).catch(() => {}); toast.success("Link copiado"); }
      onDone?.();
    } catch (e) { toast.error(errMsg(e)); } finally { setBusy(false); }
  };
  return (
    <>
      <CamposFormulario open={cf} onClose={() => setCf(false)} onConfirm={(x) => { setSel(x); setCf(false); setOpen(true); }} />
      <Button onClick={() => setCf(true)} className="rounded-full" data-testid="autocadastro-enviar-link-btn"><Send className="mr-1 h-4 w-4" />ENVIAR LINK DO AUTOCADASTRO</Button>
      <Dialog open={open} onOpenChange={(v) => !v && fechar()}>
        <DialogContent className="max-w-md" data-testid="autocadastro-enviar-link-dialog">
          <DialogHeader><DialogTitle>Enviar link do autocadastro</DialogTitle></DialogHeader>
          <TextField label="Nome do cliente" value={nome} onChange={(v) => { setNome(v); setRes(null); }} testid="autocadastro-link-nome" />
          <PhoneField label="WhatsApp do cliente" value={tel} onChange={(v) => { setTel(v); setRes(null); }} testid="autocadastro-link-telefone" />
          <p className="text-xs text-muted-foreground">O link é único, abre o formulário de autocadastro sem login e vale pelo prazo definido em Configurações.</p>
          {res && <div className="rounded-lg bg-secondary p-2 text-xs" data-testid="autocadastro-link-gerado"><p className="break-all font-mono">{res.link}</p><p className="mt-1 text-muted-foreground" data-testid="autocadastro-link-validade">Válido até {fmtDateTime(res.expires_at)} · {restante(res.expires_at)}</p></div>}
          <DialogFooter className="gap-2">
            <Button variant="outline" disabled={busy || !nome.trim() || telParcial} onClick={() => (res ? navigator.clipboard.writeText(res.link).then(() => toast.success("Link copiado")) : gerar("copiar"))} data-testid="autocadastro-link-copiar"><Copy className="mr-1 h-4 w-4" />Copiar link</Button>
            <Button disabled={busy || !nome.trim() || !telOk} onClick={() => (res?.whatsapp_url ? abrirWhats(res.whatsapp_url) : gerar("whatsapp"))} className="bg-emerald-600 hover:bg-emerald-700" data-testid="autocadastro-link-whatsapp"><MessageCircle className="mr-1 h-4 w-4" />Enviar pelo WhatsApp</Button>
          </DialogFooter>
          {!telOk && <p className="text-xs text-muted-foreground" data-testid="autocadastro-link-dica">Para enviar pelo WhatsApp, informe o nome e o WhatsApp do cliente.</p>}
        </DialogContent>
      </Dialog>
    </>
  );
}

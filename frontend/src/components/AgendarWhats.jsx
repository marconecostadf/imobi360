// "Agendar no WhatsApp": o agendamento é feito no próprio WhatsApp do corretor (segurar o botão Enviar).
// O app deixa a mensagem pronta, mostra a dica e registra a data combinada no histórico do lead.
import { useState } from "react";
import { toast } from "sonner";
import { CalendarClock, Hand } from "lucide-react";
import { api, errMsg, waNum } from "@/lib/api";
import { Field } from "@/components/Kit";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter } from "@/components/ui/dialog";

const pad = (n) => String(n).padStart(2, "0");
export const paraLocal = (d) => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`;
const amanha9 = () => { const d = new Date(); d.setDate(d.getDate() + 1); d.setHours(9, 0, 0, 0); return paraLocal(d); };
const fmt = (v) => { const d = new Date(v); return `${pad(d.getDate())}/${pad(d.getMonth() + 1)} às ${pad(d.getHours())}:${pad(d.getMinutes())}`; };
const primeiro = (n) => { const p = (n || "").trim().split(/\s+/)[0] || ""; return p ? p[0].toUpperCase() + p.slice(1).toLowerCase() : ""; };

// O WhatsApp aceita agendar de 10 minutos a 14 dias à frente.
export function validarQuando(v, agora = new Date()) {
  const d = new Date(v);
  if (!v || Number.isNaN(d.getTime())) return "Informe a data e a hora";
  if (d - agora < 10 * 60 * 1000) return "O WhatsApp só agenda a partir de 10 minutos à frente";
  if (d - agora > 14 * 24 * 60 * 60 * 1000) return "O WhatsApp só agenda até 14 dias à frente";
  return "";
}

export function AgendarWhatsBtn({ ld, onDone }) {
  const [open, setOpen] = useState(false);
  const [texto, setTexto] = useState("");
  const [quando, setQuando] = useState("");
  const abrir = () => { setTexto(`Olá, ${primeiro(ld.nome)}! `); setQuando(amanha9()); setOpen(true); };
  const erro = validarQuando(quando);
  const ir = () => {
    const tel = waNum(ld.telefone);
    window.open(`https://wa.me/${tel}?text=${encodeURIComponent(texto.trim())}`, "_blank");
    api.post(`/leads/${ld.id}/whatsapp-agendado`, { quando: new Date(quando).toISOString(), texto })
      .then(() => { toast.success(`Registrado no histórico: mensagem para ${fmt(quando)}`); onDone?.(); })
      .catch((e) => toast.error(errMsg(e)));
    setOpen(false);
  };
  return (
    <>
      <Button size="sm" variant="outline" className="border-[#1fa855] text-[#168a45]" onClick={abrir} disabled={!ld.telefone} data-testid="lead-agendar-whats-btn">
        <CalendarClock className="mr-1 h-4 w-4" />Agendar no WhatsApp
      </Button>
      <Dialog open={open} onOpenChange={setOpen}>
        <DialogContent data-testid="agendar-whats-dialog">
          <DialogHeader><DialogTitle>Agendar mensagem no WhatsApp</DialogTitle></DialogHeader>
          <div className="space-y-3">
            <Field label="Mensagem"><Textarea rows={5} value={texto} onChange={(e) => setTexto(e.target.value)} data-testid="agendar-whats-texto" /></Field>
            <Field label="Quando enviar">
              <Input type="datetime-local" value={quando} onChange={(e) => setQuando(e.target.value)} data-testid="agendar-whats-quando" />
            </Field>
            {erro && quando && <p className="text-xs text-red-700" data-testid="agendar-whats-erro">{erro}</p>}
            <div className="rounded-lg border border-emerald-300 bg-emerald-50 p-3 text-sm text-emerald-950" data-testid="agendar-whats-dica">
              <p className="mb-1 flex items-center gap-1 font-semibold"><Hand className="h-4 w-4" />Como agendar no WhatsApp</p>
              <ol className="list-decimal space-y-0.5 pl-5">
                <li>Toque em <b>Abrir WhatsApp</b>: a conversa abre com a mensagem pronta.</li>
                <li><b>Segure</b> o botão Enviar (não toque rápido, senão a mensagem sai na hora).</li>
                <li>Escolha <b>{quando && !erro ? fmt(quando) : "a data e a hora"}</b> e confirme.</li>
              </ol>
              <p className="mt-2 text-xs text-emerald-900/80">Função nova do WhatsApp no celular (Android e iPhone), sendo liberada aos poucos. Se ainda não aparecer no seu, atualize o WhatsApp. Pode não estar disponível no WhatsApp Web e no Business.</p>
            </div>
          </div>
          <DialogFooter>
            <Button variant="ghost" onClick={() => setOpen(false)}>Cancelar</Button>
            <Button className="bg-[#1fa855] hover:bg-[#168a45]" onClick={ir} disabled={!!erro || !texto.trim()} data-testid="agendar-whats-abrir">Abrir WhatsApp</Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </>
  );
}

import { useNavigate } from "react-router-dom";
import { Bell, AlertOctagon, Users, CalendarClock, CalendarDays, FileSignature, Wallet, UserCog, MessageSquare, Info } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { api, errMsg, fmtDateTime } from "@/lib/api";
import { avisarContato } from "@/lib/contatoLead";
import { ExcluirOfertaBtn } from "@/components/escala/ExcluirOferta";

/** Botão "Estou no plantão" direto no aviso/lembrete do plantão. */
function PresencaBtn({ n }) {
  const [ok, setOk] = useState(false);
  const marcar = async (e) => {
    e.stopPropagation();
    try { const { data } = await api.post(`/plantoes/${n.plantao_id}/presenca`); setOk(true); toast.success(`Presença registrada às ${data.presenca.hora} — o gerente foi avisado`); window.dispatchEvent(new Event("notif-changed")); window.dispatchEvent(new Event("presenca-changed")); } catch (er) { toast.error(errMsg(er)); }
  };
  return ok || n.presenca_ok ? <span className="mt-1.5 inline-block rounded-full bg-emerald-100 px-2 py-0.5 text-[11px] font-semibold text-emerald-800">Presença marcada</span>
    : <button onClick={marcar} className="mt-1.5 rounded-full bg-primary px-3 py-1 text-[11px] font-semibold text-white" data-testid={`notif-presenca-${n.id}`}>Estou no plantão</button>;
}

export const TIPO_ICONE = { leads: Users, agenda: CalendarClock, plantoes: CalendarDays, propostas: FileSignature, financeiro: Wallet, equipe: UserCog, mensagens: MessageSquare, sistema: Info };

export function useAbrirNotif(onDone) {
  const nav = useNavigate();
  return async (n) => {
    if (!n.read) await api.post(`/notifications/${n.id}/read`).catch(() => {});
    window.dispatchEvent(new Event("notif-changed"));
    onDone?.();
    if (n.link) n.link.startsWith("http") ? window.open(n.link, "_blank") : nav(n.link);
  };
}

export const PRIO = { urgente: ["Urgente", "bg-red-100 text-red-700", "bg-red-600"], normal: ["Normal", "bg-secondary text-primary", "bg-emerald-700"], informativa: ["Info", "bg-sky-100 text-sky-700", "bg-sky-600"] };

export function NotifItem({ n, onOpen, testid }) {
  const Ic = n.prioridade === "urgente" ? AlertOctagon : TIPO_ICONE[n.tipo] || Bell;
  const pr = PRIO[n.prioridade] || PRIO.normal;
  return (
    <div role="button" onClick={() => onOpen(n)} className={`flex w-full cursor-pointer gap-3 border-b px-4 py-3 text-left hover:bg-secondary/60 ${n.read ? "" : "bg-emerald-50/70"}`} data-testid={testid || `notif-item-${n.id}`}>
      <span className={`mt-0.5 grid h-8 w-8 shrink-0 place-items-center rounded-full ${pr[1]}`} data-testid={`notif-prio-${n.id}`} data-prioridade={n.prioridade}><Ic className="h-4 w-4" /></span>
      <div className="min-w-0 flex-1">
        <p className={`text-sm ${n.read ? "" : "font-semibold"}`}><span className={`mr-1.5 rounded px-1.5 py-0.5 align-middle text-[9px] font-bold uppercase text-white ${pr[2]}`}>{pr[0]}</span>{n.title}</p>
        <p className="text-xs text-muted-foreground">{n.message}</p>
        {n.acao === "presenca" && n.plantao_id && <PresencaBtn n={n} />}
        {n.troca_id && n.acoes?.includes("excluir_oferta") && (n.oferta_excluida ? <span className="mt-1.5 inline-block rounded-full bg-secondary px-2 py-0.5 text-[11px] font-semibold" data-testid={`notif-oferta-excluida-${n.id}`}>Oferta excluída</span>
          : <div className="mt-1.5 flex gap-2" onClick={(e) => e.stopPropagation()}><Button size="sm" className="h-7 px-3 text-[11px]" onClick={() => onOpen(n)} data-testid={`notif-ver-${n.id}`}>VER</Button><ExcluirOfertaBtn tid={n.troca_id} testid={`notif-excluir-oferta-${n.id}`} onDone={() => window.dispatchEvent(new Event("notif-changed"))} /></div>)}
        {n.telefone && <div className="mt-1.5 flex gap-2" onClick={(e) => e.stopPropagation()}>
          <a href={`tel:+${n.telefone}`} onClick={() => avisarContato(n.lead_id, "ligacao")} className="rounded-full border px-2 py-0.5 text-[11px] font-semibold" data-testid={`notif-ligar-${n.id}`}>Ligar</a>
          <a href={`https://wa.me/${n.telefone}`} onClick={() => avisarContato(n.lead_id, "whatsapp")} target="_blank" rel="noreferrer" className="rounded-full bg-[#1fa855] px-2 py-0.5 text-[11px] font-semibold text-white" data-testid={`notif-whats-${n.id}`}>WhatsApp</a>
        </div>}
        <p className="mt-1 text-[10px] text-muted-foreground">{fmtDateTime(n.created_at)}{n.read ? " · lida" : " · não lida"}</p>
      </div>
      {!n.read && <span className="mt-2 h-2 w-2 shrink-0 rounded-full bg-amber-500" />}
    </div>
  );
}

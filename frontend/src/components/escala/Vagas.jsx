import { useEffect, useState } from "react";
import { toast } from "sonner";
import { api } from "@/lib/api";
import { br } from "@/lib/escala";
import { useAuth } from "@/context/Auth";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { erroEscala } from "@/components/escala/ErroEscala";

// Plantão vago: escolher corretor (disponíveis / com quebra de regra / indisponíveis) ou manter vago — espelho: mobile/src/components/escala/Vagas.tsx
export const pedirMotivo = (titulo) => {
  const m = window.prompt(`${titulo}\n\nMotivo (obrigatório) — sugestões: Falta de corretores disponíveis · Pedido do corretor · Cobertura de urgência · Acordo com a equipe`);
  return m && m.trim() ? m.trim() : null;
};

export function PreencherVaga({ pid, onClose, onDone }) {
  const { user } = useAuth();
  const [c, setC] = useState(null);
  const ger = ["GERENTE", "GERENTE_ADM", "ADMIN"].includes(user?.role);
  useEffect(() => { api.get(`/plantoes/${pid}/candidatos`).then((r) => setC(r.data)).catch((e) => { erroEscala(e); onClose(); }); }, [pid]); // eslint-disable-line
  const escolher = async (u, quebra) => {
    let motivo = "";
    if (quebra) { motivo = pedirMotivo(`${u.name}: ${u.motivo}`); if (!motivo) return; }
    try { await api.put(`/plantoes/${pid}`, { corretor_id: u.id, confirmar: !!quebra, motivo }); toast.success(`${u.name} colocado na vaga`); onDone(); onClose(); } catch (e) { erroEscala(e); }
  };
  const manter = async () => { const m = pedirMotivo("Manter o plantão vago"); if (!m) return; try { await api.post(`/plantoes/${pid}/manter-vago`, { motivo: m }); toast.success("Plantão mantido vago (--X--)"); onDone(); onClose(); } catch (e) { erroEscala(e); } };
  const Grupo = ({ t, l, quebra, bloq, id }) => (
    <div data-testid={`vaga-grupo-${id}`}>
      <p className="mb-1 text-xs font-bold uppercase text-muted-foreground">{t} ({l.length})</p>
      {l.map((u) => (
        <div key={u.id} className="flex items-center justify-between gap-2 border-b py-1 text-sm">
          <span>{u.name}{u.motivo && <span className="block text-xs text-muted-foreground">{u.motivo}</span>}</span>
          <Button size="sm" variant={quebra ? "outline" : "default"} className="h-7 text-xs" disabled={bloq && !ger} onClick={() => escolher(u, quebra)} data-testid={`vaga-escolher-${u.id}`}>{bloq ? "Exceção" : "Escolher"}</Button>
        </div>))}
      {!l.length && <p className="text-xs text-muted-foreground">—</p>}
    </div>
  );
  return (
    <Dialog open onOpenChange={(o) => !o && onClose()}>
      <DialogContent className="max-w-lg" data-testid="vaga-dialog">
        <DialogHeader><DialogTitle>Preencher vaga{c ? ` – ${br(c.plantao.data)} ${c.plantao.periodo_nome} – ${c.plantao.local_nome}` : ""}</DialogTitle></DialogHeader>
        {c && <div className="max-h-[60vh] space-y-3 overflow-auto">
          <Grupo t="Disponíveis" l={c.disponiveis} id="disponiveis" />
          <Grupo t="Disponíveis com quebra de regra" l={c.com_quebra} quebra id="quebra" />
          <Grupo t="Indisponíveis (só Gerente/Administrador, como exceção)" l={c.indisponiveis} quebra bloq id="indisponiveis" />
        </div>}
        <div className="flex justify-between gap-2"><Button variant="outline" onClick={manter} data-testid="vaga-manter">MANTER VAGO</Button><Button variant="ghost" onClick={onClose} data-testid="vaga-fechar">Fechar</Button></div>
      </DialogContent>
    </Dialog>
  );
}

export function ResumoGeracao({ esc, onPreencher }) {
  const qb = (esc.avisos || []).filter((a) => a.tipo === "regra_quebrada");
  const vg = (esc.avisos || []).filter((a) => a.tipo === "vaga_aberta");
  const vaga = (a) => (esc.plantoes || []).find((p) => p.data === a.data && p.local_id === a.local_id && p.periodo_id === a.periodo_id && !p.corretor_id && !p.vago_confirmado);
  return (
    <>
      {qb.length > 0 && <details className="rounded-lg border border-amber-300 bg-amber-50 p-2 text-xs text-amber-900" data-testid="resumo-quebradas">
        <summary className="cursor-pointer font-semibold">Escala gerada com {qb.length} regra(s) quebrada(s) — ver lista</summary>
        {qb.map((a, i) => <p key={i} className="mt-1" data-testid={`resumo-quebrada-${i}`}><b>{a.regra}</b> · {a.onde} · {a.quem}. <i>Motivo: {a.motivo}</i></p>)}
      </details>}
      {vg.length > 0 && <div className="rounded-lg border border-red-300 bg-red-50 p-2 text-xs text-red-900" data-testid="resumo-vagas">
        <p className="font-bold">PLANTÕES VAGOS – PREENCHER MANUALMENTE</p>
        {vg.map((a, i) => { const p = vaga(a); return (
          <div key={i} className="mt-1 flex flex-wrap items-center gap-2" data-testid={`resumo-vaga-${i}`}>
            <span>{a.mensagem}</span>
            {p ? <Button size="sm" className="h-6 bg-red-700 px-2 text-[11px] text-white hover:bg-red-800" onClick={() => onPreencher(p.id)} data-testid={`resumo-vaga-preencher-${i}`}>PREENCHER</Button> : <span className="font-semibold text-emerald-700">resolvida</span>}
          </div>); })}
      </div>}
    </>
  );
}

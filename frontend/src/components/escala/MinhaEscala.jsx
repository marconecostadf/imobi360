import { XCel } from "@/components/escala/Exclusoes";
import { useEffect, useState } from "react";
import { CalendarDays, List, LayoutGrid, Repeat, Gift, Megaphone, UserX, MessageSquarePlus } from "lucide-react";
import { api } from "@/lib/api";
import { br, diaSemana, DIAS_LONGO, parse } from "@/lib/escala";
import { Card, Empty } from "@/components/Kit";
import { Button } from "@/components/ui/button";
import { TrocaDialog, AusenciaDialog, SolicitarDialog } from "@/components/escala/Dialogs";
import { useAuth } from "@/context/Auth";

function Acoes({ p, abrir }) {
  return (
    <div className="mt-3 flex flex-wrap gap-1">
      <Button size="sm" variant="outline" className="h-7 px-2 text-xs" onClick={() => abrir("troca", p)} data-testid={`pl-trocar-${p.id}`}><Repeat className="mr-1 h-3 w-3" />Trocar</Button>
      <Button size="sm" variant="outline" className="h-7 px-2 text-xs" onClick={() => abrir("cessao", p)} data-testid={`pl-ceder-${p.id}`}><Gift className="mr-1 h-3 w-3" />Ceder</Button>
      <Button size="sm" variant="outline" className="h-7 px-2 text-xs" onClick={() => abrir("oferta", p)} data-testid={`pl-ofertar-${p.id}`}><Megaphone className="mr-1 h-3 w-3" />Oferecer</Button>
      <Button size="sm" variant="outline" className="h-7 px-2 text-xs" onClick={() => abrir("solicitar", p)} data-testid={`pl-solicitar-${p.id}`}><MessageSquarePlus className="mr-1 h-3 w-3" />Solicitar alteração</Button>
      <Button size="sm" variant="ghost" className="h-7 px-2 text-xs text-red-700" onClick={() => abrir("ausencia", p)} data-testid={`pl-ausencia-${p.id}`}><UserX className="mr-1 h-3 w-3" />Não poderei comparecer</Button>
    </div>
  );
}

export default function MinhaEscala() {
  const { user } = useAuth();
  const [d, setD] = useState(null);
  const [modo, setModo] = useState(localStorage.getItem("escala_modo") || "cards");
  const [dlg, setDlg] = useState(null);
  const load = () => api.get("/escala/minha").then((r) => setD(r.data));
  useEffect(() => { load(); }, []);
  const troca = (m) => { setModo(m); localStorage.setItem("escala_modo", m); };
  const abrir = (tipo, p) => setDlg({ tipo, p });
  const fechar = () => setDlg(null);
  const feito = () => { setDlg(null); load(); };
  if (!d) return null;
  const meus = d.plantoes.filter((p) => p.corretor_id === user.id);
  const vagos = d.plantoes.filter((p) => p.ausente_id === user.id && !p.corretor_id);
  const xs = (d.exclusoes || []).map((c) => ({ ...c, x: true, id: `${c.local_id}-${c.periodo_id}-${c.data}` }));
  const todos = [...meus, ...xs].sort((a, b) => a.data.localeCompare(b.data) || a.inicio.localeCompare(b.inicio));
  const ordem = (p) => todos.indexOf(p) >= 0 ? todos.indexOf(p) : todos.findIndex((q) => q.id === p.id);
  return (
    <div className="space-y-4" data-testid="minha-escala">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex gap-1 rounded-lg border p-1">
          <Button size="sm" variant={modo === "cards" ? "default" : "ghost"} onClick={() => troca("cards")} data-testid="minha-modo-cards"><LayoutGrid className="mr-1 h-4 w-4" />Caixinhas</Button>
          <Button size="sm" variant={modo === "lista" ? "default" : "ghost"} onClick={() => troca("lista")} data-testid="minha-modo-lista"><List className="mr-1 h-4 w-4" />Lista</Button>
        </div>
        <Button variant="outline" onClick={() => abrir("solicitar", null)} data-testid="minha-solicitar-geral"><MessageSquarePlus className="mr-1 h-4 w-4" />Solicitar alteração</Button>
      </div>
      {!meus.length && <Empty icon={CalendarDays} title="Nenhum plantão futuro" sub="Quando a escala for publicada, seus plantões aparecem aqui." />}
      {modo === "cards" ? (
        <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
          {xs.map((c) => (
            <Card key={c.id} className="order-none bg-muted/40 p-4 text-muted-foreground" style={{ order: ordem(c) }} data-testid={`minha-x-${c.id}`}>
              <p className="text-xs uppercase tracking-wide">{DIAS_LONGO[parse(c.data).getDay()]}</p>
              <p className="font-display text-2xl font-bold">{br(c.data)}</p>
              <p className="mt-1 font-semibold">{c.local_nome}</p>
              <p className="mb-1 text-sm">{c.periodo_nome} · {c.inicio}–{c.fim}</p>
              <XCel c={c} />
            </Card>
          ))}
          {meus.map((p) => (
            <Card key={p.id} style={{ order: ordem(p) }} className={`p-4 ${p.id === d.proximo ? "border-primary ring-2 ring-primary/30" : ""}`} data-testid={`minha-card-${p.id}`}>
              {p.id === d.proximo && <span className="mb-2 inline-block rounded-full bg-primary px-2 py-0.5 text-[10px] font-bold uppercase text-primary-foreground" data-testid="minha-proximo">Próximo plantão</span>}
              <p className="text-xs uppercase tracking-wide text-muted-foreground">{DIAS_LONGO[parse(p.data).getDay()]}</p>
              <p className="font-display text-2xl font-bold">{br(p.data)}</p>
              <p className="mt-1 font-semibold">{p.local_nome}</p>
              <p className="text-sm text-muted-foreground">{p.periodo_nome} · {p.inicio}–{p.fim}</p>
              <Acoes p={p} abrir={abrir} />
            </Card>
          ))}
        </div>
      ) : (
        <Card className="divide-y p-0">
          {[...meus, ...xs].sort((a, b) => ordem(a) - ordem(b)).map((p) => p.x ? (
            <div key={p.id} className="flex flex-wrap items-center gap-2 p-3 text-sm text-muted-foreground" data-testid={`minha-linha-x-${p.id}`}>
              <b>{diaSemana(p.data)} {br(p.data)}</b> · {p.local_nome} · {p.periodo_nome} ({p.inicio}–{p.fim}) <span className="min-w-[140px]"><XCel c={p} /></span>
            </div>
          ) : (
            <div key={p.id} className={`p-3 ${p.id === d.proximo ? "bg-primary/5" : ""}`} data-testid={`minha-linha-${p.id}`}>
              <p className="text-sm"><b>{diaSemana(p.data)} {br(p.data)}</b> · {p.local_nome} · {p.periodo_nome} ({p.inicio}–{p.fim}) {p.id === d.proximo && <span className="ml-2 text-xs font-bold text-primary">PRÓXIMO</span>}</p>
              <Acoes p={p} abrir={abrir} />
            </div>
          ))}
        </Card>
      )}
      {vagos.length > 0 && <Card className="bg-red-50 p-3 text-sm text-red-800" data-testid="minha-ausencias">Ausências avisadas: {vagos.map((p) => `${br(p.data)} ${p.local_nome} (${p.periodo_nome})`).join(" · ")}</Card>}
      {dlg && ["troca", "cessao", "oferta"].includes(dlg.tipo) && <TrocaDialog p={dlg.p} tipo={dlg.tipo} onClose={fechar} onDone={feito} />}
      {dlg?.tipo === "ausencia" && <AusenciaDialog p={dlg.p} onClose={fechar} onDone={feito} />}
      {dlg?.tipo === "solicitar" && <SolicitarDialog p={dlg.p} onClose={fechar} onDone={feito} />}
    </div>
  );
}

import { useCallback, useEffect, useRef, useState } from "react";
import { toast } from "sonner";
import { ChevronUp, ChevronDown, UserMinus, UserPlus, Undo2, Eye, Send, LayoutList, LayoutGrid, Shuffle, LogOut, MapPinCheck } from "lucide-react";
import { api, errMsg, fileUrl } from "@/lib/api";
import { useAuth } from "@/context/Auth";
import { Card } from "@/components/Kit";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogHeader, DialogTitle } from "@/components/ui/dialog";

// Painel da roleta em FILA ou CAIXINHAS com ordem arrastável — espelhado em mobile/src/components/RoletaOrdem.tsx
const COLS = [["proximo", "Próximo a receber"], ["fila", "Na fila"], ["recebeu", "Já recebeu nesta rodada"], ["fora", "Fora da roleta"]];
const hora = (s) => (s ? new Date(s).toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit" }) : "");
const ha = (s) => { if (!s) return null; const m = Math.max(0, Math.round((Date.now() - new Date(s)) / 60000)); return m < 60 ? `há ${m} min` : `há ${Math.floor(m / 60)}h${String(m % 60).padStart(2, "0")}`; };

function LeadsDialog({ c, modo, onClose, onDone }) {
  const [leads, setLeads] = useState(null);
  useEffect(() => { if (c) api.get("/leads", { params: { corretor_id: modo === "ver" ? c.user_id : "sem" } }).then((r) => setLeads((modo === "atribuir" ? r.data.filter((l) => !l.oferta) : r.data).slice(0, 50))).catch((e) => toast.error(errMsg(e))); }, [c, modo]);
  const atribuir = async (lid) => { try { await api.post("/leads/atribuir", { lead_ids: [lid], corretor_id: c.user_id, confirmar_excecao: true, motivo: "Atribuído direto pelo painel da roleta" }); toast.success(`Lead atribuído a ${c.nome}`); onDone(); onClose(); } catch (e) { toast.error(errMsg(e)); } };
  return (
    <Dialog open={!!c} onOpenChange={(v) => !v && onClose()}>
      <DialogContent data-testid={`roleta-leads-dialog-${modo}`}>
        <DialogHeader><DialogTitle>{modo === "ver" ? `Leads de ${c?.nome}` : `Atribuir lead direto a ${c?.nome}`}</DialogTitle></DialogHeader>
        <div className="max-h-96 space-y-1 overflow-y-auto text-sm">
          {leads?.map((l) => <div key={l.id} className="flex items-center justify-between border-b py-1.5" data-testid={`roleta-lead-${l.id}`}><span><b>{l.nome}</b> <span className="text-xs text-muted-foreground">{l.produto?.nome} · {l.status}</span></span>
            {modo === "atribuir" && <Button size="sm" onClick={() => atribuir(l.id)} data-testid={`roleta-atribuir-${l.id}`}>Atribuir</Button>}</div>)}
          {leads && !leads.length && <p className="text-muted-foreground">{modo === "ver" ? "Nenhum lead." : "Nenhum lead aguardando distribuição."}</p>}
        </div>
      </DialogContent>
    </Dialog>
  );
}

function Caixinha({ c, col, aleat, onDrag, onAcao, onMove, primeiro, ultimo, onLeads }) {
  return (
    <div draggable onDragStart={(e) => { e.dataTransfer.setData("text/plain", JSON.stringify({ uid: c.user_id, col })); onDrag(c.user_id); }}
      className={`cursor-grab space-y-1 rounded-xl border bg-card p-3 text-xs shadow-sm transition-shadow hover:shadow-md active:cursor-grabbing ${col === "proximo" ? "border-2 border-emerald-500 bg-emerald-50" : col === "fora" ? "opacity-80" : ""}`} data-testid={`roleta-card-${c.user_id}`}>
      <div className="flex items-center gap-2">
        {c.photo_id ? <img src={fileUrl(c.photo_id)} alt="" className="h-9 w-9 rounded-full object-cover" /> : <span className="grid h-9 w-9 place-items-center rounded-full bg-secondary text-sm font-bold">{c.nome[0]}</span>}
        <div className="min-w-0 flex-1"><p className="truncate text-sm font-semibold">{c.nome}</p>
          <p className="text-muted-foreground">{!aleat && c.posicao ? <b data-testid={`roleta-card-pos-${c.user_id}`}>{c.posicao}º da fila</b> : null}{!aleat && c.posicao ? " · " : ""}rodada {c.rodada}</p></div>
        {(col === "fila" || col === "proximo") && !aleat && <div className="flex flex-col"><button type="button" disabled={primeiro} onClick={() => onMove(c.user_id, -1)} aria-label="Subir" data-testid={`roleta-up-${c.user_id}`} className="disabled:opacity-30"><ChevronUp className="h-4 w-4" /></button><button type="button" disabled={ultimo} onClick={() => onMove(c.user_id, 1)} aria-label="Descer" data-testid={`roleta-down-${c.user_id}`} className="disabled:opacity-30"><ChevronDown className="h-4 w-4" /></button></div>}
      </div>
      <p data-testid={`roleta-card-sit-${c.user_id}`}>{c.recebeu_rodada ? <span className="font-semibold text-emerald-700">✓ Recebeu {c.ultimo_lead_em ? `às ${hora(c.ultimo_lead_em)}` : ""}</span> : col === "fora" ? <span className="font-semibold text-red-700">{c.motivo}</span> : <span className="font-semibold text-amber-700">Falta receber</span>}</p>
      <p>Leads: <b>{c.recebidos_turno}</b> no turno · <b>{c.recebidos_dia}</b> no dia{c.ultimo_lead_em ? ` · último ${ha(c.ultimo_lead_em)}` : ""}</p>
      <p className="text-muted-foreground">{c.origem}{c.turno ? ` · ${c.turno}` : ""}{c.escala ? ` · ${c.escala}` : ""}</p>
      <p className="truncate text-muted-foreground" title={c.produtos}>Produtos: {c.produtos}</p>
      <p>{c.notificacoes ? "🔔 Notificações ligadas" : "🔕 Notificações desligadas"} · {c.participando ? "Participando (confirmado)" : "Não confirmado"}{c.leads_abertos ? <span className="ml-1 rounded-full bg-red-100 px-1.5 font-bold text-red-800" data-testid={`roleta-card-abertos-${c.user_id}`}>{c.leads_abertos} sem atendimento</span> : null}</p>
      <div className="flex flex-wrap gap-1 pt-1">
        {col === "fora" ? <Button size="sm" variant="outline" className="h-6 px-2 text-[11px]" onClick={() => onAcao(c, "incluir")} data-testid={`roleta-incluir-${c.user_id}`}><UserPlus className="mr-1 h-3 w-3" />Incluir no turno</Button>
          : <Button size="sm" variant="ghost" className="h-6 px-2 text-[11px]" onClick={() => onAcao(c, "retirar")} data-testid={`roleta-retirar-${c.user_id}`}><UserMinus className="mr-1 h-3 w-3" />Retirar do turno</Button>}
        {c.plantao?.estado === "presente" && <Button size="sm" variant="ghost" className="h-6 px-2 text-[11px] text-red-700" onClick={() => onAcao(c, "sair_plantao")} data-testid={`roleta-sair-plantao-${c.user_id}`}><LogOut className="mr-1 h-3 w-3" />Sair do plantão</Button>}
        {c.plantao?.estado === "saiu" && <Button size="sm" variant="ghost" className="h-6 px-2 text-[11px]" onClick={() => onAcao(c, "voltar_plantao")} data-testid={`roleta-voltar-plantao-${c.user_id}`}><MapPinCheck className="mr-1 h-3 w-3" />Voltar ao plantão</Button>}
        {col === "recebeu" && <Button size="sm" variant="ghost" className="h-6 px-2 text-[11px]" onClick={() => onAcao(c, "devolver")} data-testid={`roleta-devolver-${c.user_id}`}><Undo2 className="mr-1 h-3 w-3" />Devolver a vez</Button>}
        <Button size="sm" variant="ghost" className="h-6 px-2 text-[11px]" onClick={() => onLeads(c, "ver")} data-testid={`roleta-ver-leads-${c.user_id}`}><Eye className="mr-1 h-3 w-3" />Ver leads</Button>
        <Button size="sm" variant="ghost" className="h-6 px-2 text-[11px]" onClick={() => onLeads(c, "atribuir")} data-testid={`roleta-atribuir-direto-${c.user_id}`}><Send className="mr-1 h-3 w-3" />Atribuir lead direto</Button>
      </div>
    </div>
  );
}

export function RoletaOrdem({ id, onChange }) {
  const { user } = useAuth();
  const [k, setK] = useState(null);
  const [view, setView] = useState("fila");
  const [leadsDlg, setLeadsDlg] = useState(null);
  const [over, setOver] = useState(null);
  const ver = useRef({ n: -1, hash: null });
  const cb = useRef(onChange);
  cb.current = onChange;
  const load = useCallback(() => api.get(`/roletas/${id}/kanban`).then((r) => { setK(r.data); ver.current.n = r.data.versao?.n ?? 0; cb.current?.(); }).catch((e) => toast.error(errMsg(e))), [id]);
  useEffect(() => { load(); api.get("/me/prefs/roleta").then((r) => r.data?.view && setView(r.data.view)).catch(() => {}); }, [load]);
  useEffect(() => {
    const t = setInterval(async () => {
      try {
        const { data } = await api.get(`/roletas/${id}/kanban/versao`);
        if (ver.current.hash && data.hash !== ver.current.hash) {
          if (data.versao?.n > ver.current.n && data.versao.por_id !== user.id) toast.info(`A ordem foi alterada por ${data.versao.por}`, { id: "roleta-ordem-alterada" });
          load();
        }
        ver.current.hash = data.hash;
      } catch { /* sem rede: tenta de novo */ }
    }, 5000);
    return () => clearInterval(t);
  }, [id, load, user.id]);
  if (!k) return null;
  const aleat = k.forma === "aleatoria";
  const fila = [...k.colunas.proximo, ...k.colunas.fila];
  const salvarView = (v) => { setView(v); api.put("/me/prefs/roleta", { view: v }).catch((e) => toast.error(errMsg(e))); };
  const ordem = async (ids) => { try { await api.post(`/roletas/${id}/ordem`, { ordem: ids }); toast.success("Ordem de atendimento atualizada"); } catch (e) { toast.error(errMsg(e)); } load(); };
  const mover = (uid, d) => { const ids = fila.map((c) => c.user_id); const i = ids.indexOf(uid); const j = i + d; if (j < 0 || j >= ids.length) return; [ids[i], ids[j]] = [ids[j], ids[i]]; ordem(ids); };
  const acao = async (c, a) => {
    if (a === "sair_plantao" || a === "voltar_plantao") return plantao(c, a === "sair_plantao");
    let motivo = "";
    if (a === "retirar") { motivo = window.prompt(`Retirar ${c.nome} do turno — motivo (opcional)`); if (motivo === null) return; }
    if (a === "devolver" && !window.confirm(`Devolver a vez a ${c.nome}?`)) return;
    try { await api.post(`/roletas/${id}/fila/acao`, { user_id: c.user_id, acao: a, motivo: motivo || "" }); toast.success(a === "devolver" ? `Vez devolvida a ${c.nome}` : a === "retirar" ? `${c.nome} retirado(a) do turno` : `${c.nome} incluído(a) no turno`); } catch (e) { toast.error(errMsg(e)); }
    load();
  };
  // SDR marca que o corretor saiu do plantão (o mesmo que o "Sair do plantão" do corretor) ou desfaz
  const plantao = async (c, sair) => {
    let motivo = "";
    if (sair) { motivo = window.prompt(`${c.nome} saiu do plantão? Ele sai da roleta e não recebe mais leads do plantão até voltar.\n\nMotivo (opcional):`, ""); if (motivo === null) return; }
    else if (!window.confirm(`${c.nome} voltou ao plantão? Ele entra de novo no fim da roleta.`)) return;
    try { await api.post(`/plantao/corretor/${c.user_id}/${sair ? "sair" : "voltar"}`, sair ? { motivo } : {}); toast.success(sair ? `${c.nome} saiu do plantão e da roleta` : `${c.nome} voltou ao plantão`); window.dispatchEvent(new Event("presenca-changed")); } catch (e) { toast.error(errMsg(e)); }
    load();
  };
  const soltar = (alvo, antesDe) => (e) => {
    e.preventDefault(); setOver(null);
    let d; try { d = JSON.parse(e.dataTransfer.getData("text/plain")); } catch { return; }
    const c = [...fila, ...k.colunas.recebeu, ...k.colunas.fora].find((x) => x.user_id === d.uid);
    if (!c) return;
    const naFila = alvo === "fila" || alvo === "proximo";
    if (d.col === "fora" && naFila) return acao(c, "incluir");
    if (d.col === "recebeu" && naFila) return acao(c, "devolver");
    if ((d.col === "fila" || d.col === "proximo") && alvo === "fora") return acao(c, "retirar");
    if ((d.col === "fila" || d.col === "proximo") && naFila && !aleat) {
      const ids = fila.map((x) => x.user_id).filter((u) => u !== d.uid);
      const i = alvo === "proximo" ? 0 : antesDe ? ids.indexOf(antesDe) : ids.length;
      ids.splice(i < 0 ? ids.length : i, 0, d.uid);
      ordem(ids);
    }
  };
  const zona = (col) => ({ onDragOver: (e) => { e.preventDefault(); setOver(col); }, onDragLeave: () => setOver(null), onDrop: soltar(col) });
  const props = (c, col, i, n) => ({ c, col, aleat, onDrag: () => {}, onAcao: acao, onMove: mover, primeiro: i === 0, ultimo: i === n - 1, onLeads: (x, m) => setLeadsDlg({ c: x, m }) });
  return (
    <Card className="space-y-3 p-4" data-testid="roleta-ordem">
      <div className="flex flex-wrap items-center gap-2">
        <h3 className="font-display text-lg font-semibold">Ordem de atendimento</h3>
        <span className="text-xs text-muted-foreground">rodada <b data-testid="roleta-ordem-rodada">{k.rodada}</b>{k.turno ? ` · turno ${k.turno.inicio}–${k.turno.fim}` : ""}</span>
        <div className="ml-auto flex rounded-full border p-0.5" role="tablist">
          <button type="button" onClick={() => salvarView("fila")} className={`flex items-center gap-1 rounded-full px-3 py-1 text-xs font-semibold ${view === "fila" ? "bg-primary text-primary-foreground" : ""}`} data-testid="roleta-view-fila"><LayoutList className="h-3.5 w-3.5" />Fila de atendimento</button>
          <button type="button" onClick={() => salvarView("caixinhas")} className={`flex items-center gap-1 rounded-full px-3 py-1 text-xs font-semibold ${view === "caixinhas" ? "bg-primary text-primary-foreground" : ""}`} data-testid="roleta-view-caixinhas"><LayoutGrid className="h-3.5 w-3.5" />Caixinhas</button>
        </div>
      </div>
      {aleat && <p className="flex items-center gap-1 rounded-lg bg-sky-50 px-3 py-2 text-sm text-sky-900" data-testid="roleta-aviso-aleatoria"><Shuffle className="h-4 w-4" />Roleta aleatória – sorteio entre os que ainda não receberam</p>}
      {!k.em_turno && <p className="text-sm text-muted-foreground">Fora do horário de plantão — sem participantes agora.</p>}
      {view === "caixinhas" ? (
        <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-4" data-testid="roleta-kanban">
          {COLS.filter(([c]) => !(aleat && c === "proximo")).map(([col, tit]) => (
            <div key={col} {...zona(col)} className={`min-h-[120px] space-y-2 rounded-xl border-2 border-dashed p-2 ${over === col ? "border-primary bg-primary/5" : "border-transparent bg-secondary/40"}`} data-testid={`roleta-col-${col}`}>
              <p className="text-xs font-bold uppercase text-muted-foreground">{tit} ({k.colunas[col].length})</p>
              {k.colunas[col].map((c, i) => <div key={c.user_id} onDragOver={(e) => e.preventDefault()} onDrop={col === "fila" ? (e) => { e.stopPropagation(); soltar("fila", c.user_id)(e); } : undefined}><Caixinha {...props(c, col, col === "fila" ? i + k.colunas.proximo.length : i, col === "fila" || col === "proximo" ? fila.length : 0)} primeiro={col === "proximo" || (col === "fila" && i + k.colunas.proximo.length === 0)} ultimo={(col === "fila" || col === "proximo") && (col === "fila" ? i + k.colunas.proximo.length : i) === fila.length - 1} /></div>)}
            </div>
          ))}
        </div>
      ) : (
        <div className="space-y-3" data-testid="roleta-lista">
          <ol {...zona("fila")} className={`space-y-1 rounded-xl border-2 border-dashed p-1 ${over === "fila" ? "border-primary" : "border-transparent"}`}>
            {fila.map((c, i) => (
              <li key={c.user_id} draggable onDragStart={(e) => e.dataTransfer.setData("text/plain", JSON.stringify({ uid: c.user_id, col: "fila" }))} onDragOver={(e) => e.preventDefault()} onDrop={(e) => { e.stopPropagation(); soltar("fila", c.user_id)(e); }}
                className={`flex cursor-grab items-center gap-3 rounded-lg border px-3 py-2 text-sm ${i === 0 && !aleat ? "border-emerald-500 bg-emerald-50 font-semibold" : "bg-card"}`} data-testid={`roleta-fila-${c.user_id}`}>
                {!aleat && <span className="w-8 tabular font-bold">{i + 1}º</span>}<span className="flex-1">{c.nome} <span className="text-xs font-normal text-muted-foreground">· {c.recebidos_turno} no turno · {c.origem}</span></span>
                {!aleat && <><button type="button" disabled={i === 0} onClick={() => mover(c.user_id, -1)} aria-label="Subir" data-testid={`roleta-fila-up-${c.user_id}`} className="disabled:opacity-30"><ChevronUp className="h-4 w-4" /></button><button type="button" disabled={i === fila.length - 1} onClick={() => mover(c.user_id, 1)} aria-label="Descer" data-testid={`roleta-fila-down-${c.user_id}`} className="disabled:opacity-30"><ChevronDown className="h-4 w-4" /></button></>}
                {c.plantao?.estado === "presente" && <Button size="sm" variant="ghost" className="h-7 text-xs text-red-700" onClick={() => acao(c, "sair_plantao")} data-testid={`roleta-fila-sair-plantao-${c.user_id}`}><LogOut className="mr-1 h-3 w-3" />Sair do plantão</Button>}
                {c.plantao?.estado === "saiu" && <Button size="sm" variant="ghost" className="h-7 text-xs" onClick={() => acao(c, "voltar_plantao")} data-testid={`roleta-fila-voltar-plantao-${c.user_id}`}><MapPinCheck className="mr-1 h-3 w-3" />Voltar ao plantão</Button>}
                <Button size="sm" variant="ghost" className="h-7 text-xs" onClick={() => acao(c, "retirar")} data-testid={`roleta-fila-retirar-${c.user_id}`}><UserMinus className="mr-1 h-3 w-3" />Retirar</Button>
              </li>
            ))}
            {!fila.length && <li className="p-2 text-sm text-muted-foreground">Ninguém na fila nesta rodada.</li>}
          </ol>
          {[["recebeu", "Já recebeu nesta rodada"], ["fora", "Fora da roleta"]].map(([col, tit]) => k.colunas[col].length > 0 && (
            <div key={col} {...zona(col)} data-testid={`roleta-lista-${col}`}><p className="mb-1 text-xs font-bold uppercase text-muted-foreground">{tit}</p>
              {k.colunas[col].map((c) => <div key={c.user_id} draggable onDragStart={(e) => e.dataTransfer.setData("text/plain", JSON.stringify({ uid: c.user_id, col }))} className="flex cursor-grab items-center gap-2 py-1 text-sm">{c.nome} <span className="text-xs text-muted-foreground">{col === "recebeu" ? `✓ ${hora(c.ultimo_lead_em)}` : c.motivo}</span>
                {c.plantao?.estado === "presente" && <Button size="sm" variant="ghost" className="h-7 text-xs text-red-700" onClick={() => acao(c, "sair_plantao")} data-testid={`roleta-lista-sair-plantao-${c.user_id}`}><LogOut className="mr-1 h-3 w-3" />Sair do plantão</Button>}
                {c.plantao?.estado === "saiu" && <Button size="sm" variant="ghost" className="h-7 text-xs" onClick={() => acao(c, "voltar_plantao")} data-testid={`roleta-lista-voltar-plantao-${c.user_id}`}><MapPinCheck className="mr-1 h-3 w-3" />Voltar ao plantão</Button>}
                {col === "recebeu" ? <Button size="sm" variant="ghost" className="h-7 text-xs" onClick={() => acao(c, "devolver")} data-testid={`roleta-lista-devolver-${c.user_id}`}><Undo2 className="mr-1 h-3 w-3" />Devolver a vez</Button>
                  : <Button size="sm" variant="ghost" className="h-7 text-xs" onClick={() => acao(c, "incluir")} data-testid={`roleta-lista-incluir-${c.user_id}`}><UserPlus className="mr-1 h-3 w-3" />Incluir no turno</Button>}</div>)}
            </div>
          ))}
        </div>
      )}
      <p className="text-xs text-muted-foreground">Arraste para mudar a ordem (ou use ▲▼). A nova ordem vale na hora e até o fim da rodada{k.tipo === "plantao" ? "; na rodada seguinte volta à ordem da escala" : k.manter_ordem ? "; esta roleta mantém a ordem alterada nas próximas rodadas" : "; na rodada seguinte volta à ordem padrão"}.</p>
      {leadsDlg && <LeadsDialog c={leadsDlg.c} modo={leadsDlg.m} onClose={() => setLeadsDlg(null)} onDone={load} />}
    </Card>
  );
}

export function MinhaPosicao() {
  const [d, setD] = useState([]);
  useEffect(() => { const l = () => api.get("/roletas-minha-posicao").then((r) => setD(r.data)).catch(() => {}); l(); const t = setInterval(l, 60000); return () => clearInterval(t); }, []);
  if (!d.length) return null;
  return (
    <Card className="mb-6 space-y-1 border-emerald-300 bg-emerald-50 p-4 text-sm" data-testid="minha-posicao-roleta">
      {d.map((x) => <p key={x.roleta} data-testid={`minha-posicao-${x.roleta}`}>Roleta <b>{x.roleta}</b>: {x.fora ? `você está fora da roleta (${x.fora})` : x.recebeu_rodada ? "você já recebeu nesta rodada" : x.aleatoria ? "você está participando (sorteio)" : x.posicao ? <>você é o <b>{x.posicao}º</b> da fila</> : "você ainda não será contemplado(a)"}</p>)}
    </Card>
  );
}

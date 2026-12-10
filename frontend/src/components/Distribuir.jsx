import { useEffect, useState } from "react";
import { toast } from "sonner";
import { Shuffle, UserCheck } from "lucide-react";
import { api, errMsg } from "@/lib/api";
import { useAuth } from "@/context/Auth";
import { NativeSelect, TextField } from "@/components/Kit";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter } from "@/components/ui/dialog";

export const nomeRoleta = (r) => `${r.nome}${r.tipo === "plantao" ? " (Roleta do Plantão)" : ""}`;

/** Escolha da distribuição: roleta (inclui a do Plantão) ou atribuição direta a um corretor. `value` = { modo, roleta_id, corretor_id }. */
export function EscolhaDistribuicao({ value, onChange, auto = false }) {
  const [rs, setRs] = useState([]);
  const [cors, setCors] = useState([]);
  const [busca, setBusca] = useState("");
  useEffect(() => {
    api.get("/roletas").then((r) => setRs(r.data.filter((x) => x.status === "ativa"))).catch(() => {});
    api.get("/leads-corretores").then((r) => setCors(r.data)).catch(() => {});
  }, []);
  const modos = [...(auto ? [["auto", "Automático (roleta do produto)"]] : []), ["roleta", "Roleta"], ["direto", "Atribuir direto a um corretor"]];
  const lista = cors.filter((c) => c.name.toLowerCase().includes(busca.trim().toLowerCase()));
  return (
    <div className="space-y-3" data-testid="distribuicao-escolha">
      <div className="flex flex-wrap gap-2">
        {modos.map(([k, l]) => (
          <button key={k} type="button" onClick={() => onChange({ ...value, modo: k })} data-testid={`distribuicao-modo-${k}`}
            className={`rounded-full border px-3 py-1 text-xs font-semibold transition-colors ${value.modo === k ? "bg-primary text-white" : "bg-card"}`}>{l}</button>
        ))}
      </div>
      {value.modo === "roleta" && <NativeSelect label="Roleta" value={value.roleta_id || ""} onChange={(v) => onChange({ ...value, roleta_id: v })} placeholder="Escolha a roleta…"
        options={rs.map((r) => ({ value: r.id, label: nomeRoleta(r) }))} testid="distribuicao-roleta-select" />}
      {value.modo === "direto" && (
        <div className="space-y-2">
          <TextField label="Buscar corretor pelo nome" value={busca} onChange={setBusca} testid="distribuicao-busca" />
          <div className="max-h-56 space-y-1 overflow-y-auto rounded-lg border p-1" data-testid="distribuicao-corretores">
            {lista.map((c) => (
              <button key={c.id} type="button" onClick={() => onChange({ ...value, corretor_id: c.id })} data-testid={`distribuicao-corretor-${c.id}`}
                className={`flex w-full items-center justify-between rounded-md px-2 py-1.5 text-left text-sm ${value.corretor_id === c.id ? "bg-primary/10 font-semibold text-primary" : "hover:bg-secondary"}`}>
                <span>{c.name}</span><span className="text-[11px] text-muted-foreground">{c.produto?.modo === "focado" ? "focado" : ""}</span>
              </button>
            ))}
            {!lista.length && <p className="p-2 text-xs text-muted-foreground">Nenhum corretor encontrado.</p>}
          </div>
          <p className="text-xs text-muted-foreground">Vai direto para o corretor, sem passar pela roleta (não altera a ordem do rodízio).</p>
        </div>
      )}
    </div>
  );
}

/** Roleta que já vale para os leads (a que o lead está aguardando ou a do produto, igual ao automático do sistema). Só sugere quando todos caem na mesma roleta ativa. */
export function roletaIndicada(leads, roletas) {
  if (!leads?.length || leads.some((l) => !l || l.corretor_id || l.oferta)) return null;
  const ativas = roletas.filter((r) => r.status === "ativa");
  const doProduto = (pid) => pid && (ativas.find((r) => r.tipo === "plantao" && r.produto_id === pid)
    || ativas.find((r) => r.tipo !== "plantao" && r.produto_id === pid) || ativas.find((r) => r.tipo !== "plantao" && r.produto_id === "todos"));
  const ids = leads.map((l) => (ativas.find((r) => r.id === l.roleta?.id) || doProduto(l.produto?.id || l.produto_id))?.id);
  return ids[0] && ids.every((x) => x === ids[0]) ? ativas.find((r) => r.id === ids[0]) : null;
}

export const distribuicaoOk = (v) => v.modo === "auto" || (v.modo === "roleta" && v.roleta_id) || (v.modo === "direto" && v.corretor_id);

/** Botão + diálogo de distribuição para 1 ou vários leads. Só para quem tem "leads.distribuir". */
export function DistribuirBtn({ ids, leads, onDone, size = "default", testid = "distribuir-btn" }) {
  const { can } = useAuth();
  const [open, setOpen] = useState(false);
  const [v, setV] = useState({ modo: "roleta" });
  const [indicada, setIndicada] = useState(null);
  const abrir = async () => {
    let r = null;
    if (leads?.length) { try { r = roletaIndicada(leads, (await api.get("/roletas")).data); } catch { r = null; } }
    setIndicada(r);
    setV(r ? { modo: "roleta", roleta_id: r.id } : { modo: "roleta" });
    setOpen(true);
  };
  const [motivo, setMotivo] = useState("");
  const [busy, setBusy] = useState(false);
  if (!can("leads.distribuir")) return null;
  const enviar = async (confirmar = false) => {
    setBusy(true);
    try {
      if (v.modo === "roleta") {
        const { data } = await api.post("/leads/enviar-roleta", { lead_ids: ids, roleta_id: v.roleta_id, motivo });
        const of = data.enviados.filter((x) => x.ofertado_a);
        toast.success(ids.length === 1 ? (of.length ? `Ofertado a ${of[0].ofertado_a} (${data.roleta})` : `Lead aguardando distribuição na roleta ${data.roleta}`) : `${ids.length} lead(s) enviados à roleta ${data.roleta}`);
      } else {
        const { data } = await api.post("/leads/atribuir", { lead_ids: ids, corretor_id: v.corretor_id, confirmar_excecao: confirmar, motivo });
        toast.success(`${data.atribuidos} lead(s) atribuído(s) direto ao corretor${data.excecoes ? ` · ${data.excecoes} com exceção` : ""}`);
      }
      setOpen(false); setV({ modo: "roleta" }); setMotivo(""); onDone?.();
    } catch (e) {
      const d = e.response?.data?.detail;
      if (e.response?.status === 409 && d?.code === "produto_nao_atendido" && window.confirm(`${d.message}.\n\nAtribuir mesmo assim? A exceção ficará registrada com o seu nome.`)) { setBusy(false); return enviar(true); }
      if (!(e.response?.status === 409 && d?.code)) toast.error(errMsg(e));
    } finally { setBusy(false); }
  };
  return (
    <>
      <Button size={size} onClick={abrir} disabled={!ids.length} data-testid={testid}><Shuffle className="mr-1 h-4 w-4" />Distribuir{ids.length > 1 ? ` (${ids.length})` : ""}</Button>
      <Dialog open={open} onOpenChange={setOpen}>
        <DialogContent className="max-w-lg" data-testid="distribuir-dialog">
          <DialogHeader><DialogTitle>Distribuir {ids.length === 1 ? "lead" : `${ids.length} leads`}</DialogTitle></DialogHeader>
          {indicada && v.modo === "roleta" && v.roleta_id === indicada.id && <p className="rounded-md bg-emerald-50 p-2 text-xs text-emerald-800" data-testid="distribuir-roleta-indicada">Roleta já indicada para {ids.length === 1 ? "este lead" : "estes leads"}: <b>{nomeRoleta(indicada)}</b>. É só enviar, ou escolha outra opção.</p>}
          <EscolhaDistribuicao value={v} onChange={setV} />
          <TextField label="Motivo (opcional)" value={motivo} onChange={setMotivo} testid="distribuir-motivo" />
          <DialogFooter><Button onClick={() => enviar(false)} disabled={busy || !distribuicaoOk(v)} data-testid="distribuir-confirmar"><UserCheck className="mr-1 h-4 w-4" />{v.modo === "direto" ? "Atribuir" : "Enviar para a roleta"}</Button></DialogFooter>
        </DialogContent>
      </Dialog>
    </>
  );
}

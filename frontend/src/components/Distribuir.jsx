import { useEffect, useRef, useState } from "react";
import { toast } from "sonner";
import { Shuffle, UserCheck } from "lucide-react";
import { api, errMsg } from "@/lib/api";
import { useAuth } from "@/context/Auth";
import { NativeSelect, TextField } from "@/components/Kit";
import { DadosLead, useDadosLead } from "@/components/DadosLead";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter } from "@/components/ui/dialog";

export const nomeRoleta = (r) => `${r.nome}${r.tipo === "plantao" ? " (Roleta do Plantão)" : ""}`;

/** Escolha da distribuição: roleta (inclui a do Plantão) ou atribuição direta a um corretor. `value` = { modo, roleta_id, corretor_id }. */
export function EscolhaDistribuicao({ value, onChange, auto = false, extra = null }) {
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
        options={[...rs, ...(extra && !rs.some((r) => r.id === extra.id) ? [extra] : [])].map((r) => ({ value: r.id, label: nomeRoleta(r) }))} testid="distribuicao-roleta-select" />}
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

export const distribuicaoOk = (v) => v.modo === "auto" || (v.modo === "roleta" && v.roleta_id) || (v.modo === "direto" && v.corretor_id);

/** Pelo interesse: cada lead vai para a roleta do produto do interesse cadastrado (que já entrega ao corretor da vez).
 *  Lead sem interesse: o SDR cadastra o interesse aqui (recomendado) ou atribui direto a um corretor. */
function PeloInteresse({ previa, ints, escolha, setEscolha, irDireto, comDados }) {
  const sem = previa.filter((l) => l.situacao === "sem_interesse");
  const semRoleta = previa.filter((l) => l.situacao === "sem_roleta");
  const ok = previa.filter((l) => l.situacao === "ok");
  const opts = ints.filter((i) => i.ativo && i.produto_id).map((i) => ({ value: i.id, label: i.nome }));
  return (
    <div className="space-y-2" data-testid="distribuir-interesse">
      {ok.length > 0 && (
        <div className="rounded-md bg-emerald-50 p-2 text-xs text-emerald-800" data-testid="distribuir-interesse-ok">
          <p className="mb-1 font-semibold">Vai para a roleta do produto de interesse, que já entrega ao corretor da vez:</p>
          <ul className="space-y-0.5">{ok.map((l) => <li key={l.lead_id}>{l.nome}: <b>{l.interesse?.nome}</b> → roleta <b>{nomeRoleta(l.roleta)}</b>{l.corretor_nome ? ` (sai de ${l.corretor_nome})` : ""}</li>)}</ul>
        </div>
      )}
      {semRoleta.length > 0 && (
        <div className="rounded-md bg-red-50 p-2 text-xs text-red-800" data-testid="distribuir-interesse-sem-roleta">
          {semRoleta.map((l) => <p key={l.lead_id}>{l.nome}: o produto {l.produto?.nome} não tem roleta ativa.</p>)}
          <button type="button" className="mt-1 font-semibold underline" onClick={irDireto} data-testid="distribuir-sem-roleta-direto">Atribuir direto a um corretor</button>
        </div>
      )}
      {previa.some((l) => l.oferta) && <p className="rounded-md bg-amber-50 p-2 text-xs text-amber-900">Há lead aguardando aceite de um corretor: espere o aceite ou o prazo vencer.</p>}
      {sem.length > 0 && (
        <div className="space-y-2 rounded-md border border-amber-300 bg-amber-50 p-2 text-xs text-amber-900" data-testid="distribuir-sem-interesse">
          <p><b>{sem.length === 1 ? "Este lead está" : `${sem.length} leads estão`} sem interesse cadastrado.</b> {comDados ? "Escolha o interesse acima" : "Cadastre o interesse"} para enviar à roleta do produto (recomendado) ou atribua direto a um corretor.</p>
          {!comDados && sem.map((l) => (
            <NativeSelect key={l.lead_id} label={`Interesse de ${l.nome}`} value={escolha[l.lead_id] || ""} onChange={(v) => setEscolha({ ...escolha, [l.lead_id]: v })}
              options={opts} placeholder="Escolha o produto de interesse…" testid={`distribuir-interesse-select-${l.lead_id}`} />
          ))}
          <button type="button" className="font-semibold underline" onClick={irDireto} data-testid="distribuir-sem-interesse-direto">Prefiro atribuir direto a um corretor</button>
        </div>
      )}
    </div>
  );
}

/** Botão + diálogo de distribuição para 1 ou vários leads. Só para quem tem "leads.distribuir". */
export function DistribuirBtn({ ids, onDone, size = "default", testid = "distribuir-btn", redistribuir = false }) {
  const { can } = useAuth();
  const [open, setOpen] = useState(false);
  const [v, setV] = useState({ modo: "interesse" });
  const [indicada, setIndicada] = useState(null);
  const [previa, setPrevia] = useState([]);
  const [ints, setInts] = useState([]);
  const [escolha, setEscolha] = useState({});
  const dl = useDadosLead();
  const pedido = useRef(0);
  const [vendo, setVendo] = useState(false); // buscando para onde o lead vai com o interesse escolhido
  const abrir = async () => {
    pedido.current += 1; setVendo(false);
    dl.carregar(ids);
    let r = null, pv = [];
    try { pv = (await api.post("/leads/distribuir-interesse/previa", { lead_ids: ids })).data.leads; } catch { pv = []; }
    try { r = (await api.post("/leads/roleta-indicada", { lead_ids: ids })).data.roleta; } catch { r = null; }
    if (pv.some((l) => l.situacao === "sem_interesse")) api.get("/interesses").then((x) => setInts(x.data)).catch(() => {});
    setPrevia(pv); setEscolha({}); setIndicada(r);
    setV(pv.length ? { modo: "interesse" } : r ? { modo: "roleta", roleta_id: r.id } : { modo: "roleta" });
    setOpen(true);
  };
  const mudarInteresse = async (interesse_id) => { // refaz a prévia com o interesse escolhido (nada é salvo ainda)
    const n = ++pedido.current;
    setVendo(true);
    try {
      const body = { lead_ids: ids, dados: { interesse_id } };
      const [a, b] = await Promise.all([api.post("/leads/distribuir-interesse/previa", body), api.post("/leads/roleta-indicada", body)]);
      if (n !== pedido.current) return;
      const antiga = indicada?.id, nova = b.data.roleta;
      setPrevia(a.data.leads); setIndicada(nova);
      setV((x) => (antiga && x.roleta_id === antiga ? { ...x, roleta_id: nova?.id || "" } : x));
    } catch (e) { if (n === pedido.current) { setPrevia([]); toast.error(errMsg(e)); } } finally { if (n === pedido.current) setVendo(false); }
  };
  const [motivo, setMotivo] = useState("");
  const [busy, setBusy] = useState(false);
  if (!can("leads.distribuir")) return null;
  const interesseOk = previa.length > 0 && previa.every((l) => !l.oferta && (l.situacao === "ok" || (l.situacao === "sem_interesse" && escolha[l.lead_id])));
  const pronto = !vendo && dl.ok && (v.modo === "interesse" ? interesseOk : distribuicaoOk(v));
  const enviar = async (confirmar = false) => {
    setBusy(true);
    const dados = dl.mudancas();
    try {
      if (v.modo === "interesse") {
        const { data } = await api.post("/leads/distribuir-interesse", { lead_ids: ids, motivo, interesses: escolha, dados });
        const of = data.enviados.filter((x) => x.ofertado_a);
        toast.success(ids.length === 1 ? (of.length ? `Ofertado a ${of[0].ofertado_a} (${data.enviados[0].roleta})` : `Lead aguardando distribuição na roleta ${data.enviados[0].roleta}`) : `${ids.length} lead(s) enviados à roleta do produto de interesse · ${of.length} já com corretor`);
      } else if (v.modo === "roleta") {
        const { data } = await api.post("/leads/enviar-roleta", { lead_ids: ids, roleta_id: v.roleta_id, motivo, dados });
        const of = data.enviados.filter((x) => x.ofertado_a);
        toast.success(ids.length === 1 ? (of.length ? `Ofertado a ${of[0].ofertado_a} (${data.roleta})` : `Lead aguardando distribuição na roleta ${data.roleta}`) : `${ids.length} lead(s) enviados à roleta ${data.roleta}`);
      } else {
        const { data } = await api.post("/leads/atribuir", { lead_ids: ids, corretor_id: v.corretor_id, confirmar_excecao: confirmar, motivo, dados });
        toast.success(`${data.atribuidos} lead(s) atribuído(s) direto ao corretor${data.excecoes ? ` · ${data.excecoes} com exceção` : ""}`);
      }
      setOpen(false); setV({ modo: "interesse" }); setMotivo(""); onDone?.();
    } catch (e) {
      const d = e.response?.data?.detail;
      if (e.response?.status === 409 && d?.code === "produto_nao_atendido" && window.confirm(`${d.message}.\n\nAtribuir mesmo assim? A exceção ficará registrada com o seu nome.`)) { setBusy(false); return enviar(true); }
      if (!(e.response?.status === 409 && d?.code)) toast.error(errMsg(e));
    } finally { setBusy(false); }
  };
  return (
    <>
      <Button size={size} onClick={abrir} disabled={!ids.length} data-testid={testid}><Shuffle className="mr-1 h-4 w-4" />{redistribuir ? "Redistribuir" : "Distribuir"}{ids.length > 1 ? ` (${ids.length})` : ""}</Button>
      <Dialog open={open} onOpenChange={setOpen}>
        <DialogContent className="max-h-[90vh] max-w-lg overflow-y-auto" data-testid="distribuir-dialog">
          <DialogHeader><DialogTitle>{dl.base?.corretor_id ? "Redistribuir" : "Distribuir"} {ids.length === 1 ? "lead" : `${ids.length} leads`}</DialogTitle></DialogHeader>
          <DadosLead dl={dl} onInteresse={mudarInteresse} />
          {previa.length > 0 && (
            <button type="button" onClick={() => setV({ modo: "interesse" })} data-testid="distribuicao-modo-interesse"
              className={`w-fit rounded-full border px-3 py-1 text-xs font-semibold transition-colors ${v.modo === "interesse" ? "bg-primary text-white" : "bg-card"}`}>Pelo interesse (roleta do produto)</button>
          )}
          {v.modo === "interesse"
            ? <PeloInteresse comDados={!!dl.base} previa={dl.base ? previa.map((l) => ({ ...l, nome: dl.f.nome || l.nome })) : previa} ints={ints} escolha={escolha} setEscolha={setEscolha} irDireto={() => setV({ modo: "direto" })} />
            : indicada && v.modo === "roleta" && v.roleta_id === indicada.id && <p className="rounded-md bg-emerald-50 p-2 text-xs text-emerald-800" data-testid="distribuir-roleta-indicada">Roleta já indicada para {ids.length === 1 ? "este lead" : "estes leads"}: <b>{nomeRoleta(indicada)}</b>. É só enviar, ou escolha outra opção.</p>}
          <EscolhaDistribuicao value={v} onChange={(x) => setV(x.modo === "roleta" && !x.roleta_id && indicada ? { ...x, roleta_id: indicada.id } : x)} extra={indicada} />
          <TextField label="Motivo (opcional)" value={motivo} onChange={setMotivo} testid="distribuir-motivo" />
          <DialogFooter><Button onClick={() => enviar(false)} disabled={busy || !pronto} data-testid="distribuir-confirmar"><UserCheck className="mr-1 h-4 w-4" />{v.modo === "direto" ? "Atribuir" : v.modo === "interesse" ? "Enviar à roleta do interesse" : "Enviar para a roleta"}</Button></DialogFooter>
        </DialogContent>
      </Dialog>
    </>
  );
}

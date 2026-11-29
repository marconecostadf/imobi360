import { useEffect, useState } from "react";
import { toast } from "sonner";
import { Inbox } from "lucide-react";
import { api, errMsg, fmtDateTime } from "@/lib/api";
import { useAuth } from "@/context/Auth";
import { PageHead, Card, Empty, NativeSelect } from "@/components/Kit";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogHeader, DialogTitle } from "@/components/ui/dialog";

const MOTIVOS = ["Spam", "Engano", "Fornecedor", "Não é cliente", "Outro"];

function AcoesDialog({ ld, onClose, onDone }) {
  const { can } = useAuth();
  const [prods, setProds] = useState([]);
  const [cors, setCors] = useState([]);
  const [f, setF] = useState({ produto_id: "", corretor_id: "", motivo: "", outro: "", criar_mapeamento: false });
  const [modo, setModo] = useState(null);
  useEffect(() => { api.get("/produtos").then((r) => setProds(r.data)); }, []);
  useEffect(() => { if (modo === "corretor") api.get("/triagem/corretores", { params: { produto_id: f.produto_id } }).then((r) => setCors(r.data)); }, [modo, f.produto_id]);
  const fazer = async (acao) => {
    const motivo = f.motivo === "Outro" ? f.outro : f.motivo;
    try {
      const { data } = await api.post(`/triagem/${ld.id}/acao`, { acao, produto_id: f.produto_id, corretor_id: f.corretor_id, motivo, criar_mapeamento: f.criar_mapeamento });
      toast.success(acao !== "roleta" ? "Triagem concluída" : data.roleta ? `Enviado para a roleta ${data.roleta}${data.ofertado_a ? ` – ofertado a ${data.ofertado_a}` : ""}` : "Produto sem roleta: lead aguardando distribuição (gerentes avisados)");
      onDone();
    } catch (e) { toast.error(errMsg(e)); }
  };
  const c = ld.captacao || {};
  const origemMap = ["formulario", "anuncio", "campanha", "link", "codigo"].find((k) => c[k]);
  return (
    <Dialog open onOpenChange={onClose}><DialogContent className="max-w-lg" data-testid="triagem-dialog">
      <DialogHeader><DialogTitle>Triagem – {ld.nome}</DialogTitle></DialogHeader>
      <div className="space-y-1 text-sm">
        <p>Canal: <b>{ld.origem}</b>{ld.instagram?.usuario ? ` · @${ld.instagram.usuario}` : ""}{ld.telefone ? ` · ${ld.telefone}` : " · sem telefone"}</p>
        {origemMap && <p className="text-xs">Origem: {typeof c[origemMap] === "object" ? c[origemMap].nome || c[origemMap].id : c[origemMap]} (sem mapeamento)</p>}
        <div className="max-h-40 overflow-y-auto rounded-md bg-secondary p-2 text-xs" data-testid="triagem-mensagens">
          {(ld.contatos || []).map((m, i) => <p key={i}><b>{fmtDateTime(m.em)}</b> – {m.mensagem || "(sem mensagem)"}</p>)}
        </div>
      </div>
      {!modo && <div className="grid gap-2 sm:grid-cols-2 [&>button]:h-auto [&>button]:whitespace-normal [&>button]:py-2">
        <Button onClick={() => fazer("atender")} data-testid="triagem-atender">ATENDER</Button>
        <Button variant="outline" onClick={() => setModo("roleta")} data-testid="triagem-modo-roleta">DEFINIR PRODUTO E ENVIAR PARA A ROLETA</Button>
        <Button variant="outline" onClick={() => setModo("corretor")} data-testid="triagem-modo-corretor">ENCAMINHAR PARA CORRETOR</Button>
        <Button variant="outline" className="text-red-700" onClick={() => setModo("descartar")} data-testid="triagem-modo-descartar">DESCARTAR</Button>
      </div>}
      {(modo === "roleta" || modo === "corretor") && <NativeSelect label="Produto/interesse" value={f.produto_id} onChange={(v) => setF({ ...f, produto_id: v })} options={prods.map((p) => ({ value: p.id, label: p.nome }))} testid="triagem-produto" />}
      {modo === "roleta" && <>
        {origemMap && (can("triagem.mapear") || can("captacao.mapeamento")) && <label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={f.criar_mapeamento} onChange={(e) => setF({ ...f, criar_mapeamento: e.target.checked })} data-testid="triagem-criar-mapeamento" />Criar mapeamento: próximos leads desta origem vão direto para a roleta</label>}
        <Button disabled={!f.produto_id} onClick={() => fazer("roleta")} data-testid="triagem-enviar-roleta">Enviar para a roleta</Button>
      </>}
      {modo === "corretor" && <>
        <NativeSelect label="Corretor" value={f.corretor_id} onChange={(v) => setF({ ...f, corretor_id: v })} options={cors.map((u) => ({ value: u.id, label: u.name + (u.atende ? "" : " (não atende o produto)") }))} testid="triagem-corretor" />
        <Button disabled={!f.corretor_id || !f.produto_id} onClick={() => fazer("corretor")} data-testid="triagem-encaminhar">Encaminhar</Button>
      </>}
      {modo === "descartar" && <>
        <NativeSelect label="Motivo (obrigatório)" value={f.motivo} onChange={(v) => setF({ ...f, motivo: v })} options={MOTIVOS.map((m) => ({ value: m, label: m }))} testid="triagem-motivo" />
        {f.motivo === "Outro" && <input className="h-9 w-full rounded border px-2 text-sm" placeholder="Descreva o motivo" value={f.outro} onChange={(e) => setF({ ...f, outro: e.target.value })} data-testid="triagem-motivo-outro" />}
        <Button variant="destructive" disabled={!f.motivo || (f.motivo === "Outro" && !f.outro.trim())} onClick={() => fazer("descartar")} data-testid="triagem-descartar">Descartar</Button>
      </>}
      {modo && <Button variant="ghost" onClick={() => setModo(null)} data-testid="triagem-voltar">Voltar</Button>}
      {ld.minha && !modo && <Button variant="ghost" size="sm" onClick={() => api.post(`/triagem/${ld.id}/liberar`).then(onDone).catch((e) => toast.error(errMsg(e)))} data-testid="triagem-liberar">Liberar para outro SDR</Button>}
    </DialogContent></Dialog>);
}

export default function Triagem() {
  const [d, setD] = useState(null);
  const [sel, setSel] = useState(null);
  const load = () => api.get("/triagem").then((r) => setD(r.data)).catch((e) => toast.error(errMsg(e)));
  useEffect(() => { load(); const t = setInterval(load, 30000); return () => clearInterval(t); }, []);
  const abrir = async (ld) => {
    try { const { data } = await api.post(`/triagem/${ld.id}/abrir`); setSel({ ...ld, ...data, minha: true }); load(); } catch (e) { toast.error(errMsg(e)); load(); }
  };
  if (!d) return null;
  return (
    <div data-testid="triagem-page">
      <PageHead title="Triagem SDR – aguardando distribuição" sub="Leads sem produto ou sem origem definida. O primeiro que abrir fica com a triagem." />
      {d.sem_sdr && <p className="mb-3 rounded-lg bg-amber-50 p-2 text-sm text-amber-900" data-testid="triagem-sem-sdr">Não há SDR ativo: os avisos da triagem vão para os gerentes.</p>}
      <p className="mb-3 text-sm" data-testid="triagem-contador"><b>{d.quantidade}</b> lead(s) na fila{d.quantidade ? ` · mais antigo há ${d.mais_antigo_min} min` : ""}</p>
      {!d.leads.length ? <Empty>Nenhum lead aguardando triagem.</Empty> : (
        <div className="space-y-2">{d.leads.map((ld) => (
          <Card key={ld.id} className="flex flex-wrap items-center justify-between gap-2 p-3" data-testid={`triagem-lead-${ld.id}`}>
            <div className="text-sm">
              <p className="font-semibold"><Inbox className="mr-1 inline h-4 w-4" />{ld.nome}{ld.teste ? " · TESTE" : ""}</p>
              <p className="text-xs text-muted-foreground">{ld.origem} · aguardando há {ld.espera_min} min{ld.contatos?.[0]?.mensagem ? ` · "${ld.contatos[0].mensagem.slice(0, 80)}"` : ""}</p>
              {ld.triagem.por_nome && <p className="text-xs font-semibold text-sky-800" data-testid={`triagem-por-${ld.id}`}>Em triagem por {ld.triagem.por_nome}</p>}
            </div>
            <Button size="sm" onClick={() => abrir(ld)} data-testid={`triagem-abrir-${ld.id}`}>Abrir</Button>
          </Card>))}</div>)}
      {sel && <AcoesDialog ld={sel} onClose={() => setSel(null)} onDone={() => { setSel(null); load(); }} />}
    </div>);
}

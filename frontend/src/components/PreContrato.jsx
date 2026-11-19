import { useEffect, useState } from "react";
import { toast } from "sonner";
import { FileDown } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card, TextField } from "@/components/Kit";
import { Dialog, DialogContent, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { api, errMsg, openBlob } from "@/lib/api";
import { useAuth } from "@/context/Auth";
import { ImprimirBtn } from "@/components/Impressao";

const TIPOS = [["precontrato", "Pré-contrato"], ["intermediacao", "Contrato de intermediação"], ["ambos", "Pré-contrato + contrato de intermediação"]];

// Pré-contrato Botânico (frente/verso) e Contrato de Corretagem (001/002), com aviso de dados faltando e divisão da intermediação.
export function PreContrato({ p }) {
  const { can } = useAuth();
  const [d, setD] = useState(null);
  const [conf, setConf] = useState(null);
  const [exc, setExc] = useState(false);
  const [f, setF] = useState({ corretor: "", motivo: "" });
  const load = () => api.get(`/propostas/${p.id}/divisao`).then((r) => setD(r.data)).catch(() => {});
  useEffect(() => { load(); }, [p.id]); // eslint-disable-line
  const bot = p.loteamento?.motor === "botanico";
  const abrir = (t) => openBlob(`/propostas/${p.id}/precontrato?tipo=${t}&forcar=true`).catch((e) => toast.error(errMsg(e)));
  const pedir = (t) => (d?.faltando?.length ? setConf(t) : abrir(t));
  const salvar = async () => { try { await api.put(`/propostas/${p.id}/divisao`, { corretor: Number(String(f.corretor).replace(",", ".")), motivo: f.motivo }); toast.success("Divisão ajustada"); setExc(false); load(); } catch (e) { toast.error(errMsg(e)); } };
  return (
    <Card className="mb-6 space-y-3" data-testid="precontrato-card">
      <h3 className="font-display font-semibold">{bot ? "Pré-contrato e contrato de intermediação" : "Contrato de intermediação"}</h3>
      {d?.faltando?.length > 0 && <p className="rounded-lg bg-amber-50 p-2 text-xs text-amber-900" data-testid="precontrato-faltando">Dados faltando no documento: {d.faltando.join(", ")}</p>}
      <div className="flex flex-wrap gap-2">
        {TIPOS.filter(([t]) => bot || t === "intermediacao").map(([t, l]) => <Button key={t} variant="outline" size="sm" onClick={() => pedir(t)} data-testid={`precontrato-${t}`}><FileDown className="mr-1 h-4 w-4" />{l}</Button>)}
        <ImprimirBtn path={`/propostas/${p.id}/precontrato?tipo=${bot ? "ambos" : "intermediacao"}&forcar=true`} testid="precontrato-imprimir" size="sm" label={bot ? "Imprimir pré-contrato + contrato de intermediação" : "Imprimir contrato de intermediação"} nomePdf={`${bot ? "Pre-contrato" : "Contrato de intermediacao"} ${p.numero}.pdf`} />
      </div>
      {d && <p className="text-sm" data-testid="precontrato-divisao">Intermediação {d.total}: Imobiliária <b>{d.imobiliaria}</b> · Corretor <b>{d.corretor}</b>{d.excecao ? ` (ajustada por ${d.excecao.por}: ${d.excecao.motivo})` : ""}
        {can("propostas.decidir") && <Button variant="link" size="sm" onClick={() => setExc(true)} data-testid="precontrato-divisao-ajustar">Ajustar nesta proposta</Button>}</p>}
      <Dialog open={!!conf} onOpenChange={() => setConf(null)}><DialogContent data-testid="precontrato-faltando-dialog">
        <DialogHeader><DialogTitle>Dados faltando no documento</DialogTitle></DialogHeader>
        <p className="text-sm">{d?.faltando?.join(", ")}</p><p className="text-xs text-muted-foreground">Esses campos sairão com "-".</p>
        <div className="flex gap-2"><Button onClick={() => { abrir(conf); setConf(null); }} data-testid="precontrato-gerar-assim">Gerar assim mesmo</Button><Button variant="outline" onClick={() => setConf(null)} data-testid="precontrato-cancelar">Cancelar</Button></div>
      </DialogContent></Dialog>
      <Dialog open={exc} onOpenChange={setExc}><DialogContent data-testid="precontrato-divisao-dialog">
        <DialogHeader><DialogTitle>Divisão da intermediação nesta proposta</DialogTitle></DialogHeader>
        <TextField label="Valor do corretor (R$)" type="number" value={f.corretor} onChange={(v) => setF({ ...f, corretor: v })} testid="precontrato-divisao-corretor" />
        <TextField label="Motivo" value={f.motivo} onChange={(v) => setF({ ...f, motivo: v })} testid="precontrato-divisao-motivo" />
        <p className="text-xs text-muted-foreground">A imobiliária fica com o restante (inclusive centavos).</p>
        <Button onClick={salvar} data-testid="precontrato-divisao-salvar">Salvar</Button>
      </DialogContent></Dialog>
    </Card>
  );
}

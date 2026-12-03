import { useEffect, useState } from "react";
import { toast } from "sonner";
import { api, errMsg } from "@/lib/api";
import { useAuth } from "@/context/Auth";
import { NativeSelect, TextField } from "@/components/Kit";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter } from "@/components/ui/dialog";

/** Gestor (gerente, supervisor, diretor, admin): lista de corretores da equipe e se a escolha é obrigatória. Corretor: obrigatorio=false. */
export function useCorretorResp(ativo = true) {
  const [d, setD] = useState({ obrigatorio: false, opcoes: [] });
  useEffect(() => { ativo && api.get("/corretor-responsavel/opcoes").then((r) => setD(r.data)).catch(() => {}); }, [ativo]);
  return d;
}

/** Campo "Corretor responsável": só aparece para gestores. A venda fica no perfil do corretor escolhido (pode ser o próprio gestor). */
export function CorretorResp({ dados, value, onChange, testid = "corretor-resp-select", className = "" }) {
  const { user } = useAuth();
  if (!dados?.obrigatorio) return null;
  const opts = [...dados.opcoes];
  if (value && !opts.some((u) => u.id === value)) opts.push({ id: value, name: "(corretor atual)" });
  return (
    <div className={className}>
      <NativeSelect label="Corretor responsável (obrigatório)" value={value} onChange={onChange} testid={testid} placeholder="Escolha de quem é a venda…"
        options={opts.map((u) => ({ value: u.id, label: u.id === user.id ? `${u.name} (eu)` : u.name }))} />
      <p className="mt-1 text-[11px] text-muted-foreground">A venda fica no perfil deste corretor. Pode ser você mesmo.</p>
    </div>
  );
}

/** Troca do corretor da venda na proposta (também depois de aprovada pela loteadora). */
export function TrocarCorretor({ p, onDone }) {
  const dados = useCorretorResp();
  const [open, setOpen] = useState(false);
  const [cid, setCid] = useState(p.corretor_id || "");
  const [motivo, setMotivo] = useState("");
  const [busy, setBusy] = useState(false);
  if (!dados.obrigatorio || p.status === "cancelada") return null;
  const go = async () => {
    setBusy(true);
    try {
      const { data } = await api.post(`/propostas/${p.id}/corretor`, { corretor_id: cid, motivo });
      toast.success(`Venda agora no perfil de ${data.corretor_nome}` + (data.comissoes_revisar ? ` · ${data.comissoes_revisar} comissão(ões) já liberada(s) marcada(s) para o financeiro revisar` : ""));
      setOpen(false); setMotivo("");
      onDone && onDone();
    } catch (e) { toast.error(errMsg(e)); } finally { setBusy(false); }
  };
  return <>
    <Button variant="outline" className="rounded-full" onClick={() => { setCid(p.corretor_id || ""); setOpen(true); }} data-testid="prop-trocar-corretor-btn">Trocar corretor</Button>
    <Dialog open={open} onOpenChange={setOpen}>
      <DialogContent data-testid="prop-trocar-corretor-dialog">
        <DialogHeader><DialogTitle>Corretor da venda – proposta nº {p.numero}</DialogTitle></DialogHeader>
        <p className="text-sm text-muted-foreground">A venda, a reserva, as parcelas e as comissões previstas passam para o corretor escolhido. Comissões já liberadas ou pagas ficam marcadas para o financeiro revisar.</p>
        <CorretorResp dados={dados} value={cid} onChange={setCid} testid="prop-trocar-corretor-select" />
        <TextField label="Motivo (opcional)" value={motivo} onChange={setMotivo} testid="prop-trocar-corretor-motivo" />
        <DialogFooter><Button onClick={go} disabled={!cid || cid === p.corretor_id || busy} data-testid="prop-trocar-corretor-confirmar">{busy ? "Salvando…" : "Confirmar"}</Button></DialogFooter>
      </DialogContent>
    </Dialog>
  </>;
}

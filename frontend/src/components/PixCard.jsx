import { useEffect, useState } from "react";
import { toast } from "sonner";
import { api, errMsg } from "@/lib/api";
import { Card, TextField, NativeSelect } from "@/components/Kit";
import { Button } from "@/components/ui/button";

const TIPOS = [["cpf", "CPF"], ["cnpj", "CNPJ"], ["email", "E-mail"], ["telefone", "Telefone"], ["aleatoria", "Aleatória"]];

export function PixCard({ alvo, proprio }) {
  const [f, setF] = useState({ tipo: alvo.pix?.tipo || "cpf", chave: alvo.pix?.chave || "", titular: alvo.pix?.titular || alvo.name || "", titular_doc: alvo.pix?.titular_doc || alvo.cpf || "" });
  const [hist, setHist] = useState([]);
  const loadHist = () => api.get(`/users/${alvo.id}/pix-historico`).then((r) => setHist(r.data)).catch(() => {});
  useEffect(() => { loadHist(); }, [alvo.id]); // eslint-disable-line react-hooks/exhaustive-deps
  const save = async () => {
    try {
      await api.put(proprio ? "/me/pix" : `/users/${alvo.id}/pix`, f);
      toast.success("Chave Pix salva");
      loadHist();
    } catch (e) { toast.error(errMsg(e)); }
  };
  return (
    <Card className="space-y-3" data-testid="pix-card">
      <h3 className="font-display text-base font-bold">Chave Pix (recebimento de comissões)</h3>
      <div className="grid gap-3 sm:grid-cols-2">
        <NativeSelect label="Tipo da chave" value={f.tipo} onChange={(v) => setF({ ...f, tipo: v })} options={TIPOS.map(([value, label]) => ({ value, label }))} testid="pix-tipo" />
        <TextField label="Chave Pix" value={f.chave} onChange={(v) => setF({ ...f, chave: v })} testid="pix-chave" />
        <TextField label="Nome do titular" value={f.titular} onChange={(v) => setF({ ...f, titular: v })} testid="pix-titular" />
        <TextField label="CPF/CNPJ do titular" value={f.titular_doc} onChange={(v) => setF({ ...f, titular_doc: v })} testid="pix-titular-doc" />
      </div>
      <p className="text-xs text-muted-foreground">O titular deve ser o próprio corretor (CPF/CNPJ do cadastro). Toda alteração avisa o gerente e fica no histórico.</p>
      <Button onClick={save} data-testid="pix-salvar">Salvar chave Pix</Button>
      {hist.length > 0 && (
        <div className="text-xs" data-testid="pix-historico">
          <p className="mb-1 font-semibold">Histórico</p>
          {hist.map((h, i) => <p key={i}>{new Date(h.em).toLocaleString("pt-BR")} · {h.por}: {h.de} → {h.para}</p>)}
        </div>
      )}
    </Card>
  );
}

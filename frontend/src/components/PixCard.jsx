import { useEffect, useState } from "react";
import { toast } from "sonner";
import { api, errMsg } from "@/lib/api";
import { Card } from "@/components/Kit";
import { PixCampos, pixBloqueia, pixErro } from "@/components/PixCampos";
import { useAuth } from "@/context/Auth";
import { Switch } from "@/components/ui/switch";
import { Button } from "@/components/ui/button";


export function PixCard({ alvo, proprio, onSaved }) {
  const [f, setF] = useState({ tipo: alvo.pix?.tipo || "cpf", chave: alvo.pix?.chave || "", titular: alvo.pix?.titular || alvo.name || "", titular_doc: alvo.pix?.titular_doc || alvo.cpf || "" });
  const [hist, setHist] = useState([]);
  const { user, refresh } = useAuth();
  const [lib, setLib] = useState(!!alvo.pix_liberado);
  const liberar = async (v) => { try { await api.put(`/pix-liberacao/usuario/${alvo.id}`, { liberado: v }); setLib(v); toast.success(v ? "Titular diferente liberado" : "Liberação removida"); } catch (e) { toast.error(errMsg(e)); } };
  const bloqueia = pixBloqueia(f, alvo.cpf || alvo.cnpj, alvo.name, lib);
  const loadHist = () => api.get(`/users/${alvo.id}/pix-historico`).then((r) => setHist(r.data)).catch(() => {});
  useEffect(() => { loadHist(); }, [alvo.id]); // eslint-disable-line react-hooks/exhaustive-deps
  const save = async () => {
    try {
      if (pixErro(f)) return toast.error(pixErro(f));
      const { data } = await api.put(proprio ? "/me/pix" : `/users/${alvo.id}/pix`, f);
      if (data.pix) setF((x) => ({ ...x, ...data.pix }));
      toast.success(data.sem_alteracao ? "Nenhuma alteração na chave Pix" : "Cadastro salvo com sucesso");
      loadHist();
      if (proprio) refresh(); else onSaved?.(data.pix);
    } catch (e) { toast.error(errMsg(e)); }
  };
  return (
    <Card className="space-y-3" data-testid="pix-card">
      <h3 className="font-display text-base font-bold">Chave Pix (recebimento de comissões)</h3>
      <PixCampos v={f} set={(p) => setF((x) => ({ ...x, ...p }))} doc={alvo.cpf || alvo.cnpj} nome={alvo.name} isento={lib} prefix="pix" />
      {user?.role === "ADMIN" && !proprio && <label className="flex items-center gap-2 text-sm"><Switch checked={lib} onCheckedChange={liberar} data-testid="pix-liberar-titular" />Liberar titular diferente do cadastro (gerente master)</label>}
      <p className="text-xs text-muted-foreground">O titular deve ser o próprio corretor (CPF/CNPJ do cadastro). Toda alteração avisa o gerente e fica no histórico.</p>
      <Button onClick={save} disabled={bloqueia || !!pixErro(f)} data-testid="pix-salvar">Salvar chave Pix</Button>
      {hist.length > 0 && (
        <div className="text-xs" data-testid="pix-historico">
          <p className="mb-1 font-semibold">Histórico</p>
          {hist.map((h, i) => <p key={i}>{new Date(h.em).toLocaleString("pt-BR")} · {h.por}: {h.de} → {h.para}</p>)}
        </div>
      )}
    </Card>
  );
}

import { useEffect, useState } from "react";
import { toast } from "sonner";
import { api, errMsg } from "@/lib/api";
import { useAuth } from "@/context/Auth";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter } from "@/components/ui/dialog";

const GEST = ["GERENTE", "GERENTE_ADM", "DIRETOR", "ADMIN"];

// "CAMPOS DO FORMULÁRIO": escolher campos (marcar/desmarcar, obrigatório/opcional) e modelo antes de enviar o link
export function CamposFormulario({ open, onClose, onConfirm, tipo = "cliente", produtoId }) {
  const { user } = useAuth();
  const [cat, setCat] = useState(null);
  const [campos, setCampos] = useState({});
  const [modelo, setModelo] = useState("");
  const [novo, setNovo] = useState("");
  const [padraoTipo, setPadraoTipo] = useState(false);
  const [padraoProd, setPadraoProd] = useState(false);
  const load = (sel) => api.get("/cadastro-link/campos").then((r) => {
    setCat(r.data);
    const ms = r.data.modelos;
    const pad = ms.find((m) => m.id === sel) || (produtoId && ms.find((m) => (m.padrao_produtos || []).includes(produtoId))) || ms.find((m) => (m.padrao_tipos || []).includes(tipo));
    setModelo(pad?.id || ""); setCampos({ ...(pad?.campos || r.data.padrao) });
  });
  useEffect(() => { if (open) load(); }, [open]); // eslint-disable-line
  if (!open || !cat) return null;
  const escolherModelo = (id) => { setModelo(id); const m = cat.modelos.find((x) => x.id === id); setCampos({ ...(m?.campos || cat.padrao) }); };
  const toggle = (k, on) => setCampos((c) => { const n = { ...c }; if (on) n[k] = "opcional"; else delete n[k]; return n; });
  const salvarModelo = async () => {
    try { const { data } = await api.post("/cadastro-link/modelos", { nome: novo, campos, padrao_tipos: padraoTipo ? [tipo] : [], padrao_produtos: padraoProd && produtoId ? [produtoId] : [] }); toast.success("Modelo salvo"); setNovo(""); await load(data.id); }
    catch (e) { toast.error(errMsg(e)); }
  };
  return (
    <Dialog open onOpenChange={() => onClose()}>
      <DialogContent className="max-h-[90vh] max-w-xl overflow-y-auto" data-testid="campos-formulario">
        <DialogHeader><DialogTitle>CAMPOS DO FORMULÁRIO</DialogTitle></DialogHeader>
        <label className="text-xs font-semibold">Modelo<select className="mt-1 h-9 w-full rounded-md border bg-card px-2 text-sm" value={modelo} onChange={(e) => escolherModelo(e.target.value)} data-testid="campos-modelo">
          <option value="">Padrão do sistema</option>{cat.modelos.map((m) => <option key={m.id} value={m.id}>{m.nome}</option>)}</select></label>
        <p className="text-xs text-muted-foreground">Ajustes aqui valem só para este envio (o modelo da empresa não muda).</p>
        <div className="divide-y rounded-md border">{cat.campos.map((c) => <div key={c.key} className="flex items-center justify-between gap-2 px-2 py-1.5 text-sm" data-testid={`campo-${c.key}`}>
          <label className="flex items-center gap-2"><input type="checkbox" checked={!!campos[c.key]} disabled={c.fixo} onChange={(e) => toggle(c.key, e.target.checked)} data-testid={`campo-check-${c.key}`} />{c.label}{c.fixo && <span className="text-[10px] text-muted-foreground">(fixo)</span>}</label>
          {campos[c.key] && <select className="h-7 rounded border px-1 text-xs" value={campos[c.key]} disabled={c.fixo} onChange={(e) => setCampos({ ...campos, [c.key]: e.target.value })} data-testid={`campo-obrig-${c.key}`}><option value="obrigatorio">Obrigatório</option><option value="opcional">Opcional</option></select>}
        </div>)}</div>
        {GEST.includes(user.role) && <div className="flex flex-wrap items-end gap-2 rounded-md bg-secondary p-2"><input className="h-8 flex-1 rounded border px-2 text-sm" placeholder='Salvar como modelo (ex.: "Modelo Construtora X")' value={novo} onChange={(e) => setNovo(e.target.value)} data-testid="campos-novo-modelo" />
          <label className="flex items-center gap-1 text-xs"><input type="checkbox" checked={padraoTipo} onChange={(e) => setPadraoTipo(e.target.checked)} data-testid="campos-padrao-tipo" />padrão deste tipo de link</label>
          {produtoId && <label className="flex items-center gap-1 text-xs"><input type="checkbox" checked={padraoProd} onChange={(e) => setPadraoProd(e.target.checked)} data-testid="campos-padrao-produto" />padrão deste produto</label>}
          <Button size="sm" variant="outline" disabled={!novo.trim()} onClick={salvarModelo} data-testid="campos-salvar-modelo">Salvar modelo</Button></div>}
        <DialogFooter><Button variant="ghost" onClick={() => onClose()}>Cancelar</Button><Button onClick={() => onConfirm({ campos, modelo_id: modelo || null })} data-testid="campos-continuar">Continuar para o envio</Button></DialogFooter>
      </DialogContent>
    </Dialog>);
}

import { useEffect, useState } from "react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { PageHead, Card, TextField } from "@/components/Kit";
import { api, errMsg, fmtDateTime } from "@/lib/api";

const TOM = { ativa: "bg-emerald-100 text-emerald-800", pendente: "bg-amber-100 text-amber-800", suspensa: "bg-red-100 text-red-800" };

// Área do dono do Imobi360: imobiliárias cadastradas, aprovar/suspender/reativar.
export default function Imobiliarias() {
  const [l, setL] = useState([]);
  const [sus, setSus] = useState(null);
  const [motivo, setMotivo] = useState("");
  const load = () => api.get("/imobiliarias").then((r) => setL(r.data)).catch((e) => toast.error(errMsg(e)));
  useEffect(() => { load(); }, []);
  const mudar = async (i, status, m = "") => { try { await api.post(`/imobiliarias/${i.id}/status`, { status, motivo: m }); toast.success(status === "ativa" ? "Imobiliária ativa" : "Imobiliária suspensa"); setSus(null); setMotivo(""); load(); } catch (e) { toast.error(errMsg(e)); } };
  return (
    <div data-testid="imobiliarias-page">
      <PageHead title="Imobiliárias" subtitle="Imobiliárias que usam o Imobi360. Cada uma vê só os próprios dados." />
      <div className="space-y-3">{l.map((i) => (
        <Card key={i.id} className="flex flex-wrap items-center justify-between gap-3" data-testid={`imob-${i.id}`}>
          <div>
            <p className="font-semibold">{i.nome} <span className={`ml-2 rounded-full px-2 py-0.5 text-xs font-bold ${TOM[i.status]}`} data-testid={`imob-status-${i.id}`}>{i.status.toUpperCase()}</span></p>
            <p className="text-xs text-muted-foreground">{i.cnpj || "sem CNPJ"} · {i.cidade || "-"}{i.uf ? `/${i.uf}` : ""} · {i.usuarios} usuário(s) · {i.produtos} produto(s) · desde {fmtDateTime(i.created_at)}</p>
            {i.responsavel && <p className="text-xs">Responsável: {i.responsavel.nome} · {i.responsavel.email} · {i.responsavel.whatsapp}</p>}
          </div>
          {i.id !== "luh" && <div className="flex gap-2">
            {i.status !== "ativa" && <Button size="sm" onClick={() => mudar(i, "ativa")} data-testid={`imob-ativar-${i.id}`}>{i.status === "pendente" ? "Aprovar" : "Reativar"}</Button>}
            {i.status !== "suspensa" && <Button size="sm" variant="outline" onClick={() => setSus(i)} data-testid={`imob-suspender-${i.id}`}>Suspender</Button>}
          </div>}
        </Card>
      ))}</div>
      <Dialog open={!!sus} onOpenChange={() => setSus(null)}><DialogContent data-testid="imob-suspender-dialog">
        <DialogHeader><DialogTitle>Suspender {sus?.nome}</DialogTitle></DialogHeader>
        <p className="text-sm">Os usuários dela deixam de entrar no Imobi360 até você reativar. Nenhum dado é apagado.</p>
        <TextField label="Motivo" value={motivo} onChange={setMotivo} testid="imob-suspender-motivo" />
        <Button onClick={() => mudar(sus, "suspensa", motivo)} data-testid="imob-suspender-confirmar">Suspender</Button>
      </DialogContent></Dialog>
    </div>
  );
}

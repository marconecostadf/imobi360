import { useState } from "react";
import { BellRing } from "lucide-react-native";
import { api, errMsg } from "@/src/api";
import { useAuth } from "@/src/auth";
import { fmtDateTime } from "@/src/format";
import { NotaInput } from "@/src/components/NotaInput";
import { C } from "@/src/theme";
import { Btn, P, Sheet } from "@/src/ui";
import { toast } from "@/src/toast";

/** Avisa o corretor dono do lead que o cliente entrou em contato novamente (o lead sobe para o topo da coluna do kanban). */
export function AvisarCorretorBtn({ ld, onDone, small, testID = "lead-avisar-corretor" }: { ld: any; onDone?: () => void; small?: boolean; testID?: string }) {
  const { user, can } = useAuth();
  const [open, setOpen] = useState(false);
  const [recado, setRecado] = useState("");
  const [busy, setBusy] = useState(false);
  if (!(can("leads.gerenciar") || can("leads.distribuir")) || !ld.corretor_id || ld.corretor_id === user?.id || ld.status === "perdido" || ld.encerrado || ld.descarte_pendente) return null;
  const enviar = async () => {
    setBusy(true);
    try {
      const r: any = await api.post(`/leads/${ld.id}/novo-contato`, { recado });
      toast.success(`Aviso enviado para ${r.corretor_nome || "o corretor"}. O lead está no topo da coluna "${r.coluna}".`);
      setOpen(false); setRecado(""); onDone?.();
    } catch (e) { toast.error(errMsg(e)); } finally { setBusy(false); }
  };
  return (
    <>
      <Btn small={small} variant="outline" label="Avisar corretor" icon={<BellRing size={16} color={C.onSurface} />} onPress={() => setOpen(true)} testID={testID} />
      <Sheet visible={open} onClose={() => setOpen(false)} title="Cliente entrou em contato novamente" testID="avisar-corretor-dialog">
        <P>Avisar {ld.corretor_nome} que {ld.nome} entrou em contato novamente? O lead sobe para o topo da coluna em que está no kanban.</P>
        {ld.reentrada?.contato && <P muted testID="avisar-corretor-ultimo">Já avisado em {fmtDateTime(ld.reentrada.em)}, ainda sem retorno do corretor.</P>}
        <NotaInput label="Recado para o corretor (opcional)" placeholder="Ex.: pediu para ligar depois das 18h" value={recado} onChange={setRecado} testID="avisar-corretor-recado" />
        <Btn label="Avisar corretor" onPress={enviar} loading={busy} testID="avisar-corretor-enviar" />
      </Sheet>
    </>
  );
}

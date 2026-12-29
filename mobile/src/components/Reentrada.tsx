import { useState } from "react";
import { Text, View } from "react-native";
import { AlertTriangle } from "lucide-react-native";
import { api, errMsg } from "@/src/api";
import { useAuth } from "@/src/auth";
import { fmtDateTime } from "@/src/format";
import { C } from "@/src/theme";
import { Btn, Input, s } from "@/src/ui";
import { toast } from "@/src/toast";

export const cardReentrada = (ld: any) => (ld.reentrada || ld.transferencia_pendente ? { borderWidth: 2, borderColor: C.error, backgroundColor: C.errorSoft } : null);

export function ReentradaBadge({ ld }: { ld: any }) {
  const t = ld.transferencia_pendente ? "Transferência pendente" : ld.reentrada ? `${ld.reentrada.contato ? "Cliente chamou de novo" : "Entrou novamente"} · ${fmtDateTime(ld.reentrada.em)}` : ld.selo || "";
  if (!t) return null;
  const red = ld.transferencia_pendente || ld.reentrada;
  return <Text style={{ alignSelf: "flex-start", marginTop: 4, borderRadius: 6, paddingHorizontal: 8, paddingVertical: 2, fontSize: 11, fontWeight: "700", color: red ? "#fff" : "#78350F", backgroundColor: red ? C.error : "#FEF3C7" }} testID={`badge-reentrada-${ld.id}`}>{t}</Text>;
}

const OPS = [["manter", "Manter com o corretor atual"], ["transferir_manter", "Transferir e manter o agendamento"], ["transferir_cancelar", "Transferir e cancelar o agendamento"]];

export function TransferenciaPendenteBox({ ld, onDone }: { ld: any; onDone?: () => void }) {
  const { user } = useAuth() as any;
  const [obs, setObs] = useState("");
  const [busy, setBusy] = useState(false);
  const tp = ld.transferencia_pendente;
  if (!tp) return null;
  const gestor = ["GERENTE", "ADMIN", "DIRETOR"].includes(user?.role);
  const decidir = async (op: string) => {
    setBusy(true);
    try { const r: any = await api.post(`/leads/${ld.id}/transferencia-pendente`, { opcao: op }); const d = r?.data ?? r; toast.success(d?.ofertado_a ? `Transferido – oferecido a ${d.ofertado_a}` : "Decisão registrada"); onDone?.(); } catch (e) { toast.error(errMsg(e)); }
    setBusy(false);
  };
  const enviar = async () => {
    try { await api.post(`/leads/${ld.id}/transferencia-pendente/observacao`, { texto: obs }); setObs(""); toast.success("Observação enviada ao gerente"); onDone?.(); } catch (e) { toast.error(errMsg(e)); }
  };
  return (
    <View style={{ borderWidth: 2, borderColor: C.error, backgroundColor: C.errorSoft, borderRadius: 12, padding: 10, gap: 6 }} testID="transf-pendente-box">
      <View style={s.row}><AlertTriangle size={16} color={C.error} /><Text style={[s.p, s.bold, { color: C.error }]}>Transferência pendente – agendamento em aberto</Text></View>
      <Text style={s.p}>Novo interesse em {tp.produto?.nome}, que {tp.corretor_nome} não atende. Agendamento: {fmtDateTime(tp.agenda?.inicio)} – {tp.agenda?.tipo || "visita"}.</Text>
      {(tp.observacoes || []).map((o: any, i: number) => <Text key={i} style={[s.p, s.muted]}>{o.por} ({fmtDateTime(o.em)}): {o.texto}</Text>)}
      {gestor && OPS.map(([k, l]) => <Btn key={k} small variant={k === "manter" ? "outline" : "primary"} label={l} disabled={busy} onPress={() => decidir(k)} testID={`transf-decidir-${k}`} />)}
      <Input label="Observação para o gerente" value={obs} onChange={setObs} testID="transf-obs-input" />
      <Btn small variant="outline" label="Enviar observação" disabled={!obs.trim()} onPress={enviar} testID="transf-obs-enviar" />
    </View>
  );
}

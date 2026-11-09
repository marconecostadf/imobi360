import { useState } from "react";
import { Pressable, StyleSheet, Text, View } from "react-native";
import { api, errMsg } from "@/src/api";
import { useAuth } from "@/src/auth";
import { useLoad } from "@/src/hooks";
import { brl, fmtDateTime, hoursLeft } from "@/src/format";
import { C, F, STATUS_COLORS } from "@/src/theme";
import { Btn, Chip, Chips, Empty, Input, Loading, Screen, Sheet, s } from "@/src/ui";
import { LimparFiltros } from "@/src/components/LimparFiltros";
import { ResBadge } from "@/src/components/Lots";
import { toast } from "@/src/toast";

const ST = [["ativa,pendente", "Ativas"], ["pendente", "Pendentes"], ["vendida", "Vendidas"], ["expirada,cancelada,recusada", "Encerradas"]];
const TITLE: Record<string, string> = { prorrogar: "Prorrogar reserva", cancelar: "Cancelar reserva", aprovar: "Aprovar reserva", recusar: "Recusar reserva" };

function ResCard({ r, onAct, onVender, canX }: { r: any; onAct: (kind: string) => void; onVender: () => void; canX: any }) {
  const [hist, setHist] = useState(false);
  const tone = r.status === "ativa" || r.status === "pendente" ? STATUS_COLORS.reservado : r.status === "vendida" ? STATUS_COLORS.vendido : null;
  const h = hoursLeft(r.expires_at);
  return (
    <View style={[st.card, tone && { backgroundColor: tone.bg, borderColor: tone.border }]} testID={`reserva-card-${r.quadra}-${r.lote}`}>
      <View style={st.top}>
        <View style={s.flex}><Text style={st.lot}>{r.loteamento_nome}</Text><Text style={st.title}>{r.organizacao} {r.quadra} · Lote {r.lote}</Text></View>
        <Text style={st.tag}>{r.tipo} · {r.status}</Text>
      </View>
      {["ativa", "pendente"].includes(r.status) && <ResBadge r={r} />}
      <Text style={s.p}>Cliente: <Text style={s.bold}>{r.cliente_nome}</Text></Text>
      <Text style={s.p}>Corretor: {r.corretor_name} · Valor {brl(r.valor)}</Text>
      {!!r.approved_by && <Text style={s.p}>Autorizada por: {r.approved_by}</Text>}
      {r.status === "ativa" && r.expires_at && <Text style={[s.p, s.muted]}>Vence: {fmtDateTime(r.expires_at)} ({h}h)</Text>}
      <Pressable onPress={() => setHist(!hist)} testID={`reserva-hist-${r.lote}`} style={st.histBtn}><Text style={st.histTxt}>{hist ? "Ocultar histórico" : "Histórico"}</Text></Pressable>
      {hist && r.historico?.map((x: any, i: number) => <Text key={i} style={st.hist}>{fmtDateTime(x.data)} · {x.acao} · {x.usuario} {x.obs ? `— ${x.obs}` : ""}</Text>)}
      <View style={st.actions}>
        {r.status === "pendente" && canX("reserva.aprovar") && <><Btn small label="Aprovar" onPress={() => onAct("aprovar")} testID={`reserva-aprovar-${r.lote}`} /><Btn small variant="outline" label="Recusar" onPress={() => onAct("recusar")} testID={`reserva-recusar-${r.lote}`} /></>}
        {r.status === "ativa" && r.tipo !== "contrato" && canX("reserva.prorrogar") && <Btn small variant="outline" label="Prorrogar" onPress={() => onAct("prorrogar")} testID={`reserva-prorrogar-${r.lote}`} />}
        {r.status === "ativa" && canX("lote.status") && <Btn small variant="danger" label="Marcar vendido" onPress={onVender} testID={`reserva-vender-${r.lote}`} />}
        {["ativa", "pendente"].includes(r.status) && canX("cancelar", r) && <Btn small variant="ghost" label="Cancelar" onPress={() => onAct("cancelar")} testID={`reserva-cancelar-${r.lote}`} />}
      </View>
    </View>
  );
}

export default function Reservas() {
  const { user, can } = useAuth();
  const [stt, setSt] = useState("ativa,pendente");
  const [items, load] = useLoad(() => api.get("/reservas", { status: stt }), [stt]);
  const [act, setAct] = useState<any>(null);
  const [val, setVal] = useState("");
  const run = async (fn: () => Promise<any>, msg: string) => { try { await fn(); toast.success(msg); setAct(null); setVal(""); load(); } catch (e) { toast.error(errMsg(e)); } };
  const confirmAct = () => {
    const r = act.r;
    if (act.kind === "prorrogar") return run(() => api.post(`/reservas/${r.id}/prorrogar`, { horas: Number(val) }), "Reserva prorrogada");
    if (act.kind === "cancelar") return run(() => api.post(`/reservas/${r.id}/cancelar`, { motivo: val }), "Reserva cancelada");
    return run(() => api.post(`/reservas/${r.id}/decidir`, { aprovar: act.kind === "aprovar", motivo: val }), act.kind === "aprovar" ? "Reserva aprovada" : "Reserva recusada");
  };
  const canX = (p: string, r?: any) => (p === "cancelar" ? r.corretor_id === user?.id || can("lote.status") : can(p));
  return (
    <Screen back title="Reservas" sub="Simples (com prazo), extras (aprovação do gerente) e por contrato." onRefresh={load} testID="reservas-page">
      <Chips>{ST.map(([k, l]) => <Chip key={k} label={l} active={stt === k} onPress={() => setSt(k)} testID={`reservas-filter-${l.toLowerCase()}`} />)}</Chips>
      <LimparFiltros testID="reservas-limpar-filtros" ativo={stt !== "ativa,pendente"} onPress={() => setSt("ativa,pendente")} />
      {!items ? <Loading /> : items.length === 0 ? <Empty>Nenhuma reserva.</Empty> : items.map((r: any) => (
        <ResCard key={r.id} r={r} canX={canX} onAct={(kind) => { setVal(kind === "prorrogar" ? "24" : ""); setAct({ kind, r }); }}
          onVender={() => run(() => api.post(`/reservas/${r.id}/vender`), "Lote marcado como vendido")} />
      ))}
      <Sheet visible={!!act} onClose={() => setAct(null)} title={act ? TITLE[act.kind] : ""} testID="reserva-action-dialog">
        {act?.kind === "prorrogar" ? <Input label="Horas adicionais" keyboardType="number-pad" value={val} onChange={setVal} testID="reserva-horas-input" />
          : <Input label={act?.kind === "cancelar" ? "Motivo" : "Observação"} value={val} onChange={setVal} testID="reserva-motivo-input" />}
        <Btn label="Confirmar" onPress={confirmAct} testID="reserva-action-confirm" />
      </Sheet>
    </Screen>
  );
}

const st = StyleSheet.create({
  card: { backgroundColor: C.surfaceSecondary, borderRadius: 18, borderWidth: 1, borderColor: C.border, padding: 14, gap: 4 },
  top: { flexDirection: "row", alignItems: "flex-start", gap: 8 },
  lot: { fontFamily: F.bodyBold, fontSize: 11, color: C.muted, textTransform: "uppercase" },
  title: { fontFamily: F.display, fontSize: 19, color: C.onSurface },
  tag: { fontFamily: F.bodyBold, fontSize: 10, textTransform: "uppercase", backgroundColor: "rgba(255,255,255,0.7)", borderRadius: 999, paddingHorizontal: 8, paddingVertical: 3, overflow: "hidden", color: C.onSurfaceSecondary },
  histBtn: { minHeight: 36, justifyContent: "center" },
  histTxt: { fontFamily: F.bodyBold, fontSize: 12, color: C.brandPrimary },
  hist: { fontFamily: F.body, fontSize: 12, color: C.onSurfaceSecondary },
  actions: { flexDirection: "row", flexWrap: "wrap", gap: 8, marginTop: 6 },
});

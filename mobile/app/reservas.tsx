import { useState } from "react";
import { Pressable, StyleSheet, Text, View } from "react-native";
import { useRouter } from "expo-router";
import { api, errMsg } from "@/src/api";
import { useAuth } from "@/src/auth";
import { useClientes, useLoad, useTick } from "@/src/hooks";
import { brl, fmtDateTime, tempoRestante } from "@/src/format";
import { C, F, STATUS_COLORS } from "@/src/theme";
import { Btn, Chip, Chips, Empty, Input, Loading, Screen, Sheet, s } from "@/src/ui";
import { FiltrosLista, VAZIO, filtrar } from "@/src/components/FiltrosLista";
import { ResBadge, VincularClienteSheet, podeVincular } from "@/src/components/Lots";
import { toast } from "@/src/toast";

const ST = [["ativa,pendente", "Ativas"], ["pendente", "Pendentes"], ["vendida", "Vendidas"], ["expirada,cancelada,recusada", "Encerradas"]];
const TITLE: Record<string, string> = { prorrogar: "Prorrogar reserva", cancelar: "Cancelar reserva", aprovar: "Aprovar reserva", recusar: "Recusar reserva" };

function ResCard({ r, onAct, onVender, canX }: { r: any; onAct: (kind: string) => void; onVender: () => void; canX: any }) {
  const [hist, setHist] = useState(false);
  useTick();
  const tone = r.status === "ativa" || r.status === "pendente" ? STATUS_COLORS.reservado : r.status === "vendida" ? STATUS_COLORS.vendido : null;
  return (
    <View style={[st.card, tone && { backgroundColor: tone.bg, borderColor: tone.border }]} testID={`reserva-card-${r.quadra}-${r.lote}`}>
      <View style={st.top}>
        <View style={s.flex}><Text style={st.lot}>{r.loteamento_nome}</Text><Text style={st.title}>{r.organizacao} {r.quadra} · Lote {r.lote}</Text></View>
        <Text style={st.tag}>{r.tipo === "renovacao" ? "renovação" : r.tipo} · {r.status}</Text>
      </View>
      {["ativa", "pendente"].includes(r.status) && <ResBadge r={r} />}
      <Text style={s.p} testID={`reserva-cliente-${r.quadra}-${r.lote}`}>Cliente: <Text style={s.bold}>{r.cliente_nome || "sem cliente"}</Text> ({r.cliente_id ? "reserva com cliente" : "reserva sem cliente"})</Text>
      <Text style={s.p}>Corretor: {r.corretor_name} · Valor {brl(r.valor)}</Text>
      {!!r.justificativa && <Text style={s.p} testID={`reserva-justificativa-${r.quadra}-${r.lote}`}>Justificativa da renovação: {r.justificativa}</Text>}
      {!!r.approved_by && <Text style={s.p}>Autorizada por: {r.approved_by}</Text>}
      {r.status === "ativa" && r.expires_at && <Text style={[s.p, s.muted]}>Vence: {fmtDateTime(r.expires_at)} (em {tempoRestante(r.expires_at)})</Text>}
      {r.status === "ativa" && !r.expires_at && ["simples", "extra", "renovacao"].includes(r.tipo) && <Text style={[s.p, s.muted]}>Prazo ilimitado (sem vencimento)</Text>}
      {!!r.created_at && <Text style={[s.p, s.muted]} testID={`reserva-criada-${r.quadra}-${r.lote}`}>Criada em {fmtDateTime(r.created_at)}</Text>}
      <Pressable onPress={() => setHist(!hist)} testID={`reserva-hist-${r.quadra}-${r.lote}`} style={st.histBtn}><Text style={st.histTxt}>{hist ? "Ocultar histórico" : "Histórico"}</Text></Pressable>
      {hist && r.historico?.map((x: any, i: number) => <Text key={i} style={st.hist}>{fmtDateTime(x.data)} · {x.acao} · {x.usuario} {x.obs ? `— ${x.obs}` : ""}</Text>)}
      <View style={st.actions}>
        {r.status === "pendente" && canX("reserva.aprovar") && <><Btn small label="Aprovar" onPress={() => onAct("aprovar")} testID={`reserva-aprovar-${r.quadra}-${r.lote}`} /><Btn small variant="outline" label="Recusar" onPress={() => onAct("recusar")} testID={`reserva-recusar-${r.quadra}-${r.lote}`} /></>}
        {canX("vincular", r) && <Btn small variant="outline" label="Vincular cliente" onPress={() => onAct("vincular")} testID={`reserva-vincular-${r.quadra}-${r.lote}`} />}
        {r.status === "ativa" && r.tipo !== "contrato" && canX("reserva.prorrogar") && <Btn small variant="outline" label="Prorrogar" onPress={() => onAct("prorrogar")} testID={`reserva-prorrogar-${r.quadra}-${r.lote}`} />}
        {r.status === "ativa" && canX("lote.status") && <Btn small variant="danger" label="Marcar vendido" onPress={onVender} testID={`reserva-vender-${r.quadra}-${r.lote}`} />}
        {["ativa", "pendente"].includes(r.status) && canX("cancelar", r) && <Btn small variant="ghost" label="Cancelar" onPress={() => onAct("cancelar")} testID={`reserva-cancelar-${r.quadra}-${r.lote}`} />}
      </View>
    </View>
  );
}

// Vermelho quando falta menos que o aviso configurado (padrão 30 min com cliente / 10 min sem cliente).
const urg = (r: any) => new Date(r.expires_at).getTime() - Date.now() <= (r.aviso_min || (r.cliente_id ? 30 : 10)) * 6e4;
const lotHref = (r: any) => `/espelho?l=${r.loteamento_id}&lote=${r.lote_id}&t=${Date.now()}`;

function PainelGestor({ items }: { items: any[] }) {
  useTick();
  const router = useRouter();
  const ativas = items.filter((r) => r.status === "ativa" && r.tipo !== "contrato" && r.expires_at).sort((a, b) => a.expires_at.localeCompare(b.expires_at));
  const grupos = Object.entries(ativas.reduce((g: any, r) => ({ ...g, [r.corretor_name]: [...(g[r.corretor_name] || []), r] }), {})) as [string, any[]][];
  if (!grupos.length) return null;
  // Toque abre o lote no espelho (detalhe com a reserva).
  const abrir = (r: any) => router.push(lotHref(r) as any);
  return (
    <View style={st.card} testID="painel-reservas-gestor">
      <Text style={st.title}>Painel de Reservas – vencendo por corretor</Text>
      {grupos.map(([nome, rs]) => (
        <View key={nome} style={st.pGrupo} testID={`painel-corretor-${nome}`}>
          <Text style={s.bold}>{nome} <Text style={s.muted}>({rs.length})</Text></Text>
          {rs.map((r) => (
            <Pressable key={r.id} onPress={() => abrir(r)} style={({ pressed }) => [st.pRow, urg(r) && st.pUrg, pressed && { opacity: 0.7 }]} testID={`painel-reserva-${r.quadra}-${r.lote}`}>
              <Text style={[st.pTxt, urg(r) && st.pUrgTxt]} numberOfLines={2}>{r.loteamento_nome} · {r.quadra}/{r.lote} · {r.cliente_nome || "sem cliente"}</Text>
              <Text style={[st.pTempo, urg(r) && st.pUrgTxt]} testID={`painel-tempo-${r.quadra}-${r.lote}`}>{tempoRestante(r.expires_at)}</Text>
            </Pressable>
          ))}
        </View>
      ))}
    </View>
  );
}

export default function Reservas() {
  const { user, can } = useAuth();
  const [stt, setSt] = useState("ativa,pendente");
  const [all, load] = useLoad(() => api.get("/reservas", { status: stt }), [stt]);
  const [f, setF] = useState(VAZIO);
  const items = all && filtrar(all, f, () => "", (r) => r.created_at);
  const [prazo, setPrazo] = useState("");
  const [act, setAct] = useState<any>(null);
  const [val, setVal] = useState("");
  const [un, setUn] = useState("dias");
  const run = async (fn: () => Promise<any>, msg: string) => { try { await fn(); toast.success(msg); setAct(null); setVal(""); load(); } catch (e) { toast.error(errMsg(e)); } };
  const confirmAct = () => {
    const r = act.r;
    if (act.kind === "prorrogar") return run(() => api.post(`/reservas/${r.id}/prorrogar`, un === "ilimitado" ? { ilimitado: true } : { [un === "h" ? "horas" : "dias"]: Number(val) }), un === "ilimitado" ? "Reserva com prazo ilimitado" : "Reserva prorrogada");
    if (act.kind === "cancelar") return run(() => api.post(`/reservas/${r.id}/cancelar`, { motivo: val }), "Reserva cancelada");
    const renov = act.kind === "aprovar" && r.tipo === "renovacao" && !!prazo && Number(prazo) !== r.prazo_min;
    return run(() => api.post(`/reservas/${r.id}/decidir`, { aprovar: act.kind === "aprovar", motivo: val, ...(renov ? { prazo_min: Number(prazo) } : {}) }), act.kind === "aprovar" ? "Reserva aprovada" : "Reserva recusada");
  };
  const canX = (p: string, r?: any) => (p === "cancelar" ? r.corretor_id === user?.id || can("lote.status") : p === "vincular" ? can("reserva.criar") && podeVincular(r, user, can) : can(p));
  const clientes = useClientes();
  return (
    <Screen back title="Reservas" sub="Com ou sem cliente (com prazo), extras e renovações (aprovação do gerente) e por contrato." onRefresh={load} testID="reservas-page">
      <Chips>{ST.map(([k, l]) => <Chip key={k} label={l} active={stt === k} onPress={() => setSt(k)} testID={`reservas-filter-${l.toLowerCase()}`} />)}</Chips>
      <FiltrosLista f={f} setF={setF} prefix="reservas" semSituacao ativo={stt !== "ativa,pendente" || !!(f.de || f.ate)} onLimpar={() => { setSt("ativa,pendente"); setF(VAZIO); }} />
      {!!items && can("reserva.prorrogar") && stt.includes("ativa") && <PainelGestor items={items} />}
      {!items ? <Loading /> : items.length === 0 ? <Empty>Nenhuma reserva.</Empty> : items.map((r: any) => (
        <ResCard key={r.id} r={r} canX={canX} onAct={(kind) => { setVal(kind === "prorrogar" ? "1" : ""); setUn("dias"); setPrazo(kind === "aprovar" && r.prazo_min ? String(r.prazo_min) : ""); setAct({ kind, r }); }}
          onVender={() => run(() => api.post(`/reservas/${r.id}/vender`), "Lote marcado como vendido")} />
      ))}
      {act?.kind === "vincular" && <VincularClienteSheet reserva={act.r} open clientes={clientes} onClose={(ok) => { setAct(null); if (ok) load(); }} />}
      <Sheet visible={!!act && act.kind !== "vincular"} onClose={() => setAct(null)} title={act ? TITLE[act.kind] : ""} testID="reserva-action-dialog">
        {act?.kind === "prorrogar" ? <View style={{ gap: 4 }}>
            <Chips>{[["dias", "Dias"], ["h", "Horas"], ["ilimitado", "Ilimitado"]].map(([k, l]) => <Chip key={k} label={l} active={un === k} onPress={() => setUn(k)} testID={`reserva-prorrogar-${k}`} />)}</Chips>
            {un !== "ilimitado" ? <Input label={un === "h" ? "Horas adicionais" : "Dias adicionais"} keyboardType="number-pad" value={val} onChange={setVal} testID="reserva-horas-input" />
              : <Text style={[s.p, s.muted]}>A reserva fica sem vencimento até alguém cancelar, vender ou emitir o contrato.</Text>}
          </View>
          : <Input label={act?.kind === "cancelar" ? "Motivo" : "Observação"} value={val} onChange={setVal} testID="reserva-motivo-input" />}
        {act?.kind === "aprovar" && act.r.tipo === "renovacao" && (
          <View style={{ gap: 4 }} testID="reserva-prazo-aprovacao">
            <Input label={`Prazo da renovação em minutos (${act.r.prazo_min ? `máximo ${act.r.prazo_min}` : "sem máximo"})`} keyboardType="number-pad" value={prazo} onChange={setPrazo} testID="reserva-prazo-input" />
            <Text style={[s.p, s.muted]}>Escolha um prazo menor, se quiser. Em branco = prazo cheio.</Text>
          </View>
        )}
        <Btn label="Confirmar" onPress={confirmAct} testID="reserva-action-confirm" />
      </Sheet>
    </Screen>
  );
}

const st = StyleSheet.create({
  pGrupo: { marginTop: 10, gap: 4 },
  pRow: { flexDirection: "row", alignItems: "center", justifyContent: "space-between", gap: 8, minHeight: 44, paddingHorizontal: 10, paddingVertical: 6, borderRadius: 10, backgroundColor: C.surface },
  pUrg: { backgroundColor: "#FEE2E2" },
  pUrgTxt: { color: "#991B1B" },
  pTxt: { flex: 1, fontFamily: F.body, fontSize: 13, color: C.onSurface },
  pTempo: { fontFamily: F.bodyBold, fontSize: 13, color: C.onSurface },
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

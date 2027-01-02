import { StyleSheet, Text, View } from "react-native";
import { useRouter } from "expo-router";
import { AlertTriangle, Cake, CalendarClock, Clock } from "lucide-react-native";
import { api } from "@/src/api";
import { useAuth } from "@/src/auth";
import { useEspelhoAtivo, useLoad, useTick } from "@/src/hooks";
import { brl, firstName, tempoRestante } from "@/src/format";
import { C, F, STATUS_COLORS } from "@/src/theme";
import { Banner, Btn, Card, Empty, H, Loading, P, Screen, s } from "@/src/ui";
import { AgendaHoje } from "@/src/components/AgendaKit";
import { Indicadores } from "@/app/agenda";
import { BoasVindas } from "@/src/components/BoasVindas";
import { AniversariantesCard } from "@/src/components/EquipeCfg";
import { AvisoAguardando } from "@/src/components/LeadsAguardando";
import { MeuPlantaoHoje, PresencaHoje } from "@/src/components/PresencaPlantao";
import { MinhaRoletaPlantao } from "@/src/components/RoletaPlantao";
import { MinhaPosicao } from "@/src/components/RoletaOrdem";
import { PlantaoNotifBanner } from "@/src/components/PlantaoNotifBanner";
import { PedidosRoleta } from "@/src/components/PedidosRoleta";
import { AvisosImportantes } from "@/src/components/AvisosImportantes";

const ResRow = ({ r }: { r: any }) => {
  useTick();
  const curto = r.expires_at && new Date(r.expires_at).getTime() - Date.now() <= 6e5 * (r.cliente_id ? 3 : 1);
  const tone = r.status === "pendente" ? STATUS_COLORS.indisponivel : curto && r.tipo !== "contrato" ? STATUS_COLORS.vendido : STATUS_COLORS.reservado;
  return (
    <View style={st.resRow}>
      <View style={s.flex}>
        <Text style={st.resT}>{r.loteamento_nome} · {r.organizacao} {r.quadra} / Lote {r.lote}</Text>
        <Text style={st.resS}>{r.cliente_nome || "sem cliente"} · {r.corretor_name}</Text>
      </View>
      <View style={[st.tag, { backgroundColor: tone.bg }]}><Text style={[st.tagTxt, { color: tone.text }]}>{r.status === "pendente" ? "aguardando gerente" : r.tipo === "contrato" ? "contrato emitido" : !r.expires_at ? "sem vencimento" : `vence em ${tempoRestante(r.expires_at)}`}</Text></View>
    </View>
  );
};

const Stat = ({ label, value, status, testID }: { label: string; value: any; status?: string; testID: string }) => {
  const t = status ? STATUS_COLORS[status] : null;
  return (
    <View style={[st.stat, t && { backgroundColor: t.bg, borderColor: t.border }]} testID={testID}>
      <Text style={[st.statK, t && { color: t.text }]}>{label}</Text>
      <Text style={[st.statV, t && { color: t.text }]}>{value}</Text>
    </View>
  );
};

function Bars({ lotes }: { lotes: any[] }) {
  const keys = [["disponivel", "#10B981"], ["reservado", "#F59E0B"], ["vendido", "#EF4444"], ["indisponivel", "#94A3B8"]];
  return (
    <View style={{ gap: 12 }}>
      {lotes.map((l) => {
        const tot = keys.reduce((a, [k]) => a + (l[k] || 0), 0) || 1;
        return (
          <View key={l.nome} style={{ gap: 4 }}>
            <View style={st.between}><Text style={st.barName} numberOfLines={1}>{l.nome}</Text><Text style={st.resS}>{l.disponivel} disp. · {l.reservado} res. · {l.vendido} vend.</Text></View>
            <View style={st.bar}>{keys.map(([k, c]) => (l[k] ? <View key={k} style={{ flex: l[k] / tot, backgroundColor: c }} /> : null))}</View>
          </View>
        );
      })}
    </View>
  );
}

export default function Painel() {
  const { user, can } = useAuth();
  const router = useRouter();
  const allowed = can("painel.ver");
  const [d, reload] = useLoad(() => (allowed ? api.get("/dashboard") : Promise.resolve(null)), [allowed]);
  const gestor = can("painel.gestor");
  const espelhoAtivo = useEspelhoAtivo(can("espelho.ver"));
  const tot = (d?.lotes || []).reduce((a: any, l: any) => ({ disp: a.disp + l.disponivel, res: a.res + l.reservado, vend: a.vend + l.vendido }), { disp: 0, res: 0, vend: 0 });
  return (
    <Screen title={`Olá, ${firstName(user?.name)}`} banner={(top) => <BoasVindas top={top} />} onRefresh={reload} testID="dashboard-page">
      <P muted>{gestor ? "Visão geral da equipe e dos loteamentos." : "Seus clientes, reservas e simulações."}</P>
      <View style={s.row}>
        {can("orcamento.criar") && <Btn style={s.flex} label="Nova simulação" onPress={() => router.push("/orcamento/novo")} testID="dash-new-orcamento" />}
        {can("espelho.ver") && espelhoAtivo && <Btn style={s.flex} variant="outline" label="Abrir espelho" onPress={() => router.push("/espelho")} testID="dash-open-espelho" />}
      </View>
      {user?.role === "CORRETOR" && <PlantaoNotifBanner />}
      <AniversariantesCard />
      <AvisosImportantes />
      {can("leads.ver") && !can("leads.distribuir") && <><MinhaRoletaPlantao /><MinhaPosicao /></>}
      {can("escala.ver") && <MeuPlantaoHoje />}
      {can("leads.distribuir") && <AvisoAguardando />}
      {(can("escala.equipe") || can("leads.distribuir")) && <PresencaHoje />}
      {can("roleta.autorizar") && <PedidosRoleta resumo />}
      {can("agenda.ver") && <AgendaHoje />}
      {can("agenda.equipe") && (
        <Card testID="dash-indicadores-card">
          <View style={s.between}><H>Indicadores do mês (agenda)</H><Btn small variant="ghost" label="Ver tudo" onPress={() => router.push("/agenda")} testID="dash-indicadores-ver" /></View>
          <Indicadores compact />
        </Card>
      )}
      {!allowed ? <Empty>Use o menu para acessar suas telas.</Empty> : !d ? <Loading label="Carregando painel…" /> : (
        <>
          <View style={st.stats}>
            <Stat label="Disponíveis" value={tot.disp} status="disponivel" testID="stat-disponiveis" />
            <Stat label="Reservados" value={tot.res} status="reservado" testID="stat-reservados" />
            <Stat label="Vendidos" value={tot.vend} status="vendido" testID="stat-vendidos" />
            <Stat label="Reservas ativas" value={d.reservas_ativas} testID="stat-reservas-ativas" />
            <Stat label={gestor ? "Clientes (equipe)" : "Meus clientes"} value={d.clientes} testID="stat-clientes" />
            <Stat label="Propostas pendentes" value={d.propostas_pendentes} testID="stat-propostas" />
          </View>
          {gestor && (d.reservas_pendentes > 0 || d.descontos_pendentes > 0) && (
            <Banner testID="dash-aprovacoes">
              <View style={s.row}><AlertTriangle size={16} color={C.warning} /><Text style={[s.p, s.flex, { color: C.warning }]}>{d.reservas_pendentes} reserva(s) extra e {d.descontos_pendentes} pedido(s) de simulação aguardando aprovação.</Text></View>
              <Btn small variant="amber" label="Ver reservas" onPress={() => router.push("/reservas")} testID="dash-aprovacoes-ver" />
            </Banner>
          )}
          <Card><H>Lotes por status</H><Bars lotes={d.lotes} /></Card>
          <Card testID="dash-vencendo">
            <View style={s.row}><Clock size={16} color={C.accentDeep} /><H>Reservas vencendo (24h)</H></View>
            {d.reservas_vencendo.length ? d.reservas_vencendo.map((r: any) => <ResRow key={r.id} r={r} />) : <Empty>Nenhuma reserva vencendo.</Empty>}
          </Card>
          <Card>
            <View style={s.row}><CalendarClock size={16} color={C.onSurface} /><H>Minhas reservas</H></View>
            {d.minhas_reservas.length ? d.minhas_reservas.map((r: any) => <ResRow key={r.id} r={r} />) : <Empty>Sem reservas.</Empty>}
          </Card>
          <Card>
            <H>Vendas do mês</H>
            <P>Comissões previstas (propostas em andamento): <Text style={s.bold} testID="dash-comissoes">{brl(d.comissoes_previstas)}</Text></P>
            {d.vendas_mes.length ? d.vendas_mes.map((v: any) => <View key={v.corretor} style={st.resRow}><Text style={[s.p, s.flex]}>{v.corretor} ({v.qtd})</Text><Text style={s.bold}>{brl(v.vgv)}</Text></View>) : <Empty>Nenhuma venda registrada neste mês.</Empty>}
            <Text style={st.statK}>Funil de clientes</Text>
            <View style={st.wrap}>{Object.entries(d.funil).map(([k, v]) => <View key={k} style={st.funil}><Text style={st.funilTxt}>{k}: {String(v)}</Text></View>)}</View>
          </Card>
          {gestor && (
            <Card testID="dash-aniversariantes">
              <View style={s.row}><Cake size={16} color={C.accentDeep} /><H>Aniversariantes do mês</H></View>
              {d.aniversariantes.length ? d.aniversariantes.map((a: any) => <View key={a.nome} style={st.resRow}><Text style={[s.p, s.flex]}>{a.nome}</Text><Text style={s.muted}>dia {a.dia}</Text></View>) : <Empty>Ninguém faz aniversário este mês.</Empty>}
            </Card>
          )}
        </>
      )}
    </Screen>
  );
}

const st = StyleSheet.create({
  stats: { flexDirection: "row", flexWrap: "wrap", gap: 10 },
  stat: { flexBasis: "30%", flexGrow: 1, borderRadius: 16, borderWidth: 1, borderColor: C.border, backgroundColor: C.surfaceSecondary, padding: 12, minHeight: 84, justifyContent: "space-between" },
  statK: { fontFamily: F.bodyBold, fontSize: 10, letterSpacing: 0.6, textTransform: "uppercase", color: C.muted },
  statV: { fontFamily: F.display, fontSize: 28, color: C.onSurface },
  resRow: { flexDirection: "row", alignItems: "center", gap: 10, paddingVertical: 10, borderBottomWidth: 1, borderBottomColor: C.divider },
  resT: { fontFamily: F.bodyMed, fontSize: 14, color: C.onSurface },
  resS: { fontFamily: F.body, fontSize: 12, color: C.muted },
  tag: { borderRadius: 999, paddingHorizontal: 10, paddingVertical: 5 },
  tagTxt: { fontFamily: F.bodyBold, fontSize: 11 },
  between: { flexDirection: "row", justifyContent: "space-between", gap: 8 },
  barName: { fontFamily: F.bodyMed, fontSize: 13, color: C.onSurface, flexShrink: 1 },
  bar: { height: 12, borderRadius: 6, overflow: "hidden", flexDirection: "row", backgroundColor: C.surfaceTertiary },
  wrap: { flexDirection: "row", flexWrap: "wrap", gap: 6 },
  funil: { backgroundColor: C.surfaceTertiary, borderRadius: 999, paddingHorizontal: 10, paddingVertical: 5 },
  funilTxt: { fontFamily: F.bodyMed, fontSize: 12, color: C.onSurfaceSecondary },
});

import { useEffect, useState } from "react";
import { Pressable, StyleSheet, Text, View } from "react-native";
import { useRouter } from "expo-router";
import { api, errMsg } from "@/src/api";
import { useAuth } from "@/src/auth";
import { fmtDateTime } from "@/src/format";
import { AG_STATUS, AG_TIPOS, addD, corDe, hhmm, sod, toIso, validTime } from "@/src/leads";
import { C, F } from "@/src/theme";
import { Btn, Card, DateInput, H, Input, P, TimeInput, s, todayISO } from "@/src/ui";
import { toast } from "@/src/toast";
import { TermoVisitaBtn } from "@/src/components/TermoVisita";

export const AgBadge = ({ status, testID }: { status: string; testID?: string }) => {
  const t = AG_STATUS[status] || AG_STATUS.agendado;
  return <Text style={[st.badge, { backgroundColor: t.bg, borderColor: t.border, color: t.text }]} testID={testID}>{t.label}</Text>;
};

/** Data (calendário) + horário (seletor de hora). Datas anteriores a hoje bloqueadas. */
export function DataHora({ d, t, setD, setT, testid }: { d: string; t: string; setD: (v: string) => void; setT: (v: string) => void; testid: string }) {
  return (
    <View style={s.grid2}>
      <DateInput style={{ flexBasis: "58%", flexGrow: 1 }} label="Data" value={d} onChange={setD} min={todayISO()} testID={`${testid}-date`} />
      <TimeInput style={{ flexBasis: "36%", flexGrow: 1 }} label="Horário" value={t} onChange={setT} testID={`${testid}-time`} />
    </View>
  );
}

const ACOES = [["confirmado", "Confirmado"], ["visitou", "Visitou"], ["no_show", "Não compareceu"], ["remarcado", "Remarcou"]];

/** Botões de status do agendamento; o formulário abre logo abaixo (sem janela sobre janela). */
export function AgStatusActions({ ag, onDone }: { ag: any; onDone?: () => void }) {
  const [sel, setSel] = useState<string | null>(null);
  const [obs, setObs] = useState("");
  const [d, setD] = useState("");
  const [t, setT] = useState("09:00");
  const [rd, setRd] = useState("");
  const [rt, setRt] = useState("");
  const [busy, setBusy] = useState(false);
  if (["visitou", "no_show", "remarcado"].includes(ag.status)) return null;
  const open = (x: string) => { setSel(x === sel ? null : x); setObs(""); setD(""); setRd(""); setRt(""); };
  const go = async (x = sel as string) => {
    setBusy(true);
    try {
      await api.post(`/agenda/${ag.id}/status`, { status: x, observacao: obs, nova_data: x === "remarcado" ? toIso(d, t) : null, realizado_em: x === "visitou" && rd ? toIso(rd, rt || "09:00") : null });
      toast.success(`Status: ${AG_STATUS[x].label}`);
      setSel(null);
      onDone?.();
    } catch (e) { toast.error(errMsg(e)); } finally { setBusy(false); }
  };
  const ok = sel === "remarcado" ? !!d && validTime(t) : !!obs.trim();
  return (
    <View style={{ gap: 10 }}>
      <View style={st.acts}>
        {ACOES.filter(([k]) => k !== "confirmado" || ag.status === "agendado").map(([k, l]) => (
          <Pressable key={k} onPress={() => (k === "confirmado" ? go(k) : open(k))} style={[st.act, { borderColor: AG_STATUS[k].border }, sel === k && { backgroundColor: AG_STATUS[k].bg }]}
            testID={`ag-${ag.id}-${k === "no_show" ? "noshow" : k === "remarcado" ? "remarcar" : k === "confirmado" ? "confirmar" : k}`}>
            <Text style={[st.actTxt, { color: AG_STATUS[k].text }]}>{l}</Text>
          </Pressable>
        ))}
      </View>
      {ag.tipo === "visita" && ["agendado", "confirmado"].includes(ag.status) && <TermoVisitaBtn small agendaId={ag.id} />}
      {sel && (
        <View style={st.form} testID="ag-status-dialog">
          <Text style={st.formT}>{AG_STATUS[sel].label} · {ag.lead_nome}</Text>
          {sel === "remarcado" && <DataHora d={d} t={t} setD={setD} setT={setT} testid="ag-remarcar" />}
          {sel === "visitou" && (
            <View style={s.grid2}>
              <DateInput style={{ flexBasis: "58%", flexGrow: 1 }} label="Comparecimento (opcional)" value={rd} onChange={setRd} max={todayISO()} testID="ag-realizado-date" />
              <TimeInput style={{ flexBasis: "36%", flexGrow: 1 }} label="Hora" value={rt} onChange={setRt} testID="ag-realizado-time" />
            </View>
          )}
          <Input label={sel === "remarcado" ? "Observação (opcional)" : "Observação do atendimento"} value={obs} onChange={setObs} multiline testID="ag-obs-input" />
          <View style={s.row}>
            <Btn small variant="ghost" style={s.flex} label="Cancelar" onPress={() => setSel(null)} testID="ag-status-cancel" />
            <Btn small style={s.flex} label="Salvar" onPress={() => go()} disabled={!ok} loading={busy} testID="ag-status-confirm" />
          </View>
        </View>
      )}
    </View>
  );
}

/** Card de agendamento (lista/semana/dia). Barra lateral = cor do corretor na agenda da equipe. */
export function AgItem({ a, equipe, onPress, full }: { a: any; equipe?: boolean; onPress: () => void; full?: boolean }) {
  const t = AG_STATUS[a.status] || AG_STATUS.agendado;
  return (
    <Pressable onPress={onPress} testID={`agenda-evento-${a.id}`}
      style={({ pressed }) => [st.ev, { backgroundColor: t.bg, borderLeftColor: equipe ? corDe(a.corretor_id) : t.border }, pressed && { opacity: 0.8 }]}>
      <View style={s.between}>
        <Text style={[st.evT, { color: t.text }]} numberOfLines={1}>{full ? fmtDateTime(a.inicio) : hhmm(a.inicio)} · {a.lead_nome}</Text>
        <AgBadge status={a.status} />
      </View>
      <Text style={[st.evS, { color: t.text }]} numberOfLines={1}>{AG_TIPOS[a.tipo]} · {a.produto_nome}{equipe ? ` · ${a.corretor_nome}` : ""}</Text>
      {!!a.descricao && <Text style={[st.evS, { color: t.text }]} numberOfLines={1}>{a.descricao}</Text>}
    </Pressable>
  );
}

/** Painel: agendamentos de hoje do próprio usuário. */
export function AgendaHoje() {
  const { user } = useAuth();
  const router = useRouter();
  const [items, setItems] = useState<any[] | null>(null);
  useEffect(() => {
    const d = sod(new Date());
    api.get("/agenda", { de: d.toISOString(), ate: addD(d, 1).toISOString(), corretor_id: user.id })
      .then((r: any[]) => setItems(r.filter((a) => a.corretor_id === user.id))).catch(() => setItems([]));
  }, [user.id]);
  if (!items) return null;
  return (
    <Card testID="agenda-hoje">
      <View style={s.between}><H>Seus agendamentos de hoje</H><Btn small variant="ghost" label="Agenda" onPress={() => router.push("/agenda")} testID="agenda-hoje-abrir" /></View>
      {!items.length ? <P muted>Nenhum agendamento hoje.</P> : items.map((a) => (
        <Pressable key={a.id} onPress={() => router.push(`/lead/${a.lead_id}`)} style={st.hoje} testID={`agenda-hoje-${a.id}`}>
          <Text style={[s.p, s.flex]}><Text style={s.bold}>{hhmm(a.inicio)}</Text> · {a.lead_nome} <Text style={s.muted}>({AG_TIPOS[a.tipo]})</Text></Text>
          <AgBadge status={a.status} />
        </Pressable>
      ))}
    </Card>
  );
}

const st = StyleSheet.create({
  badge: { fontFamily: F.bodyBold, fontSize: 10.5, borderWidth: 1, borderRadius: 999, paddingHorizontal: 8, paddingVertical: 2, overflow: "hidden" },
  acts: { flexDirection: "row", flexWrap: "wrap", gap: 8 },
  act: { minHeight: 40, paddingHorizontal: 12, borderRadius: 999, borderWidth: 1.5, alignItems: "center", justifyContent: "center", backgroundColor: C.surfaceSecondary },
  actTxt: { fontFamily: F.bodyBold, fontSize: 13 },
  form: { gap: 10, borderWidth: 1, borderColor: C.border, borderRadius: 14, padding: 12, backgroundColor: C.surfaceSecondary },
  formT: { fontFamily: F.displaySemi, fontSize: 15, color: C.onSurface },
  ev: { borderLeftWidth: 5, borderRadius: 12, paddingHorizontal: 12, paddingVertical: 10, gap: 2 },
  evT: { fontFamily: F.bodyBold, fontSize: 14, flex: 1, marginRight: 8 },
  evS: { fontFamily: F.body, fontSize: 12, opacity: 0.85 },
  hoje: { flexDirection: "row", alignItems: "center", gap: 8, minHeight: 44, borderBottomWidth: 1, borderBottomColor: C.divider },
});

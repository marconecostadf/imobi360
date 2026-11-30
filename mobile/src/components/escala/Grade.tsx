import { Pressable, StyleSheet, Text, View } from "react-native";
import { br, diaSemana, hoje, nomesCurtos } from "@/src/escala";
import { C, F } from "@/src/theme";
import { indicador } from "@/src/components/escala/Turnos";
import { XCel } from "@/src/components/escala/Exclusoes";

/** Grade da escala no celular: um bloco por dia, linhas por local/período. Toque num nome para ajustar (substitui o arrastar do web). */
export function Grade({ plantoes, dias, onCell, sel, exclusoes = [], pend = {} }: { plantoes: any[]; dias: string[]; onCell?: (p: any) => void; sel?: string | null; exclusoes?: any[]; pend?: Record<string, number> }) {
  const curto = nomesCurtos(plantoes.flatMap((p) => [p.corretor_nome, p.ausente_nome]));
  const comPl = dias.filter((d) => plantoes.some((p) => p.data === d) || exclusoes.some((c) => c.data === d));
  return (
    <View style={{ gap: 10 }} testID="escala-grade">
      {comPl.map((d) => {
        const doDia = plantoes.filter((p) => p.data === d).sort((a, b) => a.local_nome.localeCompare(b.local_nome, "pt", { sensitivity: "base" }) || a.inicio.localeCompare(b.inicio));
        return (
          <View key={d} style={st.dia} testID={`grade-dia-${d}`}>
            <Text style={[st.diaT, d === hoje() && { color: C.brandPrimary }]}>{diaSemana(d)} {br(d)}</Text>
            {doDia.map((p) => (
              <Pressable key={p.id} disabled={!onCell} onPress={() => onCell?.(p)} testID={`grade-pl-${p.id}`}
                style={({ pressed }) => [st.row, pressed && { opacity: 0.7 }, sel === p.id && st.sel]}>
                <Text style={st.loc} numberOfLines={3}>{p.local_nome}{"\n"}<Text style={st.per}>{p.periodo_nome} {p.inicio}–{p.fim}</Text>{(() => { const ind = p.vaga === Math.min(...doDia.filter((x) => x.local_id === p.local_id && x.periodo_id === p.periodo_id).map((x) => x.vaga)) && indicador(doDia.filter((x) => x.local_id === p.local_id && x.periodo_id === p.periodo_id)); return ind ? <Text style={[st.per, { color: ind.cor, fontFamily: F.bodyBold }]} testID={`grade-ind-${p.id}`}>{"\n"}{ind.txt}{ind.motivo ? ` ⓘ ${ind.motivo}` : ""}</Text> : null; })()}</Text>
                <Text style={[st.nome, !p.corretor_id && st.vago]} numberOfLines={2}>{curto(p.corretor_nome) || (p.vago_confirmado ? "--X--" : p.ausente_nome ? `VAGO (${curto(p.ausente_nome)})` : "VAGO")}</Text>
              </Pressable>
            ))}
            {[...new Map(doDia.map((p) => [`${p.local_id}|${p.periodo_id}`, p])).values()].flatMap((p) => {
              const n = doDia.filter((x) => x.local_id === p.local_id && x.periodo_id === p.periodo_id).length;
              const f = p.necessario != null && p.necessario !== "TODOS" ? Number(p.necessario) - n : 0;
              return Array.from({ length: Math.max(0, f) }, (_, k) => (
                <View key={`falta-${p.local_id}-${p.periodo_id}-${k}`} style={st.row} testID={`grade-falta-${p.local_id}-${p.periodo_id}-${d}-${k}`}>
                  <Text style={st.loc} numberOfLines={3}>{p.local_nome}{"\n"}<Text style={st.per}>{p.periodo_nome} {p.inicio}–{p.fim}</Text></Text>
                  <Text style={[st.nome, st.vago]} numberOfLines={3}>{k < (pend[`${d}|${p.local_id}|${p.periodo_id}`] || 0) ? "VAGA PREENCHIDA NAS ALTERAÇÕES PENDENTES (aguardando o Gerente Administrativo aplicar)" : "VAGA ABERTA – PREENCHER MANUALMENTE (quantidade mudou depois da geração)"}</Text>
                </View>));
            })}
            {exclusoes.filter((c) => c.data === d).map((c) => (
              <View key={`x-${c.local_id}-${c.periodo_id}`} style={st.row} testID={`grade-x-${c.local_id}-${c.periodo_id}-${d}`}>
                <Text style={st.loc} numberOfLines={3}>{c.local_nome}{"\n"}<Text style={st.per}>{c.periodo_nome} {c.inicio}–{c.fim}</Text></Text>
                <XCel c={c} />
              </View>
            ))}
          </View>
        );
      })}
    </View>
  );
}

const st = StyleSheet.create({
  dia: { gap: 6, backgroundColor: C.surfaceSecondary, borderWidth: 1, borderColor: C.border, borderRadius: 14, padding: 12 },
  diaT: { fontFamily: F.bodyBold, fontSize: 14, color: C.onSurface },
  row: { flexDirection: "row", alignItems: "center", gap: 10, minHeight: 44, borderTopWidth: 1, borderTopColor: C.divider, paddingTop: 6 },
  sel: { backgroundColor: C.brandTertiary, borderRadius: 8 },
  loc: { flex: 1, fontFamily: F.bodyMed, fontSize: 13, color: C.onSurface },
  per: { fontFamily: F.body, fontSize: 11.5, color: C.muted },
  nome: { flex: 1, textAlign: "right", fontFamily: F.bodyBold, fontSize: 13, color: C.onSurface },
  vago: { color: "#B91C1C" },
});

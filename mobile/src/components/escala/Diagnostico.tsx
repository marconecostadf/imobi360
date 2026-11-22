import { useState } from "react";
import { Text, View } from "react-native";
import { api, errMsg } from "@/src/api";
import { br } from "@/src/escala";
import { C } from "@/src/theme";
import { Btn, P, Sheet, s } from "@/src/ui";
import { toast } from "@/src/toast";

/** Diagnóstico da geração (somente leitura): roda o gerador em memória, sem gravar nada. */
export function DiagnosticoGeracao({ cfg, escalaId }: { cfg: any; escalaId?: string }) {
  const [d, setD] = useState<any>(null);
  const [busy, setBusy] = useState(false);
  const abrir = async () => {
    setBusy(true);
    try { setD(await api.post("/escala/diagnostico", { ...cfg, escala_id: escalaId || null })); } catch (e) { toast.error(errMsg(e)); } finally { setBusy(false); }
  };
  return (<>
    <Btn variant="outline" label={busy ? "Analisando…" : "Diagnóstico da geração"} onPress={abrir} disabled={busy || !cfg.local_ids?.length} testID="montar-diagnostico" />
    <Sheet visible={!!d} onClose={() => setD(null)} title="Diagnóstico da geração" testID="diag-dialog">{d && <>
      <P muted>Somente leitura – nada foi gravado. Simulação: os nomes podem variar a cada geração (desempate aleatório).</P>
      <Text style={s.p} testID="diag-resumo">{d.resumo.dias_turno} dia(s)/turno · vagas {d.resumo.vagas} · preenchidas {d.resumo.preenchidas} · abertas {d.resumo.abertas}</Text>
      {d.avisos.filter((a: any) => a.tipo === "qtd_menor").map((a: any, i: number) => <Text key={i} style={[s.p, { color: C.error }]} testID={`diag-qtd-menor-${i}`}>{a.mensagem}</Text>)}
      {d.linhas.map((l: any, i: number) => {
        const falta = l.configuradas !== "TODOS" && l.preenchidas < l.configuradas;
        return (
          <View key={i} style={{ borderTopWidth: 1, borderTopColor: C.border, paddingTop: 6, backgroundColor: falta ? "#FEF2F2" : undefined }} testID={`diag-linha-${i}`}>
            <Text style={s.bold}>{br(l.data)} · {l.local} – {l.periodo}</Text>
            <Text style={s.p}>Vagas {l.configuradas} ({l.origem}{l.origem !== "vagas do período" ? `; período: ${l.vagas_periodo}` : ""}) · preenchidas {l.preenchidas}{falta ? " · VAGA ABERTA" : ""}{l.na_escala ? ` · na escala ${l.na_escala.preenchidas}/${l.na_escala.vagas}` : ""}</Text>
            {l.motivo ? <Text style={[s.p, { color: C.error }]}>Motivo: {l.motivo}</Text> : null}
            {l.regras_quebradas.length > 0 && <P muted>Regras quebradas: {l.regras_quebradas.join("; ")}</P>}
            {l.descartados.length > 0 && <P muted>Descartados: {l.descartados.map((x: any) => `${x.nome}: ${x.motivo}`).join("; ")}</P>}
          </View>);
      })}
      <Text style={s.bold}>Corretores</Text>
      {d.corretores.map((c: any) => <P key={c.nome}>{c.nome}: {c.motivo || `${c.plantoes} plantão(ões)`}{c.nao_vende?.length ? ` · não vende: ${c.nao_vende.join(", ")}` : ""}{c.motivos?.length ? ` · descartado: ${c.motivos.map((m: any) => `${m.motivo} (${m.vezes}×)`).join("; ")}` : ""}</P>)}
      {d.fora_da_forca.map((c: any) => <P key={c.nome} muted>{c.nome}: fora da força de trabalho – {c.motivo}</P>)}
    </>}</Sheet>
  </>);
}

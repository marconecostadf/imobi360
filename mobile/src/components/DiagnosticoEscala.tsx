import { useEffect, useState } from "react";
import { Text, View } from "react-native";
import { api, errMsg } from "@/src/api";
import { C } from "@/src/theme";
import { P, Sheet, s } from "@/src/ui";

const fmt = (v: any) => (v === null || v === undefined ? "(vazio)" : typeof v === "object" ? JSON.stringify(v) : String(v));

/** Somente leitura: por que o usuário está (ou não) na força de trabalho da escala. */
export function DiagnosticoEscala({ u, onClose }: { u: any; onClose: () => void }) {
  const [d, setD] = useState<any>(null);
  const [erro, setErro] = useState("");
  useEffect(() => { api.get(`/users/${u.id}/diagnostico-escala`).then(setD).catch((e) => setErro(errMsg(e))); }, [u.id]);
  return (
    <Sheet visible onClose={onClose} title={`Diagnóstico da escala — ${u.name}`} testID="diag-dialog">
      {!!erro && <P testID="diag-erro">{erro}</P>}
      {!d && !erro && <P muted>Verificando…</P>}
      {d && <View style={{ gap: 8 }}>
        <Text style={[s.p, s.bold, { color: d.na_forca ? C.success : C.error }]} testID="diag-resultado">{d.na_forca ? "Está na força de trabalho da escala." : `Fora da força de trabalho: ${d.motivo}`}</Text>
        {d.verificacoes.map((c: any, i: number) => (
          <View key={c.campo} style={{ borderTopWidth: 1, borderTopColor: C.divider, paddingTop: 4 }} testID={`diag-item-${i}`}>
            <Text style={[s.p, s.bold, { color: c.ok ? C.success : C.error }]}>{c.ok ? "✓" : "✗"} {c.campo}</Text>
            <Text style={s.p}>{fmt(c.valor)} ({c.tipo})</Text>
            <P muted>{c.regra}</P>
          </View>
        ))}
        {d.outras_contas.length > 0 && <View testID="diag-outras"><Text style={[s.p, s.bold]}>Outras contas com mesmo nome/CPF/e-mail/telefone</Text>
          {d.outras_contas.map((o: any) => <P key={o.id}>{o.name} · {o.email} · {o.role} · ativo {fmt(o.active)} · imobiliária {fmt(o.imobiliaria_id)} · {o.na_forca ? "na força de trabalho" : "fora"}</P>)}</View>}
        {d.fora_dos_participantes.length > 0 && <P testID="diag-participantes">Não marcado como participante em: {d.fora_dos_participantes.join(", ")}</P>}
      </View>}
    </Sheet>
  );
}

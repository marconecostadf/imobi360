import { useState } from "react";
import { Text, View } from "react-native";
import { Btn, Chip, DateInput, Select, TimeInput, Toggle, s } from "@/src/ui";
import { AG, SEM, dataLabel, toggle } from "./consts";
import { st } from "./styles";

/** Tipo de agendamento + horário + datas/dias + vigência + status. */
export function Agendamento({ m, setM }: { m: any; setM: (m: any) => void }) {
  const a = m.agendamento || {};
  const sa = (k: string, v: any) => setM({ ...m, agendamento: { ...a, [k]: v } });
  const [nova, setNova] = useState("");
  const [anual, setAnual] = useState(false);
  const addData = () => { if (!nova) return; sa("datas", [...new Set([...(a.datas || []), anual ? nova.slice(5) : nova])]); setNova(""); };
  const dUnica = (a.data || "").slice(0, 10);
  const hUnica = (a.data || "").slice(11, 16);
  return (
    <View style={st.gap}>
      <Select label="Tipo de agendamento" value={a.tipo} allowEmpty={false} onChange={(v) => setM({ ...m, agendamento: { tipo: v } })} options={AG.map(([value, label]) => ({ value, label }))} testID="msg-ag-tipo" />
      {a.tipo !== "unica" && <TimeInput label="Horário de envio" value={m.horario} onChange={(v) => setM({ ...m, horario: v })} testID="msg-horario" />}
      {a.tipo === "aniversario" && m.publico === "equipe" && <Toggle label={'Avisar também a equipe ("Hoje é aniversário de {NOME}")'} value={!!a.avisar_equipe} onChange={(v) => sa("avisar_equipe", v)} testID="msg-avisar-equipe" />}
      {a.tipo === "aniversario" && <Text style={[s.p, s.muted]}>Enviada no dia do aniversário de cada {m.publico === "equipe" ? "corretor" : "cliente"}, pela data de nascimento do cadastro.</Text>}
      {a.tipo === "datas" && (
        <View style={st.gap} testID="msg-ag-datas">
          <DateInput label="Data no calendário" value={nova} onChange={setNova} testID="msg-ag-data" />
          <Toggle label="Repetir todo ano (só dia e mês)" value={anual} onChange={setAnual} testID="msg-ag-data-anual" />
          <Btn small variant="outline" label="Adicionar data" onPress={addData} disabled={!nova} testID="msg-ag-data-add" />
          <View style={st.wrap}>{(a.datas || []).map((x: string) => <Chip key={x} label={`${dataLabel(x)}  ×`} active onPress={() => sa("datas", a.datas.filter((y: string) => y !== x))} testID={`msg-ag-data-${x}`} />)}</View>
        </View>
      )}
      {a.tipo === "dia_mes" && (
        <View style={st.gap}>
          <Text style={s.label}>Dias do mês</Text>
          <View style={st.wrap} testID="msg-ag-dias-mes">{Array.from({ length: 31 }, (_, i) => i + 1).map((n) => <Chip key={n} label={String(n)} active={(a.dias_mes || []).includes(n)} onPress={() => sa("dias_mes", toggle(a.dias_mes, n))} testID={`msg-ag-dia-${n}`} />)}</View>
          <Text style={[s.p, s.muted]}>Meses sem o dia (ex.: 31) enviam no último dia.</Text>
        </View>
      )}
      {a.tipo === "dia_semana" && <View style={st.wrap} testID="msg-ag-dias-semana">{SEM.map((d, i) => <Chip key={d} label={d} active={(a.dias_semana || []).includes(i)} onPress={() => sa("dias_semana", toggle(a.dias_semana, i))} testID={`msg-ag-semana-${i}`} />)}</View>}
      {a.tipo === "unica" && (
        <View style={st.gap}>
          <Toggle label="Enviar agora" value={!!a.agora} onChange={(v) => sa("agora", v)} testID="msg-ag-agora" />
          {!a.agora && <View style={st.gap}>
            <DateInput label="Data do envio" value={dUnica} onChange={(d) => sa("data", d ? `${d}T${hUnica || m.horario || "09:00"}` : "")} testID="msg-ag-unica" />
            <TimeInput label="Hora do envio" value={hUnica || m.horario} onChange={(h) => { setM({ ...m, horario: h, agendamento: { ...a, data: dUnica ? `${dUnica}T${h}` : "" } }); }} testID="msg-ag-unica-hora" />
          </View>}
        </View>
      )}
      <View style={st.gap}>
        <DateInput label="Vigência — início" value={m.vigencia_ini} onChange={(v) => setM({ ...m, vigencia_ini: v })} testID="msg-vig-ini" />
        <DateInput label="Vigência — fim (opcional)" value={m.vigencia_fim || ""} onChange={(v) => setM({ ...m, vigencia_fim: v })} testID="msg-vig-fim" />
      </View>
    </View>
  );
}

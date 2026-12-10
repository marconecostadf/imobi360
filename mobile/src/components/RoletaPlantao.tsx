import { useEffect, useState } from "react";
import { DeviceEventEmitter, StyleSheet, Text, View } from "react-native";
import { CalendarClock, CheckCircle2, Undo2, UserMinus, UserPlus } from "lucide-react-native";
import { api, errMsg } from "@/src/api";
import { fmtDateTime } from "@/src/format";
import { C, F } from "@/src/theme";
import { Btn, Card, Chip, H, Input, P, Select, confirm, s } from "@/src/ui";
import { toast } from "@/src/toast";

// Espelha frontend/src/components/RoletaPlantao.jsx.
const hora = (x?: string) => (x ? new Date(x).toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit" }) : "");

function Confirmacao({ p, cors, onDone }: { p: any; cors: any[]; onDone: () => void }) {
  const [part, setPart] = useState<string[]>(p.participantes.map((x: any) => x.user_id));
  const [inc, setInc] = useState<string[]>([]);
  const [novo, setNovo] = useState("");
  const lista = [...p.escalados.map((e: any) => ({ ...e, origem: "Escala" })), ...p.participantes.filter((x: any) => x.origem !== "Escala"), ...inc.map((id) => ({ user_id: id, nome: cors.find((c) => c.id === id)?.name, origem: "Incluído agora" }))];
  const ids = lista.map((x: any) => x.user_id);
  const set = (id: string, on: boolean) => setPart((x) => (on ? [...new Set([...x, id])] : x.filter((y) => y !== id)));
  const confirmar = async () => {
    try { await api.post(`/roletas/${p.id}/plantao/confirmar`, { participando: part, incluir: inc }); toast.success("Roleta do Plantão confirmada"); onDone(); } catch (e) { toast.error(errMsg(e)); }
  };
  return (
    <View style={st.conf} testID="plantao-confirmacao">
      <Text style={st.n}>Confirme os corretores da Roleta do Plantão</Text>
      {lista.map((x: any) => (
        <View key={x.user_id} style={{ gap: 4 }} testID={`plantao-conf-${x.user_id}`}>
          <Text style={st.t}>{x.nome} <Text style={st.sub}>{x.origem}</Text></Text>
          <View style={s.row}>
            <Chip label="Participando" active={part.includes(x.user_id)} onPress={() => set(x.user_id, true)} testID={`plantao-conf-sim-${x.user_id}`} />
            <Chip label="Não participando" active={!part.includes(x.user_id)} onPress={() => set(x.user_id, false)} testID={`plantao-conf-nao-${x.user_id}`} />
          </View>
        </View>
      ))}
      <Select label="Incluir outro corretor" value={novo} onChange={setNovo} placeholder="Escolha…" options={cors.filter((c) => !ids.includes(c.id)).map((c) => ({ value: c.id, label: c.name }))} testID="plantao-conf-incluir-select" />
      <Btn small variant="outline" label="Incluir" icon={<UserPlus size={14} color={C.onSurface} />} disabled={!novo} onPress={() => { setInc([...inc, novo]); set(novo, true); setNovo(""); }} testID="plantao-conf-incluir" />
      <Btn label="Confirmar roleta" icon={<CheckCircle2 size={16} color={C.onBrandPrimary} />} onPress={confirmar} testID="plantao-confirmar-btn" />
    </View>
  );
}

export function PainelPlantao({ id }: { id: string }) {
  const [p, setP] = useState<any>(null);
  const [cors, setCors] = useState<any[]>([]);
  const [incluir, setIncluir] = useState("");
  const [motivo, setMotivo] = useState("");
  const [conf, setConf] = useState(false);
  const load = () => api.get(`/roletas/${id}/plantao`).then(setP).catch((e: any) => toast.error(errMsg(e)));
  useEffect(() => { load(); api.get("/leads-corretores").then(setCors).catch(() => {}); const t = setInterval(load, 30000); return () => clearInterval(t); }, [id]); // eslint-disable-line
  if (!p) return null;
  const ajuste = async (user_id: string, acao: string) => {
    try { await api.post(`/roletas/${id}/plantao/ajuste`, { user_id, acao, motivo }); toast.success("Ajuste registrado (vale só neste turno)"); setIncluir(""); setMotivo(""); load(); } catch (e) { toast.error(errMsg(e)); }
  };
  // SDR/gerente marca que o corretor saiu do plantão (o mesmo que o "Sair do plantão" do corretor) ou desfaz
  const plantaoSaida = async (c: any, sair: boolean) => {
    if (!(await confirm(sair ? "Sair do plantão" : "Voltar ao plantão", sair ? `${c.nome} saiu do plantão? Ele sai da roleta e não recebe mais leads do plantão até voltar.` : `${c.nome} voltou ao plantão? Ele entra de novo no fim da roleta.`))) return;
    try { await api.post(`/plantao/corretor/${c.user_id}/${sair ? "sair" : "voltar"}`, sair ? { motivo: "" } : {}); toast.success(sair ? `${c.nome} saiu do plantão e da roleta` : `${c.nome} voltou ao plantão`); DeviceEventEmitter.emit("presenca-changed"); } catch (e) { toast.error(errMsg(e)); }
    load();
  };
  const naRoleta = [...p.participantes.map((x: any) => x.user_id), ...p.retirados.map((x: any) => x.user_id)];
  return (
    <Card testID="plantao-painel">
      <View style={s.row}><CalendarClock size={18} color={C.brandPrimary} /><H>Roleta do Plantão{p.produto_nome ? ` · ${p.produto_nome}` : ""}</H></View>
      <P testID="plantao-turno">{p.turno ? `Hoje ${p.turno.data.split("-").reverse().join("/")} · turno ${p.turno.inicio}–${p.turno.fim}` : "Fora do horário de plantão — sem participantes"}</P>
      {!!p.turno && <Text style={[st.selo, p.confirmacao ? st.ok : st.pend]} testID="plantao-selo">{p.confirmacao ? `Confirmada por ${p.confirmacao.por} às ${hora(p.confirmacao.em)}` : "Pendente de confirmação"}</Text>}
      {p.modo === "direta" && <Text style={[st.selo, { backgroundColor: "#E0F2FE", color: "#0C4A6E" }]} testID="plantao-modo-direta">Só 1 corretor no plantão: sem roleta, atribuição direta</Text>}
      <P muted>Aguardando distribuição: <Text style={s.bold} testID="plantao-fila">{p.fila}</Text>{p.turno ? (p.modo === "direta" ? ` · Leads vão direto para: ${p.participantes[0]?.nome || "—"}` : ` · ${p.forma === "aleatoria" ? "Aleatória" : "Sequencial"} · rodada ${p.rodada} · ${p.forma === "aleatoria" ? `sorteio entre: ${(p.sorteio_entre || []).join(", ") || "—"}` : `próximo: ${p.proximo || "—"}`} · faltam: ${(p.faltam || []).join(", ") || "ninguém"}`) : ""}</P>
      {p.participantes.map((x: any) => (
        <View key={x.user_id} style={[st.lin, x.posicao === 1 && st.vez]} testID={`plantao-part-${x.user_id}`}>
          <Text style={st.n}>{x.posicao}º · {x.recebeu_rodada ? "✓ " : ""}{x.nome}{x.fora_notificacoes ? " · Fora – notificações desligadas" : ""}</Text>
          <Text style={st.sub}>{x.origem}{x.local ? ` · ${x.local}` : ""} · recebidos no turno: {x.recebidos}</Text>
          <Btn small variant="ghost" label="Retirar neste turno" icon={<UserMinus size={14} color={C.onSurface} />} onPress={() => ajuste(x.user_id, "retirar")} testID={`plantao-retirar-${x.user_id}`} />
          {x.plantao?.estado === "presente" && <Btn small variant="ghost" label="Sair do plantão" onPress={() => plantaoSaida(x, true)} testID={`plantao-sair-plantao-${x.user_id}`} />}
        </View>
      ))}
      {!!p.turno && !p.participantes.length && <P muted>Ninguém participando agora.</P>}
      {!!p.turno && p.escalados.filter((e: any) => e.saiu && !naRoleta.includes(e.user_id)).map((e: any) => (
        <View key={e.user_id} style={st.lin} testID={`plantao-saiu-${e.user_id}`}>
          <Text style={st.t}>— · {e.nome} <Text style={[st.sub, { color: "#9A3412" }]}>saiu do plantão às {e.saiu}</Text></Text>
          <Btn small variant="ghost" label="Voltar ao plantão" onPress={() => plantaoSaida(e, false)} testID={`plantao-voltar-plantao-${e.user_id}`} />
        </View>))}
      {!!p.turno && p.escalados.filter((e: any) => !e.presenca && !e.saiu && !naRoleta.includes(e.user_id)).length > 0 && <View testID="plantao-sem-presenca">
        {p.escalados.filter((e: any) => !e.presenca && !e.saiu && !naRoleta.includes(e.user_id)).map((e: any) => (
          <View key={e.user_id} style={st.lin} testID={`plantao-sem-presenca-${e.user_id}`}>
            <Text style={st.t}>— · {e.nome} <Text style={[st.sub, { color: "#92400E" }]}>aguardando confirmação</Text></Text>
            <Text style={st.sub}>Escala · sem "Estou no plantão"{e.local ? ` · ${e.local}` : ""}</Text>
            <Btn small variant="ghost" label="Incluir mesmo assim" icon={<UserPlus size={14} color={C.onSurface} />} onPress={() => ajuste(e.user_id, "incluir")} testID={`plantao-incluir-sem-presenca-${e.user_id}`} />
          </View>))}</View>}
      {p.retirados.length > 0 && <View testID="plantao-retirados"><Text style={st.sub}>RETIRADOS NO TURNO</Text>
        {p.retirados.map((x: any) => (
          <View key={x.user_id} style={st.lin} testID={`plantao-retirado-${x.user_id}`}>
            <Text style={st.t}>{x.nome} <Text style={st.sub}>por {x.por} às {hora(x.em)}{x.motivo ? ` · ${x.motivo}` : ""}</Text></Text>
            <Btn small variant="ghost" label="Voltar" icon={<Undo2 size={14} color={C.onSurface} />} onPress={() => ajuste(x.user_id, "restaurar")} testID={`plantao-restaurar-${x.user_id}`} />
          </View>))}</View>}
      {!!p.turno && <>
        <Input value={motivo} onChange={setMotivo} placeholder="Motivo do ajuste (opcional)" testID="plantao-motivo" />
        <Select label="Incluir corretor neste turno (fora da escala)" value={incluir} onChange={setIncluir} placeholder="Escolha…" options={cors.filter((c) => !naRoleta.includes(c.id)).map((c) => ({ value: c.id, label: c.name }))} testID="plantao-incluir-select" />
        <Btn small variant="outline" label="Incluir" icon={<UserPlus size={14} color={C.onSurface} />} disabled={!incluir} onPress={() => ajuste(incluir, "incluir")} testID="plantao-incluir-btn" />
        <Btn small variant={p.confirmacao ? "ghost" : "primary"} label={p.confirmacao ? "Refazer confirmação" : "Confirmar participantes"} onPress={() => setConf(!conf)} testID="plantao-abrir-confirmacao" />
      </>}
      {conf && !!p.turno && <Confirmacao p={p} cors={cors} onDone={() => { setConf(false); load(); }} />}
      {p.ajustes.length > 0 && <View testID="plantao-ajustes">{[...p.ajustes].reverse().slice(0, 20).map((a: any, i: number) => <Text key={i} style={st.sub}>{fmtDateTime(a.em)} · {a.por}: {a.descricao}</Text>)}</View>}
      <P muted>Só entra na roleta quem está na escala publicada e tocou em "Estou no plantão" (ou foi incluído aqui). Ajustes valem só para este turno. Sem confirmação, o pedido é reenviado uma vez após {p.reenvio_min} min.</P>
    </Card>
  );
}

/** Corretor: só vê se está participando da Roleta do Plantão no turno atual. */
export function MinhaRoletaPlantao() {
  const [d, setD] = useState<any>(null);
  useEffect(() => { const l = () => api.get("/roleta-plantao/minha").then(setD).catch(() => {}); l(); const sub = DeviceEventEmitter.addListener("presenca-changed", l); return () => sub.remove(); }, []);
  if (!d?.roletas?.length) return null;
  const t = d.roletas.find((x: any) => x.turno)?.turno;
  return (
    <Card testID="minha-roleta-plantao" style={d.participando ? { borderColor: "#6EE7B7", backgroundColor: "#ECFDF5" } : undefined}>
      <View style={s.row}><CalendarClock size={18} color={C.brandPrimary} />
        <Text style={[st.t, s.flex]}>Roleta do Plantão: <Text style={s.bold} testID="minha-roleta-plantao-status">{d.participando ? "você está participando" : "você não está participando"}</Text>{t ? ` · turno ${t.inicio}–${t.fim}` : " · fora do horário de plantão"}</Text>
      </View>
    </Card>
  );
}

const st = StyleSheet.create({
  n: { fontFamily: F.bodyBold, fontSize: 14, color: C.onSurface },
  t: { fontFamily: F.body, fontSize: 14, color: C.onSurface },
  sub: { fontFamily: F.body, fontSize: 11.5, color: C.muted },
  lin: { gap: 4, borderTopWidth: 1, borderTopColor: C.divider, paddingVertical: 8 },
  vez: { backgroundColor: "#ECFDF5", borderRadius: 10, paddingHorizontal: 8 },
  selo: { alignSelf: "flex-start", fontFamily: F.bodyBold, fontSize: 12, borderRadius: 999, paddingHorizontal: 10, paddingVertical: 3, overflow: "hidden" },
  ok: { backgroundColor: "#D1FAE5", color: "#065F46" },
  pend: { backgroundColor: "#FEF3C7", color: "#92400E" },
  conf: { gap: 8, borderWidth: 2, borderColor: "#FCD34D", backgroundColor: "#FFFBEB", borderRadius: 14, padding: 10 },
});

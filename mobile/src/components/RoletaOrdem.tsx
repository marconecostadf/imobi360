import { useCallback, useEffect, useRef, useState } from "react";
import { Animated, DeviceEventEmitter, Pressable, StyleSheet, Text, View } from "react-native";
import { Gesture, GestureDetector } from "react-native-gesture-handler";
import { Image } from "expo-image";
import { ChevronDown, ChevronUp, Shuffle } from "lucide-react-native";
import { api, errMsg, fileUrl } from "@/src/api";
import { useAuth } from "@/src/auth";
import { C, F } from "@/src/theme";
import { Btn, Card, Chip, H, Input, P, Sheet, confirm, s } from "@/src/ui";
import { toast } from "@/src/toast";

// Painel da roleta em FILA ou CAIXINHAS — espelha frontend/src/components/RoletaOrdem.jsx. No celular: segure e arraste (na fila) ou use ▲▼.
const COLS: [string, string][] = [["proximo", "Próximo a receber"], ["fila", "Na fila"], ["recebeu", "Já recebeu nesta rodada"], ["fora", "Fora da roleta"]];
const hora = (x?: string) => (x ? new Date(x).toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit" }) : "");
const ha = (x?: string) => { if (!x) return ""; const m = Math.max(0, Math.round((Date.now() - new Date(x).getTime()) / 60000)); return m < 60 ? `há ${m} min` : `há ${Math.floor(m / 60)}h${String(m % 60).padStart(2, "0")}`; };

function Arrastavel({ idx, total, altura, onSoltar, children, ativo }: { idx: number; total: number; altura: number; onSoltar: (de: number, para: number) => void; children: any; ativo: boolean }) {
  const y = useRef(new Animated.Value(0)).current;
  const [sel, setSel] = useState(false);
  const g = Gesture.Pan().enabled(ativo).activateAfterLongPress(250).runOnJS(true)
    .onStart(() => setSel(true))
    .onUpdate((e) => y.setValue(e.translationY))
    .onEnd((e) => { const para = Math.max(0, Math.min(total - 1, idx + Math.round(e.translationY / Math.max(40, altura)))); y.setValue(0); setSel(false); if (para !== idx) onSoltar(idx, para); })
    .onFinalize(() => { y.setValue(0); setSel(false); });
  return <GestureDetector gesture={g}><Animated.View style={{ transform: [{ translateY: y }], zIndex: sel ? 10 : 0, opacity: sel ? 0.9 : 1 }}>{children}</Animated.View></GestureDetector>;
}

function Caixa({ c, col, aleat, i, n, onMove, onAcao, onLeads }: any) {
  const naFila = col === "fila" || col === "proximo";
  return (
    <View style={[st.card, col === "proximo" && st.prox]} testID={`roleta-card-${c.user_id}`}>
      <View style={[s.row, { alignItems: "center" }]}>
        {c.photo_id ? <Image source={{ uri: fileUrl(c.photo_id) }} style={st.foto} /> : <View style={[st.foto, st.fotoFb]}><Text style={st.b}>{c.nome?.[0]}</Text></View>}
        <View style={s.flex}><Text style={st.b} numberOfLines={1}>{c.nome}</Text><Text style={st.sub}>{!aleat && c.posicao ? `${c.posicao}º da fila · ` : ""}rodada {c.rodada}</Text></View>
        {naFila && !aleat && <View><Pressable disabled={i === 0} onPress={() => onMove(c.user_id, -1)} hitSlop={8} testID={`roleta-up-${c.user_id}`}><ChevronUp size={20} color={i === 0 ? C.divider : C.onSurface} /></Pressable>
          <Pressable disabled={i === n - 1} onPress={() => onMove(c.user_id, 1)} hitSlop={8} testID={`roleta-down-${c.user_id}`}><ChevronDown size={20} color={i === n - 1 ? C.divider : C.onSurface} /></Pressable></View>}
      </View>
      <Text style={[st.t, { color: c.recebeu_rodada ? C.success : col === "fora" ? C.error : C.warning, fontFamily: F.bodyBold }]} testID={`roleta-card-sit-${c.user_id}`}>{c.recebeu_rodada ? `✓ Recebeu ${c.ultimo_lead_em ? `às ${hora(c.ultimo_lead_em)}` : ""}` : col === "fora" ? c.motivo : "Falta receber"}</Text>
      <Text style={st.t}>Leads: {c.recebidos_turno} no turno · {c.recebidos_dia} no dia{c.ultimo_lead_em ? ` · último ${ha(c.ultimo_lead_em)}` : ""}</Text>
      <Text style={st.sub}>{c.origem}{c.turno ? ` · ${c.turno}` : ""}{c.escala ? ` · ${c.escala}` : ""}</Text>
      <Text style={st.sub} numberOfLines={1}>Produtos: {c.produtos}</Text>
      <Text style={st.sub}>{c.notificacoes ? "Notificações ligadas" : "Notificações desligadas"} · {c.participando ? "Participando (confirmado)" : "Não confirmado"}{c.leads_abertos ? ` · ${c.leads_abertos} sem atendimento` : ""}</Text>
      <View style={[s.row, { flexWrap: "wrap" }]}>
        {col === "fora" ? <Btn small variant="outline" label="Incluir no turno" onPress={() => onAcao(c, "incluir")} testID={`roleta-incluir-${c.user_id}`} />
          : <Btn small variant="ghost" label="Retirar do turno" onPress={() => onAcao(c, "retirar")} testID={`roleta-retirar-${c.user_id}`} />}
        {c.plantao?.estado === "presente" && <Btn small variant="ghost" label="Sair do plantão" onPress={() => onAcao(c, "sair_plantao")} testID={`roleta-sair-plantao-${c.user_id}`} />}
        {c.plantao?.estado === "saiu" && <Btn small variant="ghost" label="Voltar ao plantão" onPress={() => onAcao(c, "voltar_plantao")} testID={`roleta-voltar-plantao-${c.user_id}`} />}
        {col === "recebeu" && <Btn small variant="ghost" label="Devolver a vez" onPress={() => onAcao(c, "devolver")} testID={`roleta-devolver-${c.user_id}`} />}
        <Btn small variant="ghost" label="Ver leads" onPress={() => onLeads(c, "ver")} testID={`roleta-ver-leads-${c.user_id}`} />
        <Btn small variant="ghost" label="Atribuir lead direto" onPress={() => onLeads(c, "atribuir")} testID={`roleta-atribuir-direto-${c.user_id}`} />
      </View>
    </View>
  );
}

function LeadsSheet({ c, modo, onClose, onDone }: any) {
  const [leads, setLeads] = useState<any[] | null>(null);
  useEffect(() => { if (c) api.get("/leads", { corretor_id: modo === "ver" ? c.user_id : "sem" }).then((r: any[]) => setLeads((modo === "atribuir" ? r.filter((l) => !l.oferta) : r).slice(0, 50))).catch((e) => toast.error(errMsg(e))); }, [c, modo]);
  const atribuir = async (lid: string) => { try { await api.post("/leads/atribuir", { lead_ids: [lid], corretor_id: c.user_id, confirmar_excecao: true, motivo: "Atribuído direto pelo painel da roleta" }); toast.success(`Lead atribuído a ${c.nome}`); onDone(); onClose(); } catch (e) { toast.error(errMsg(e)); } };
  return (
    <Sheet visible={!!c} onClose={onClose} title={modo === "ver" ? `Leads de ${c?.nome}` : `Atribuir lead direto a ${c?.nome}`} testID={`roleta-leads-dialog-${modo}`}>
      {leads?.map((l) => <View key={l.id} style={[s.row, { alignItems: "center", borderBottomWidth: 1, borderBottomColor: C.divider, paddingVertical: 6 }]} testID={`roleta-lead-${l.id}`}>
        <Text style={[st.t, s.flex]}><Text style={st.b}>{l.nome}</Text> · {l.produto?.nome} · {l.status}</Text>
        {modo === "atribuir" && <Btn small label="Atribuir" onPress={() => atribuir(l.id)} testID={`roleta-atribuir-${l.id}`} />}</View>)}
      {leads && !leads.length && <P muted>{modo === "ver" ? "Nenhum lead." : "Nenhum lead aguardando distribuição."}</P>}
    </Sheet>
  );
}

export function RoletaOrdem({ id, onChange }: { id: string; onChange?: () => void }) {
  const { user } = useAuth();
  const [k, setK] = useState<any>(null);
  const [view, setView] = useState("fila");
  const [dlg, setDlg] = useState<any>(null);
  const [motivo, setMotivo] = useState<{ c: any } | null>(null);
  const [txt, setTxt] = useState("");
  const [alt, setAlt] = useState(160);
  const ver = useRef<{ n: number; hash: string | null }>({ n: -1, hash: null });
  const cb = useRef(onChange);
  cb.current = onChange;
  const load = useCallback(() => api.get(`/roletas/${id}/kanban`).then((d: any) => { setK(d); ver.current.n = d.versao?.n ?? 0; cb.current?.(); }).catch((e) => toast.error(errMsg(e))), [id]);
  useEffect(() => { load(); api.get("/me/prefs/roleta").then((r: any) => r?.view && setView(r.view)).catch(() => {}); }, [load]);
  useEffect(() => {
    const t = setInterval(async () => {
      try {
        const d: any = await api.get(`/roletas/${id}/kanban/versao`);
        if (ver.current.hash && d.hash !== ver.current.hash) {
          if (d.versao?.n > ver.current.n && d.versao.por_id !== user?.id) toast.info(`A ordem foi alterada por ${d.versao.por}`);
          load();
        }
        ver.current.hash = d.hash;
      } catch { /* sem rede */ }
    }, 5000);
    return () => clearInterval(t);
  }, [id, load, user?.id]);
  if (!k) return null;
  const aleat = k.forma === "aleatoria";
  const fila = [...k.colunas.proximo, ...k.colunas.fila];
  const salvarView = (v: string) => { setView(v); api.put("/me/prefs/roleta", { view: v }).catch((e) => toast.error(errMsg(e))); };
  const ordem = async (ids: string[]) => { try { await api.post(`/roletas/${id}/ordem`, { ordem: ids }); toast.success("Ordem de atendimento atualizada"); } catch (e) { toast.error(errMsg(e)); } load(); };
  const mover = (uid: string, d: number) => { const ids = fila.map((c: any) => c.user_id); const i = ids.indexOf(uid); const j = i + d; if (j < 0 || j >= ids.length) return; [ids[i], ids[j]] = [ids[j], ids[i]]; ordem(ids); };
  const soltar = (de: number, para: number) => { const ids = fila.map((c: any) => c.user_id); const [u] = ids.splice(de, 1); ids.splice(para, 0, u); ordem(ids); };
  const enviar = async (c: any, a: string, m = "") => {
    try { await api.post(`/roletas/${id}/fila/acao`, { user_id: c.user_id, acao: a, motivo: m }); toast.success(a === "devolver" ? `Vez devolvida a ${c.nome}` : a === "retirar" ? `${c.nome} retirado(a) do turno` : `${c.nome} incluído(a) no turno`); } catch (e) { toast.error(errMsg(e)); }
    load();
  };
  // SDR/gerente marca que o corretor saiu do plantão (o mesmo que o "Sair do plantão" do corretor) ou desfaz
  const plantaoSaida = async (c: any, sair: boolean) => {
    if (!(await confirm(sair ? "Sair do plantão" : "Voltar ao plantão", sair ? `${c.nome} saiu do plantão? Ele sai da roleta e não recebe mais leads do plantão até voltar.` : `${c.nome} voltou ao plantão? Ele entra de novo no fim da roleta.`))) return;
    try { await api.post(`/plantao/corretor/${c.user_id}/${sair ? "sair" : "voltar"}`, sair ? { motivo: "" } : {}); toast.success(sair ? `${c.nome} saiu do plantão e da roleta` : `${c.nome} voltou ao plantão`); DeviceEventEmitter.emit("presenca-changed"); } catch (e) { toast.error(errMsg(e)); }
    load();
  };
  const acao = async (c: any, a: string) => {
    if (a === "sair_plantao" || a === "voltar_plantao") return plantaoSaida(c, a === "sair_plantao");
    if (a === "retirar") { setTxt(""); setMotivo({ c }); return; }
    if (a === "devolver" && !(await confirm("Devolver a vez", `Devolver a vez a ${c.nome}?`))) return;
    enviar(c, a);
  };
  const props = { aleat, onMove: mover, onAcao: acao, onLeads: (c: any, m: string) => setDlg({ c, m }) };
  const lista = (col: string, itens: any[], base = 0) => itens.map((c: any, i: number) => {
    const naFila = (col === "fila" || col === "proximo") && !aleat;
    const el = <Caixa key={c.user_id} c={c} col={col} i={base + i} n={fila.length} {...props} />;
    return naFila ? <View key={c.user_id} onLayout={(e) => i === 0 && setAlt(e.nativeEvent.layout.height + 8)}><Arrastavel idx={base + i} total={fila.length} altura={alt} onSoltar={soltar} ativo>{el}</Arrastavel></View> : el;
  });
  return (
    <Card testID="roleta-ordem">
      <H>Ordem de atendimento</H>
      <P muted>rodada {k.rodada}{k.turno ? ` · turno ${k.turno.inicio}–${k.turno.fim}` : ""}</P>
      <View style={s.row}><Chip label="Fila de atendimento" active={view === "fila"} onPress={() => salvarView("fila")} testID="roleta-view-fila" /><Chip label="Caixinhas" active={view === "caixinhas"} onPress={() => salvarView("caixinhas")} testID="roleta-view-caixinhas" /></View>
      {aleat && <View style={[s.row, { alignItems: "center" }]} testID="roleta-aviso-aleatoria"><Shuffle size={16} color={C.brandPrimary} /><Text style={st.t}>Roleta aleatória – sorteio entre os que ainda não receberam</Text></View>}
      {!k.em_turno && <P muted>Fora do horário de plantão — sem participantes agora.</P>}
      {view === "caixinhas" ? (
        <View style={{ gap: 10 }} testID="roleta-kanban">
          {COLS.filter(([c]) => !(aleat && c === "proximo")).map(([col, tit]) => (
            <View key={col} style={st.col} testID={`roleta-col-${col}`}>
              <Text style={st.colT}>{tit} ({k.colunas[col].length})</Text>
              {lista(col, k.colunas[col], col === "fila" ? k.colunas.proximo.length : 0)}
            </View>
          ))}
        </View>
      ) : (
        <View style={{ gap: 6 }} testID="roleta-lista">
          {fila.map((c: any, i: number) => {
            const row = (
              <View style={[st.row, i === 0 && !aleat && st.prox]} testID={`roleta-fila-${c.user_id}`}>
                {!aleat && <Text style={[st.b, { width: 30 }]}>{i + 1}º</Text>}
                <Text style={[st.t, s.flex]}>{c.nome} <Text style={st.sub}>· {c.recebidos_turno} no turno</Text></Text>
                {!aleat && <><Pressable disabled={i === 0} onPress={() => mover(c.user_id, -1)} hitSlop={8} testID={`roleta-fila-up-${c.user_id}`}><ChevronUp size={20} color={i === 0 ? C.divider : C.onSurface} /></Pressable>
                  <Pressable disabled={i === fila.length - 1} onPress={() => mover(c.user_id, 1)} hitSlop={8} testID={`roleta-fila-down-${c.user_id}`}><ChevronDown size={20} color={i === fila.length - 1 ? C.divider : C.onSurface} /></Pressable></>}
                {c.plantao?.estado === "presente" && <Btn small variant="ghost" label="Sair do plantão" onPress={() => acao(c, "sair_plantao")} testID={`roleta-fila-sair-plantao-${c.user_id}`} />}
                <Btn small variant="ghost" label="Retirar" onPress={() => acao(c, "retirar")} testID={`roleta-fila-retirar-${c.user_id}`} />
              </View>
            );
            return aleat ? <View key={c.user_id}>{row}</View> : <Arrastavel key={c.user_id} idx={i} total={fila.length} altura={52} onSoltar={soltar} ativo>{row}</Arrastavel>;
          })}
          {!fila.length && <P muted>Ninguém na fila nesta rodada.</P>}
          {k.colunas.recebeu.map((c: any) => <View key={c.user_id} style={st.row}><Text style={[st.t, s.flex]}>{c.nome} <Text style={st.sub}>✓ {hora(c.ultimo_lead_em)}</Text></Text><Btn small variant="ghost" label="Devolver a vez" onPress={() => acao(c, "devolver")} testID={`roleta-lista-devolver-${c.user_id}`} /></View>)}
          {k.colunas.fora.map((c: any) => <View key={c.user_id} style={st.row}><Text style={[st.t, s.flex]}>{c.nome} <Text style={st.sub}>{c.motivo}</Text></Text>{c.plantao?.estado === "saiu" && <Btn small variant="ghost" label="Voltar ao plantão" onPress={() => acao(c, "voltar_plantao")} testID={`roleta-lista-voltar-plantao-${c.user_id}`} />}<Btn small variant="outline" label="Incluir" onPress={() => acao(c, "incluir")} testID={`roleta-lista-incluir-${c.user_id}`} /></View>)}
        </View>
      )}
      <P muted>Segure e arraste para mudar a ordem (ou use ▲▼). Vale na hora e até o fim da rodada{k.tipo === "plantao" ? "; na rodada seguinte volta à ordem da escala" : k.manter_ordem ? "; esta roleta mantém a ordem nas próximas rodadas" : "; na rodada seguinte volta à ordem padrão"}.</P>
      {dlg && <LeadsSheet c={dlg.c} modo={dlg.m} onClose={() => setDlg(null)} onDone={load} />}
      <Sheet visible={!!motivo} onClose={() => setMotivo(null)} title={`Retirar ${motivo?.c?.nome || ""} do turno`} testID="roleta-retirar-sheet">
        <Input label="Motivo (opcional)" value={txt} onChange={setTxt} testID="roleta-retirar-motivo" />
        <Btn label="Retirar do turno" onPress={() => { const c = motivo!.c; setMotivo(null); enviar(c, "retirar", txt); }} testID="roleta-retirar-confirmar" />
      </Sheet>
    </Card>
  );
}

export function MinhaPosicao() {
  const [d, setD] = useState<any[]>([]);
  useEffect(() => { const l = () => api.get("/roletas-minha-posicao").then(setD).catch(() => {}); l(); const t = setInterval(l, 60000); return () => clearInterval(t); }, []);
  if (!d.length) return null;
  return (
    <Card testID="minha-posicao-roleta" style={{ borderColor: "#6EE7B7", backgroundColor: "#ECFDF5" }}>
      {d.map((x) => <Text key={x.roleta} style={st.t}>Roleta <Text style={st.b}>{x.roleta}</Text>: {x.fora ? `você está fora da roleta (${x.fora})` : x.recebeu_rodada ? "você já recebeu nesta rodada" : x.aleatoria ? "você está participando (sorteio)" : x.posicao ? <Text>você é o <Text style={st.b}>{x.posicao}º</Text> da fila</Text> : "você ainda não será contemplado(a)"}</Text>)}
    </Card>
  );
}

const st = StyleSheet.create({
  card: { gap: 3, borderWidth: 1, borderColor: C.divider, borderRadius: 12, padding: 10, backgroundColor: C.surface },
  prox: { borderWidth: 2, borderColor: "#10B981", backgroundColor: "#ECFDF5" },
  col: { gap: 6, backgroundColor: "#F3F4F1", borderRadius: 12, padding: 8 },
  colT: { fontFamily: F.bodyBold, fontSize: 12, color: C.muted, textTransform: "uppercase" },
  row: { flexDirection: "row", alignItems: "center", gap: 6, borderWidth: 1, borderColor: C.divider, borderRadius: 10, paddingHorizontal: 8, minHeight: 46, backgroundColor: C.surface },
  foto: { width: 36, height: 36, borderRadius: 18 },
  fotoFb: { backgroundColor: C.divider, alignItems: "center", justifyContent: "center" },
  b: { fontFamily: F.bodyBold, fontSize: 14, color: C.onSurface },
  t: { fontFamily: F.body, fontSize: 13, color: C.onSurface },
  sub: { fontFamily: F.body, fontSize: 11.5, color: C.muted },
});

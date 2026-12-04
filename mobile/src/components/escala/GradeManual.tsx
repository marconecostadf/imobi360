import { useEffect, useMemo, useState } from "react";
import { bateData, descIndisp } from "@/src/indisp";
import { Alert, Pressable, ScrollView, StyleSheet, Text, TextInput, View } from "react-native";
import { api, errMsg } from "@/src/api";
import { br, DIAS, range } from "@/src/escala";
import { C, F } from "@/src/theme";
import { Banner, Btn, Card, Chip, Input, P, Toggle, confirm, s } from "@/src/ui";
import { toast } from "@/src/toast";
import { useMotivo } from "@/src/components/escala/Vagas";
import { erroEscala } from "@/src/components/escala/ErroEscala";

// Espelha frontend/src/components/escala/GradeManual.jsx. No celular: toque no corretor e depois na célula
// (ou no nome dentro da célula para mover); "Selecionar várias" para marcar sem plantão / colocar em várias.
const k = (d: string, l: string, p: string) => `${d}|${l}|${p}`;
const wd = (d: string) => new Date(`${d}T12:00:00`).getDay();
const semDe = (esc: any, d: string, l: string, p: string) => (esc.sem_plantao || []).find((x: any) => x.data === d && x.local_id === l && (!x.periodo_id || x.periodo_id === p));

export function GradeManual({ esc, locais, cors, fora = [], setEsc, hl, onPreencher }: any) {
  const mot = useMotivo();
  const dias = range(esc.inicio, esc.fim);
  const ls = locais.filter((l: any) => esc.local_ids.includes(l.id));
  const cel = useMemo(() => { const m: Record<string, any[]> = {}; (esc.plantoes || []).forEach((p: any) => { (m[k(p.data, p.local_id, p.periodo_id)] ||= []).push(p); }); Object.values(m).forEach((ps) => ps.sort((a, b) => a.vaga - b.vaga)); return m; }, [esc.plantoes]);
  const [cor, setCor] = useState("");
  const [mov, setMov] = useState<any>(null);
  const [multi, setMulti] = useState(false);
  const [sel, setSel] = useState<string[]>([]);
  const [motivo, setMotivo] = useState("");
  const celulas = (keys: string[]) => keys.map((x) => { const [data, local_id, periodo_id] = x.split("|"); return { data, local_id, periodo_id }; });
  const [rs, setRs] = useState<any[]>([]);
  useEffect(() => { api.get("/escala/restricoes").then((r: any[]) => setRs(r.filter((x) => x.status === "aprovada"))).catch(() => {}); }, []);
  const doCor = (uid: string) => rs.filter((r) => r.corretor_id === uid && dias.some((d) => bateData(r, d)));
  const colocar = async (uid: string, cs: any[], de?: string, confirmar = false, motivo = ""): Promise<void> => {
    try {
      const d = await api.post(`/escalas/${esc.id}/colocar`, { corretor_id: uid, celulas: cs, de_plantao_id: de || null, confirmar, motivo }); setEsc(d.escala);
      for (const r of d.resultados.filter((x: any) => x.code !== "indisponivel" && x.plantao_id && x.alertas?.length)) {  // quebra de regra manual: motivo obrigatório (ou desfaz)
        const m = await mot.pedir(`Regra quebrada em ${br(r.data)}: ${r.alertas.join(" · ")}`);
        if (m) await api.post(`/plantoes/${r.plantao_id}/quebra`, { regra: r.alertas.join("; "), motivo: m }).catch((e) => erroEscala(e));
        else { setEsc(await api.post(`/plantoes/${r.plantao_id}/retirar`, {})); toast.info("Alteração desfeita (sem motivo)"); }
      }
      const ind = d.resultados.filter((r: any) => r.code === "indisponivel");
      if (ind.length) { const m = await mot.pedir(`${ind.map((r: any) => r.erro).join("\n")}\n\nConfirmar como exceção (fica no histórico)?`); if (m) return colocar(uid, ind.map((r: any) => ({ data: r.data, local_id: r.local_id, periodo_id: r.periodo_id })), de, true, m); }
      const a = d.resultados.filter((r: any) => r.code !== "indisponivel").flatMap((r: any) => (r.erro ? [`${br(r.data)}: ${r.erro}`] : (r.alertas || []).map((m: string) => `${br(r.data)}: ${m}`)));
      if (a.length) toast.info(a.slice(0, 3).join(" · "));
    } catch (e) { erroEscala(e); }
  };
  const tocarCel = (key: string, c: any) => {
    if (multi) return setSel((x) => (x.includes(key) ? x.filter((y) => y !== key) : [...x, key]));
    if (mov) { colocar(mov.corretor_id, [c], mov.id); setMov(null); return; }
    if (cor) colocar(cor, [c]); else toast.info("Escolha um corretor acima (ou ative \"Selecionar várias\")");
  };
  const tocarChip = (p: any) => {
    if (multi) return;
    Alert.alert(p.corretor_nome, "O que deseja fazer?", [
      { text: "Cancelar", style: "cancel" },
      { text: "Retirar", style: "destructive", onPress: async () => { try { setEsc(await api.post(`/plantoes/${p.id}/retirar`, {})); } catch (e) { erroEscala(e); } } },
      { text: "Mover", onPress: () => setMov(p) },
    ]);
  };
  const semPlantao = async (remover = false): Promise<void> => {
    if (!motivo.trim()) { toast.error("Informe o motivo"); return; }
    try { setEsc(await api.post(`/escalas/${esc.id}/sem-plantao`, { celulas: celulas(sel), motivo, remover })); setSel([]); toast.success("Marcado sem plantão"); }
    catch (e: any) { if (e?.detail?.code === "confirmar_sem_plantao") { if (await confirm("Sem plantão", e.detail.message)) return semPlantao(true); } else erroEscala(e); }
  };
  const desmarcar = async () => { try { setEsc(await api.post(`/escalas/${esc.id}/sem-plantao/desmarcar`, { celulas: celulas(sel) })); setSel([]); } catch (e) { erroEscala(e); } };
  const [auto, setAuto] = useState<string[] | null>(null);
  const montarAuto = async () => {
    try {
      const d = await api.post(`/escalas/${esc.id}/completar`, { celulas: celulas(sel), corretores: auto });
      setEsc(d.escala); setAuto(null); setSel([]);
      toast.success(d.preenchidas ? `${d.preenchidas} vaga(s) montada(s) automaticamente` : "Nenhuma vaga em aberto nos dias/turnos marcados");
    } catch (e) { erroEscala(e); }
  };
  const completar = async () => { try { const d = await api.post(`/escalas/${esc.id}/completar`, {}); setEsc(d.escala); toast.success(`${d.preenchidas} vaga(s) completada(s)`); } catch (e) { erroEscala(e); } };
  return (
    <Card testID="grade-manual">
      <P muted>Toque no corretor e depois na célula. Toque num nome dentro da célula para mover ou retirar. ⊘ = tem indisponibilidade no período (segure para ver).</P>
      <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: 6 }} testID="gm-corretores">
        {cors.map((c: any) => <Chip key={c.id} onLongPress={() => { if (doCor(c.id).length) Alert.alert(`Indisponibilidades de ${c.name}`, doCor(c.id).map((r) => `${descIndisp(r)}${r.motivo ? ` – ${r.motivo}` : ""}`).join("\n")); }} label={`${doCor(c.id).length ? "⊘ " : ""}${c.name} (${(esc.plantoes || []).filter((p: any) => p.corretor_id === c.id).length})`} active={cor === c.id} onPress={() => { setCor(cor === c.id ? "" : c.id); setMov(null); }} testID={`gm-cor-${c.id}`} />)}
        {fora.map((c: any) => <Pressable key={c.id} onPress={() => Alert.alert(`${c.name} – fora da escala`, c.motivo_fora)} style={{ borderWidth: 1, borderStyle: "dashed", borderColor: C.border, borderRadius: 999, paddingHorizontal: 10, paddingVertical: 6, opacity: 0.55 }} testID={`gm-fora-${c.id}`}><Text style={[s.muted, { fontSize: 12 }]}>{c.name} (fora)</Text></Pressable>)}
      </ScrollView>
      {fora.length > 0 && <P muted testID="gm-fora-dica">Em cinza: fora da força de trabalho – toque para ver o motivo.</P>}
      {mov && <Banner testID="gm-movendo"><P>Toque na célula de destino de <Text style={s.bold}>{mov.corretor_nome}</Text>.</P><Btn small variant="ghost" label="Cancelar" onPress={() => setMov(null)} testID="gm-mover-cancelar" /></Banner>}
      <Toggle label="Selecionar várias células" value={multi} onChange={(v: boolean) => { setMulti(v); setSel([]); }} testID="gm-multi" />
      {multi && <View style={{ gap: 6 }} testID="gm-barra">
        <P testID="gm-sel-qtd">{sel.length} célula(s) selecionada(s)</P>
        <Btn small variant="outline" label={`Colocar ${cors.find((c: any) => c.id === cor)?.name || "corretor escolhido"}`} disabled={!sel.length || !cor} onPress={() => { colocar(cor, celulas(sel)); setSel([]); }} testID="gm-colocar-sel" />
        <Btn small variant="outline" label="Montar automático nos marcados" disabled={!sel.length} onPress={() => setAuto(auto ? null : cors.map((c: any) => c.id))} testID="gm-montar-auto" />
        {auto && <View style={{ gap: 6 }} testID="gm-auto">
          <P muted>Escolha os corretores. As vagas em aberto dos {sel.length} dia(s)/turno(s) marcados serão distribuídas entre eles.</P>
          <View style={[s.row, { flexWrap: "wrap" }]}>
            {cors.map((c: any) => <Chip key={c.id} label={c.name} active={auto.includes(c.id)} onPress={() => setAuto((x) => (x || []).includes(c.id) ? (x || []).filter((y) => y !== c.id) : [...(x || []), c.id])} testID={`gm-auto-cor-${c.id}`} />)}
          </View>
          <Btn small label={`Montar com ${auto.length} corretor(es)`} disabled={!auto.length} onPress={montarAuto} testID="gm-auto-ok" />
        </View>}
        <Input label="Motivo do sem plantão (ex.: Feriado – Natal)" value={motivo} onChange={setMotivo} testID="gm-motivo" />
        <View style={s.row}>
          <Btn style={s.flex} small variant="outline" label="Marcar sem plantão" disabled={!sel.length} onPress={() => semPlantao()} testID="gm-sem-plantao" />
          <Btn style={s.flex} small variant="outline" label="Desmarcar" disabled={!sel.length} onPress={desmarcar} testID="gm-desmarcar-sem" />
        </View>
      </View>}
      <Btn small label="Completar vagas em aberto" onPress={completar} testID="gm-completar" />
      <ScrollView horizontal>
        <View>
          <View style={st.row}><View style={[st.cab, st.first]}><Text style={st.ct}>Turno</Text></View>
            {dias.map((d) => <Pressable key={d} onPress={() => multi && setSel((x) => [...new Set([...x, ...ls.flatMap((l: any) => l.periodos.filter((p: any) => !semDe(esc, d, l.id, p.id) && !(esc.exclusoes || []).some((c: any) => c.data === d && c.local_id === l.id && c.periodo_id === p.id) && ((cel[k(d, l.id, p.id)] || []).length || (l.dias || []).includes(wd(d)))).map((p: any) => k(d, l.id, p.id)))])])} style={st.cab} testID={`gm-dia-${d}`}><Text style={st.ct}>{DIAS[wd(d)]} {br(d).slice(0, 5)}</Text></Pressable>)}</View>
          {ls.map((l: any) => (
            <View key={l.id}>
              <Text style={st.local}>{l.nome}</Text>
              {l.periodos.map((p: any) => (
                <View key={p.id} style={st.row}>
                  <Pressable onPress={() => multi && setSel((x) => [...new Set([...x, ...dias.filter((d) => !semDe(esc, d, l.id, p.id) && !(esc.exclusoes || []).some((c: any) => c.data === d && c.local_id === l.id && c.periodo_id === p.id) && ((cel[k(d, l.id, p.id)] || []).length || (l.dias || []).includes(wd(d)))).map((d) => k(d, l.id, p.id))])])} style={[st.cel, st.first]} testID={`gm-turno-${l.id}-${p.id}`}><Text style={st.ct}>{p.nome}</Text><Text style={st.sub}>{p.inicio}–{p.fim}</Text></Pressable>
                  {dias.map((d) => {
                    const key = k(d, l.id, p.id), ps = cel[key] || [], sem = semDe(esc, d, l.id, p.id);
                    const xc = (esc.exclusoes || []).find((c: any) => c.data === d && c.local_id === l.id && c.periodo_id === p.id);
                    if (xc) return <Pressable key={d} onPress={() => Alert.alert("Sem plantão", `${xc.motivo} – só o Gerente/Administrador pode desbloquear, removendo a exclusão no cadastro do local.`)} style={[st.cel, { backgroundColor: "#E5E7EB", justifyContent: "center" }]} testID={`gm-x-${key}`}><Text numberOfLines={1} style={[st.sub, { color: "#6B7280", textAlign: "center" }]}>-x-x-x-x-x-x-x-</Text></Pressable>;
                    if (!ps.length && !sem && !(l.dias || []).includes(wd(d))) return <View key={d} style={[st.cel, { backgroundColor: "#F1F5F9" }]}><Text style={st.sub}>—</Text></View>;
                    const nec = ps[0]?.necessario, n = ps.filter((x) => x.corretor_id).length, falta = nec !== "TODOS" && nec != null && n < Number(nec);
                    const vz = ps.filter((x) => !x.corretor_id), confirmado = falta && vz.length > 0 && vz.every((x) => x.vago_confirmado), aberta = falta && !confirmado && vz.length > 0;
                    const qb = ps.flatMap((x) => (x.quebras || []).map((q: any) => `${x.corretor_nome || ""}: ${q.regra} — motivo: ${q.motivo}`));
                    return (
                      <Pressable key={d} onPress={() => !sem || multi ? tocarCel(key, { data: d, local_id: l.id, periodo_id: p.id }) : null} testID={`gm-cel-${key}`}
                        style={[st.cel, { backgroundColor: sem ? "#E7E5E4" : confirmado ? "#F5F5F4" : aberta ? "#FEE2E2" : !falta ? (nec !== "TODOS" && nec != null && n > Number(nec) ? "#F0F9FF" : "#ECFDF5") : n === 0 ? "#FEF2F2" : "#FFFBEB" }, sel.includes(key) && { borderColor: C.brandPrimary, borderWidth: 2 }, hl === key && { borderColor: "#F59E0B", borderWidth: 2 }]}>
                        {sem ? <Text style={[st.sub, { color: "#44403C" }]} testID={`gm-sem-${key}`}>Sem plantão{sem.motivo ? ` – ${sem.motivo}` : ""}</Text> : <>
                          {ps.filter((x) => x.corretor_id).map((x, i) => (
                            <Pressable key={x.id} onPress={() => tocarChip(x)} testID={`gm-chip-${x.id}`}
                              style={[st.chip, { backgroundColor: nec !== "TODOS" && nec != null && i >= Number(nec) ? "#0284C7" : "#D1FAE5" }, mov?.id === x.id && { opacity: 0.4 }]}>
                              <Text numberOfLines={1} style={[st.chipT, { color: nec !== "TODOS" && nec != null && i >= Number(nec) ? "#fff" : "#064E3B" }]}>{x.corretor_nome}</Text>
                            </Pressable>))}
                          <Text style={[st.sub, falta && { color: "#B91C1C", fontFamily: F.bodyBold }]} testID={`gm-qtd-${key}`}>{nec === "TODOS" ? "TODOS" : `${n}/${nec ?? 0}`}</Text>
                          {qb.length > 0 && <Pressable onPress={() => Alert.alert("Regras quebradas", qb.join("\n"))} testID={`gm-quebra-${key}`}><Text style={[st.sub, { color: "#C2410C", fontFamily: F.bodyBold }]}>⚠ {qb.length} regra(s) quebrada(s)</Text></Pressable>}
                          {aberta && <Pressable onPress={() => onPreencher?.(vz[0].id)} testID={`gm-preencher-${key}`}><Text style={[st.sub, { color: "#B91C1C", fontFamily: F.bodyBold }]}>--X-- · + Preencher vaga</Text></Pressable>}
                          {confirmado && <Text style={st.sub} testID={`gm-vago-confirmado-${key}`}>--X--</Text>}
                        </>}
                      </Pressable>
                    );
                  })}
                </View>
              ))}
            </View>
          ))}
        </View>
      </ScrollView>
      <P muted>Verde: completo · Amarelo: incompleto · Vermelho: vazio/vaga aberta · Azul: acima da quantidade · Cinza: sem plantão.</P>
      {mot.node}
    </Card>
  );
}

export function ValidacaoPainel({ v, onIr, onAcao }: any) {
  if (!v) return null;
  const tone = v.erros.length ? "error" : v.alertas.length ? "warning" : "success";
  return (
    <Banner tone={tone} testID="validar-painel">
      <Text style={[s.p, s.bold]} testID="validar-resumo">{v.erros.length ? `${v.erros.length} erro(s) — corrija antes de publicar` : (v.alertas.length ? "Sem erros — pode publicar (com confirmação dos alertas)" : "Escala validada sem inconsistências")}{v.alertas.length ? ` · ${v.alertas.length} alerta(s)` : ""}</Text>
      {[...v.erros, ...v.alertas.filter((x: any) => !x.quebrada), ...v.alertas.filter((x: any) => x.quebrada)].slice(0, 60).map((x: any, i: number) => (
        <View key={i} style={{ gap: 2 }}>
          <Pressable onPress={() => onIr(x)} testID={`validar-item-${i}`}><Text style={[s.p, { fontSize: 12, color: x.nivel === "erro" ? "#991B1B" : x.quebrada ? "#9A3412" : "#92400E" }]}><Text style={s.bold}>{x.nivel === "erro" ? "ERRO" : x.quebrada ? "REGRA QUEBRADA" : "ALERTA"}</Text> · {x.celula ? `${x.celula} · ` : ""}{x.corretor ? `${x.corretor} · ` : ""}{x.motivo}</Text></Pressable>
          {onAcao && x.acao?.tipo === "inverter" && <Btn small variant="outline" label="Inverter manhã/tarde" onPress={() => onAcao(x)} testID={`validar-inverter-${i}`} />}
          {onAcao && x.tipo === "vaga_aberta" && x.plantao_id && <Btn small label="Preencher" onPress={() => onAcao(x)} testID={`validar-preencher-${i}`} />}
        </View>
      ))}
    </Banner>
  );
}

const st = StyleSheet.create({
  row: { flexDirection: "row" },
  cab: { width: 112, padding: 6, backgroundColor: "#ECFDF5", borderWidth: StyleSheet.hairlineWidth, borderColor: C.border },
  first: { width: 92 },
  ct: { fontFamily: F.bodyBold, fontSize: 11, color: C.onSurface },
  sub: { fontFamily: F.body, fontSize: 10, color: C.muted },
  local: { fontFamily: F.bodyBold, fontSize: 11, color: "#FFFBEB", backgroundColor: "#022C22", paddingHorizontal: 8, paddingVertical: 4 },
  cel: { width: 112, minHeight: 56, padding: 4, gap: 2, borderWidth: StyleSheet.hairlineWidth, borderColor: C.border },
  chip: { borderRadius: 6, paddingHorizontal: 5, paddingVertical: 2 },
  chipT: { fontFamily: F.bodyBold, fontSize: 10 },
  num: { borderWidth: 1, borderColor: C.border, borderRadius: 10, paddingHorizontal: 10, height: 40, fontFamily: F.body, color: C.onSurface },
});

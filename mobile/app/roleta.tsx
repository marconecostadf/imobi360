import { LigarEscala, StatusEscala } from "@/src/components/LigarEscala";
import { useEffect, useState } from "react";
import { Pressable, StyleSheet, Text, View } from "react-native";
import { ArrowDown, ArrowUp, Plus, UserCheck, UserMinus, X } from "lucide-react-native";
import { api, errMsg } from "@/src/api";
import { fmtDateTime } from "@/src/format";
import { useProdutos } from "@/src/leads";
import { C, F } from "@/src/theme";
import { Btn, Card, Chip, Empty, H, Input, Label, P, Screen, Select, TimeInput, Toggle, confirm, s } from "@/src/ui";
import { toast } from "@/src/toast";
import { useAuth } from "@/src/auth";
import { PainelPlantao } from "@/src/components/RoletaPlantao";
import { RoletaOrdem } from "@/src/components/RoletaOrdem";

const DIAS = ["Dom", "Seg", "Ter", "Qua", "Qui", "Sex", "Sáb"];
const NOVA = { forma: "sequencial", tipo: "normal", locais: [], confirmacao_reenvio_min: 30, nome: "", produto_id: "", membros: [], qtd_padrao: 1, prazo_aceite_min: 15, repassar_expirado: true, dias: [1, 2, 3, 4, 5, 6], hora_ini: "08:00", hora_fim: "20:00", h24: false, status: "ativa", fora_horario: "fila", perde_vez: true };

// Montagem: no celular, toque em "Adicionar à roleta" e use as setas para ordenar o rodízio (equivale ao arrastar do web).
function Editor({ inicial, onSaved }: { inicial: any; onSaved: (id: string) => void }) {
  const produtos = useProdutos();
  const [r, setR] = useState<any>(inicial);
  const [cors, setCors] = useState<any[]>([]);
  const [outro, setOutro] = useState(![1, 2].includes(inicial.qtd_padrao));
  const [locais, setLocais] = useState<any[]>([]);
  const plantao = r.tipo === "plantao";
  useEffect(() => { setR(inicial); setOutro(![1, 2].includes(inicial.qtd_padrao)); }, [inicial]);
  useEffect(() => { if (plantao) api.get("/leads/plantao-hoje").then((x: any) => setLocais(x.locais || [])).catch(() => {}); }, [plantao]);
  useEffect(() => { if (!plantao && r.produto_id) api.get("/roletas-corretores", { produto_id: r.produto_id }).then(setCors).catch(() => {}); }, [r.produto_id]);
  const sv = (k: string) => (v: any) => setR((x: any) => ({ ...x, [k]: v }));
  const ids = r.membros.map((m: any) => m.user_id);
  const livres = cors.filter((c) => !ids.includes(c.id));
  const add = async (c: any) => {
    if (!c.atende && !(await confirm("Exceção de produto", `${c.name} não atende este produto. Incluir mesmo assim? A exceção ficará registrada com o seu nome.`))) return;
    setR((x: any) => ({ ...x, membros: [...x.membros, { user_id: c.id, nome: c.name, photo_id: c.photo_id, qtd: null, ausente: false, excecao: c.atende ? null : { nova: true } }] }));
  };
  const move = (i: number, d: number) => setR((x: any) => { const ms = [...x.membros]; const j = i + d; if (j < 0 || j >= ms.length) return x; [ms[i], ms[j]] = [ms[j], ms[i]]; return { ...x, membros: ms }; });
  const rem = (uid: string) => setR((x: any) => ({ ...x, membros: x.membros.filter((m: any) => m.user_id !== uid) }));
  const setM = (uid: string, patch: any) => setR((x: any) => ({ ...x, membros: x.membros.map((m: any) => (m.user_id === uid ? { ...m, ...patch } : m)) }));
  const [errEsc, setErrEsc] = useState<any>(null);
  const save = async (confEsc = false) => {
    const body = { ...r, confirmar_escala: confEsc === true, tipo: r.tipo || "normal", locais: r.locais || [], confirmacao_reenvio_min: Number(r.confirmacao_reenvio_min || 30), membros: (plantao ? [] : r.membros).map((m: any) => ({ user_id: m.user_id, qtd: m.qtd ? Number(m.qtd) : null, ausente: !!m.ausente, temporario: !!m.temporario })), qtd_padrao: Number(r.qtd_padrao), prazo_aceite_min: Number(r.prazo_aceite_min), confirmar_excecao: true };
    try {
      if (r.id) { const d = await api.put(`/roletas/${r.id}`, body); toast.success(d.pendente ? "Salvo — nova regra vale a partir da próxima volta" : "Roleta salva"); onSaved(r.id); }
      else { const d = await api.post("/roletas", body); toast.success("Roleta criada"); onSaved(d.id); }
      setErrEsc(null);
    } catch (e: any) {
      const d = e?.detail;
      if (d?.code === "escala_outro_produto") { if (await confirm("Escala de outro produto", d.message)) save(true); return; }
      if (d?.code === "escala_bloqueio") setErrEsc({ ok: false, mensagem: d.message });
      toast.error(errMsg(e));
    }
  };
  return (
    <View style={{ gap: 12 }} testID="roleta-editor">
      <Card>
        <Input label="Nome da roleta" value={r.nome} onChange={sv("nome")} testID="roleta-nome-input" />
        <Select label={plantao ? "Empreendimento (uma Roleta do Plantão por empreendimento)" : "Produto"} value={r.produto_id} onChange={sv("produto_id")} options={[...(plantao ? [] : [{ value: "todos", label: "Todos os produtos" }]), ...produtos.filter((p) => !plantao || p.id !== "imoveis").map((p) => ({ value: p.id, label: p.nome }))]} testID="roleta-produto-select" />
        <Toggle label={r.status === "ativa" ? "Ativa" : "Pausada"} value={r.status === "ativa"} onChange={(v) => sv("status")(v ? "ativa" : "pausada")} testID="roleta-status-switch" />
      </Card>
      {plantao ? (
        <Card testID="roleta-plantao-config">
          <P>Roleta do Plantão: os corretores entram e saem sozinhos conforme a escala de plantão publicada (dia e horário). Não é preciso anexar corretores. Com só um corretor no plantão não há roleta: o lead vai direto para ele.</P>
          <Label>Locais de plantão considerados (nenhum = todos)</Label>
          <View style={[s.row, { flexWrap: "wrap" }]}>{locais.filter((l) => !r.produto_id || l.empreendimento_id === r.produto_id).map((l) => <Chip key={l.id} label={l.nome} active={(r.locais || []).includes(l.id)} onPress={() => sv("locais")((r.locais || []).includes(l.id) ? r.locais.filter((x: string) => x !== l.id) : [...(r.locais || []), l.id])} testID={`roleta-local-${l.id}`} />)}</View>
          <Input label="Reenviar o pedido de confirmação após (min)" keyboardType="number-pad" value={String(r.confirmacao_reenvio_min ?? 30)} onChange={sv("confirmacao_reenvio_min")} testID="roleta-reenvio-input" />
        </Card>
      ) : !r.produto_id ? <Empty testID="roleta-bloqueada">Escolha o produto para liberar a montagem da roleta.</Empty> : <>
        <Card testID="roleta-area" style={{ borderColor: C.brandPrimary, borderStyle: "dashed", borderWidth: 2 }}>
          <H>Área da roleta (ordem do rodízio)</H>
          {r.membros.map((m: any, i: number) => {
            const dif = m.qtd && Number(m.qtd) !== Number(r.qtd_padrao);
            return (
              <View key={m.user_id} style={[st.m, m.ausente && { opacity: 0.5 }]} testID={`roleta-membro-${m.user_id}`}>
                <Pressable onPress={() => setM(m.user_id, { ausente: !m.ausente })} testID={`roleta-participa-${m.user_id}`} style={{ padding: 4 }}><Text style={{ fontSize: 18 }}>{m.ausente ? "☐" : "☑"}</Text></Pressable>
                <Text style={st.pos}>{i + 1}</Text>
                <View style={s.flex}><Text style={st.n} numberOfLines={1}>{m.nome}</Text>{!!m.temporario && <Text style={st.exc}>temporário, sai no fim do plantão</Text>}{m.ausente ? <Text style={st.exc} testID={`roleta-desmarcado-${m.user_id}`}>não participando · regras não verificadas</Text> : m.excecao && <Text style={st.exc}>exceção de produto</Text>}</View>
                <Text style={[st.badge, dif && st.badgeDif]} testID={`roleta-qtd-badge-${m.user_id}`}>x{m.qtd || r.qtd_padrao}</Text>
                <Input style={{ width: 64 }} placeholder="pad." keyboardType="number-pad" value={m.qtd ? String(m.qtd) : ""} onChange={(v) => setM(m.user_id, { qtd: v.replace(/\D/g, "") })} testID={`roleta-qtd-${m.user_id}`} />
                <View>
                  <Pressable onPress={() => move(i, -1)} style={st.arr} testID={`roleta-subir-${m.user_id}`}><ArrowUp size={16} color={C.onSurface} /></Pressable>
                  <Pressable onPress={() => move(i, 1)} style={st.arr} testID={`roleta-descer-${m.user_id}`}><ArrowDown size={16} color={C.onSurface} /></Pressable>
                </View>
                <Pressable disabled={!!m.temporario} onPress={() => rem(m.user_id)} style={[st.arr, !!m.temporario && { opacity: 0 }]} testID={`roleta-remover-${m.user_id}`}><X size={18} color={C.error} /></Pressable>
              </View>
            );
          })}
          {!r.membros.length && <P muted>Toque em “Adicionar à roleta” nos corretores abaixo.</P>}
        </Card>
        <Card testID="roleta-disponiveis">
          <H>Corretores disponíveis</H>
          {livres.map((c) => (
            <View key={c.id} style={[st.m, !c.atende && { opacity: 0.6 }]} testID={`roleta-disp-${c.id}`}>
              <View style={s.flex}><Text style={st.n}>{c.name}</Text><Text style={st.sub}>{!c.atende ? "não atende este produto" : c.produto?.modo === "focado" ? "Focado" : "Todos"}</Text></View>
              <Btn small variant="ghost" label="Adicionar à roleta" icon={<Plus size={14} color={C.brandPrimary} />} onPress={() => add(c)} testID={`roleta-add-${c.id}`} />
            </View>
          ))}
          {!livres.length && <P muted>Todos já estão na roleta.</P>}
        </Card>
      </>}
      <Card>
        <Label>Forma de distribuição *</Label>
        <View style={s.row}>{[["sequencial", "Sequencial"], ["aleatoria", "Aleatória"]].map(([k, l]) => <Chip key={k} label={l} active={(r.forma || "sequencial") === k} onPress={() => sv("forma")(k)} testID={`roleta-forma-${k}`} />)}</View>
        <P muted>{(r.forma || "sequencial") === "sequencial" ? "Segue a ordem da fila." : "Sorteia entre quem ainda não recebeu na rodada."} Ninguém recebe de novo antes de todos receberem.</P>
        <Label>Quantidade por vez (padrão)</Label>
        <View style={s.row}>
          {[1, 2].map((n) => <Chip key={n} label={`${n} a ${n}`} active={!outro && Number(r.qtd_padrao) === n} onPress={() => { setOutro(false); sv("qtd_padrao")(n); }} testID={`roleta-padrao-${n}`} />)}
          <Chip label="Outro" active={outro} onPress={() => setOutro(true)} testID="roleta-padrao-outro" />
          {outro && <Input style={{ width: 70 }} keyboardType="number-pad" value={String(r.qtd_padrao)} onChange={sv("qtd_padrao")} testID="roleta-padrao-input" />}
        </View>
        <Input label="Prazo para aceitar (min)" keyboardType="number-pad" value={String(r.prazo_aceite_min)} onChange={sv("prazo_aceite_min")} testID="roleta-prazo-input" />
        <Toggle label="Acabou o prazo: repassar ao próximo corretor da roleta" hint={r.repassar_expirado !== false ? "O gerente é avisado e o próximo corretor recebe o lead." : "O gerente é avisado e o lead fica em Aguardando distribuição."} value={r.repassar_expirado !== false} onChange={sv("repassar_expirado")} testID="roleta-repassar-expirado" />
        <Toggle label="Na recusa/expiração o corretor perde o restante da vez" value={!!r.perde_vez} onChange={sv("perde_vez")} testID="roleta-perde-vez" />
        {!plantao && (r.forma || "sequencial") === "sequencial" && <Toggle label="Manter a ordem alterada nas próximas rodadas" value={!!r.manter_ordem} onChange={sv("manter_ordem")} testID="roleta-manter-ordem" />}
        {!plantao && <><Label>Dias de funcionamento</Label>
        <View style={[s.row, { flexWrap: "wrap" }]}>{DIAS.map((d, i) => <Chip key={d} label={d} active={r.dias.includes(i)} onPress={() => sv("dias")(r.dias.includes(i) ? r.dias.filter((x: number) => x !== i) : [...r.dias, i])} testID={`roleta-dia-${i}`} />)}</View>
        <Toggle label="24 horas" hint="Os corretores recebem leads o dia todo, nos dias marcados." value={!!r.h24} onChange={sv("h24")} testID="roleta-h24" />
        <View style={[s.grid2, r.h24 && { opacity: 0.5 }]} pointerEvents={r.h24 ? "none" : "auto"}>
          <TimeInput style={s.half} label="Das" value={r.hora_ini} onChange={sv("hora_ini")} testID="roleta-hora-ini" />
          <TimeInput style={s.half} label="Até" value={r.hora_fim} onChange={sv("hora_fim")} testID="roleta-hora-fim" />
        </View>
        <Select label="Fora do horário" value={r.fora_horario} onChange={sv("fora_horario")} allowEmpty={false} options={[{ value: "fila", label: "Fica na fila até o próximo período" }, { value: "sdr", label: "Vai para o SDR distribuir" }]} testID="roleta-fora-horario" /></>}
      </Card>
      {!plantao && <LigarEscala r={r} setR={setR} erro={errEsc} />}
      <Btn label="Salvar roleta" onPress={() => save()} disabled={!r.nome || !r.produto_id} testID="roleta-salvar-btn" />
    </View>
  );
}

function Painel({ id, tick, onChange }: { id: string; tick: number; onChange: () => void }) {
  const [p, setP] = useState<any>(null);
  const load = () => api.get(`/roletas/${id}/painel`).then(setP).catch(() => {});
  useEffect(() => { load(); const t = setInterval(load, 30000); return () => clearInterval(t); }, [id, tick]); // eslint-disable-line
  if (!p) return null;
  const ausente = async (uid: string, v: boolean) => { try { await api.post(`/roletas/${id}/membros/${uid}/ausente`, { ausente: v }); load(); onChange(); } catch (e) { toast.error(errMsg(e)); } };
  return (
    <Card testID="roleta-painel">
      <View style={s.between}><H>Painel</H><Text style={[st.badge, p.em_funcionamento && { backgroundColor: "#D1FAE5", color: "#065F46" }]} testID="roleta-funcionando">{p.em_funcionamento ? "Em funcionamento" : "Fora do horário / pausada"}</Text></View>
      <P testID="roleta-proximo">{p.forma === "aleatoria" ? "Aleatória" : "Sequencial"} · rodada {p.rodada} · {p.forma === "aleatoria" ? `sorteio entre: ${(p.sorteio_entre || []).join(", ") || "-"}` : `próximo: ${p.proximo || "-"}`} · faltam: {(p.faltam || []).join(", ") || "ninguém"}</P>
      <P muted>Leads aguardando: <Text style={s.bold} testID="roleta-fila">{p.fila}</Text>{p.pendente ? " · nova regra pendente (próxima volta)" : ""}</P>
      {p.linhas.map((l: any) => (
        <View key={l.user_id} style={[st.lin, p.da_vez === l.user_id && st.daVez]} testID={`roleta-painel-${l.user_id}`}>
          <View style={s.between}><Text style={st.n}>{l.recebeu_rodada ? "✓ " : ""}{l.nome}{p.da_vez === l.user_id ? "  · da vez" : ""}{l.fora_notificacoes ? "  · Fora – notificações desligadas" : ""}{l.fora_plantao ? "  · Fora – não está de plantão" : ""}</Text><Text style={st.badge}>x{l.qtd}</Text></View>
          <Text style={st.sub}>Na rodada {l.na_volta} · Hoje {l.hoje} · Período {l.periodo} · Aceitos {l.aceitos} · Recusados {l.recusados} · Expirados {l.expirados} · Tempo médio {l.tempo_medio_aceite_min == null ? "-" : `${l.tempo_medio_aceite_min} min`}</Text>
          {l.ausente
            ? <Btn small variant="outline" label="Ausente · marcar presente" icon={<UserCheck size={14} color={C.success} />} onPress={() => ausente(l.user_id, false)} testID={`roleta-presente-${l.user_id}`} />
            : <Btn small variant="ghost" label="Marcar ausente" icon={<UserMinus size={14} color={C.onSurface} />} onPress={() => ausente(l.user_id, true)} testID={`roleta-ausente-${l.user_id}`} />}
        </View>
      ))}
      <Label>Histórico da roleta</Label>
      <View testID="roleta-historico">{[...p.historico].reverse().slice(0, 30).map((h: any, i: number) => <Text key={i} style={st.sub}>{fmtDateTime(h.data)} · {h.usuario}: {h.descricao}</Text>)}</View>
    </Card>
  );
}

export default function Roleta() {
  const { can } = useAuth();
  const gerencia = can("roleta.gerenciar");
  const [lista, setLista] = useState<any[]>([]);
  const [sel, setSel] = useState<any>(null);
  const [tick, setTick] = useState(0);
  const [ptick, setPtick] = useState(0);
  const load = () => api.get("/roletas").then((d: any[]) => setLista(gerencia ? d : d.filter((x) => x.tipo === "plantao"))).catch(() => {});
  useEffect(() => { load(); }, []); // eslint-disable-line
  const abrir = (id: string) => (gerencia ? api.get(`/roletas/${id}`).then(setSel).catch((e: any) => toast.error(errMsg(e))) : setSel(lista.find((x) => x.id === id)));
  return (
    <Screen back title="Roleta de leads" sub="Rodízio de corretores por produto. Leads novos vão para o corretor da vez." onRefresh={load} testID="roleta-page">
      {gerencia && <>
        <Btn label="Nova roleta" icon={<Plus size={18} color={C.onBrandPrimary} />} onPress={() => setSel({ ...NOVA })} testID="roleta-nova-btn" />
        <Btn variant="outline" label="Nova Roleta do Plantão" icon={<Plus size={18} color={C.onSurface} />} onPress={() => setSel({ ...NOVA, tipo: "plantao", nome: "Roleta do Plantão", produto_id: "", dias: [0, 1, 2, 3, 4, 5, 6], hora_ini: "00:00", hora_fim: "23:59" })} testID="roleta-nova-plantao-btn" />
      </>}
      {lista.map((r) => (
        <Pressable key={r.id} onPress={() => abrir(r.id)} style={[st.item, sel?.id === r.id && { borderColor: C.brandPrimary }]} testID={`roleta-item-${r.id}`}>
          <Text style={st.n}>{r.nome}</Text><Text style={st.sub}>{r.tipo === "plantao" ? "Roleta do Plantão · pela escala" : r.produto_nome} · {r.membros.length} corretor(es) agora · {r.status}</Text>
        </Pressable>
      ))}
      {!lista.length && !sel && <Empty>Nenhuma roleta ainda. Crie uma por loteamento.</Empty>}
      {sel?.id && can("roleta.ordem") && <RoletaOrdem key={`o-${sel.id}-${tick}`} id={sel.id} onChange={() => { setPtick((t) => t + 1); if (gerencia) abrir(sel.id); }} />}
      {sel?.id && (sel.tipo === "plantao" ? <PainelPlantao key={`${sel.id}-${tick}-${ptick}`} id={sel.id} /> : <>{sel.escala?.ativo && <StatusEscala id={sel.id} tick={tick * 1000 + ptick} />}<Painel id={sel.id} tick={tick * 1000 + ptick} onChange={() => abrir(sel.id)} /></>)}
      {sel && gerencia && <Editor inicial={sel} onSaved={(id) => { load(); abrir(id); setTick((t) => t + 1); }} />}
    </Screen>
  );
}

const st = StyleSheet.create({
  item: { borderWidth: 2, borderColor: C.border, borderRadius: 14, padding: 12, backgroundColor: C.surfaceSecondary },
  m: { flexDirection: "row", alignItems: "center", gap: 6, borderWidth: 1, borderColor: C.border, borderRadius: 12, padding: 8, backgroundColor: C.surfaceSecondary },
  pos: { width: 22, textAlign: "center", fontFamily: F.display, fontSize: 18, color: C.brandPrimary },
  n: { fontFamily: F.bodyBold, fontSize: 14, color: C.onSurface },
  sub: { fontFamily: F.body, fontSize: 11.5, color: C.muted },
  exc: { fontFamily: F.body, fontSize: 10, color: "#C2410C" },
  badge: { fontFamily: F.bodyBold, fontSize: 11, backgroundColor: C.surfaceTertiary, color: C.onSurface, borderRadius: 999, paddingHorizontal: 8, paddingVertical: 2, overflow: "hidden" },
  badgeDif: { backgroundColor: "#FBBF24", color: "#FFFFFF" },
  arr: { width: 36, height: 30, alignItems: "center", justifyContent: "center" },
  lin: { gap: 4, borderTopWidth: 1, borderTopColor: C.divider, paddingVertical: 8 },
  daVez: { backgroundColor: "#ECFDF5", borderRadius: 10, paddingHorizontal: 8 },
});

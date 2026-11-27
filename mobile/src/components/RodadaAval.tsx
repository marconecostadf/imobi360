import { useEffect, useState } from "react";
import { router } from "expo-router";
import { Linking, Pressable, Text, View } from "react-native";
import { api, errMsg } from "@/src/api";
import { useAuth } from "@/src/auth";
import { brl, fmtDateTime } from "@/src/format";
import { C } from "@/src/theme";
import { Btn, Card, Chip, DateInput, Empty, H, Input, P, Select, Sheet, TimeInput, Toggle, confirm, s } from "@/src/ui";
import { toast } from "@/src/toast";
import { comMarca, useIdentidade } from "@/src/marca";
export { comMarca };

export function MarcaTxt({ t }: { t: string }) { const d: any = useIdentidade(); return <>{comMarca(t, d?.nome)}</>; }
export const useMarca = () => { const d: any = useIdentidade(); return (t: string) => comMarca(t, d?.nome); };

export function SessoesLista({ uid }: { uid?: string }) {
  const [ss, setSs] = useState<any[]>([]);
  const base = uid ? `/users/${uid}/sessoes` : "/me/sessoes";
  const load = () => api.get(uid ? base : "/me/sessoes/ativas").then(setSs).catch(() => {});
  useEffect(() => { load(); }, [uid]); // eslint-disable-line
  return (
    <Card testID="sessoes-lista"><H>Sessões ativas</H>
      {ss.map((x) => <View key={x.id} style={[s.row, { justifyContent: "space-between" }]} testID={`sessao-${x.id}`}>
        <Text style={[s.p, s.flex]}>{x.tipo} · {x.aparelho} · {fmtDateTime(x.login_em)}{x.atual ? " · esta" : ""}</Text>
        {!x.atual && <Btn small variant="outline" label="Encerrar sessão" onPress={async () => { if (await confirm("Encerrar sessão", `Encerrar a sessão em ${x.aparelho}?`)) api.del(`${base}/${x.id}`).then(load).catch((e) => toast.error(errMsg(e))); }} testID={`sessao-encerrar-${x.id}`} />}</View>)}
      {!uid && ss.length > 1 && <Btn variant="danger" label="Não fui eu – encerrar as outras sessões" onPress={() => api.post("/me/sessoes/nao-fui-eu").then(() => { toast.success("Outras sessões encerradas"); load(); }).catch((e) => toast.error(errMsg(e)))} testID="sessao-nao-fui-eu" />}
    </Card>
  );
}

export function AvalCfg() {
  const { can } = useAuth();
  const [c, setC] = useState<any>(null);
  useEffect(() => { api.get("/avaliacoes/config").then(setC).catch(() => {}); }, []);
  if (!c) return null;
  const setL = (i: number, p: any) => setC({ ...c, lembretes: c.lembretes.map((l: any, j: number) => (j === i ? { ...l, ...p } : l)) });
  return (
    <Card testID="aval-cfg"><H>Avaliações – lembretes</H>
      {c.lembretes.map((l: any, i: number) => <View key={i} style={{ gap: 4, borderTopWidth: 1, borderTopColor: C.border, paddingTop: 6 }} testID={`aval-lembrete-${i}`}>
        <Input label="Antecedência" keyboardType="number-pad" value={String(l.qtd)} onChange={(v) => setL(i, { qtd: v })} testID={`aval-lembrete-${i}-qtd`} />
        <View style={[s.row, { flexWrap: "wrap" }]}>{["dias", "horas", "minutos"].map((u) => <Chip key={u} label={u} active={l.unidade === u} onPress={() => setL(i, { unidade: u })} />)}</View>
        <View style={[s.row, { flexWrap: "wrap" }]}>{[["ambos", "ambos"], ["corretor", "corretor"], ["superiores", "superiores"]].map(([v, t]) => <Chip key={v} label={t} active={l.para === v} onPress={() => setL(i, { para: v })} />)}</View>
        <Chip label="Excluir" onPress={() => setC({ ...c, lembretes: c.lembretes.filter((_: any, j: number) => j !== i) })} /></View>)}
      <Btn small variant="outline" label="Incluir lembrete" onPress={() => setC({ ...c, lembretes: [...c.lembretes, { qtd: 30, unidade: "minutos", para: "ambos" }] })} testID="aval-lembrete-add" />
      <Input label="Reenvio da convocação (horas antes)" keyboardType="numeric" value={String(c.reenvio_horas)} onChange={(v) => setC({ ...c, reenvio_horas: v })} testID="aval-reenvio" />
      {can("avaliacoes.config") && <Btn label="Salvar" onPress={() => api.put("/avaliacoes/config", c).then(() => toast.success("Lembretes salvos")).catch((e) => toast.error(errMsg(e)))} testID="aval-cfg-salvar" />}
    </Card>
  );
}

export function FileirasCfg() {
  const [fs, setFs] = useState<any[] | null>(null);
  const load = () => api.get("/crm/fileiras").then(setFs).catch(() => {});
  useEffect(() => { load(); }, []);
  if (!fs) return null;
  const set = (i: number, p: any) => setFs(fs.map((f, j) => (j === i ? { ...f, ...p } : f)));
  const salvar = async (confirmar = false): Promise<void> => {
    try { const d = await api.put("/crm/fileiras", { fileiras: fs, confirmar }); toast.success(d.migrados ? `${d.migrados} lead(s) migrado(s)` : "Fileiras salvas"); load(); }
    catch (e: any) { const d = e?.detail || e?.data?.detail; if (d?.code === "confirmar_migracao") { toast.info(d.message); return salvar(true); } toast.error(errMsg(e)); }
  };
  return (
    <Card testID="fileiras-cfg"><H>Fileiras do Kanban</H>
      {fs.map((f, i) => <View key={f.id || i} style={{ gap: 4, borderTopWidth: 1, borderTopColor: C.border, paddingTop: 6 }} testID={`fileira-${i}`}>
        <View style={s.row}><Input style={{ width: 70 }} label="Ordem" keyboardType="number-pad" value={String(f.ordem)} onChange={(v) => set(i, { ordem: v })} testID={`fileira-${i}-ordem`} />
          <Input style={s.flex} label="Nome" value={f.nome} onChange={(v) => set(i, { nome: v })} testID={`fileira-${i}-nome`} /></View>
        <Input label="Cor (#hex)" value={f.cor || ""} onChange={(v) => set(i, { cor: v })} testID={`fileira-${i}-cor`} />
        <Toggle label={`Ativa · ${f.leads || 0} leads${f.sistema ? " · do sistema" : ""}`} value={f.ativa !== false} onChange={(v: boolean) => set(i, { ativa: v })} testID={`fileira-${i}-ativa`} />
        {!f.sistema && <Chip label="Remover" onPress={() => setFs(fs.filter((_, j) => j !== i))} testID={`fileira-${i}-remover`} />}</View>)}
      <Btn variant="outline" label="Criar fileira" onPress={() => setFs([...fs, { nome: "Nova fileira", cor: "#0D5C3A", ordem: fs.length + 1, ativa: true }])} testID="fileira-add" />
      <Btn label="Salvar" onPress={() => salvar()} testID="fileiras-salvar" />
    </Card>
  );
}

const SIT: any = { agendada: "Agendada", confirmada: "Confirmada", realizada: "Realizada", reagendada: "Reagendada", cancelada: "Cancelada" };
const CV: any = { aguardando: "Aguardando resposta", confirmado: "Confirmado", recusado: "Recusado" };

export function AvaliacoesTela() {
  const { user } = useAuth();
  const [itens, setItens] = useState<any[]>([]);
  const [sit, setSit] = useState("");
  const [novo, setNovo] = useState<any>(null);
  const [det, setDet] = useState<any>(null);
  const [sup, setSup] = useState<any[]>([]);
  const [escolher, setEscolher] = useState(false);
  const [r, setR] = useState<any>({ valor: "", parecer: "", motivo: "" });
  const load = () => api.get("/avaliacoes", sit ? { situacao: sit } : {}).then(setItens).catch(() => {});
  useEffect(() => { load(); api.get("/avaliacoes/superiores").then(setSup).catch(() => {}); }, [sit]); // eslint-disable-line
  const run = async (url: string, body: any) => { try { const d = await api.post(`/avaliacoes/${det.id}/${url}`, body); toast.success("Registrado"); setDet(d); load(); } catch (e) { toast.error(errMsg(e)); } };
  const salvar = async () => {
    if (!novo.data || !/^\d{2}:\d{2}$/.test(novo.hora || "")) return toast.error("Informe a data (dd/mm/aaaa) e a hora (hh:mm)");
    try { await api.post("/avaliacoes", { ...novo, inicio: new Date(`${novo.data}T${novo.hora}:00`).toISOString() }); toast.success("Avaliação agendada"); setNovo(null); load(); } catch (e) { toast.error(errMsg(e)); }
  };
  const P_ = (k: string) => (v: string) => setNovo({ ...novo, proprietario: { ...novo.proprietario, [k]: v } });
  const I_ = (k: string) => (v: string) => setNovo({ ...novo, imovel: { ...novo.imovel, [k]: v } });
  const eu = det?.convocados?.find((c: any) => c.user_id === user?.id);
  return (<>
    <Btn label="AVALIAR" variant="outline" onPress={() => setEscolher(true)} testID="aval-avaliar-btn" />
    <Sheet visible={escolher} onClose={() => setEscolher(false)} title="Qual avaliação você vai fazer?" testID="aval-escolher">
      {itens.filter((a) => a.situacao !== "cancelada").map((a) => <Btn key={a.id} variant="outline" label={`${a.proprietario.nome} · ${fmtDateTime(a.inicio)}${a.ficha_status === "concluida" ? " · ficha concluída" : ""}`} onPress={() => { setEscolher(false); router.push(`/avaliacao-ficha/${a.id}` as any); }} testID={`aval-escolher-${a.id}`} />)}
      {!itens.some((a) => a.situacao !== "cancelada") && <P muted>Nenhuma avaliação agendada. Use "Agendar avaliação" primeiro.</P>}
    </Sheet>
    <Btn label="Agendar avaliação" onPress={() => setNovo({ proprietario: { nome: "", telefone: "" }, imovel: { tipo: "casa", situacao: "quitado" }, quando: "", duracao_min: 60, convocar: false, convocados: [], mensagem: "" })} testID="aval-novo" />
    <View style={[s.row, { flexWrap: "wrap" }]}><Chip label="Todas" active={!sit} onPress={() => setSit("")} />{Object.entries(SIT).map(([k, l]: any) => <Chip key={k} label={l} active={sit === k} onPress={() => setSit(k)} testID={`aval-f-${k}`} />)}</View>
    {!itens.length ? <Empty>Nenhuma avaliação.</Empty> : itens.map((a) => <Pressable key={a.id} onPress={() => setDet(a)} testID={`aval-item-${a.id}`}>
      <Card style={a.convocado_por_mim ? { borderColor: C.warning, borderWidth: 2 } : undefined}><Text style={s.bold}>{fmtDateTime(a.inicio)} · {SIT[a.situacao]}</Text>
        <P>{[a.imovel.tipo, a.imovel.bairro, a.proprietario.nome].filter(Boolean).join(" · ")} · {a.corretor_nome}{a.convocado_por_mim ? " · você foi convocado" : ""}</P></Card></Pressable>)}
    <Sheet visible={!!novo} onClose={() => setNovo(null)} title="Agendar avaliação" testID="aval-form">{novo && <>
      <Input label="Proprietário – nome" value={novo.proprietario.nome} onChange={P_("nome")} testID="aval-prop-nome" />
      <Input label="Telefone/WhatsApp" value={novo.proprietario.telefone} onChange={P_("telefone")} testID="aval-prop-telefone" />
      <Select label="Tipo" value={novo.imovel.tipo} onChange={I_("tipo")} allowEmpty={false} options={["lote", "casa", "apartamento", "chácara", "comercial", "outros"].map((t) => ({ value: t, label: t }))} testID="aval-tipo" />
      {[["cep", "CEP"], ["logradouro", "Endereço"], ["bairro", "Bairro"], ["cidade", "Cidade"], ["condominio", "Condomínio"], ["area_terreno", "Área terreno (m²)"], ["quartos", "Quartos"], ["valor_pretendido", "Valor pretendido"], ["observacoes", "Observações"]].map(([k, l]) =>
        <Input key={k} label={l} value={novo.imovel[k] || ""} onChange={I_(k)} testID={`aval-${k}`} />)}
      <View style={s.row}><DateInput style={s.flex} label="Data (dd/mm/aaaa)" value={novo.data} onChange={(v) => setNovo({ ...novo, data: v })} testID="aval-inicio" />
        <TimeInput style={s.flex} label="Hora" value={novo.hora} onChange={(v) => setNovo({ ...novo, hora: v })} testID="aval-hora" /></View>
      <Toggle label="CONVOCAR SUPERIOR PARA ACOMPANHAR" value={novo.convocar} onChange={(v: boolean) => setNovo({ ...novo, convocar: v })} testID="aval-convocar" />
      {novo.convocar && <View style={[s.row, { flexWrap: "wrap" }]}>{sup.map((x) => <Chip key={x.id} label={`${x.name} · ${x.cargo}`} active={novo.convocados.includes(x.id)} testID={`aval-sup-${x.id}`}
        onPress={() => setNovo({ ...novo, convocados: novo.convocados.includes(x.id) ? novo.convocados.filter((y: string) => y !== x.id) : [...novo.convocados, x.id] })} />)}</View>}
      {novo.convocar && <Input label="Mensagem (opcional)" value={novo.mensagem} onChange={(v) => setNovo({ ...novo, mensagem: v })} testID="aval-mensagem" />}
      <Btn label="Salvar" onPress={salvar} testID="aval-salvar" /></>}</Sheet>
    <Sheet visible={!!det} onClose={() => setDet(null)} title={det ? `Avaliação · ${SIT[det.situacao]}` : ""} testID="aval-detalhe">{det && <>
      <Btn label={det.ficha_status === "concluida" ? "VER FICHA DE AVALIAÇÃO" : "AVALIAR"} onPress={() => { const i = det.id; setDet(null); router.push(`/avaliacao-ficha/${i}` as any); }} testID="aval-detalhe-avaliar" />
      <P>{fmtDateTime(det.inicio)} · {det.proprietario.nome} · {det.proprietario.telefone}</P>
      <Pressable onPress={() => Linking.openURL(`https://www.google.com/maps/search/?api=1&query=${encodeURIComponent([det.imovel.logradouro, det.imovel.bairro, det.imovel.cidade].filter(Boolean).join(", "))}`)}><Text style={{ color: C.accent }} testID="aval-mapa">Abrir no mapa</Text></Pressable>
      {det.valor_avaliado ? <P>Valor avaliado {brl(det.valor_avaliado)}</P> : null}
      {det.convocados.map((c: any) => <P key={c.user_id} testID={`aval-cv-${c.user_id}`}>{c.nome}: {CV[c.status]}{c.motivo ? ` (${c.motivo})` : ""}</P>)}
      {eu?.status === "aguardando" && <View style={s.row}><Btn small label="ACEITAR" onPress={() => run("resposta", { aceitar: true })} testID="aval-aceitar" /><Btn small variant="outline" label="RECUSAR" onPress={() => run("resposta", { aceitar: false, motivo: r.motivo })} testID="aval-recusar" /></View>}
      <Input label="Motivo / valor avaliado / parecer" value={r.parecer} onChange={(v) => setR({ ...r, parecer: v, motivo: v })} testID="aval-texto" />
      {!["realizada", "cancelada"].includes(det.situacao) && <View style={[s.row, { flexWrap: "wrap" }]}>
        <Btn small variant="outline" label="Confirmada" onPress={() => run("situacao", { situacao: "confirmada" })} testID="aval-confirmar" />
        <Btn small label="Realizada" onPress={() => run("situacao", { situacao: "realizada", parecer: r.parecer })} testID="aval-realizada" />
        <Btn small variant="danger" label="Cancelar" onPress={() => run("situacao", { situacao: "cancelada", motivo: r.motivo })} testID="aval-cancelar" /></View>}
      {det.situacao === "realizada" && <View style={[s.row, { flexWrap: "wrap" }]}>
        <Btn small variant="outline" label="Registrar parecer" onPress={() => run("parecer", { parecer: r.parecer })} testID="aval-parecer-salvar" />
        <Btn small label="CONVERTER EM CAPTAÇÃO" onPress={() => api.post(`/avaliacoes/${det.id}/captacao`).then(() => toast.success("Captação criada em Imóveis")).catch((e) => toast.error(errMsg(e)))} testID="aval-captacao" /></View>}
    </>}</Sheet>
  </>);
}

import { useEffect, useState } from "react";
import { Image, Linking, Pressable, Text, View } from "react-native";
import { api, authUrl, errMsg, uploadMany } from "@/src/api";
import { fmtDateTime } from "@/src/format";
import { takePhoto } from "@/src/pick";
import { C } from "@/src/theme";
import { Btn, Card, Chip, Empty, H, Input, P, Screen, Select, Sheet, Toggle, s } from "@/src/ui";
import { toast } from "@/src/toast";
import { useAuth } from "@/src/auth";
import { MatCadastro, MatDevolver, MatHistorico, MatMsgs, MatPainel, MatRetirar, MatTransferir } from "@/src/components/Materiais";

const MOTIVOS = ["visita", "vistoria", "avaliação", "manutenção", "outro"];
const SITS: any = { aguardando: "Aguardando confirmação", confirmada: "Retirada confirmada", atrasada: "Atrasada", devolvida: "Devolvida", devolvida_pendencia: "Devolvida com pendência" };
const itensTxt = (i: any) => [i.chaves || !(i.tags || i.controles) ? `${i.chaves} chave(s)` : "", i.tags ? `${i.tags} tag(s)` : "", i.controles ? `${i.controles} controle(s)` : ""].filter(Boolean).join(", ");
const resta = (p: string) => { const m = Math.round((new Date(p).getTime() - Date.now()) / 60000); const a = Math.abs(m); return `${m >= 0 ? "faltam" : "atraso de"} ${Math.floor(a / 60)}h ${a % 60}min`; };
const ROT: any = { confirmacao: "Confirmação (link)", senhas: "Senhas de acesso", lembrete: "Lembrete", cobranca: "Cobrança", devolucao: "Devolução registrada" };
// same rule as backend chaves._e164
const e164 = (v: string) => { const t = (v || "").trim(); let d = t.replace(/\D/g, ""); if (t.startsWith("+")) return d.length >= 8 && d.length <= 15 ? `+${d}` : null; if (d.startsWith("55") && [12, 13].includes(d.length)) d = d.slice(2); return [10, 11].includes(d.length) ? `+55${d}` : null; };

function Detalhe({ id, onClose, resp }: { id: string; onClose: () => void; resp: boolean }) {
  const [r, setR] = useState<any>(null);
  const [dev, setDev] = useState<any>(null);
  const load = () => api.get(`/chaves/retiradas/${id}`).then(setR).catch((e) => toast.error(errMsg(e)));
  useEffect(() => { load(); }, [id]); // eslint-disable-line
  const enviar = async (m: any) => { try { const d = await api.post(`/chaves/retiradas/${id}/mensagens/${m.id}/abrir`); Linking.openURL(d.url); load(); } catch (e) { toast.error(errMsg(e)); } };
  const devolver = async () => { try { const d = await api.post(`/chaves/retiradas/${id}/devolver`, { chaves: Number(dev.chaves), tags: Number(dev.tags), controles: Number(dev.controles), observacao: dev.obs }); toast.success(d.situacao_rotulo); if (d.alerta_senhas) toast.info(d.alerta_senhas); setDev(null); load(); } catch (e) { toast.error(errMsg(e)); } };
  const base = r?.pendencias || r?.itens;
  return (
    <Sheet visible onClose={onClose} title={r?.imovel_nome || "Retirada"} testID="chaves-detalhe">{r && <>
      <Text style={[s.p, s.bold]} testID="chaves-detalhe-situacao">{r.situacao_rotulo}</Text>
      <P>{r.retirante_nome}{r.tipo === "cliente" ? ` (cliente · corretor ${r.corretor_nome})` : ""} · {r.telefone_e164}</P>
      <P>Itens: {itensTxt(r.itens)} · prazo {fmtDateTime(r.prazo)}{r.confirmada_em ? ` · confirmada ${fmtDateTime(r.confirmada_em)}` : ""}</P>
      {r.pendencias && <Text style={[s.p, { color: C.error }]}>Pendente: {itensTxt(r.pendencias)}</Text>}
      {r.tem_selfie && <Image source={{ uri: authUrl(`/chaves/retiradas/${r.id}/selfie`) }} style={{ width: 120, height: 120, borderRadius: 8 }} testID="chaves-detalhe-selfie" />}
      {(r.mensagens || []).map((m: any) => <View key={m.id} style={{ borderTopWidth: 1, borderTopColor: C.border, paddingTop: 6, gap: 4 }} testID={`chaves-msg-${m.id}`}>
        <P>{ROT[m.tipo]} · {m.enviada_em ? `enviada por ${m.enviada_por}` : "pendente de envio"}</P>
        <Btn small variant={m.enviada_em ? "outline" : "primary"} label="Enviar pelo WhatsApp" onPress={() => enviar(m)} testID={`chaves-msg-enviar-${m.id}`} /></View>)}
      {resp && r.situacao !== "devolvida" && <View style={s.row}>
        <Btn small label="Devolver" onPress={() => setDev({ chaves: String(base.chaves), tags: String(base.tags), controles: String(base.controles), obs: "" })} testID="chaves-ret-devolver" />
        {["atrasada", "devolvida_pendencia"].includes(r.situacao) && <Btn small variant="outline" label="Enviar cobrança agora" onPress={() => api.post(`/chaves/retiradas/${id}/cobrar`).then(load).catch((e) => toast.error(errMsg(e)))} testID="chaves-ret-cobrar" />}</View>}
      {dev && <View style={{ gap: 6 }} testID="chaves-devolver-form">
        {["chaves", "tags", "controles"].map((k) => <Input key={k} label={`${k} devolvidas`} keyboardType="number-pad" value={dev[k]} onChange={(v) => setDev({ ...dev, [k]: v })} testID={`chaves-dev-${k}`} />)}
        <Input label="Observação" value={dev.obs} onChange={(v) => setDev({ ...dev, obs: v })} testID="chaves-dev-obs" />
        <Btn label="Registrar devolução" onPress={devolver} testID="chaves-dev-salvar" /></View>}
    </>}</Sheet>
  );
}

function Retirar({ cfg, onFeito }: { cfg: any; onFeito: (id: string) => void }) {
  const [q, setQ] = useState("");
  const [kits, setKits] = useState<any[]>([]);
  const [kit, setKit] = useState<any>(null);
  const [cors, setCors] = useState<any[]>([]);
  const [f, setF] = useState<any>({ tipo: "corretor", corretor_id: "", cliente: { nome: "", cpf: "", telefone: "" }, motivo: "visita", motivo_obs: "", prazo_h: String(cfg.prazo_padrao_h) });
  const [it, setIt] = useState<any>(null);
  const [foto, setFoto] = useState<any>(null);
  const [busy, setBusy] = useState(false);
  useEffect(() => { api.get("/chaves/kits", { q, disponiveis: true }).then(setKits).catch(() => {}); }, [q]);
  useEffect(() => { if (cfg.responsavel) api.get("/chaves/corretores").then(setCors).catch(() => {}); }, [cfg.responsavel]);
  const tel = e164(f.cliente.telefone);
  const selfie = async () => { try { const p = await takePhoto(); if (p) setFoto(p); } catch (e) { toast.error(errMsg(e)); } };
  const salvar = async () => {
    if (f.tipo === "cliente" && (!f.cliente.nome.trim() || !tel)) return toast.error("Informe o nome e um telefone/WhatsApp válido do cliente");
    if (!foto) return toast.error("Tire a selfie pela câmera");
    setBusy(true);
    try {
      const d = await uploadMany("/chaves/retiradas", { dados: JSON.stringify({ ...f, corretor_id: f.corretor_id || null, prazo_h: Number(f.prazo_h), kit_id: kit.id, selfie_origem: "camera", itens: { chaves: Number(it.chaves), tags: Number(it.tags), controles: Number(it.controles), enviar_senhas: it.enviar_senhas }, cliente: f.tipo === "cliente" ? { ...f.cliente, telefone: tel } : null }) }, [{ ...foto, name: "selfie.jpg" }], "selfie");
      toast.success("Retirada registrada: aguardando confirmação"); setKit(null); setFoto(null); onFeito(d.id);
    } catch (e) { toast.error(errMsg(e)); } finally { setBusy(false); }
  };
  if (!kit) return (<>
    <Input label="Buscar imóvel (endereço, código ou proprietário)" value={q} onChange={setQ} testID="chaves-busca-imovel" />
    {!kits.length ? <Empty>Nenhum kit disponível.</Empty> : kits.map((k) => <Pressable key={k.id} onPress={() => { setKit(k); setIt({ chaves: String(k.qtd_chaves), tags: String(k.qtd_tag), controles: String(k.qtd_controle), enviar_senhas: k.tem_senhas }); }} testID={`chaves-kit-op-${k.id}`}>
      <Card><Text style={s.bold}>{k.imovel_nome}</Text><P muted>kit {k.codigo} · {k.local_guarda}</P></Card></Pressable>)}
  </>);
  return (<Card testID="chaves-retirar-form">
    <Text style={s.bold}>{kit.imovel_nome} · kit {kit.codigo}</Text><Chip label="trocar imóvel" onPress={() => setKit(null)} />
    <View style={s.row}>{[["corretor", cfg.responsavel ? "Corretor" : "Corretor (eu)"], ["cliente", "Cliente/terceiro"]].map(([v, l]) => <Chip key={v} label={l} active={f.tipo === v} onPress={() => setF({ ...f, tipo: v })} testID={`chaves-tipo-${v}`} />)}</View>
    {cfg.responsavel ? <Select label={f.tipo === "cliente" ? "Corretor responsável" : "Corretor"} value={f.corretor_id} onChange={(v) => setF({ ...f, corretor_id: v })} placeholder="Eu mesmo" searchable options={cors.map((c) => ({ value: c.id, label: c.name }))} testID="chaves-corretor" />
      : f.tipo === "cliente" && <P muted testID="chaves-corretor-eu">Corretor responsável: você</P>}
    {f.tipo === "cliente" && <>{[["nome", "Nome *"], ["cpf", "CPF (opcional)"], ["telefone", "Telefone/WhatsApp * (DDD ou +DDI)"]].map(([k, l]) => <Input key={k} label={l} keyboardType={k === "nome" ? "default" : "phone-pad"} value={f.cliente[k]} onChange={(v) => setF({ ...f, cliente: { ...f.cliente, [k]: v } })} testID={`chaves-cliente-${k}`} />)}
      {!!f.cliente.telefone && <Text style={[s.p, { color: tel ? C.onSurface : C.error }]} testID="chaves-cliente-e164">{tel ? `WhatsApp: ${tel}` : "Telefone inválido"}</Text>}</>}
    <Input label={`Chaves (de ${kit.qtd_chaves})`} keyboardType="number-pad" value={it.chaves} onChange={(v) => setIt({ ...it, chaves: v })} testID="chaves-itens-chaves" />
    {kit.tem_tag && <Input label={`Tags (de ${kit.qtd_tag})`} keyboardType="number-pad" value={it.tags} onChange={(v) => setIt({ ...it, tags: v })} testID="chaves-itens-tags" />}
    {kit.tem_controle && <Input label={`Controles (de ${kit.qtd_controle})`} keyboardType="number-pad" value={it.controles} onChange={(v) => setIt({ ...it, controles: v })} testID="chaves-itens-controles" />}
    {kit.tem_senhas && <Toggle label="Enviar as senhas (após a confirmação)" value={it.enviar_senhas} onChange={(v: boolean) => setIt({ ...it, enviar_senhas: v })} testID="chaves-enviar-senhas" />}
    <Select label="Motivo" value={f.motivo} onChange={(v) => setF({ ...f, motivo: v })} allowEmpty={false} options={MOTIVOS.map((m) => ({ value: m, label: m }))} testID="chaves-motivo" />
    <Input label="Lead/visita vinculada (opcional)" value={f.motivo_obs} onChange={(v) => setF({ ...f, motivo_obs: v })} testID="chaves-motivo-obs" />
    <Input label={`Prazo de devolução (horas, máx. ${cfg.prazo_max_h})`} keyboardType="numeric" value={f.prazo_h} onChange={(v) => setF({ ...f, prazo_h: v })} testID="chaves-prazo" />
    <P muted testID="chaves-prazo-limite">Devolver até {new Date(Date.now() + Number(f.prazo_h || 0) * 36e5).toLocaleString("pt-BR")}</P>
    {foto && <Image source={{ uri: foto.uri }} style={{ width: 100, height: 100, borderRadius: 8 }} />}
    <Btn variant="outline" label={foto ? "Tirar outra selfie" : "SELFIE OBRIGATÓRIA (câmera)"} onPress={selfie} testID="chaves-selfie-abrir" />
    <Btn label="Registrar retirada" onPress={salvar} loading={busy} testID="chaves-retirar-salvar" />
  </Card>);
}

function Lista({ itens, abrir }: { itens: any[]; abrir: (id: string) => void }) {
  if (!itens.length) return <Empty>Nenhuma retirada.</Empty>;
  return <>{itens.map((r) => <Pressable key={r.id} onPress={() => abrir(r.id)} testID={`chaves-ret-${r.id}`}>
    <Card style={r.situacao === "atrasada" ? { borderColor: C.error, borderWidth: 2 } : undefined}>
      <Text style={s.bold}>{r.imovel_nome}</Text>
      <P>{r.retirante_nome} · {itensTxt(r.pendencias || r.itens)}</P>
      <Text style={[s.p, { color: r.situacao === "atrasada" ? C.error : C.onSurface }]} testID={`chaves-ret-sit-${r.id}`}>{r.situacao_rotulo} · {fmtDateTime(r.prazo)}{["aguardando", "confirmada", "atrasada"].includes(r.situacao) ? ` · ${resta(r.prazo)}` : ""}</Text>
    </Card></Pressable>)}</>;
}

function Kits() {
  const [kits, setKits] = useState<any[]>([]);
  const [vis, setVis] = useState<any>({});
  useEffect(() => { api.get("/chaves/kits").then(setKits).catch(() => {}); }, []);
  const revelar = async (k: any, x: any) => { try { const d = await api.post(`/chaves/kits/${k.id}/senhas/${x.id}/revelar`); setVis({ ...vis, [x.id]: d.senha }); toast.info("Visualização registrada"); } catch (e) { toast.error(errMsg(e)); } };
  if (!kits.length) return <Empty>Nenhum kit cadastrado (cadastre pelo computador).</Empty>;
  return <>{kits.map((k) => <Card key={k.id} testID={`chaves-kit-${k.id}`}><Text style={s.bold}>{k.imovel_nome} · kit {k.codigo}</Text>
    <P muted>{k.local_guarda} · {itensTxt({ chaves: k.qtd_chaves, tags: k.qtd_tag, controles: k.qtd_controle })}</P>
    {k.senhas.map((x: any) => <View key={x.id} style={[s.row, { justifyContent: "space-between" }]}><Text style={s.p}>{x.descricao}: {vis[x.id] || "••••"}</Text>
      {!vis[x.id] && <Chip label="revelar" onPress={() => revelar(k, x)} testID={`chaves-senha-revelar-${x.id}`} />}</View>)}</Card>)}</>;
}

export default function ChavesTela() {
  const { can } = useAuth();
  const [cfg, setCfg] = useState<any>(null);
  const [mcfg, setMcfg] = useState<any>(null);
  const [tab, setTab] = useState("painel");
  const [d, setD] = useState<any>(null);
  const [hist, setHist] = useState<any[]>([]);
  const [sit, setSit] = useState("");
  const [det, setDet] = useState<string | null>(null);
  const [rev, setRev] = useState(0);
  const [feita, setFeita] = useState<any>(null);
  const temCh = can("chaves.retirar") || can("chaves.controle");
  const temMat = can("materiais.retirar") || can("materiais.controle");
  const [tp, setTp] = useState<any>({ painel: temCh && temMat ? "todos" : temCh ? "chaves" : "materiais", retirar: temCh ? "chaves" : "materiais", devolver: temCh ? "chaves" : "materiais", historico: temCh ? "chaves" : "materiais" });
  const load = () => { if (!temCh) return; api.get("/chaves/painel").then(setD).catch(() => {}); api.get("/chaves/retiradas", sit ? { situacao: sit } : {}).then(setHist).catch(() => {}); setRev((x) => x + 1); };
  useEffect(() => { api.get("/chaves/config").then(setCfg).catch(() => setCfg({ responsavel: false })); api.get("/materiais/config").then(setMcfg).catch(() => setMcfg({ responsavel: false })); }, []);
  useEffect(() => { load(); }, [sit, tab]); // eslint-disable-line
  if (!cfg || !mcfg) return <Screen back title="Chaves e Materiais" testID="chaves-page"><P muted>Carregando…</P></Screen>;
  const TABS = [["painel", "Painel"], ["retirar", "Retirar"], ...(temMat ? [["transferir", "Transferir material"]] : []), ...(cfg.responsavel || mcfg.responsavel ? [["devolver", "Devolver"]] : []),
    ...(cfg.responsavel ? [["cadastro", "Kits"]] : []), ...(mcfg.responsavel ? [["cadastro-mat", "Cadastro de materiais"]] : []), ["historico", "Histórico"]];
  const TOT = [["disponiveis", "Disponíveis"], ["retirados", "Retirados"], ["aguardando", "Aguardando"], ["atrasados", "Atrasados"], ["pendencia", "Com pendência"]];
  const Tipo = ({ k }: { k: string }) => temCh && temMat ? <View style={s.row}>{[...(k === "painel" ? [["todos", "Todos"]] : []), ["chaves", "Chaves"], ["materiais", "Materiais"]].map(([v, l]) => <Chip key={v} label={l} active={tp[k] === v} onPress={() => setTp({ ...tp, [k]: v })} testID={`chaves-tipo-${k}-${v}`} />)}</View> : null;
  const ch = (k: string) => temCh && tp[k] !== "materiais";
  const devCh = cfg.responsavel && (tp.devolver !== "materiais" || !mcfg.responsavel);
  return (
    <Screen back title="Chaves e Materiais" sub="Chaves dos imóveis e materiais da imobiliária" onRefresh={load} testID="chaves-page">
      <View style={[s.row, { flexWrap: "wrap" }]}>{TABS.map(([v, l]) => <Chip key={v} label={l} active={tab === v} onPress={() => setTab(v)} testID={`chaves-tab-${v}`} />)}</View>
      {(tab === "painel" || tab === "retirar" || tab === "historico" || (tab === "devolver" && cfg.responsavel && mcfg.responsavel)) && <Tipo k={tab} />}
      {((tab === "painel" && ch("painel")) || (tab === "devolver" && devCh)) && d && <>
        <View style={[s.row, { flexWrap: "wrap" }]}>{TOT.map(([k, l]) => <Card key={k} style={{ minWidth: 100 }} testID={`chaves-total-${k}`}><P muted>{l}</P><H>{String(d.totais[k])}</H></Card>)}</View>
        <Lista itens={d.abertas} abrir={setDet} /></>}
      {tab === "painel" && temMat && tp.painel !== "chaves" && <MatPainel rev={rev} />}
      {tab === "retirar" && (ch("retirar") ? <Retirar cfg={cfg} onFeito={(id) => { setTab("painel"); setDet(id); }} /> : <MatRetirar resp={mcfg.responsavel} onCadastrar={mcfg.responsavel ? () => setTab("cadastro-mat") : undefined} onFeito={setFeita} />)}
      {tab === "transferir" && <MatTransferir resp={mcfg.responsavel} cfg={mcfg} />}
      {tab === "devolver" && !devCh && mcfg.responsavel && <MatDevolver />}
      {tab === "cadastro" && <Kits />}
      {tab === "cadastro-mat" && <MatCadastro cfg={mcfg} />}
      {tab === "historico" && (ch("historico") ? <>
        <View style={[s.row, { flexWrap: "wrap" }]}><Chip label="Todas" active={!sit} onPress={() => setSit("")} />{Object.entries(SITS).map(([k, l]: any) => <Chip key={k} label={l} active={sit === k} onPress={() => setSit(k)} testID={`chaves-hist-${k}`} />)}</View>
        <Lista itens={hist} abrir={setDet} /></> : <MatHistorico resp={mcfg.responsavel} />)}
      {det && <Detalhe id={det} resp={cfg.responsavel} onClose={() => { setDet(null); load(); }} />}
      <Sheet visible={!!feita} onClose={() => setFeita(null)} title="Retirada de materiais registrada" testID="mat-retirada-feita">{feita && <>
        <P>{feita.corretor_nome} · {feita.itens.map((i: any) => `${i.qtd} × ${i.nome}`).join(", ")} · {feita.situacao_rotulo}</P>
        <MatMsgs col="retiradas" doc={feita} /></>}</Sheet>
    </Screen>
  );
}

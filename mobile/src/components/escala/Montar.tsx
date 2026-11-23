import { comConfirmacao, Restricoes } from "@/src/components/escala/Regras";
import { indisponivel } from "@/src/indisp";
import { TurnoStats } from "@/src/components/escala/Turnos";
import { useEffect, useState } from "react";
import { Text, View } from "react-native";
import { Plus, Repeat, Save, Send, Trash2, Wand2 } from "lucide-react-native";
import { api, errMsg } from "@/src/api";
import { fmtDateTime } from "@/src/format";
import { addDays, br, DIAS, hoje, inicioSemana, opts, range } from "@/src/escala";
import { C } from "@/src/theme";
import { Banner, Btn, Card, Chip, DateInput, Input, Label, P, Select, Sheet, Toggle, confirm, s } from "@/src/ui";
import { toast } from "@/src/toast";
import { Grade } from "@/src/components/escala/Grade";
import { GradeManual, ValidacaoPainel } from "@/src/components/escala/GradeManual";
import { PreencherVaga, ResumoGeracao, useMotivo } from "@/src/components/escala/Vagas";
import { Salvas, publicarEscala } from "@/src/components/escala/Salvas";
import { ExcluirEscala, podeExcluir } from "@/src/components/escala/Excluir";
import { useAuth } from "@/src/auth";
import { useLocalSearchParams } from "expo-router";
import { erroEscala } from "@/src/components/escala/ErroEscala";
import { DiagnosticoGeracao } from "@/src/components/escala/Diagnostico";
import { PendentesBanner, usePendentes } from "@/src/components/escala/Pendentes";
import { Conformidade } from "@/src/components/escala/Conformidade";

const TIPOS: Record<string, string> = { fixo: "Plantão fixo", recorrente: "Plantão recorrente", adicional: "Adicional livre (por semana)", periodo: "Preferência de período", indisponivel: "Indisponibilidade (De/Até – antiga)", limite: "Limite máximo" };
const SIT: Record<string, string> = { rascunho: "Rascunho", alteracao: "Publicada – alterações pendentes", publicada: "Publicada" };
const CAMPOS_CFG = ["nome", "inicio", "fim", "local_ids", "participantes", "modo", "pesos", "quantidades", "regras", "excecoes"];
const doEsc = (e: any) => ({ ...CFG0(), ...Object.fromEntries(CAMPOS_CFG.filter((k) => e[k] != null).map((k) => [k, e[k]])) });

function ParametrosUsados({ p }: { p: any }) {
  const [ab, setAb] = useState(false);
  if (!p) return null;
  return (
    <View style={{ borderWidth: 1, borderColor: C.border, borderRadius: 10, padding: 8, gap: 4 }} testID="montar-parametros">
      <Btn small variant="ghost" label={`${ab ? "▾" : "▸"} Parâmetros e regras usados${p.atuais ? " (configuração atual)" : ""}`} onPress={() => setAb(!ab)} testID="montar-parametros-toggle" />
      {ab && <>
        <P muted>Evitar duplas consecutivas: {p.regra_dupla ? "ligado" : "desligado"} · Evitar dias consecutivos: {p.regra_consecutivo ? "ligado" : "desligado"}</P>
        {(p.locais || []).map((l: any) => <P key={l.id} testID={`montar-param-local-${l.id}`}>{l.nome} (prioridade {l.prioridade || "—"}) · dias: {(l.dias || []).map((d: number) => DIAS[d]).join(", ")} · turnos: {(l.periodos || []).map((x: any) => `${x.nome} ${x.inicio}–${x.fim} (${x.vagas})`).join(", ")}</P>)}
        {(p.excecoes_qtd || []).length > 0 && <P muted>Exceções de quantidade: {p.excecoes_qtd.length}</P>}
      </>}
    </View>
  );
}

const CFG0 = () => ({ nome: "", inicio: inicioSemana(addDays(hoje(), 7)), fim: addDays(inicioSemana(addDays(hoje(), 7)), 6), local_ids: [] as string[], participantes: [] as string[], modo: "igualitario", pesos: {} as any, quantidades: {} as any, regras: [] as any[], excecoes: [] as string[], montagem: "automatica" });
const num = (v: string) => (v === "" ? "" : Number(v.replace(/\D/g, "")));

function prevPct(r: any, pls: any[]) {
  const pc = Math.max(1, Math.min(100, Number(r.percentual) || 100)), n = pls.length, x = Math.floor((n * pc) / 100);
  const [m, t] = r.periodo === "tarde" ? [n - x, x] : [x, n - x];
  const rm = pls.filter((p) => p.turno === "manha").length, rt = pls.filter((p) => p.turno === "tarde").length;
  const seq = Array.from({ length: n }, (_, k) => (Math.floor(((k + 1) * (n - x)) / n) > Math.floor((k * (n - x)) / n) ? (r.periodo === "tarde" ? "M" : "T") : (r.periodo === "tarde" ? "T" : "M"))).join(" ");
  return `Com ${n} plantões: ${m} manhã / ${t} tarde${n ? ` (${seq})` : ""}${n ? ` · realizado Manhã ${rm}/${m} – Tarde ${rt}/${t}` : ""}`;
}

function Regra({ r, i, locais, onChange, onRemove, pls = [] }: any) {
  const sv = (k: string) => (v: any) => onChange({ ...r, [k]: v });
  const lc = locais.find((x: any) => x.id === r.local_id);
  return (
    <View style={{ gap: 6, borderWidth: 1, borderColor: C.border, borderRadius: 12, padding: 10 }} testID={`regra-${i}`}>
      <View style={s.between}><Text style={[s.p, s.bold]}>{TIPOS[r.tipo]}</Text><Btn small variant="ghost" label="" icon={<Trash2 size={15} color={C.error} />} onPress={onRemove} testID={`regra-${i}-rem`} /></View>
      {["fixo", "recorrente"].includes(r.tipo) && <>
        <Select label="Dia" value={r.dia_semana ?? ""} onChange={sv("dia_semana")} options={DIAS.map((d, j) => ({ value: String(j), label: d }))} testID={`regra-${i}-dia_semana`} />
        <Select label="Local" value={r.local_id ?? ""} onChange={sv("local_id")} options={opts(locais)} testID={`regra-${i}-local_id`} />
        {lc && <Select label="Período" value={r.periodo_id ?? ""} onChange={sv("periodo_id")} options={opts(lc.periodos)} testID={`regra-${i}-periodo_id`} />}
      </>}
      {r.tipo === "recorrente" && <>
        <Select label="Frequência" value={r.frequencia ?? "semanal"} onChange={sv("frequencia")} allowEmpty={false} options={[{ value: "semanal", label: "Semanal" }, { value: "quinzenal", label: "A cada 15 dias" }, { value: "mensal", label: "Mensal" }]} testID={`regra-${i}-frequencia`} />
        <DateInput label="A partir de" value={r.data_ref || ""} onChange={sv("data_ref")} testID={`regra-${i}-ref`} />
      </>}
      {r.tipo === "adicional" && <Input label="Plantões extras/semana" keyboardType="number-pad" value={String(r.qtd ?? "")} onChange={(v) => sv("qtd")(num(v))} testID={`regra-${i}-qtd`} />}
      {r.tipo === "periodo" && <Select label="Período" value={r.periodo ?? ""} onChange={sv("periodo")} options={[{ value: "manha", label: "Manhã" }, { value: "tarde", label: "Tarde" }]} testID={`regra-${i}-periodo`} />}
      {r.tipo === "periodo" && !!r.periodo && <><Input label="Percentual dos plantões neste período (1–100%)" keyboardType="number-pad" value={String(r.percentual ?? 100)} onChange={(v) => sv("percentual")(v === "" ? "" : Math.max(1, Math.min(100, Number(v.replace(/\D/g, "")) || 1)))} testID={`regra-${i}-pct`} />
        <P muted testID={`regra-pct-previa-${r.corretor_id}`}>{prevPct(r, pls)}</P></>}
      {r.tipo === "indisponivel" && <View style={s.grid2}><DateInput style={s.half} label="De" value={r.data_inicio || ""} onChange={sv("data_inicio")} testID={`regra-${i}-de`} /><DateInput style={s.half} label="Até" value={r.data_fim || ""} onChange={sv("data_fim")} testID={`regra-${i}-ate`} /></View>}
      {r.tipo === "limite" && <View style={s.grid2}><Input style={s.half} label="Máx. no período" keyboardType="number-pad" value={String(r.max_periodo ?? "")} onChange={(v) => sv("max_periodo")(num(v))} testID={`regra-${i}-maxp`} /><Input style={s.half} label="Máx. por semana" keyboardType="number-pad" value={String(r.max_semana ?? "")} onChange={(v) => sv("max_semana")(num(v))} testID={`regra-${i}-maxs`} /></View>}
    </View>
  );
}

// dias do período da escala em que o corretor está indisponível (em algum local da escala)
const diasIndisp = (rs: any[], cfg: any) => (cfg.inicio && cfg.fim && cfg.inicio <= cfg.fim ? range(cfg.inicio, cfg.fim) : []).filter((d: string) => (cfg.local_ids.length ? cfg.local_ids : [undefined]).some((lid: any) => indisponivel(rs, d, lid)));

function Participante({ c, cfg, setCfg, locais, indisps = [], escopo, onIndisp, pls = [] }: any) {
  const on = cfg.participantes.includes(c.id);
  const [ind, setInd] = useState(false);
  const [verDias, setVerDias] = useState(false);
  const di = diasIndisp(indisps.filter((r: any) => r.corretor_id === c.id), cfg);
  const set = (k: string, v: any) => setCfg((x: any) => ({ ...x, [k]: v }));
  const focoFora = c.produto?.modo === "focado" ? locais.filter((l: any) => cfg.local_ids.includes(l.id) && l.empreendimento_id && !(c.produto.itens || []).includes(l.empreendimento_id)) : [];
  const regras = cfg.regras.map((r: any, i: number) => [r, i]).filter(([r]: any) => r.corretor_id === c.id);
  const exc = (lid: string) => `${c.id}|${lid}`;
  return (
    <View style={{ gap: 8, borderWidth: 1, borderColor: C.border, borderRadius: 12, padding: 10 }} testID={`part-${c.id}`}>
      <Toggle label={`${c.name} · ${c.produto?.modo === "focado" ? "Focado" : "Todos"}`} value={on} onChange={(v) => set("participantes", v ? [...cfg.participantes, c.id] : cfg.participantes.filter((x: string) => x !== c.id))} testID={`part-check-${c.id}`} />
      <View style={[s.row, { flexWrap: "wrap" }]}>
        {di.length > 0 && <Btn small variant="ghost" label={`⚠ Indisponível (${di.length} dia(s))`} onPress={() => setVerDias(!verDias)} testID={`part-indisp-icone-${c.id}`} />}
      </View>
      {verDias && <P muted testID={`part-indisp-dias-${c.id}`}>Indisponível: {di.map(br).join(", ")}</P>}
      {ind && <View testID={`part-indisp-secao-${c.id}`}><Btn small variant="ghost" label="Fechar indisponibilidades" onPress={() => setInd(false)} testID={`part-indisp-fechar-${c.id}`} /><Restricoes corretorId={c.id} escopo={escopo} onChange={onIndisp} /></View>}
      {on && cfg.modo === "personalizado" && <View style={s.grid2}>
        <Input style={s.half} label="Peso" keyboardType="number-pad" value={String(cfg.pesos[c.id] ?? 1)} onChange={(v) => set("pesos", { ...cfg.pesos, [c.id]: Number(v) || 0 })} testID={`part-peso-${c.id}`} />
        <Input style={s.half} label="ou qtd." keyboardType="number-pad" value={String(cfg.quantidades[c.id] ?? "")} onChange={(v) => set("quantidades", { ...cfg.quantidades, [c.id]: num(v) })} testID={`part-qtd-${c.id}`} />
      </View>}
      {on && focoFora.map((l: any) => <Toggle key={l.id} label={`Focado: não atende ${l.nome}. Ative para permitir plantão lá.`} value={cfg.excecoes.includes(exc(l.id))} onChange={(v) => set("excecoes", v ? [...cfg.excecoes, exc(l.id)] : cfg.excecoes.filter((x: string) => x !== exc(l.id)))} testID={`part-focado-${c.id}-${l.id}`} />)}
      {on && regras.map(([r, i]: any) => <Regra key={i} i={i} r={r} pls={pls.filter((p: any) => p.corretor_id === c.id && ["manha", "tarde"].includes(p.turno))} locais={locais.filter((l: any) => cfg.local_ids.includes(l.id))} onChange={(nr: any) => set("regras", cfg.regras.map((x: any, j: number) => (j === i ? nr : x)))} onRemove={() => set("regras", cfg.regras.filter((_: any, j: number) => j !== i))} />)}
      {on && <Select label="+ REGRA" value="" onChange={(t) => { if (t === "indisponivel") setInd(true); else if (t) set("regras", [...cfg.regras, { corretor_id: c.id, tipo: t, frequencia: "semanal", ...(t === "periodo" ? { percentual: 100 } : {}) }]); }} options={Object.entries(TIPOS).map(([value, label]) => ({ value, label: value === "indisponivel" ? "Indisponibilidade" : label }))} placeholder="+ REGRA…" testID={`part-addregra-${c.id}`} />}
    </View>
  );
}

function Ajuste({ p, cors, onClose, onDone, onSwap }: any) {
  const mot = useMotivo();
  const [uid, setUid] = useState(p.corretor_id || "");
  const salvar = async () => { try { await comConfirmacao((x) => api.put(`/plantoes/${p.id}`, { corretor_id: uid || null, ...x }), mot.pedir); onDone(); } catch (e) { erroEscala(e); } };
  const excluir = async () => { try { await comConfirmacao((x) => api.del(`/plantoes/${p.id}${x.confirmar ? "?confirmar=true" : ""}`)); onDone(); } catch (e) { erroEscala(e); } };
  return (
    <Sheet visible onClose={onClose} title={`${p.local_nome} · ${br(p.data)} · ${p.periodo_nome}`} testID="ajuste-dialog">
      <Select label="Corretor" value={uid} onChange={setUid} options={opts(cors)} placeholder="(vago)" testID="ajuste-corretor" />
      <Btn label="Salvar" onPress={salvar} testID="ajuste-salvar" />
      {!!p.corretor_id && <Btn variant="outline" label="Trocar com outro plantão…" icon={<Repeat size={15} color={C.onSurface} />} onPress={() => onSwap(p)} testID="ajuste-trocar-com" />}
      <Btn variant="ghost" label="Excluir vaga" icon={<Trash2 size={15} color={C.error} />} onPress={excluir} testID="ajuste-excluir" />
      {mot.node}
    </Sheet>
  );
}

export function Montar() {
  const [locais, setLocais] = useState<any[]>([]);
  const [cors, setCors] = useState<any[]>([]);
  const [fora, setFora] = useState<any[]>([]);
  const [cfg, setCfg] = useState<any>(CFG0());
  const [esc, setEsc] = useState<any>(null);
  const [lista, setLista] = useState<any[]>([]);
  const [modelos, setModelos] = useState<any[]>([]);
  const [aj, setAj] = useState<any>(null);
  const [swap, setSwap] = useState<any>(null);
  const [modeloNome, setModeloNome] = useState("");
  const [extra, setExtra] = useState({ data: "", local_id: "", periodo_id: "" });
  const { user, can } = useAuth();
  const adm = ["ADMIN", "GERENTE_ADM"].includes(user?.role || "");
  const [nome, setNome] = useState("");
  const [regerar, setRegerar] = useState(false);
  const [soDias, setSoDias] = useState<string[]>([]);
  const [soOn, setSoOn] = useState(false);
  const editando = esc && ["rascunho", "alteracao"].includes(esc.status);
  const [vista, setVista] = useState("lista");
  const [val, setVal] = useState<any>(null);
  const [hl, setHl] = useState<string | null>(null);
  const setEscV = (e: any) => { setEsc(e); setVal(null); };
  const [vagaPid, setVagaPid] = useState<string | null>(null);
  const acaoValidar = async (x: any) => {
    if (x.tipo === "vaga_aberta" && x.plantao_id) return setVagaPid(x.plantao_id);
    if (x.acao?.tipo === "inverter") { try { setEscV(await api.post(`/escalas/${esc.id}/inverter`, { data: x.acao.data, local_id: x.acao.local_id })); toast.success("Manhã/tarde invertidos"); } catch (e) { erroEscala(e); } }
  };
  useEffect(() => { if (esc?.id) setVista(esc.montagem === "manual" ? "manual" : "lista"); setVal(null); }, [esc?.id]); // eslint-disable-line
  const validar = async () => { try { const d = await api.get(`/escalas/${esc.id}/validar`); setVal(d); if (!d.erros.length && !d.alertas.length) toast.success("Escala validada: nenhum erro ou alerta"); } catch (e) { erroEscala(e); } };
  const criarManual = async () => {
    try { const e = await api.post("/escalas/manual", { nome: cfg.nome, inicio: cfg.inicio, fim: cfg.fim, local_ids: cfg.local_ids, participantes: cfg.participantes }); setEsc(e); setNome(e.nome); setCfg(doEsc(e)); loadAux(); toast.success(`Escala criada para montagem manual: ${e.plantoes.length} vaga(s)`); }
    catch (e: any) { const d = e?.detail; if (d?.code === "escala_sobreposta") { if (await confirm("Período já usado", `${d.message}\n\nAbrir escala existente?`)) abrir(d.escala_id); } else erroEscala(e); }
  };
  const sp = useLocalSearchParams<{ editar?: string }>();
  useEffect(() => { if (sp.editar) abrir({ id: sp.editar, status: "publicada" }); }, [sp.editar]); // eslint-disable-line
  const [indisps, setIndisps] = useState<any[]>([]);
  const loadIndisps = () => api.get("/escala/restricoes").then(setIndisps).catch(() => {});
  useEffect(() => { loadIndisps(); }, []);
  const loadAux = () => { api.get("/escalas-salvas").then(setLista).catch(() => {}); api.get("/escala/modelos").then(setModelos).catch(() => {}); };
  useEffect(() => { api.get("/plantao-locais").then((r: any[]) => setLocais(r.filter((x) => x.ativo))).catch(() => {}); api.get("/escala/corretores?fora=true").then((r: any[]) => { setCors(r.filter((c) => !c.motivo_fora)); setFora(r.filter((c) => c.motivo_fora)); }).catch(() => {}); loadAux(); }, []);
  const sv = (k: string) => (v: any) => setCfg((x: any) => ({ ...x, [k]: v }));
  const abrir = async (x: any) => {
    if (!x) { setEsc(null); setCfg(CFG0()); return; }
    try {
      const id = typeof x === "string" ? x : x.id;
      const st = typeof x === "string" ? lista.find((l) => l.id === id)?.status : x.status;
      const e = st === "publicada" ? await api.post(`/escalas/${id}/editar`, {}) : await api.get(`/escalas/${id}`);
      setEsc(e); setNome(e.nome); setCfg(doEsc(e)); loadAux();
    } catch (e) { erroEscala(e); }
  };
  const recarregar = async () => { if (esc) { setEscV(await api.get(`/escalas/${esc.id}`)); loadAux(); } };
  const salvarNome = async () => { try { const d = await api.put(`/escalas/${esc.id}/config`, { ...cfg, nome }); setNome(d.nome); setEsc(d); setCfg(doEsc(d)); loadAux(); if (d.removidas) toast.info(`${d.removidas} vaga(s) fora do novo período/locais removidas`); toast.success(`Salvo às ${new Date().toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit" })}`); } catch (e) { erroEscala(e); } };
  const aplicar = async (confirmar = false): Promise<void> => {
    try { const d = await api.post(`/escalas/${esc.id}/aplicar`, { confirmar }); toast.success(`Escala publicada atualizada: ${d.alteracoes} alteração(ões), ${d.avisados} avisado(s)`); setEsc(null); setCfg(CFG0()); loadAux(); }
    catch (e: any) {
      const d = e?.detail;
      if (d?.code === "confirmar_publicacao") { if (await confirm("Atualizar mesmo assim?", `Alertas:\n• ${d.alertas.join("\n• ")}`)) return aplicar(true); return; }
      if (d?.code === "publicacao_bloqueada") { await confirm("Bloqueado", `Resolva antes:\n• ${d.bloqueios.join("\n• ")}`); return; }
      erroEscala(e);
    }
  };
  const descartar = async () => { if (!(await confirm("Descartar alterações", "Voltar à escala como estava publicada?"))) return; try { await api.post(`/escalas/${esc.id}/descartar`, {}); toast.success("Alterações descartadas"); setEsc(null); setCfg(CFG0()); loadAux(); } catch (e) { erroEscala(e); } };
  const gerar = async (dias: string[] = []) => {
    setRegerar(false);
    try { const e = await api.post("/escalas/gerar", { ...cfg, nome: editando ? nome : cfg.nome, dias, escala_id: editando ? esc.id : null }); setEsc(e); setNome(e.nome); setCfg(doEsc(e)); loadAux(); toast.success(`${e.status === "alteracao" ? "Alterações pendentes salvas" : "Rascunho salvo"}: ${e.plantoes.length} vagas, ${e.vagas_abertas} sem corretor`); }
    catch (e: any) { const d = e?.detail; if (d?.code === "escala_sobreposta") { if (await confirm("Período já usado", `${d.message}\n\nAbrir escala existente?`)) abrir(d.escala_id); } else erroEscala(e); }
  };
  const publicar = () => publicarEscala(esc.id, () => { recarregar(); loadAux(); });
  const [exc, setExc] = useState<string | null>(null);
  const escBase = esc && (esc.status === "alteracao" ? { ...esc, id: esc.origem_id, status: "publicada" } : esc);
  const salvarModelo = async () => { try { await api.post("/escala/modelos", { ...cfg, nome: modeloNome }); toast.success("Modelo salvo"); setModeloNome(""); loadAux(); } catch (e) { erroEscala(e); } };
  const usarModelo = (id: string) => { const m = modelos.find((x) => x.id === id); if (m) setCfg((x: any) => ({ ...x, ...Object.fromEntries(Object.entries(m.config).filter(([, v]) => v != null)) })); };
  const tocar = async (p: any) => {
    if (!swap) return setAj(p);
    const a = swap; setSwap(null);
    if (a.id === p.id) return;
    try { await api.post(`/plantoes/${a.id}/trocar-com/${p.id}`); toast.success("Plantões trocados"); recarregar(); } catch (e) { erroEscala(e); }
  };
  const incluir = async () => { try { await comConfirmacao((x) => api.post("/plantoes", { escala_id: esc.id, ...extra, ...x })); toast.success("Vaga incluída"); recarregar(); } catch (e) { erroEscala(e); } };
  const lx = locais.find((x) => x.id === extra.local_id);
  const [pend, loadPend] = usePendentes(true);
  return (
    <View style={{ gap: 12 }} testID="montar-escala">
      <PendentesBanner lista={pend} onAplicado={() => { loadPend(); if (esc?.status === "alteracao") { setEsc(null); setCfg(CFG0()); } loadAux(); }} />
      <Card>
        <Btn variant="outline" label="Nova escala" icon={<Plus size={15} color={C.onSurface} />} onPress={() => abrir(null)} testID="montar-nova" />
        <Select label="Aplicar modelo" value="" onChange={usarModelo} options={opts(modelos)} testID="montar-modelo" />
        <Input label="Salvar como modelo (nome)" value={modeloNome} onChange={setModeloNome} testID="montar-modelo-nome"
          right={<Btn small variant="outline" label="Salvar" icon={<Save size={14} color={C.onSurface} />} onPress={salvarModelo} disabled={!modeloNome.trim()} testID="montar-salvar-modelo" />} />
      </Card>
      {editando && <Banner testID="montar-editando"><Text style={[s.p, s.bold]}>Editando: {esc.nome} – {SIT[esc.status]}</Text></Banner>}
      {(!esc || editando) && (
        <Card>
          {editando && <ParametrosUsados p={esc.parametros} />}
          {!editando && <Input label="Nome (opcional)" value={cfg.nome} onChange={sv("nome")} testID="montar-nome" />}
          <View style={s.grid2}><DateInput style={s.half} label="Data inicial" value={cfg.inicio} onChange={sv("inicio")} testID="montar-inicio" /><DateInput style={s.half} label="Data final" value={cfg.fim} onChange={sv("fim")} testID="montar-fim" /></View>
          {!editando && <Select label="Montagem" value={cfg.montagem} onChange={sv("montagem")} allowEmpty={false} options={[{ value: "automatica", label: "Automática" }, { value: "manual", label: "Manual (tocar e colocar)" }]} testID="montar-montagem" />}
          <Select label="Distribuição" value={cfg.modo} onChange={sv("modo")} allowEmpty={false} options={[{ value: "igualitario", label: "Igualitário" }, { value: "personalizado", label: "Personalizado (peso/quantidade)" }]} testID="montar-modo" />
          <Label>Locais</Label>
          <View style={[s.row, { flexWrap: "wrap" }]}>{locais.map((l) => <Chip key={l.id} label={l.nome} active={cfg.local_ids.includes(l.id)} onPress={() => sv("local_ids")(cfg.local_ids.includes(l.id) ? cfg.local_ids.filter((x: string) => x !== l.id) : [...cfg.local_ids, l.id])} testID={`montar-local-${l.id}`} />)}</View>
          {!locais.length && <P muted>Cadastre locais na aba “Locais e parâmetros”.</P>}
          <View style={s.between}><Label>Participantes (nenhum marcado = todos)</Label>
            <Btn small variant="ghost" label={cfg.participantes.length === cors.length && cors.length ? "Desmarcar todos" : "Marcar todos"} onPress={() => sv("participantes")(cfg.participantes.length === cors.length ? [] : cors.map((c) => c.id))} testID="montar-todos" /></View>
          {cors.map((c) => <Participante key={c.id} c={c} cfg={cfg} setCfg={setCfg} locais={locais} indisps={indisps} onIndisp={loadIndisps} pls={esc?.plantoes || []}
            escopo={{ escala_id: esc?.id, local_ids: cfg.local_ids, onRetirado: recarregar }} />)}
          {!cors.length && <P muted>Nenhum corretor ativo.</P>}
          {fora.map((c) => (
            <View key={c.id} style={{ borderWidth: 1, borderStyle: "dashed", borderColor: C.border, borderRadius: 12, padding: 10, opacity: 0.6 }} testID={`part-fora-${c.id}`}>
              <Text style={[s.p, s.bold, s.muted]}>{c.name}</Text>
              <Text style={[s.p, s.muted, { fontSize: 12 }]} testID={`part-fora-motivo-${c.id}`}>Fora da escala: {c.motivo_fora}</Text>
            </View>
          ))}
          {editando ? <>
            <Btn label="Salvar alterações (sem regerar)" icon={<Save size={16} color={C.onBrandPrimary} />} onPress={salvarNome} testID="montar-salvar-parametros" />
            <Btn variant="outline" label="Gerar novamente" icon={<Wand2 size={16} color={C.onSurface} />} onPress={() => { setSoOn(false); setSoDias([]); setRegerar(true); }} testID="montar-gerar-novamente" />
          </> : cfg.montagem === "manual" ? <Btn label="Criar escala para montar manualmente" icon={<Plus size={16} color={C.onBrandPrimary} />} onPress={criarManual} disabled={!cfg.local_ids.length} testID="montar-criar-manual" />
            : <Btn label="Gerar escala" icon={<Wand2 size={16} color={C.onBrandPrimary} />} onPress={() => gerar()} testID="montar-gerar" />}
          {cfg.montagem !== "manual" && can("escala.gerenciar") && <DiagnosticoGeracao cfg={cfg} escalaId={editando ? esc?.id : undefined} />}
        </Card>
      )}
      {esc && (
        <View style={{ gap: 10 }} testID="montar-resultado">
          <Card>
            <Input label="Nome da escala" value={nome} onChange={setNome} testID="montar-nome-escala" right={<Btn small label="SALVAR ESCALA" onPress={salvarNome} testID="montar-salvar-escala" />} />
            <P muted testID="montar-salvo-em">{esc.status === "alteracao" ? "Escala PUBLICADA em edição — alterações pendentes (só valem depois de aplicadas)" : "Rascunho — não aparece na Escala Geral"} · salvo às {new Date(esc.updated_at || Date.now()).toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit" })}</P>
            {esc.status === "alteracao" && <View style={{ gap: 6 }}>
              {adm ? <Btn label="SALVAR E ATUALIZAR A ESCALA PUBLICADA" onPress={() => aplicar(false)} testID="montar-aplicar" /> : <P muted testID="montar-pendente-aviso">O Gerente Administrativo aplica as alterações na escala publicada.</P>}
              <Btn variant="outline" label="DESCARTAR ALTERAÇÕES" onPress={descartar} testID="montar-descartar" />
            </View>}
            <P muted>{esc.status === "publicada" ? `Publicada em ${fmtDateTime(esc.published_at)} — alterações notificam os corretores afetados` : "Rascunho — toque num plantão para trocar o nome, excluir a vaga ou trocar com outro plantão"}</P>
            <Text style={[s.p, s.bold, { color: esc.vagas_abertas ? "#B91C1C" : C.success }]} testID="montar-vagas-abertas">{esc.vagas_abertas} vaga(s) sem corretor</Text>
            {podeExcluir(can, user, escBase) && <Btn variant="outline" label="EXCLUIR ESCALA" icon={<Trash2 size={15} color={C.error} />} onPress={() => setExc(escBase.id)} testID="montar-excluir" />}
            {exc && <ExcluirEscala id={exc} onClose={() => setExc(null)} onDone={(d) => { if (d.modo === "inteira") { setEsc(null); setCfg(CFG0()); } else recarregar(); loadAux(); }} />}
            {esc.status === "rascunho" && <View style={s.row}>
              {can("escala.gerenciar") && <Btn style={s.flex} label="Publicar" icon={<Send size={15} color={C.onBrandPrimary} />} onPress={publicar} testID="montar-publicar" />}
            </View>}
          </Card>
          <Conformidade itens={esc.conformidade} />
          {esc.avisos?.length > 0 && <Banner testID="montar-avisos">{esc.avisos.filter((a: any) => !["regra_quebrada", "vaga_aberta"].includes(a.tipo)).map((a: any, i: number) => <P key={i} testID={`montar-aviso-${a.tipo}`}>{["excecao_regra", "preferencia", "falta"].includes(a.tipo) ? "⚠ " : ""}{a.mensagem}</P>)}</Banner>}
          <Btn label="VALIDAR" onPress={validar} testID="montar-validar" />
          {!val && <P muted testID="montar-validar-dica">Ao publicar, a validação roda de novo: erros bloqueiam, alertas pedem confirmação.</P>}
          <ResumoGeracao esc={esc} onPreencher={setVagaPid} />
          {vagaPid && <PreencherVaga pid={vagaPid} onClose={() => setVagaPid(null)} onDone={recarregar} />}
          <ValidacaoPainel v={val} onIr={(x: any) => { if (x.data) { setVista("manual"); setHl(`${x.data}|${x.local_id}|${x.periodo_id}`); } }} onAcao={acaoValidar} />
          <View style={[s.row, { flexWrap: "wrap" }]}>
            <Chip label="Grade manual" active={vista === "manual"} onPress={() => setVista("manual")} testID="montar-vista-manual" />
            <Chip label="Visualização por dia" active={vista === "lista"} onPress={() => setVista("lista")} testID="montar-vista-lista" />
          </View>
          {vista === "manual" && <GradeManual esc={esc} locais={locais} cors={cors} fora={fora} setEsc={setEscV} hl={hl} onPreencher={setVagaPid} />}
          <TurnoStats plantoes={esc.plantoes} />
          {swap && <Banner testID="montar-swap-aviso"><P>Toque no plantão que vai trocar com <Text style={s.bold}>{swap.corretor_nome}</Text> ({br(swap.data)} {swap.periodo_nome}).</P><Btn small variant="ghost" label="Cancelar troca" onPress={() => setSwap(null)} testID="montar-swap-cancelar" /></Banner>}
          {vista === "lista" && <Grade plantoes={esc.plantoes} exclusoes={esc.exclusoes} dias={range(esc.inicio, esc.fim)} onCell={tocar} sel={swap?.id} />}
          <Card>
            <DateInput label="Incluir vaga em" value={extra.data} onChange={(v) => setExtra({ ...extra, data: v })} testID="extra-data" />
            <Select label="Local" value={extra.local_id} onChange={(v) => setExtra({ ...extra, local_id: v, periodo_id: "" })} options={opts(locais.filter((l) => esc.local_ids.includes(l.id)))} testID="extra-local" />
            {lx && <Select label="Período" value={extra.periodo_id} onChange={(v) => setExtra({ ...extra, periodo_id: v })} options={opts(lx.periodos)} testID="extra-periodo" />}
            <Btn variant="outline" label="Incluir" icon={<Plus size={15} color={C.onSurface} />} onPress={incluir} disabled={!extra.data || !extra.periodo_id} testID="extra-incluir" />
          </Card>
        </View>
      )}
      {regerar && esc && <Sheet visible onClose={() => setRegerar(false)} title="Gerar novamente" testID="regerar-dialog">
        <P>Isso vai refazer a escala do período. Deseja continuar?</P>
        <Toggle label="Regerar só os dias selecionados" value={soOn} onChange={setSoOn} testID="regerar-so-dias" />
        {soOn && <View style={[s.row, { flexWrap: "wrap" }]}>{range(esc.inicio, esc.fim).filter((d) => d >= hoje()).map((d) => <Chip key={d} label={br(d).slice(0, 5)} active={soDias.includes(d)} onPress={() => setSoDias((x) => (x.includes(d) ? x.filter((y) => y !== d) : [...x, d]))} testID={`regerar-dia-${d}`} />)}</View>}
        <P muted>Dias que já passaram não são alterados.</P>
        <Btn label="Sim, gerar novamente" disabled={soOn && !soDias.length} onPress={() => gerar(soOn ? soDias : [])} testID="regerar-confirmar" />
      </Sheet>}
      {aj && <Ajuste p={aj} cors={cors} onClose={() => setAj(null)} onDone={() => { setAj(null); recarregar(); }} onSwap={(p: any) => { setAj(null); setSwap(p); }} />}
      <Salvas lista={lista} locais={locais} atual={esc?.origem_id || esc?.id} onAbrir={abrir} onReload={loadAux} />
    </View>
  );
}

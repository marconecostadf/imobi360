import { useEffect, useRef, useState } from "react";
import { Pressable, ScrollView, StyleSheet, Text, View } from "react-native";
import { useLocalSearchParams, useRouter } from "expo-router";
import { Plus } from "lucide-react-native";
import { api, errMsg, postPdf } from "@/src/api";
import { ImprimirBtn } from "@/src/components/Impressao";
import { nomeAuto, chaveCen } from "@/src/nomeOrc";
import { useAuth } from "@/src/auth";
import { useClientes, useLeaves } from "@/src/hooks";
import { brl, todayISO } from "@/src/format";

const atoUrba = (r: any) => (r?.entrada?.urba_pct != null ? `${brl(r.entrada.urba)} (${String(Math.round(r.entrada.urba_pct * 100) / 100).replace(".", ",")}%)` : "—");
import { C, F } from "@/src/theme";
import { Banner, Btn, Card, Chip, Chips, DateInput, Empty, H, Input, Screen, Select, confirm, s } from "@/src/ui";

const AVISO_TROCA = "Ao trocar o produto, as condições da simulação serão reiniciadas. Deseja continuar?";
import { CalcResult, CalcStatus, linhasEntrada } from "@/src/components/CalcResult";
import { ClienteSelect } from "@/src/components/ClienteSelect";
import { ContatoCampos, useContato } from "@/src/components/ContatoOrcamento";
import { CorretorResp, useCorretorResp } from "@/src/components/CorretorResp";
import { DescTabela, ParcelasImob, difImob } from "@/src/components/ParcelasImob";
import { FIN_DEFAULTS, FIN_KEYS, Params } from "@/src/components/Params";
import { toast } from "@/src/toast";
import { AVISO_ESPELHO, irAoEspelho, lerRascunho, salvarRascunho } from "@/src/draft";

/** Data local (aaaa-mm-dd) daqui a N dias. */
const isoMais = (dias: number) => { const d = new Date(Date.now() + dias * 864e5); return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`; };

let lastRecalc = 0;
const notifyRecalc = () => {
  if (Date.now() - lastRecalc > 2500) toast.info("Condições recalculadas com a nova entrada/desconto");
  lastRecalc = Date.now();
};

// máscara R$: digita só números, os 2 últimos são centavos (19999000 → 199.990,00)
const mascaraBRL = (v: string) => {
  const d = String(v).replace(/\D/g, "").replace(/^0+/, "");
  if (!d) return "";
  const n = (Number(d) / 100).toFixed(2).split(".");
  return `${n[0].replace(/\B(?=(\d{3})+(?!\d))/g, ".")},${n[1]}`;
};
const NEW = () => ({ nome: "", plano_id: null as any, params: { entrada_tipo: "pct", desconto_tipo: "valor", parc_loteadora_qtd: 1, parc_inter_qtd: 1, parc_ideal_qtd: 1, parc_luh_qtd: 1, prazo: 180, entrada_parcelas: 0 } as any, res: null as any, want: null as string | null, prefill: false, auto: true as boolean });

export default function NovoOrcamento() {
  const sp = useLocalSearchParams<{ l?: string; lote?: string; sol?: string; cli?: string; de?: string; restaurar?: string; modo?: string }>();
  const router = useRouter();
  const { user } = useAuth();
  const { leaves, options } = useLeaves();
  const clientes = useClientes();
  const [leads, setLeads] = useState<any[]>([]);
  useEffect(() => { api.get("/orcamento-leads").then(setLeads).catch(() => {}); }, []);
  // Volta do espelho por "Voltar à simulação": restaura o rascunho salvo antes de trocar o loteamento.
  const [draft] = useState(() => (sp.restaurar ? lerRascunho("orcamento") : null));
  const [lid, setLid] = useState(draft?.lid ?? sp.l ?? "");
  const [loteId, setLoteId] = useState(draft?.loteId ?? sp.lote ?? "");
  const [cli, setCli] = useState(draft?.cli ?? sp.cli ?? "");
  const resp = useCorretorResp();
  const [corretor, setCorretor] = useState<string>(draft?.corretor ?? "");
  const contato = useContato(sp.sol ? "" : cli);
  const [lots, setLots] = useState<any[]>([]);
  const [lotsOk, setLotsOk] = useState(false);
  const [valorSim, setValorSim] = useState<string>(draft?.valorSim ?? "");
  const [modo, setModo] = useState<string>(sp.modo === "valor" && !sp.lote && !sp.sol ? "valor" : "lote");
  const vDig = Number(String(valorSim).replace(/\./g, "").replace(",", ".")) || 0;
  const vSim = loteId ? 0 : vDig; // simulação por valor, sem lote
  const vCalc = loteId ? vDig : 0; // com lote: valor informado no lugar do valor do lote (base de toda a conta)
  const [campoVazio, setCampoVazio] = useState(false); // apagou o valor para digitar outro: o campo não volta sozinho ao valor do lote
  const pronto = !!loteId || vSim > 0;
  const [cens, setCens] = useState<ReturnType<typeof NEW>[]>(draft?.cens ?? [NEW()]);
  const [tab, setTab] = useState<number>(draft?.tab ?? 0);
  const [busy, setBusy] = useState(false);
  const [sol, setSol] = useState<any>(null);
  const [editNum, setEditNum] = useState<number | null>(null);
  // Simulação montada pelo SDR a partir de uma solicitação: cliente/lotes vêm da solicitação.
  useEffect(() => { if (sp.sol) api.get(`/solicitacoes/${sp.sol}`).then((x: any) => { setSol(x); setLid(x.loteamento_id); }).catch(() => {}); }, [sp.sol]); // eslint-disable-line
  // "Editar" de uma simulação salva: nova simulação já preenchida com os cenários (inclui À VISTA e Plano Fácil).
  useEffect(() => {
    if (!sp.de) return;
    api.get(`/orcamentos/${sp.de}`).then((o: any) => {
      setEditNum(o.numero); contato.carregar(o); setCorretor(o.corretor_id || "");
      setLid(o.loteamento_id); setLoteId(o.lote_id || ""); setCli(o.cliente_id || (o.lead_id ? `lead:${o.lead_id}` : "")); if (o.simulacao) { setModo("valor"); setValorSim(mascaraBRL(String(Math.round(o.valor_simulacao * 100)))); }
      else setValorSim(mascaraBRL(String(Math.round((Number(o.cenarios[0]?.params?.valor_calculo) || 0) * 100))));
      setCens(o.cenarios.map((c: any) => ({ ...NEW(), nome: c.nome, auto: !!c.params._nome_auto, params: { ...NEW().params, ...c.params, valor_calculo: undefined }, plano_id: c.plano_id, want: String(c.params.prazo), prefill: true, res: null })));
    }).catch((e) => toast.error(errMsg(e)));
  }, [sp.de]);
  // Regras sempre recarregadas do servidor ao trocar de produto/subdivisão (sem cache do anterior).
  const [prod, setProd] = useState<any>(null);
  const lot = prod && prod.id === lid ? { ...leaves.find((l) => l.id === lid), ...prod } : null;
  const calcSeq = useRef(0);
  useEffect(() => {
    let alive = true;
    setProd(null);
    if (lid) api.get(`/loteamentos/${lid}`).then((r) => alive && setProd(r)).catch((e) => toast.error(errMsg(e)));
    return () => { alive = false; };
  }, [lid]);
  const reiniciar = () => { calcSeq.current += 1; setCens((cs) => (sol ? [{ ...NEW(), params: { ...cs[0].params, ...NEW().params, entrada_valor: cs[0].params.entrada_valor } }] : [NEW()])); setTab(0); };
  const preenchido = () => !!loteId || !!valorSim || cens.some((x) => x.res || JSON.stringify(x.params) !== JSON.stringify(NEW().params));
  const trocarProduto = async (v: string) => {
    if (v === lid) return;
    if (sol) {
      if (preenchido() && !(await confirm("Trocar produto", AVISO_TROCA))) return;
      setLid(v); setLoteId(""); setLots([]); if (sol) setValorSim(""); reiniciar();
      return;
    }
    if (modo === "valor") {
      // por valor informado: fica nesta tela, libera o valor e carrega as regras do novo empreendimento
      if (lid && preenchido() && !(await confirm("Trocar empreendimento", "Os campos financeiros serão reiniciados e recalculados com as regras do novo empreendimento. Continuar?"))) return;
      setLid(v); setLoteId(""); reiniciar();
      return;
    }
    if (!lid && vSim > 0) { setLid(v); setLoteId(""); return; } // valor digitado antes do empreendimento: fica aqui e calcula
    // Troca de loteamento: escolhe o lote no espelho (mantém o cliente); rascunho permite "Voltar à simulação".
    if (preenchido() && !(await confirm("Trocar loteamento", AVISO_ESPELHO))) return;
    salvarRascunho("orcamento", { lid, loteId, cli, corretor, valorSim: loteId ? valorSim : "", cens: cens.map((x: any) => ({ ...x, res: null })), tab });
    irAoEspelho(router, v, "orcamento", cli);
  };
  const trocarLote = (v: string) => {
    if (v === loteId) return;
    // Por valor informado: o lote entra só com o endereço (quadra e lote); o valor digitado e as condições continuam
    if (modo === "valor" && vDig > 0) { setLoteId(v); setCampoVazio(false); calcSeq.current += 1; return; }
    setLoteId(v); setValorSim(""); setCampoVazio(false); calcSeq.current += 1; // o campo de valor passa a mostrar o valor do lote
    // Lote escolhido aqui: mesma rotina do "Simular" do espelho (começa do zero, com a entrada da tabela do lote)
    if (v && !sol && !sp.de) { setCens([NEW()]); setTab(0); setSel(null); return; }
    setCens((cs) => cs.map((x) => ({ ...x, res: null, plano_id: null, params: { ...x.params, intermediarias: [], aplicar_desconto_tabela: undefined, parcelas_imob: undefined, parcelas_lot: undefined, ...(x.params.entrada_tipo === "valor" ? { entrada_valor: "" } : {}), ...(x.params.desconto_tipo === "valor" ? { desconto_valor: "" } : {}), ...((x.params.desconto_especial_tipo || "valor") === "valor" ? { desconto_especial_valor: undefined } : {}) } })));
  };
  useEffect(() => {
    let alive = true;
    setLots([]); setLotsOk(false);
    if (lid) api.get("/lots", { loteamento_id: lid }).then((r) => alive && (setLotsOk(true), setLots(r.filter((x: any) => (sol ? sol.lote_ids.includes(x.id) : x.status === "disponivel" || (x.status === "reservado" && [user?.id, corretor].includes(x.reserva?.corretor_id)))))));
    return () => { alive = false; };
  }, [lid, user?.id, sol]);
  // Unique: o plano escolhido vai no cálculo (saldo/memória seguem o plano selecionado).
  const uniq = lot?.motor === "unique";
  const paramsKey = JSON.stringify(cens.map((c) => (uniq ? { ...c.params, plano_id: c.plano_id } : c.params)));
  // Recálculo sem "piscar": debounce de 350 ms, nunca dois cálculos ao mesmo tempo (o último valor roda em seguida),
  // resultado anterior fica na tela com "calculando…"; erro de rede mantém os valores anteriores.
  const censRef = useRef(cens);
  censRef.current = cens;
  const running = useRef(false);
  const pending = useRef(false);
  const [calculando, setCalculando] = useState(false);
  const [calcErro, setCalcErro] = useState("");
  const rodarRef = useRef<any>(null);
  const rodar = async (seq: number) => {
    if (!lid || !pronto || !lot) return;
    if (running.current) { pending.current = true; return; }
    running.current = true; pending.current = false;
    setCalculando(true);
    const snap = censRef.current;
    let out: any[] | null = null;
    try {
      out = await Promise.all(snap.map((c) => api.post("/calc", { loteamento_id: lid, lote_id: loteId || null, valor_simulacao: vSim > 0 ? vSim : null, params: { ...c.params, valor_calculo: vCalc || undefined, ...(uniq ? { urba_avista: !!c.params.urba_avista, ...(c.plano_id ? { plano_id: c.plano_id } : {}) } : {}), cliente_nascimento: clientes.find((x) => x.id === cli)?.data_nascimento } })));
      setCalcErro("");
    } catch (e) { setCalcErro(`Não foi possível recalcular: ${errMsg(e)}. Valores anteriores mantidos.`); }
    running.current = false;
    if (pending.current) { setCalculando(false); rodarRef.current(calcSeq.current); return; }
    setCalculando(false);
    if (!out || seq !== calcSeq.current) return; // resposta de um produto/lote anterior: descarta
    const res = out;
    setCens((cs) => cs.map((c, i) => {
      if (!res[i]) return c;
      // Abrindo do espelho/lote: entrada já preenchida com o % da tabela vigente (o corretor pode alterar depois).
      const pre = !sp.de && !sol && !c.prefill && (c.params.entrada_valor === "" || c.params.entrada_valor == null) && res[i].entrada_pct_tabela != null;
      if (pre) return { ...c, prefill: true, params: { ...c.params, entrada_tipo: "pct", entrada_valor: String(res[i].entrada_pct_tabela) } };
      const pl = res[i]?.planos || [];
      // Unique: troca de prazo ou do Plano Fácil seleciona o plano correspondente; senão mantém o plano escolhido pelo corretor.
      const want = uniq ? String(c.params.prazo) : null;
      const mudou = !!want && want !== c.want;
      const keep = pl.some((x: any) => x.id === c.plano_id) && (uniq ? !mudou : true) ? c.plano_id : null;
      return { ...c, prefill: true, res: res[i], want, plano_id: keep || pl.find((x: any) => x.id === want)?.id || (uniq ? pl.find((x: any) => x.id === String(c.params.prazo))?.id : c.plano_id) || pl[0]?.id };
    }));
  };
  rodarRef.current = rodar;
  useEffect(() => {
    if (!lid || !pronto || !lot) return;
    const seq = ++calcSeq.current;
    const t = setTimeout(() => rodar(seq), 350);
    return () => clearTimeout(t);
  }, [lid, loteId, vSim, vCalc, paramsKey, cli, !!lot]); // eslint-disable-line
  const semLotes = !!lid && lotsOk && !sol && lots.length === 0;
  const mudarModo = (m: string) => {
    if (m === modo) return;
    setModo(m);
    if (m === "valor" && loteId) return; // lote já escolhido: o endereço fica, é só digitar o valor
    if (m === "valor") setLoteId(""); else setValorSim("");
    reiniciar();
  };
  const mudarValor = (v: string) => {
    const limpo = mascaraBRL(v);
    setCampoVazio(!limpo);
    if (limpo === valorSim) return;
    setValorSim(limpo); calcSeq.current += 1;
    setCens((cs) => cs.map((x) => ({ ...x, res: null, plano_id: null, params: { ...x.params, intermediarias: [], aplicar_desconto_tabela: undefined, parcelas_imob: undefined, parcelas_lot: undefined, ...(x.params.entrada_tipo === "valor" ? { entrada_valor: "" } : {}), ...(x.params.desconto_tipo === "valor" ? { desconto_valor: "" } : {}), ...((x.params.desconto_especial_tipo || "valor") === "valor" ? { desconto_especial_valor: undefined } : {}) } })));
  };
  // Validade: padrão hoje + prazo das Configurações; pode encurtar, nunca passar do máximo nem ficar antes de hoje.
  const diasVal = Number(lot?.regras?.validade_orcamento_dias || 7);
  const maxVal = isoMais(diasVal);
  const [validade, setValidade] = useState("");
  useEffect(() => { if (lot) setValidade(maxVal); }, [lot?.id]); // eslint-disable-line
  const upd = (i: number, patch: any) => setCens((cs) => cs.map((c, j) => (j === i ? { ...c, ...patch } : c)));
  const loteSel = lots.find((x: any) => x.id === loteId);
  const valorLote = Number(cens[tab]?.res?.valor_lote ?? (lot?.motor === "casas_vale" ? 0 : loteSel?.valor_final)) || 0;
  const difValor = vCalc > 0 && valorLote > 0 ? Math.round((vCalc - valorLote) * 100) / 100 : 0;
  const campoValor = valorSim || (loteId && !campoVazio && valorLote > 0 ? mascaraBRL(String(Math.round(valorLote * 100))) : "");
  const nomeC = (x: any) => (x.auto === false ? x.nome : nomeAuto({ lot, lote: loteSel, valorSim: vSim, p: x.params, res: x.res, planoId: x.plano_id }) || x.nome);
  const chaves = cens.map(chaveCen);
  const repetido = (i: number) => chaves.indexOf(chaves[i]) !== i;
  const [sel, setSel] = useState<boolean[] | null>(null);
  const marcados = cens.map((_, i) => !sel || sel[i] !== false);
  const corpo = (soMarcados?: boolean) => ({ cliente_id: sol || cli.startsWith("lead:") ? null : cli, lead_id: !sol && cli.startsWith("lead:") ? cli.slice(5) : null, solicitacao_id: sol?.id || null, corretor_id: sol ? null : corretor || null, loteamento_id: lid, lote_id: loteId || null, valor_simulacao: vSim > 0 ? vSim : null, validade: validade || null, ...contato.corpo(), cenarios: cens.map((c: any, i) => ({ nome: nomeC(c) || `Cenário ${i + 1}`, params: { ...c.params, valor_calculo: vCalc || undefined, _nome_auto: c.auto !== false }, plano_id: c.plano_id })).filter((_, i) => !soMarcados || marcados[i]) });
  const [imprimindo, setImprimindo] = useState(false);
  const imprimir = async () => {
    setImprimindo(true);
    try { await postPdf("/orcamentos/preview/pdf", corpo(true), "orcamento_previa.pdf"); } catch (e) { toast.error(errMsg(e)); } finally { setImprimindo(false); }
  };
  const save = async () => {
    setBusy(true);
    try {
      // "Editar": atualiza a mesma simulação (mesmo número) e volta ao detalhe dela.
      const body = { ...corpo(), atualizar_cadastro: await contato.salvar() };
      const d = sp.de ? await api.put(`/orcamentos/${sp.de}`, body) : await api.post("/orcamentos", body);
      toast.success(d.status === "aguardando_desconto" ? `Pedido de autorização enviado ao gerente (simulação #${d.numero}). Você recebe um aviso quando ele decidir.` : sp.de ? `Simulação #${d.numero} atualizada` : "Simulação salva");
      if (sp.de) return voltarDetalhe();
      router.replace(sol ? `/solicitacoes?abrir=${sol.id}` : `/orcamento/${d.id}`);
    } catch (e) { toast.error(errMsg(e)); } finally { setBusy(false); }
  };
  const voltarDetalhe = () => (router.canGoBack() ? router.back() : router.replace(`/orcamento/${sp.de}`));
  const c = cens[Math.min(tab, cens.length - 1)];
  const canSave = (!resp.obrigatorio || !!sol || !!corretor) && !!lid && pronto && !cens.some((_, i) => repetido(i)) && !cens.some((x) => x.res?.erros?.length || Math.abs(difImob(x.res, x.params.parcelas_imob, lot?.regras)) >= 0.01 || Math.abs(difImob(x.res, x.params.parcelas_lot, lot?.regras, "lot")) >= 0.01);
  const pedeAprov = cens.some((x) => x.res?.desconto_requer_aprovacao); // crítica ou desconto acima do limite: só segue com a autorização do gerente
  const canPrint = !pedeAprov && (!!cli || !!sol) && !!lid && pronto && marcados.some(Boolean) && !cens.some((x) => !x.res || x.res.erros?.length);
  const salvarBtn = <Btn style={s.flex} label={pedeAprov ? "Pedir autorização" : sp.de ? "Salvar" : "Salvar simulação"} onPress={save} loading={busy} disabled={!canSave} testID="orcamento-save-btn" />;
  const imprimirBtn = <><ImprimirBtn style={s.flex} path="/imprimir/orcamento" body={() => corpo(true)} disabled={!canPrint} testID="orcamento-imprimir-btn" nomePdf="Orcamento.pdf" /><Btn style={s.flex} variant="outline" label="PDF" onPress={imprimir} loading={imprimindo} disabled={!canPrint} testID="orcamento-baixar-pdf-btn" /></>;
  return (
    <Screen back title={sp.de ? `Editar simulação${editNum ? ` #${editNum}` : ""}` : "Nova simulação"} sub="Entrada em R$ ou %, desconto, parcelas e até 4 cenários." testID="orcamento-page"
      footer={<View style={s.row}>{!!sp.de && <Btn style={s.flex} variant="outline" label="Cancelar" onPress={voltarDetalhe} testID="orcamento-cancelar-edicao" />}{imprimirBtn}{salvarBtn}</View>}>
      <Card>
        {sol ? <View testID="orc-solicitacao-info"><Text style={s.label}>Solicitação #{sol.numero} · {sol.corretor_nome}</Text><Text style={[s.p, s.bold]}>{sol.cliente_nome}</Text></View>
          : <><CorretorResp dados={resp} value={corretor} onChange={setCorretor} testID="orc-corretor-select" /><ClienteSelect value={cli} onChange={setCli} clientes={clientes} leads={leads} label="Lead ou cliente (opcional)" testID="orc-cliente-select" />{!!cli && <ContatoCampos k={contato} />}</>}
        {!sol && !sp.de && <Chips>{[["lote", "Por lote (espelho)"], ["valor", "Por valor informado"]].map(([k, l]) => <Chip key={k} label={l} active={modo === k} onPress={() => mudarModo(k)} testID={`orc-modo-${k}`} />)}</Chips>}
        <Select label={modo === "valor" ? "Empreendimento (obrigatório)" : "Loteamento / subdivisão"} value={lid} onChange={trocarProduto} options={options} testID="orc-loteamento-select" />
        {(!sol || !!loteId) && <Input label={modo === "valor" ? "Valor do lote (R$)" : "Valor para cálculo (R$)"} keyboardType="number-pad" value={campoValor ? `R$ ${campoValor}` : ""} onChange={mudarValor} onBlur={() => setCampoVazio(false)} placeholder="R$ 0,00" testID="orc-valor-simulacao" />}
        {difValor !== 0 ? <View testID="orc-valor-diferenca">
          <Text style={s.p}>Valor do lote: <Text style={s.bold}>{brl(valorLote)}</Text></Text>
          <Text style={[s.p, s.bold, { color: difValor < 0 ? C.error : C.onSurface }]}>{`Diferença: ${brl(Math.abs(difValor))} ${difValor < 0 ? "a menos" : "a mais"} (${String(+((Math.abs(difValor) / valorLote) * 100).toFixed(2)).replace(".", ",")}%)`}</Text>
          <Text style={[s.p, s.muted]}>Toda a conta usa o valor informado.</Text>
          <Pressable onPress={() => { mudarValor(""); setCampoVazio(false); }} testID="orc-valor-voltar"><Text style={[s.p, { color: C.brandPrimary, textDecorationLine: "underline" }]}>Voltar ao valor do lote</Text></Pressable>
        </View> : !!loteId && <Text style={[s.p, s.muted]} testID="orc-valor-do-lote">Valor do lote. Digite outro valor para calcular por ele.</Text>}
        {!sol && !lid && vSim > 0 && <Text style={[s.p, s.muted]} testID="orc-valor-simulacao-bloqueado">Escolha o empreendimento para calcular</Text>}
        <Select label={modo === "valor" ? "Lote (opcional)" : "Lote"} value={loteId} onChange={trocarLote} disabled={semLotes} options={lots.map((x) => ({ value: x.id, label: `${lot?.organizacao || ""} ${x.quadra} · Lote ${x.lote} — ${brl(x.valor_final)}${x.status === "reservado" ? " (reservado por você)" : ""}` }))} testID="orc-lote-select" />
        {semLotes && <Text style={[s.p, { color: C.warning }]} testID="orc-sem-lotes">Sem lotes disponíveis no espelho – informe o valor para calcular</Text>}
        {modo === "valor" ? !loteId && <Text style={[s.p, s.muted]} testID="orc-lote-bloqueado">Sem lote, a simulação sai sem o endereço. Escolha o lote para mostrar quadra e lote, mantendo o valor informado.</Text>
          : vSim > 0 && !semLotes && <Text style={[s.p, s.muted]} testID="orc-lote-bloqueado">Ao escolher um lote, o valor passa a ser o do lote</Text>}
        {!!(lot && pronto) && <DateInput label={`Validade da simulação (até ${diasVal} dias)`} value={validade} onChange={(v) => setValidade(v && v > maxVal ? maxVal : v)} min={todayISO()} max={maxVal} testID="orc-validade" />}
      </Card>
      {vSim > 0 && <View style={st.sim} testID="orc-simulacao-banner"><Text style={[s.p, s.bold, { color: C.warning }]}>POR VALOR INFORMADO – sem lote · {lot?.nome || options.find((o: any) => o.value === lid)?.label || ""} · {brl(vSim)}. Pode ser salva e enviada; para proposta ou reserva, escolha o lote.</Text></View>}
      {!(lot && pronto) ? <Empty testID="orc-informe-valor">{lot && modo === "valor" ? "Informe o valor para calcular — salvar e imprimir ficam bloqueados até informar o valor." : "Escolha o loteamento e o lote (ou informe o valor para cálculo)."}</Empty> : (
        <>
          <View style={st.tabs}>
            {cens.map((x, i) => <Pressable key={i} onPress={() => setTab(i)} testID={`cenario-tab-${i}`} style={[st.tab, tab === i && st.tabOn, repetido(i) && { borderColor: C.error }]}><Text style={[st.tabTxt, tab === i && st.tabTxtOn]}>Cenário {i + 1} – {nomeC(x) || "…"}</Text></Pressable>)}
            <Pressable disabled={cens.length >= 4} onPress={() => { setCens([...cens, { ...NEW(), params: { ...NEW().params, urba_avista: c.params.urba_avista || !!(c.params as any).desconto_especial } }]); setSel(null); setTab(cens.length); }} testID="cenario-add-btn" style={[st.tab, cens.length >= 4 && { opacity: 0.4 }]}><Plus size={14} color={C.onSurface} /><Text style={st.tabTxt}>Novo cenário</Text></Pressable>
            <Pressable disabled={cens.length >= 4} onPress={() => { setCens([...cens, { ...c, auto: true, res: null, prefill: true }]); setSel(null); setTab(cens.length); }} testID="cenario-duplicar-btn" style={[st.tab, cens.length >= 4 && { opacity: 0.4 }]}><Text style={st.tabTxt}>Duplicar cenário</Text></Pressable>
            {cens.length > 1 && <Pressable onPress={() => { setCens(cens.filter((_, j) => j !== tab)); setSel(null); setTab(0); }} testID="cenario-remove-btn" style={st.tab}><Text style={[st.tabTxt, { color: C.error }]}>Excluir cenário</Text></Pressable>}
          </View>
          {cens.length >= 4 && <Text style={[s.p, s.muted]} testID="cenario-limite">Limite de 4 cenários por simulação</Text>}
          {repetido(Math.min(tab, cens.length - 1)) && <Banner tone="error" testID="cenario-repetido">Este cenário já existe — altere a condição ou exclua-o.</Banner>}
          {cens.length > 1 && <View style={st.tabs}>{cens.map((x, i) => <Chip key={i} label={`${marcados[i] ? "☑" : "☐"} Imprimir ${i + 1}`} active={marcados[i]} onPress={() => setSel(cens.map((_, j) => (j === i ? !marcados[i] : marcados[j])))} testID={`cenario-imprimir-${i}`} />)}</View>}
          <Card>
            <Input label="Nome da simulação / cenário" value={nomeC(c)} onChange={(v) => upd(tab, { nome: v, auto: false })} testID="cenario-nome-input" />
            {(c as any).auto === false && <Pressable onPress={() => upd(tab, { auto: true })} testID="cenario-nome-restaurar"><Text style={[s.p, { color: C.brandPrimary, textDecorationLine: "underline" }]}>Restaurar nome automático</Text></Pressable>}
            <Params key={!sol && !sp.de ? loteId || "sem-lote" : "fixo"} motor={lot.motor} regras={lot.regras || {}} p={c.params} res={c.res} set={(params, reset) => {
              // Mesmo valor/opção já selecionado: sem efeito (não recalcula nem redesenha).
              if (JSON.stringify(params) === JSON.stringify(c.params)) return;
              if (reset && FIN_KEYS.every((k) => String(params[k] ?? "") === String(c.params[k] ?? ""))) reset = false;
              if (!reset) {
                // Só prazo/intermediárias mudaram: mantém as parcelas editadas; qualquer outra mudança volta à divisão igual.
                const soPrazo = Object.keys({ ...params, ...c.params }).every((k) => ["prazo", "intermediarias", "parcelas_imob", "parcelas_lot"].includes(k) || JSON.stringify(params[k]) === JSON.stringify(c.params[k]));
                return upd(tab, { params: soPrazo ? params : { ...params, parcelas_imob: undefined, parcelas_lot: undefined } });
              }
              const keep = lot.motor === "unique" ? { plano_facil: params.plano_facil, entrada_parcelas: params.entrada_parcelas, urba_avista: params.urba_avista, intermediarias: params.intermediarias, prazo: params.prazo } : {};
              // Mantém o resultado anterior na tela até o novo cálculo chegar (nada some).
              upd(tab, { params: { ...params, ...FIN_DEFAULTS, prazo: lot.regras?.prazo_max || 180, ...keep, parcelas_imob: undefined, parcelas_lot: undefined } }); // nova entrada/desconto: parcelamento manual antigo não vale mais
              notifyRecalc();
            }} />
          </Card>
          {pedeAprov && <Banner tone="error" testID="desconto-pedir-aprovacao"><View style={{ gap: 8 }}>
            {cens.map((x, i) => (x.res?.desconto_requer_aprovacao ? <Text key={i} style={[s.p, { color: C.error }]}>{cens.length > 1 ? `${nomeC(x) || `Cenário ${i + 1}`}: ` : ""}{x.res.desconto_aviso}</Text> : null))}
            <Text style={[s.p, { color: C.error }]}>{cens.some((x) => x.res?.erros?.length) ? "Corrija antes os outros erros mostrados na simulação. Depois é possível pedir a autorização." : "Baixar, imprimir e enviar ficam bloqueados até o gerente aprovar."}</Text>
            <Btn label="Pedir autorização ao gerente" onPress={save} loading={busy} disabled={!canSave || calculando} testID="desconto-pedir-btn" />
          </View></Banner>}
          {!pedeAprov && cens.some((x) => x.res?.criticas?.length) && <Banner testID="critica-autorizada"><View style={{ gap: 4 }}>
            {cens.map((x, i) => (x.res?.criticas || []).map((k: any) => <Text key={`${i}${k.chave}`} style={s.p}>{cens.length > 1 ? `${nomeC(x) || `Cenário ${i + 1}`}: ` : ""}{k.msg}</Text>))}
            <Text style={s.p}>Alerta: condição fora do padrão. Você está autorizado(a): ao salvar, a simulação já fica liberada e isso aparece no histórico.</Text>
          </View></Banner>}
          <CalcStatus calculando={calculando} erro={calcErro} tid="calc" />
          <View style={[{ gap: 12 }, calculando && { opacity: 0.7 }]}>
            <CalcResult r={c.res} plano={c.plano_id} enxuto={uniq} onPlano={(id) => id !== c.plano_id && upd(tab, { plano_id: id })} />
            {c.res?.descontos_tabela?.length > 0 && <DescTabela on={c.params.aplicar_desconto_tabela !== false} set={(v) => upd(tab, { params: { ...c.params, aplicar_desconto_tabela: v, parcelas_imob: undefined, parcelas_lot: undefined } })} />}
            {c.res && <ParcelasImob pedeAutorizacao res={c.res} regras={lot.regras} value={c.params.parcelas_imob} onChange={(v) => upd(tab, { params: { ...c.params, parcelas_imob: v, data_financiamento: undefined } })} />}
            {c.res && <ParcelasImob pedeAutorizacao tipo="lot" res={c.res} regras={lot.regras} value={c.params.parcelas_lot} onChange={(v) => upd(tab, { params: { ...c.params, parcelas_lot: v, data_financiamento: undefined } })} />}
          </View>
          {cens.length > 1 && (
            <Card testID="cenarios-comparacao">
              <H>Comparação de cenários</H>
              <ScrollView horizontal testID="cenarios-comparacao-scroll"><View style={{ flexDirection: "row", gap: 10 }}>
              {cens.map((x, i) => {
                const pl = x.res?.planos?.find((y: any) => y.id === x.plano_id);
                return (
                  <View key={i} style={[st.cmp, { width: 220 }]}>
                    <Text style={s.bold}>{nomeC(x) || `Cenário ${i + 1}`}</Text>
                    <Text style={s.p}>Valor final {brl(x.res?.valor_final)} · Entrada {brl(x.res?.entrada?.total)}</Text>
                    <Text style={[s.p, new Set(cens.map((y) => atoUrba(y.res))).size > 1 && atoUrba(x.res) !== "—" && s.bold]} testID={`cenario-${i}-ato-urba`}>Ato Urba {atoUrba(x.res)}</Text>
                    <Text style={s.p}>Saldo {brl(x.res?.saldo)}</Text>
                    {(() => { const e = linhasEntrada(x.res?.entrada?.quadro); return e ? <View testID={`cenario-${i}-parcelas-entrada`}>{e.lin.map((l: any) => <Text key={l.k} style={[s.p, { fontSize: 12 }]}>{l.rot} – <Text style={s.bold}>{l.total}</Text> <Text style={[s.muted, { fontSize: 11 }]}>{l.comp}</Text></Text>)}<Text style={[s.p, s.bold, { fontSize: 12 }]}>TOTAL DA ENTRADA – {e.total} <Text style={[s.muted, { fontSize: 11, fontWeight: "400" }]}>{e.comp}</Text></Text></View> : <Text style={[s.p, s.muted]} testID={`cenario-${i}-parcelas-entrada`}>Parcelas da entrada —</Text>; })()}
                    <Text style={[s.p, s.muted]} testID={`cenario-${i}-plano`}>{pl ? `${pl.nome}${pl.subtitulo ? ` ${pl.subtitulo}` : ""}: ${pl.series.map((z: any) => `${z.qtd}×${brl(z.valor)}`).join(" + ")}` : "-"}</Text>
                  </View>
                );
              })}
              </View></ScrollView>
            </Card>
          )}
        </>
      )}
    </Screen>
  );
}

const st = StyleSheet.create({
  tabs: { flexDirection: "row", flexWrap: "wrap", gap: 8 },
  tab: { minHeight: 40, borderRadius: 999, borderWidth: 1, borderColor: C.border, backgroundColor: C.surfaceSecondary, paddingHorizontal: 14, flexDirection: "row", alignItems: "center", gap: 4 },
  tabOn: { backgroundColor: C.brandPrimary, borderColor: C.brandPrimary },
  tabTxt: { fontFamily: F.bodyBold, fontSize: 13, color: C.onSurface },
  tabTxtOn: { color: C.onBrandPrimary },
  sim: { borderWidth: 2, borderStyle: "dashed", borderColor: C.warning, borderRadius: 12, padding: 10, backgroundColor: C.accentSoft },
  cmp: { borderTopWidth: 1, borderTopColor: C.divider, paddingTop: 8, gap: 2 },
});

import { useEffect, useRef, useState } from "react";
import { Pressable, StyleSheet, Text, View } from "react-native";
import { useLocalSearchParams, useRouter } from "expo-router";
import { Plus } from "lucide-react-native";
import { api, errMsg } from "@/src/api";
import { useAuth } from "@/src/auth";
import { useClientes, useLeaves } from "@/src/hooks";
import { brl } from "@/src/format";
import { C, F } from "@/src/theme";
import { Btn, Card, Empty, H, Input, Screen, Select, confirm, s } from "@/src/ui";

const AVISO_TROCA = "Ao trocar o produto, as condições do orçamento serão reiniciadas. Deseja continuar?";
import { CalcResult } from "@/src/components/CalcResult";
import { FIN_DEFAULTS, Params } from "@/src/components/Params";
import { toast } from "@/src/toast";
import { AVISO_ESPELHO, irAoEspelho, lerRascunho, salvarRascunho } from "@/src/draft";

let lastRecalc = 0;
const notifyRecalc = () => {
  if (Date.now() - lastRecalc > 2500) toast.info("Condições recalculadas com a nova entrada/desconto");
  lastRecalc = Date.now();
};

const NEW = () => ({ nome: "", plano_id: null as any, params: { entrada_tipo: "pct", desconto_tipo: "valor", parc_loteadora_qtd: 1, parc_inter_qtd: 1, parc_ideal_qtd: 1, parc_luh_qtd: 1, prazo: 180, entrada_parcelas: 0 } as any, res: null as any, want: null as string | null });

export default function NovoOrcamento() {
  const sp = useLocalSearchParams<{ l?: string; lote?: string; sol?: string; cli?: string; de?: string; restaurar?: string }>();
  const router = useRouter();
  const { user } = useAuth();
  const { leaves, options } = useLeaves();
  const clientes = useClientes();
  // Volta do espelho por "Voltar ao orçamento": restaura o rascunho salvo antes de trocar o loteamento.
  const [draft] = useState(() => (sp.restaurar ? lerRascunho("orcamento") : null));
  const [lid, setLid] = useState(draft?.lid ?? sp.l ?? "");
  const [loteId, setLoteId] = useState(draft?.loteId ?? sp.lote ?? "");
  const [cli, setCli] = useState(draft?.cli ?? sp.cli ?? "");
  const [lots, setLots] = useState<any[]>([]);
  const [cens, setCens] = useState<ReturnType<typeof NEW>[]>(draft?.cens ?? [NEW()]);
  const [tab, setTab] = useState<number>(draft?.tab ?? 0);
  const [busy, setBusy] = useState(false);
  const [sol, setSol] = useState<any>(null);
  const [editNum, setEditNum] = useState<number | null>(null);
  // Orçamento montado pelo SDR a partir de uma solicitação: cliente/lotes vêm da solicitação.
  useEffect(() => { if (sp.sol) api.get(`/solicitacoes/${sp.sol}`).then((x: any) => { setSol(x); setLid(x.loteamento_id); }).catch(() => {}); }, [sp.sol]); // eslint-disable-line
  // "Editar" de um orçamento salvo: novo orçamento já preenchido com os cenários (inclui À VISTA e Plano Fácil).
  useEffect(() => {
    if (!sp.de) return;
    api.get(`/orcamentos/${sp.de}`).then((o: any) => {
      setEditNum(o.numero);
      setLid(o.loteamento_id); setLoteId(o.lote_id); setCli(o.cliente_id || "");
      setCens(o.cenarios.map((c: any) => ({ ...NEW(), nome: c.nome, params: { ...NEW().params, ...c.params }, plano_id: c.plano_id, want: c.params.plano_facil ? "plano_facil" : String(c.params.prazo), res: null })));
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
  const preenchido = () => !!loteId || cens.some((x) => x.res || JSON.stringify(x.params) !== JSON.stringify(NEW().params));
  const trocarProduto = async (v: string) => {
    if (v === lid) return;
    if (sol) {
      if (preenchido() && !(await confirm("Trocar produto", AVISO_TROCA))) return;
      setLid(v); setLoteId(""); setLots([]); reiniciar();
      return;
    }
    // Troca de loteamento: escolhe o lote no espelho (mantém o cliente); rascunho permite "Voltar ao orçamento".
    if (preenchido() && !(await confirm("Trocar loteamento", AVISO_ESPELHO))) return;
    salvarRascunho("orcamento", { lid, loteId, cli, cens: cens.map((x: any) => ({ ...x, res: null })), tab });
    irAoEspelho(router, v, "orcamento", cli);
  };
  const trocarLote = (v: string) => {
    if (v === loteId) return;
    setLoteId(v); calcSeq.current += 1;
    setCens((cs) => cs.map((x) => ({ ...x, res: null, plano_id: null, params: { ...x.params, intermediarias: [], ...(x.params.entrada_tipo === "valor" ? { entrada_valor: "" } : {}), ...(x.params.desconto_tipo === "valor" ? { desconto_valor: "" } : {}) } })));
  };
  useEffect(() => {
    let alive = true;
    setLots([]);
    if (lid) api.get("/lots", { loteamento_id: lid }).then((r) => alive && setLots(r.filter((x: any) => (sol ? sol.lote_ids.includes(x.id) : x.status === "disponivel" || (x.status === "reservado" && x.reserva?.corretor_id === user?.id)))));
    return () => { alive = false; };
  }, [lid, user?.id, sol]);
  // Unique: o plano escolhido vai no cálculo (saldo/memória seguem o plano selecionado).
  const uniq = lot?.motor === "unique";
  const paramsKey = JSON.stringify(cens.map((c) => (uniq ? { ...c.params, plano_id: c.plano_id } : c.params)));
  useEffect(() => {
    if (!lid || !loteId || !lot) return;
    const seq = ++calcSeq.current;
    const t = setTimeout(async () => {
      const out = await Promise.all(cens.map((c) => api.post("/calc", { loteamento_id: lid, lote_id: loteId, params: { ...c.params, ...(uniq ? { urba_avista: !!c.params.urba_avista, ...(c.plano_id ? { plano_id: c.plano_id } : {}) } : {}), cliente_nascimento: clientes.find((x) => x.id === cli)?.data_nascimento } })
        // Cálculo recusado: mostra só a mensagem do motor (CalcResult exibe apenas os erros quando não há planos).
        .catch((e) => ({ erros: [errMsg(e)], alertas: [], memoria: [], planos: [], entrada: { total: 0, partes: [] }, composicoes: {} }))));
      if (seq !== calcSeq.current) return; // resposta de um produto/lote anterior: descarta
      setCens((cs) => cs.map((c, i) => {
        const pl = out[i]?.planos || [];
        // Unique: troca de prazo ou do Plano Fácil seleciona o plano correspondente; senão mantém o plano escolhido pelo corretor.
        const want = uniq ? (c.params.plano_facil ? "plano_facil" : String(c.params.prazo)) : null;
        const mudou = !!want && want !== c.want;
        const keep = pl.some((x: any) => x.id === c.plano_id) && (uniq ? !mudou : true) ? c.plano_id : null;
        return { ...c, res: out[i], want, plano_id: keep || pl.find((x: any) => x.id === want)?.id || (uniq ? pl.find((x: any) => x.id === String(c.params.prazo))?.id : c.plano_id) || pl[0]?.id };
      }));
    }, 400);
    return () => clearTimeout(t);
  }, [lid, loteId, paramsKey, cli, !!lot]); // eslint-disable-line
  const upd = (i: number, patch: any) => setCens((cs) => cs.map((c, j) => (j === i ? { ...c, ...patch } : c)));
  const save = async () => {
    setBusy(true);
    try {
      const corpo = { cliente_id: sol ? null : cli, solicitacao_id: sol?.id || null, loteamento_id: lid, lote_id: loteId, cenarios: cens.map((c, i) => ({ nome: c.nome || `Cenário ${i + 1}`, params: c.params, plano_id: c.plano_id })) };
      // "Editar": atualiza o mesmo orçamento (mesmo número) e volta ao detalhe dele.
      const d = sp.de ? await api.put(`/orcamentos/${sp.de}`, corpo) : await api.post("/orcamentos", corpo);
      toast.success(d.status === "aguardando_desconto" ? "Orçamento salvo — desconto aguardando aprovação do gerente" : sp.de ? `Orçamento #${d.numero} atualizado` : "Orçamento salvo");
      if (sp.de) return voltarDetalhe();
      router.replace(sol ? `/solicitacoes?abrir=${sol.id}` : `/orcamento/${d.id}`);
    } catch (e) { toast.error(errMsg(e)); } finally { setBusy(false); }
  };
  const voltarDetalhe = () => (router.canGoBack() ? router.back() : router.replace(`/orcamento/${sp.de}`));
  const c = cens[Math.min(tab, cens.length - 1)];
  const canSave = (!!cli || !!sol) && !!loteId && !cens.some((x) => x.res?.erros?.length);
  const salvarBtn = <Btn style={s.flex} label="Salvar orçamento" onPress={save} loading={busy} disabled={!canSave} testID="orcamento-save-btn" />;
  return (
    <Screen back title={sp.de ? `Editar orçamento${editNum ? ` #${editNum}` : ""}` : "Novo orçamento"} sub="Entrada em R$ ou %, desconto, parcelas e até 3 cenários." testID="orcamento-page"
      footer={sp.de ? <View style={s.row}><Btn style={s.flex} variant="outline" label="Cancelar" onPress={voltarDetalhe} testID="orcamento-cancelar-edicao" />{salvarBtn}</View> : salvarBtn}>
      <Card>
        {sol ? <View testID="orc-solicitacao-info"><Text style={s.label}>Solicitação #{sol.numero} · {sol.corretor_nome}</Text><Text style={[s.p, s.bold]}>{sol.cliente_nome}</Text></View>
          : <Select label="Cliente" value={cli} onChange={setCli} options={clientes.map((x) => ({ value: x.id, label: x.nome }))} testID="orc-cliente-select" />}
        <Select label="Loteamento / subdivisão" value={lid} onChange={trocarProduto} options={options} testID="orc-loteamento-select" />
        <Select label="Lote" value={loteId} onChange={trocarLote} options={lots.map((x) => ({ value: x.id, label: `${lot?.organizacao || ""} ${x.quadra} · Lote ${x.lote} — ${brl(x.valor_final)}${x.status === "reservado" ? " (reservado por você)" : ""}` }))} testID="orc-lote-select" />
      </Card>
      {!(lot && loteId) ? <Empty>Escolha o loteamento e o lote para calcular.</Empty> : (
        <>
          <View style={st.tabs}>
            {cens.map((x, i) => <Pressable key={i} onPress={() => setTab(i)} testID={`cenario-tab-${i}`} style={[st.tab, tab === i && st.tabOn]}><Text style={[st.tabTxt, tab === i && st.tabTxtOn]}>{x.nome || `Cenário ${i + 1}`}</Text></Pressable>)}
            {cens.length < 3 && <Pressable onPress={() => { setCens([...cens, { ...NEW(), params: { ...c.params } }]); setTab(cens.length); }} testID="cenario-add-btn" style={st.tab}><Plus size={14} color={C.onSurface} /><Text style={st.tabTxt}>cenário</Text></Pressable>}
            {cens.length > 1 && <Pressable onPress={() => { setCens(cens.filter((_, j) => j !== tab)); setTab(0); }} testID="cenario-remove-btn" style={st.tab}><Text style={[st.tabTxt, { color: C.error }]}>remover</Text></Pressable>}
          </View>
          <Card>
            <Input label="Nome do cenário" value={c.nome} onChange={(v) => upd(tab, { nome: v })} testID="cenario-nome-input" />
            <Params motor={lot.motor} regras={lot.regras || {}} p={c.params} res={c.res} set={(params, reset) => {
              if (!reset) return upd(tab, { params });
              const keep = lot.motor === "unique" ? { plano_facil: params.plano_facil, entrada_parcelas: params.entrada_parcelas, urba_avista: params.urba_avista, intermediarias: params.intermediarias, prazo: params.prazo } : {};
              upd(tab, { params: { ...params, ...FIN_DEFAULTS, prazo: lot.regras?.prazo_max || 180, ...keep }, plano_id: null, res: null });
              notifyRecalc();
            }} />
          </Card>
          <CalcResult r={c.res} plano={c.plano_id} onPlano={(id) => upd(tab, { plano_id: id })} />
          {cens.length > 1 && (
            <Card testID="cenarios-comparacao">
              <H>Comparação de cenários</H>
              {cens.map((x, i) => {
                const pl = x.res?.planos?.find((y: any) => y.id === x.plano_id);
                return (
                  <View key={i} style={st.cmp}>
                    <Text style={s.bold}>{x.nome || `Cenário ${i + 1}`}</Text>
                    <Text style={s.p}>Valor final {brl(x.res?.valor_final)} · Entrada {brl(x.res?.entrada?.total)} · Saldo {brl(x.res?.saldo)}</Text>
                    <Text style={[s.p, s.muted]}>{pl ? `${pl.nome}: ${pl.series.map((z: any) => `${z.qtd}×${brl(z.valor)}`).join(" + ")}` : "-"}</Text>
                  </View>
                );
              })}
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
  cmp: { borderTopWidth: 1, borderTopColor: C.divider, paddingTop: 8, gap: 2 },
});

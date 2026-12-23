import { useCallback, useEffect, useRef, useState } from "react";
import { Text, View } from "react-native";
import { useLocalSearchParams, useRouter } from "expo-router";
import { AlertTriangle, XCircle } from "lucide-react-native";
import { api, errMsg } from "@/src/api";
import { useAuth } from "@/src/auth";
import { useClienteCriado, useClientes, useLeaves } from "@/src/hooks";
import { brl } from "@/src/format";
import { C } from "@/src/theme";
import { Banner, Btn, Card, Input, Screen, Select, s, confirm } from "@/src/ui";
import { CalcResult, CalcStatus } from "@/src/components/CalcResult";
import { ClienteSelect } from "@/src/components/ClienteSelect";
import { PropChecklist } from "@/src/components/PropChecklist";
import { DescTabela, ParcelasImob, abaixoAtoUrba, difImob, qtdMudou } from "@/src/components/ParcelasImob";
import { DatasPlano } from "@/src/components/DatasPlano";
import { CorretorResp, useCorretorResp } from "@/src/components/CorretorResp";
import { toast } from "@/src/toast";
import { AVISO_ESPELHO, irAoEspelho, lerRascunho, salvarRascunho } from "@/src/draft";

export default function NovaProposta() {
  const sp = useLocalSearchParams<{ orc?: string; l?: string; lote?: string; cli?: string; restaurar?: string }>();
  const router = useRouter();
  const { user, can } = useAuth();
  const { options, leaves } = useLeaves();
  const clientes = useClientes();
  const [orcs, setOrcs] = useState<any[]>([]);
  const [f, setF] = useState(() => (sp.restaurar && lerRascunho("proposta")) || { cliente_id: sp.cli || "", orcamento_id: sp.orc || "", cenario: 0, loteamento_id: sp.l || "", lote_id: sp.lote || "", observacoes: "", corretor_id: "", parcelas_imob: undefined as any, parcelas_lot: undefined as any, dia_vencimento: undefined as any, primeiro_vencimento: undefined as any, data_financiamento: undefined as any, aplicar_desconto_tabela: undefined as boolean | undefined });
  const [lots, setLots] = useState<any[]>([]);
  const [val, setVal] = useState<any>(null);
  const [busy, setBusy] = useState(false);
  const resp = useCorretorResp();
  const carregarOrcs = useCallback(() => { api.get("/orcamentos").then(setOrcs).catch(() => {}); }, []);
  useEffect(() => { carregarOrcs(); }, [carregarOrcs]);
  useClienteCriado(carregarOrcs);
  useEffect(() => {
    let alive = true;
    setLots([]);
    if (f.loteamento_id) api.get("/lots", { loteamento_id: f.loteamento_id }).then((r) => alive && setLots(r.filter((x: any) => x.status === "disponivel" || [user?.id, f.corretor_id].includes(x.reserva?.corretor_id))));
    return () => { alive = false; };
  }, [f.loteamento_id, user?.id, f.corretor_id]);
  const orc = orcs.find((o) => o.id === f.orcamento_id);
  useEffect(() => { if (orc?.cliente_id && f.cliente_id !== orc.cliente_id) setF((x: any) => ({ ...x, cliente_id: orc.cliente_id })); }, [orc?.cliente_id]); // eslint-disable-line
  useEffect(() => { if (orc?.corretor_id && !f.corretor_id && resp.obrigatorio) setF((x: any) => ({ ...x, corretor_id: orc.corretor_id })); }, [orc?.corretor_id, resp.obrigatorio]); // eslint-disable-line
  const extra = { ...(f.parcelas_imob?.length ? { parcelas_imob: f.parcelas_imob } : {}), ...(f.parcelas_lot?.length ? { parcelas_lot: f.parcelas_lot } : {}), ...(f.aplicar_desconto_tabela === false && !f.orcamento_id ? { aplicar_desconto_tabela: false } : {}),
    ...(f.dia_vencimento ? { dia_vencimento: f.dia_vencimento } : {}), ...(f.data_financiamento ? { data_financiamento: f.data_financiamento } : {}) };
  const body = () => ({ corretor_id: f.corretor_id || null, ...(f.orcamento_id ? { orcamento_id: f.orcamento_id, cenario: Number(f.cenario), observacoes: f.observacoes, params: extra } : { cliente_id: f.cliente_id, loteamento_id: f.loteamento_id, lote_id: f.lote_id, params: extra, plano_id: val?.plano_id, observacoes: f.observacoes }) });
  const decide = can("propostas.decidir");
  const regras = leaves.find((l) => l.id === (orc?.loteamento_id || f.loteamento_id))?.regras;
  const ready = f.orcamento_id || (f.cliente_id && f.lote_id);
  const [validando, setValidando] = useState(false);
  const [valErro, setValErro] = useState("");
  const vSeq = useRef(0);
  // Recalcula sem apagar a tela: mantém o resultado anterior, mostra "calculando…" e, em erro, mantém os valores anteriores.
  useEffect(() => {
    if (!ready) { setVal(null); return undefined; }
    const seq = ++vSeq.current;
    const t = setTimeout(() => {
      setValidando(true);
      api.post("/propostas/validar", body()).then((r) => { if (seq === vSeq.current) { setVal(r); setValErro(""); } })
        .catch((e) => seq === vSeq.current && setValErro(e?.detail?.code === "lead_sem_cliente" ? "" : `Não foi possível recalcular: ${errMsg(e)} Valores anteriores mantidos.`))
        .finally(() => seq === vSeq.current && setValidando(false));
    }, 300);
    return () => clearTimeout(t);
  }, [f.orcamento_id, f.cenario, f.cliente_id, f.lote_id, f.loteamento_id, JSON.stringify(f.parcelas_imob || []), JSON.stringify(f.parcelas_lot || []), f.aplicar_desconto_tabela, f.dia_vencimento, f.primeiro_vencimento, f.data_financiamento, f.corretor_id]); // eslint-disable-line
  const emitir = async () => {
    setBusy(true);
    try {
      const d = await api.post("/propostas", body());
      toast.success(d.status === "emitida" ? `Proposta #${d.numero} aprovada, emitida e enviada por e-mail` : `Proposta #${d.numero} enviada para aprovação do gerente`);
      router.replace(`/proposta/${d.id}`);
    } catch (e) { toast.error(errMsg(e)); } finally { setBusy(false); }
  };
  const clienteOrcs = orcs.filter((o) => !f.cliente_id || o.cliente_id === f.cliente_id);
  const blocked = (resp.obrigatorio && !f.corretor_id) || !val || val.erros.length > 0 || val.faltantes.length > 0 || Math.abs(difImob(val?.resultado, f.parcelas_imob, regras)) >= 0.01 || Math.abs(difImob(val?.resultado, f.parcelas_lot, regras, "lot")) >= 0.01 || abaixoAtoUrba(val?.resultado, f.parcelas_lot, regras);
  return (
    <Screen back title="Emitir proposta" sub="Cliente, simulação salva ou lote do espelho. O sistema valida antes de gerar." testID="proposta-nova-page"
      footer={<Btn label={busy ? "Enviando…" : decide ? "Aprovar e emitir (venda)" : "Enviar para aprovação"} onPress={emitir} loading={busy} disabled={blocked} testID="proposta-emitir-btn" />}>
      <Card>
        <CorretorResp dados={resp} value={f.corretor_id} onChange={(v) => setF({ ...f, corretor_id: v })} testID="prop-corretor-select" />
        <ClienteSelect value={f.cliente_id} onChange={(v) => setF({ ...f, cliente_id: v, orcamento_id: "", parcelas_imob: undefined, parcelas_lot: undefined, dia_vencimento: undefined, primeiro_vencimento: undefined, data_financiamento: undefined })} clientes={clientes} testID="prop-cliente-select" />
        <Select label="Simulação salva (traz as condições)" value={f.orcamento_id} onChange={(v) => setF({ ...f, orcamento_id: v, cenario: 0, parcelas_imob: undefined, parcelas_lot: undefined, dia_vencimento: undefined, primeiro_vencimento: undefined, data_financiamento: undefined })} options={clienteOrcs.map((o) => ({ value: o.id, label: `#${o.numero} ${o.cliente_nome || "Sem cliente"} — ${o.loteamento_nome} ${o.quadra}/${o.lote}` }))} placeholder="(sem simulação — usar tabela vigente)" testID="prop-orcamento-select" />
        {!!orc && !orc.cliente_id && !!orc.lead_id && <Banner tone="warning" testID="prop-lead-converter">{`Esta simulação é do lead ${orc.cliente_nome}. Para emitir a proposta, transforme-o em cliente — os dados já cadastrados vêm preenchidos; complete só o que faltar.`}</Banner>}
        {!!orc && !orc.cliente_id && !!orc.lead_id && <Btn label="Transformar em cliente" onPress={() => router.push(`/pessoa/novo?tipo=cliente&lead=${orc.lead_id}&retorno=1` as any)} testID="prop-lead-converter-btn" />}
        {orc ? (
          <Select label="Usar este cenário na proposta" value={String(f.cenario)} onChange={(v) => setF({ ...f, cenario: Number(v), parcelas_imob: undefined, parcelas_lot: undefined, dia_vencimento: undefined, primeiro_vencimento: undefined, data_financiamento: undefined })} allowEmpty={false} options={orc.cenarios.map((c: any, i: number) => ({ value: String(i), label: c.nome || `Cenário ${i + 1}` }))} testID="prop-cenario-select" />
        ) : (
          <>
            <Select label="Loteamento" value={f.loteamento_id} onChange={async (v) => {
              if (v === f.loteamento_id) return;
              // Troca de loteamento: escolhe o lote no espelho (mantém o cliente); rascunho permite "Voltar à proposta".
              if (f.lote_id && !(await confirm("Trocar loteamento", AVISO_ESPELHO))) return;
              salvarRascunho("proposta", f);
              irAoEspelho(router, v, "proposta", f.cliente_id);
            }} options={options} testID="prop-loteamento-select" />
            <Select label="Lote" value={f.lote_id} onChange={(v) => setF({ ...f, lote_id: v, parcelas_imob: undefined, parcelas_lot: undefined, dia_vencimento: undefined, primeiro_vencimento: undefined, data_financiamento: undefined })} options={lots.map((x) => ({ value: x.id, label: `${x.quadra} · Lote ${x.lote} — ${brl(x.valor_final)}` }))} testID="prop-lote-select" />
          </>
        )}
        <Input label="Observações" multiline value={f.observacoes} onChange={(v) => setF({ ...f, observacoes: v })} testID="prop-obs-input" />
      </Card>
      <CalcStatus calculando={validando} erro={valErro} tid="prop" />
      {val && (
        <View style={[{ gap: 12 }, validando && { opacity: 0.7 }]}>
          {val.erros.length > 0 || val.faltantes.length > 0 ? (
            <Banner tone="error" testID="prop-validacao-erros">
              {val.erros.map((e: string) => <View key={e} style={s.row}><XCircle size={16} color={C.error} /><Text style={[s.p, s.flex, { color: C.error }]}>{e}</Text></View>)}
              {val.faltantes.length > 0 && <View style={s.row}><AlertTriangle size={16} color={C.error} /><Text style={[s.p, s.flex, { color: C.error }]}>Campos faltando no cadastro do cliente: {val.faltantes.join(", ")}.</Text></View>}
            </Banner>
          ) : <Banner tone="success" testID="prop-validacao-ok">Tudo certo: tabela vigente, lote, desconto e campos obrigatórios conferidos.</Banner>}
          <PropChecklist itens={val.checklist} />
          <CalcResult r={val.resultado} plano={orc ? orc.cenarios[f.cenario]?.plano_id : val.plano_id} onPlano={orc ? undefined : (id) => id !== val.plano_id && setVal({ ...val, plano_id: id })} compact />
          {!orc && val.resultado.descontos_tabela?.length > 0 && <DescTabela on={f.aplicar_desconto_tabela !== false} set={(v) => setF({ ...f, aplicar_desconto_tabela: v, parcelas_imob: undefined, parcelas_lot: undefined, dia_vencimento: undefined, primeiro_vencimento: undefined, data_financiamento: undefined })} />}
          <DatasPlano res={val.resultado} regras={regras} f={f} setF={setF} />
          <ParcelasImob res={val.resultado} regras={regras} value={f.parcelas_imob} dia={f.dia_vencimento} onChange={(v) => setF({ ...f, parcelas_imob: v, ...(qtdMudou(val.resultado, regras, f.parcelas_imob, v, "imob") ? { data_financiamento: undefined } : {}) })} />
          <ParcelasImob tipo="lot" res={val.resultado} regras={regras} value={f.parcelas_lot} dia={f.dia_vencimento} onChange={(v) => setF({ ...f, parcelas_lot: v, ...(qtdMudou(val.resultado, regras, f.parcelas_lot, v, "lot") ? { data_financiamento: undefined } : {}) })} />
        </View>
      )}
    </Screen>
  );
}

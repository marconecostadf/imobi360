import { useCallback, useEffect, useRef, useState } from "react";
import { Text, View } from "react-native";
import { useFocusEffect, useLocalSearchParams, useRouter } from "expo-router";
import { AlertTriangle, FileDown, Printer, Share2 } from "lucide-react-native";
import { api, errMsg, openFile, shareFile } from "@/src/api";
import { ImprimirBtn } from "@/src/components/Impressao";
import { useAuth } from "@/src/auth";
import { useClientes, useLoad } from "@/src/hooks";
import { ClienteSelect } from "@/src/components/ClienteSelect";
import { brl, fmtDate, fmtDateTime } from "@/src/format";
import { urlEspelho } from "@/src/draft";
import { C } from "@/src/theme";
import { Banner, Btn, Card, Loading, Screen, StatusPill, confirm, s } from "@/src/ui";
import { Recolhido, SimulacaoSalva } from "@/src/components/SimulacaoSalva";
import { toast } from "@/src/toast";
import { EnvioOrcamento, ReenvioBanner } from "@/src/components/EnvioOrcamento";

export const ORC_STATUS: Record<string, string> = { valido: "Válido", aguardando_desconto: "Aguardando autorização do gerente", desconto_recusado: "Recusado pelo gerente" };

/** Simulação salva sem cliente: o corretor associa depois a um cliente ou lead. */
function AssociarCliente({ o, onDone }: { o: any; onDone: () => void }) {
  const clientes = useClientes();
  const [leads, setLeads] = useState<any[]>([]);
  const [cli, setCli] = useState("");
  const [busy, setBusy] = useState(false);
  useEffect(() => { api.get("/orcamento-leads").then(setLeads).catch(() => {}); }, []);
  const salvar = async () => {
    setBusy(true);
    try {
      const d: any = await api.post(`/orcamentos/${o.id}/cliente`, cli.startsWith("lead:") ? { lead_id: cli.slice(5) } : { cliente_id: cli });
      toast.success(`Simulação associada a ${d?.cliente_nome || "cliente"}`); onDone();
    } catch (e) { toast.error(errMsg(e)); }
    setBusy(false);
  };
  return (
    <Card testID="orc-associar-cliente">
      <Text style={[s.p, s.bold]}>Simulação sem cliente</Text>
      <ClienteSelect value={cli} onChange={setCli} clientes={clientes} leads={leads} label="Associar a um lead ou cliente" testID="orc-associar-select" />
      <Btn label="Associar" onPress={salvar} loading={busy} disabled={!cli} testID="orc-associar-btn" />
    </Card>
  );
}

export default function OrcamentoDetalhe() {
  const { id, reenviar } = useLocalSearchParams<{ id: string; reenviar?: string }>();
  const { can } = useAuth();
  const router = useRouter();
  const [o, load] = useLoad(() => api.get(`/orcamentos/${id}`), [id]);
  // Ao voltar da edição (mesma simulação), recarrega para mostrar as condições e o histórico atualizados.
  const primeiro = useRef(true);
  useFocusEffect(useCallback(() => { if (primeiro.current) { primeiro.current = false; return; } load(); }, [load]));
  if (!o) return <Screen back title="Simulação"><Loading /></Screen>;
  const decidir = async (aprovar: boolean) => { try { await api.post(`/orcamentos/${id}/desconto`, { aprovar }); toast.success("Decisão registrada"); load(); } catch (e) { toast.error(errMsg(e)); } };
  const pdf = (share: boolean) => (share ? shareFile(`/orcamentos/${id}/pdf`, o.pdf_nome || `orcamento_${o.numero}.pdf`) : openFile(`/orcamentos/${id}/pdf`)).catch((e) => toast.error(errMsg(e)));
  const decide = can("orcamento.autorizar") || (can("desconto.aprovar") && !o.desconto_pedido?.criticas?.length);
  const travada = o.status !== "valido" && !decide; // PDF e impressão só depois da aprovação do pedido
  return (
    <Screen back title={`Simulação #${o.numero}`} sub={`${o.cliente_nome || "Sem cliente"} · ${o.loteamento_nome} · ${o.simulacao ? `SIMULAÇÃO POR VALOR – sem lote definido (${brl(o.valor_simulacao)})` : `${o.organizacao} ${o.quadra} Lote ${o.lote}`}`} onRefresh={load} testID="orcamento-detail">
      <View style={s.row}>
        <Btn small iconOnly style={s.flex} label="PDF" icon={<FileDown size={16} color={C.onBrandPrimary} />} disabled={travada} onPress={() => pdf(false)} testID="orcamento-pdf-btn" />
        <ImprimirBtn disabled={travada} small style={s.flex} path={`/imprimir/orcamento/${id}`} testID="orcamento-imprimir-btn" nomePdf={o.pdf_nome || `orcamento_${o.numero}.pdf`} />
        <Btn small iconOnly style={s.flex} variant="outline" label="Compartilhar PDF" icon={<Share2 size={16} color={C.onSurface} />} disabled={travada} onPress={() => pdf(true)} testID="orcamento-share-btn" />
      </View>
      {can("orcamento.criar") && !o.solicitacao_id && <Btn variant="outline" label="Editar" onPress={() => router.push(`/orcamento/novo?de=${id}`)} testID="orc-editar" />}
      {can("propostas.emitir") && o.status === "valido" && <Btn variant="outline" label="Emitir proposta" onPress={async () => { if (!o.simulacao) { router.push(`/proposta/nova?orc=${id}`); if (!o.cliente_id && o.lead_id) router.push(`/pessoa/novo?tipo=cliente&lead=${o.lead_id}&retorno=1` as any); return; } if (await confirm("Escolha o lote", "Esta é uma SIMULAÇÃO POR VALOR, sem lote definido. Para gerar proposta ou reserva, escolha o lote no espelho — o cálculo será refeito com o valor da tabela. Abrir o espelho?")) router.push(urlEspelho(o.loteamento_id, "orcamento", o.cliente_id || (o.lead_id ? `lead:${o.lead_id}` : undefined)) as any); }} testID="orc-emitir-proposta" />}
      {!!o.simulacao && <Banner testID="orc-simulacao-banner"><Text style={[s.p, s.bold, { color: C.warning }]}>Simulação por valor, sem lote definido. Para proposta ou reserva, escolha o lote.</Text></Banner>}
      {o.tabela_mudou && <Banner testID="orc-tabela-mudou"><View style={s.row}><AlertTriangle size={16} color={C.warning} /><Text style={[s.p, s.flex, { color: C.warning }]}>A tabela deste loteamento mudou desde a emissão. A simulação permanece válida até o vencimento.</Text></View></Banner>}
      <View style={s.row}>
        <StatusPill status={o.vencido ? "vendido" : o.status === "valido" ? "disponivel" : o.status === "aguardando_desconto" ? "reservado" : "vendido"} label={o.vencido ? "Vencido" : ORC_STATUS[o.status]} testID="orc-status" />
        {!o.vencido && <Text style={[s.p, s.muted, { fontSize: 12 }]} testID="orc-validade">válida até {fmtDate(o.validade)}</Text>}
      </View>
      {o.vencido && <Text style={[s.p, { color: C.error }]} testID="orc-vencido-aviso">Para gerar proposta, recalcule com a tabela vigente (Editar → Salvar).</Text>}
      {(o.status === "aguardando_desconto" || o.status === "desconto_recusado") && (
        <Banner tone={o.status === "desconto_recusado" ? "error" : undefined} testID="desconto-situacao"><View style={{ gap: 4 }}>
          {(o.desconto_pedido?.criticas || []).map((c: string) => <Text key={c} style={[s.p, s.bold]} testID="criticas-pedido">• {c}</Text>)}
          {!!o.desconto_pedido?.valor && <Text style={s.p} testID="desconto-solicitado">Desconto solicitado: <Text style={s.bold}>{brl(o.desconto_pedido.valor)} ({String(o.desconto_pedido.pct).replace(".", ",")}%)</Text>. Limite do corretor: {o.desconto_pedido.limite}.</Text>}
          {!!o.desconto_pedido?.valor_calculo && <Text style={s.p} testID="desconto-valor-informado">Valor informado: <Text style={s.bold}>{brl(o.desconto_pedido.valor_calculo)}</Text>. Valor do lote: {brl(o.desconto_pedido.valor_lote)}.</Text>}
          {!!o.desconto_pedido && <Text style={s.p}>Pedido por {o.desconto_pedido.por} em {fmtDateTime(o.desconto_pedido.em)}.</Text>}
          <Text style={s.p}>{o.status === "desconto_recusado" ? `Pedido recusado${o.desconto_decisao?.por ? ` por ${o.desconto_decisao.por}` : ""}. Toque em Editar e ${o.desconto_pedido?.criticas?.length ? "ajuste a simulação" : "informe um desconto menor"}.` : "Baixar, imprimir e enviar ficam liberados depois da aprovação do gerente."}</Text>
        </View></Banner>
      )}
      {o.status === "aguardando_desconto" && decide && (
        <View style={s.row}>
          <Btn style={s.flex} small label={o.desconto_pedido?.criticas?.length ? "Autorizar" : "Aprovar desconto"} onPress={() => decidir(true)} testID="orc-aprovar-desconto" />
          <Btn style={s.flex} small variant="outline" label="Recusar" onPress={() => decidir(false)} testID="orc-recusar-desconto" />
        </View>
      )}
      {can("orcamento.criar") && !o.cliente_id && !o.lead_id && !o.solicitacao_id && <AssociarCliente o={o} onDone={load} />}
      <ReenvioBanner o={o} forcar={reenviar === "1"} onSent={() => { router.setParams({ reenviar: undefined } as any); load(); }} />
      {o.status === "valido" && <EnvioOrcamento key={JSON.stringify(o.envio_status)} o={o} />}
      {o.cenarios.map((c: any, i: number) => <SimulacaoSalva key={i} r={c.resultado} plano={c.plano_id} titulo={c.nome} />)}
      {(o.historico?.length > 0 || o.editado_por_nome) && (
        <Recolhido titulo={`Histórico de edições${o.historico?.length ? ` (${o.historico.length})` : ""}`} testID="orc-historico">
          {!!o.updated_at && <Text style={[s.p, s.muted]} testID="orc-historico-ultima">Última edição: {fmtDateTime(o.updated_at)}{o.editado_por_nome ? ` por ${o.editado_por_nome}` : ""}</Text>}
          {(o.historico || []).map((h: any, i: number) => <Text key={i} style={s.p} testID={`orc-historico-${i}`}>{fmtDateTime(h.data)} · {h.descricao}</Text>)}
        </Recolhido>
      )}
    </Screen>
  );
}

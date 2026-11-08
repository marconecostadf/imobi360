import { useEffect, useState } from "react";
import { Text, View } from "react-native";
import { useLocalSearchParams, useRouter } from "expo-router";
import { AlertTriangle, XCircle } from "lucide-react-native";
import { api, errMsg } from "@/src/api";
import { useAuth } from "@/src/auth";
import { useClientes, useLeaves } from "@/src/hooks";
import { brl } from "@/src/format";
import { C } from "@/src/theme";
import { Banner, Btn, Card, Input, Screen, Select, s, confirm } from "@/src/ui";
import { CalcResult } from "@/src/components/CalcResult";
import { toast } from "@/src/toast";
import { AVISO_ESPELHO, irAoEspelho, lerRascunho, salvarRascunho } from "@/src/draft";

export default function NovaProposta() {
  const sp = useLocalSearchParams<{ orc?: string; l?: string; lote?: string; cli?: string; restaurar?: string }>();
  const router = useRouter();
  const { user } = useAuth();
  const { options } = useLeaves();
  const clientes = useClientes();
  const [orcs, setOrcs] = useState<any[]>([]);
  const [f, setF] = useState(() => (sp.restaurar && lerRascunho("proposta")) || { cliente_id: sp.cli || "", orcamento_id: sp.orc || "", cenario: 0, loteamento_id: sp.l || "", lote_id: sp.lote || "", observacoes: "" });
  const [lots, setLots] = useState<any[]>([]);
  const [val, setVal] = useState<any>(null);
  const [busy, setBusy] = useState(false);
  useEffect(() => { api.get("/orcamentos").then(setOrcs).catch(() => {}); }, []);
  useEffect(() => {
    let alive = true;
    setLots([]);
    if (f.loteamento_id) api.get("/lots", { loteamento_id: f.loteamento_id }).then((r) => alive && setLots(r.filter((x: any) => x.status === "disponivel" || x.reserva?.corretor_id === user?.id)));
    return () => { alive = false; };
  }, [f.loteamento_id, user?.id]);
  const orc = orcs.find((o) => o.id === f.orcamento_id);
  const body = () => (f.orcamento_id ? { orcamento_id: f.orcamento_id, cenario: Number(f.cenario), observacoes: f.observacoes } : { cliente_id: f.cliente_id, loteamento_id: f.loteamento_id, lote_id: f.lote_id, params: {}, plano_id: val?.plano_id, observacoes: f.observacoes });
  const ready = f.orcamento_id || (f.cliente_id && f.lote_id);
  useEffect(() => {
    let alive = true;
    setVal(null);
    if (!ready) return undefined;
    // Ignora validações que chegam depois de trocar o produto/lote.
    api.post("/propostas/validar", body()).then((r) => alive && setVal(r)).catch((e) => alive && toast.error(errMsg(e)));
    return () => { alive = false; };
  }, [f.orcamento_id, f.cenario, f.cliente_id, f.lote_id, f.loteamento_id]); // eslint-disable-line
  const emitir = async () => {
    setBusy(true);
    try {
      const d = await api.post("/propostas", body());
      toast.success(`Proposta #${d.numero} emitida e enviada por e-mail`);
      router.replace(`/proposta/${d.id}`);
    } catch (e) { toast.error(errMsg(e)); } finally { setBusy(false); }
  };
  const clienteOrcs = orcs.filter((o) => !f.cliente_id || o.cliente_id === f.cliente_id);
  const blocked = !val || val.erros.length > 0 || val.faltantes.length > 0;
  return (
    <Screen back title="Emitir proposta" sub="Cliente, orçamento salvo ou lote do espelho. O sistema valida antes de gerar." testID="proposta-nova-page"
      footer={<Btn label={busy ? "Gerando…" : "Gerar PDFs e enviar"} onPress={emitir} loading={busy} disabled={blocked} testID="proposta-emitir-btn" />}>
      <Card>
        <Select label="Cliente" value={f.cliente_id} onChange={(v) => setF({ ...f, cliente_id: v, orcamento_id: "" })} options={clientes.map((c) => ({ value: c.id, label: c.nome }))} testID="prop-cliente-select" />
        <Select label="Orçamento salvo (traz as condições)" value={f.orcamento_id} onChange={(v) => setF({ ...f, orcamento_id: v, cenario: 0 })} options={clienteOrcs.map((o) => ({ value: o.id, label: `#${o.numero} ${o.cliente_nome} — ${o.loteamento_nome} ${o.quadra}/${o.lote}` }))} placeholder="(sem orçamento — usar tabela vigente)" testID="prop-orcamento-select" />
        {orc ? (
          <Select label="Cenário" value={String(f.cenario)} onChange={(v) => setF({ ...f, cenario: Number(v) })} allowEmpty={false} options={orc.cenarios.map((c: any, i: number) => ({ value: String(i), label: c.nome || `Cenário ${i + 1}` }))} testID="prop-cenario-select" />
        ) : (
          <>
            <Select label="Loteamento" value={f.loteamento_id} onChange={async (v) => {
              if (v === f.loteamento_id) return;
              // Troca de loteamento: escolhe o lote no espelho (mantém o cliente); rascunho permite "Voltar à proposta".
              if (f.lote_id && !(await confirm("Trocar loteamento", AVISO_ESPELHO))) return;
              salvarRascunho("proposta", f);
              irAoEspelho(router, v, "proposta", f.cliente_id);
            }} options={options} testID="prop-loteamento-select" />
            <Select label="Lote" value={f.lote_id} onChange={(v) => setF({ ...f, lote_id: v })} options={lots.map((x) => ({ value: x.id, label: `${x.quadra} · Lote ${x.lote} — ${brl(x.valor_final)}` }))} testID="prop-lote-select" />
          </>
        )}
        <Input label="Observações" multiline value={f.observacoes} onChange={(v) => setF({ ...f, observacoes: v })} testID="prop-obs-input" />
      </Card>
      {val && (
        <>
          {val.erros.length > 0 || val.faltantes.length > 0 ? (
            <Banner tone="error" testID="prop-validacao-erros">
              {val.erros.map((e: string) => <View key={e} style={s.row}><XCircle size={16} color={C.error} /><Text style={[s.p, s.flex, { color: C.error }]}>{e}</Text></View>)}
              {val.faltantes.length > 0 && <View style={s.row}><AlertTriangle size={16} color={C.error} /><Text style={[s.p, s.flex, { color: C.error }]}>Campos faltando no cadastro do cliente: {val.faltantes.join(", ")}.</Text></View>}
            </Banner>
          ) : <Banner tone="success" testID="prop-validacao-ok">Tudo certo: tabela vigente, lote, desconto e campos obrigatórios conferidos.</Banner>}
          <CalcResult r={val.resultado} plano={orc ? orc.cenarios[f.cenario]?.plano_id : val.plano_id} onPlano={orc ? undefined : (id) => setVal({ ...val, plano_id: id })} compact />
        </>
      )}
    </Screen>
  );
}

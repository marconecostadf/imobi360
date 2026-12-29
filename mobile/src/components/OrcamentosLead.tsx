import { useState } from "react";
import { Pressable, Text, View } from "react-native";
import { useRouter } from "expo-router";
import { Calculator, FileText, MessageCircle } from "lucide-react-native";
import { api, errMsg } from "@/src/api";
import { toast } from "@/src/toast";
import { useAuth } from "@/src/auth";
import { brl, fmtDate } from "@/src/format";
import { C } from "@/src/theme";
import { Btn, H, Sheet, s } from "@/src/ui";
import { EnvioBadge, enviarWhats } from "@/src/components/EnvioOrcamento";

const STATUS: any = { valido: "Válido", aguardando_desconto: "Aguardando autorização", desconto_recusado: "Recusado pelo gerente" };

export const urlOrcar = (ld: any) => `/orcamento/novo?cli=${ld.cliente_id || `lead:${ld.id}`}`;
const valoresOrc = (o: any) => [...new Set((o.valores || []).filter((v: any) => v != null))].map((v: any) => brl(v)).join(" / ") || "—";
const podeEnviar = (o: any) => o.status === "valido" && !o.vencido;

/** Espelha frontend/src/components/OrcamentosLead.jsx: botão "Simular" com o lead já escolhido. */
export function OrcarBtn({ ld, testID = "lead-orcar-btn", small = true, onPress, label = "Simular" }: { ld: any; testID?: string; small?: boolean; onPress?: () => void; label?: string }) {
  const { can } = useAuth();
  const router = useRouter();
  if (!can("orcamento.criar")) return null;
  return <Btn small={small} variant="outline" label={label} icon={<Calculator size={15} color={C.onSurface} />} onPress={() => { onPress?.(); router.push(urlOrcar(ld) as any); }} testID={testID} style={{ alignSelf: "flex-start" }} />;
}

/** Card do kanban: "Simular" sem simulação; "Ver simulação" (1 → abre direto; 2+ → lista com "Nova simulação"). */
export function OrcarOuVer({ ld, testID }: { ld: any; testID: string }) {
  const router = useRouter();
  const [lista, setLista] = useState<any[] | null>(null);
  if (!ld.orc_n) return <OrcarBtn ld={ld} testID={testID} />;
  const ver = () => ld.orc_n === 1 ? router.push(`/orcamento/${ld.orc_id}` as any) : api.get(`/leads/${ld.id}`).then((r: any) => setLista(r.orcamentos || [])).catch((e) => toast.error(errMsg(e)));
  return (<>
    <Btn small variant="outline" label={`Ver simulação${ld.orc_n > 1 ? ` (${ld.orc_n})` : ""}`} icon={<FileText size={15} color={C.onSurface} />} onPress={ver} testID={`${testID}-ver`} style={{ alignSelf: "flex-start" }} />
    <Sheet visible={!!lista} onClose={() => setLista(null)} title={`Simulações de ${ld.nome}`} testID="crm-orc-lista">
      {(lista || []).map((o) => (
        <Pressable key={o.id} onPress={() => { setLista(null); router.push(`/orcamento/${o.id}` as any); }} style={{ borderWidth: 1, borderColor: C.border, borderRadius: 10, padding: 10, marginBottom: 6 }} testID={`crm-orc-lista-${o.id}`}>
          <Text style={s.bold}>Simulação #{o.numero} · {o.loteamento_nome}</Text>
          <Text style={s.p}>{fmtDate(o.created_at)} · {o.n_cenarios || 0} cenário(s)</Text>
        </Pressable>))}
      <OrcarBtn ld={ld} testID="crm-orc-lista-novo" label="Nova simulação" onPress={() => setLista(null)} />
    </Sheet>
  </>);
}

function ItemOrc({ o, tel, onSent, onOpen }: { o: any; tel?: string; onSent?: () => void; onOpen?: () => void }) {
  const router = useRouter();
  const { user } = useAuth();
  const [busy, setBusy] = useState(false);
  const reenviar = async () => { setBusy(true); if (await enviarWhats(o, tel || "", user)) onSent?.(); setBusy(false); };
  return (
    <View style={{ borderWidth: 1, borderColor: C.divider, borderRadius: 10, padding: 8, gap: 4 }} testID={`lead-orc-${o.id}`}>
      <Pressable onPress={() => { onOpen?.(); router.push(`/orcamento/${o.id}` as any); }} testID={`lead-orc-${o.id}-abrir`}>
        <Text style={s.bold}>#{o.numero} · {o.loteamento_nome} · {o.simulacao ? "Simulação por valor" : `Quadra ${o.quadra} Lote ${o.lote}`}</Text>
        <Text style={s.bold} testID={`lead-orc-${o.id}-valor`}>{valoresOrc(o)}</Text>
        <Text style={[s.p, s.muted]}>{fmtDate(o.created_at)} · {o.corretor_name} · {o.vencido ? "Vencido" : STATUS[o.status] || o.status}</Text>
      </Pressable>
      <View style={[s.row, { flexWrap: "wrap" }]}>
        <EnvioBadge e={o.envio} testID={`lead-orc-${o.id}-envio`} />
        {podeEnviar(o) && <Btn small variant="whatsapp" label="Reenviar" icon={<MessageCircle size={14} color="#FFFFFF" />} loading={busy} disabled={!tel} onPress={reenviar} testID={`lead-orc-${o.id}-reenviar`} />}
      </View>
    </View>
  );
}

export function OrcamentosLead({ lista, tel, onSent, onOpen }: { lista?: any[]; tel?: string; onSent?: () => void; onOpen?: () => void }) {
  return (
    <View style={{ gap: 6 }} testID="lead-orcamentos">
      <H>{`Simulações (${lista?.length || 0})`}</H>
      {!lista?.length ? <Text style={[s.p, s.muted]} testID="lead-orcamentos-vazio">Nenhuma simulação feita para este lead.</Text>
        : lista.map((o) => <ItemOrc key={o.id} o={o} tel={tel} onSent={onSent} onOpen={onOpen} />)}
      {!!lista?.some((o) => !podeEnviar(o)) && <Text style={[s.p, s.muted]}>Reenviar só aparece em simulações válidas e dentro da validade.</Text>}
    </View>
  );
}

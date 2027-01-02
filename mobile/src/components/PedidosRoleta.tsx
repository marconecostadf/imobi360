import { useCallback, useEffect, useState } from "react";
import { Text, View } from "react-native";
import { Check, LogOut, UserPlus, X } from "lucide-react-native";
import { api, errMsg } from "@/src/api";
import { useAuth } from "@/src/auth";
import { fmtDateTime } from "@/src/format";
import { C } from "@/src/theme";
import { Btn, Card, Empty, H, Input, Loading, P, Sheet, s } from "@/src/ui";
import { toast } from "@/src/toast";

// Corretor pede para participar de uma roleta em andamento; gerente autoriza; sai sozinho no fim do plantão — espelha frontend/src/components/PedidosRoleta.jsx
function useCarregar(url: string, vazio: any): [any, () => void] {
  const [d, setD] = useState<any>(null);
  const load = useCallback(() => { api.get(url).then(setD).catch(() => setD((x: any) => x || vazio)); }, [url]); // eslint-disable-line
  useEffect(() => { load(); const t = setInterval(load, 30000); return () => clearInterval(t); }, [load]);
  return [d, load];
}

function useAcao(load: () => void): [(url: string, body: any, msg: string) => Promise<boolean>, boolean] {
  const [ocupado, setOcupado] = useState(false);
  const acao = async (url: string, body: any, msg: string) => {
    setOcupado(true);
    try { await api.post(url, body); toast.success(msg); return true; } catch (e) { toast.error(errMsg(e)); return false; } finally { setOcupado(false); load(); }
  };
  return [acao, ocupado];
}

const ETIQUETA: Record<string, [string, string]> = { participando: ["Você está participando", "#065F46"], pendente: ["Aguardando o gerente", "#92400E"], bloqueada: ["Indisponível", C.muted] };

export function EscolherRoleta() {
  const [d, load] = useCarregar("/roleta-pedidos/roletas", []);
  const [acao, ocupado] = useAcao(load);
  const [sel, setSel] = useState<any>(null);
  const [motivo, setMotivo] = useState("");
  if (!d) return <Loading />;
  const pedir = async () => { if (await acao("/roleta-pedidos", { roleta_id: sel.id, motivo }, "Pedido enviado ao gerente")) { setSel(null); setMotivo(""); } };
  return (
    <View style={{ gap: 12 }} testID="escolher-roleta">
      <H>Participar da roleta</H>
      <P muted>Escolha uma roleta em andamento. O gerente recebe o pedido e, se autorizar, você participa até o fim do plantão e sai sozinho(a).</P>
      {!d.length && <Empty>Nenhuma roleta em andamento agora.</Empty>}
      {d.map((r: any) => {
        const et = ETIQUETA[r.situacao];
        return (
          <Card key={r.id} testID={`roleta-aberta-${r.id}`} style={r.situacao === "participando" ? { borderColor: "#34D399" } : undefined}>
            <H>{r.nome}</H>
            <P>{r.produto_nome} · {r.h24 ? <Text style={s.bold}>Roleta 24 horas</Text> : <>em andamento até <Text style={s.bold}>{r.ate}</Text></>}</P>
            {et && <Text style={[s.p, s.bold, { color: et[1] }]} testID={`roleta-situacao-${r.id}`}>{et[0]}</Text>}
            {!!r.motivo && <P muted>{r.motivo}</P>}
            {r.situacao === "livre" && <Btn label="Pedir para participar" icon={<UserPlus size={18} color={C.onBrandPrimary} />} onPress={() => setSel(r)} testID={`roleta-pedir-${r.id}`} />}
            {!!r.pedido_id && <Btn variant="outline" disabled={ocupado} label={r.situacao === "pendente" ? "Cancelar pedido" : "Sair da roleta"} icon={r.situacao === "pendente" ? <X size={18} color={C.onSurface} /> : <LogOut size={18} color={C.onSurface} />}
              onPress={() => acao(`/roleta-pedidos/${r.pedido_id}/sair`, {}, r.situacao === "pendente" ? "Pedido cancelado" : "Você saiu da roleta")} testID={`roleta-desistir-${r.id}`} />}
          </Card>
        );
      })}
      <Sheet visible={!!sel} onClose={() => setSel(null)} title={`Participar da roleta ${sel?.nome || ""}`} testID="roleta-pedido-dialog">
        <P>O gerente vai receber o seu pedido. Se autorizar, você recebe leads desta roleta até <Text style={s.bold}>{sel?.ate}</Text>.</P>
        <Input label="Motivo (opcional)" value={motivo} onChange={setMotivo} maxLength={300} testID="roleta-pedido-motivo" />
        <Btn label="Enviar pedido" loading={ocupado} onPress={pedir} testID="roleta-pedido-enviar" />
      </Sheet>
    </View>
  );
}

/** Gerente: pedidos esperando resposta e quem está na roleta por autorização. resumo = só os pendentes (painel inicial). */
export function PedidosRoleta({ resumo, onCount }: { resumo?: boolean; onCount?: (n: number) => void }) {
  const [d, load] = useCarregar("/roleta-pedidos", { pendentes: [], na_roleta: [] });
  const [acao, ocupado] = useAcao(load);
  const [recusar, setRecusar] = useState<any>(null);
  const [motivo, setMotivo] = useState("");
  const n = d?.pendentes.length || 0;
  useEffect(() => { onCount?.(n); }, [n]); // eslint-disable-line
  if (!d || (resumo && !n)) return null;
  const nao = async () => { await acao(`/roleta-pedidos/${recusar.id}/decidir`, { aprovar: false, motivo }, "Corretor avisado"); setRecusar(null); setMotivo(""); };
  return (
    <View style={{ gap: 12 }} testID="roleta-pedidos">
      <H>Pedidos para entrar na roleta</H>
      {!n && <Empty>Nenhum pedido esperando resposta.</Empty>}
      {d.pendentes.map((p: any) => (
        <Card key={p.id} style={{ borderColor: "#FBBF24", borderWidth: 2, backgroundColor: "#FFFBEB" }} testID={`roleta-pedido-${p.id}`}>
          <H>{p.corretor_nome}</H>
          <P>Roleta <Text style={s.bold}>{p.roleta_nome}</Text>, até <Text style={s.bold}>{p.ate}</Text></P>
          {!!p.motivo && <P>Motivo: {p.motivo}</P>}
          <P muted>Pedido em {fmtDateTime(p.pedido_em)}</P>
          <Btn label="Autorizar" disabled={ocupado} icon={<Check size={18} color={C.onBrandPrimary} />} onPress={() => acao(`/roleta-pedidos/${p.id}/decidir`, { aprovar: true }, `${p.corretor_nome} está na roleta`)} testID={`roleta-pedido-autorizar-${p.id}`} />
          <Btn variant="outline" label="Não autorizar" disabled={ocupado} icon={<X size={18} color={C.onSurface} />} onPress={() => setRecusar(p)} testID={`roleta-pedido-recusar-${p.id}`} />
        </Card>))}
      {!resumo && d.na_roleta.length > 0 && <Card testID="roleta-autorizados"><H>Na roleta agora, por autorização</H>
        {d.na_roleta.map((p: any) => <View key={p.id} style={{ gap: 6, borderTopWidth: 1, borderTopColor: C.divider, paddingTop: 8 }}><P><Text style={s.bold}>{p.corretor_nome}</Text> · {p.roleta_nome} · sai às <Text style={s.bold}>{p.ate}</Text></P>
          <Btn small variant="outline" label="Retirar agora" disabled={ocupado} icon={<LogOut size={16} color={C.onSurface} />} onPress={() => acao(`/roleta-pedidos/${p.id}/sair`, {}, `${p.corretor_nome} saiu da roleta`)} testID={`roleta-autorizado-retirar-${p.id}`} /></View>)}</Card>}
      <Sheet visible={!!recusar} onClose={() => setRecusar(null)} title={`Não autorizar ${recusar?.corretor_nome || ""}`} testID="roleta-recusar-dialog">
        <Input label="Motivo (opcional, o corretor vê)" value={motivo} onChange={setMotivo} maxLength={300} testID="roleta-recusar-motivo" />
        <Btn variant="danger" label="Não autorizar" loading={ocupado} onPress={nao} testID="roleta-recusar-confirmar" />
      </Sheet>
    </View>
  );
}

export function AbaRoleta({ onCount }: { onCount?: (n: number) => void }) {
  const { user, can } = useAuth();
  return <View style={{ gap: 20 }}>{can("roleta.autorizar") && <PedidosRoleta onCount={onCount} />}{["CORRETOR", "SUPERVISOR"].includes(user?.role || "") && can("leads.ver") && <EscolherRoleta />}</View>;
}

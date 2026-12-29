import { useState } from "react";
import { Text } from "react-native";
import { Trash2 } from "lucide-react-native";
import { api, errMsg } from "@/src/api";
import { useAuth } from "@/src/auth";
import { C } from "@/src/theme";
import { Btn, P, Select, Sheet, s } from "@/src/ui";
import { toast } from "@/src/toast";

const n = (q: number, um: string, varios: string) => `${q} ${q === 1 ? um : varios}`;

/** Quem pode ser excluído por quem (o servidor confere de novo, inclusive a equipe). */
const podeExcluir = (me: any, u: any) => u.id !== me?.id && u.role !== "ADMIN" && !(u.role === "GERENTE_ADM" && me?.perfil === "GERENTE_ADM")
  && (me?.role === "ADMIN" || ["SUPERVISOR", "CORRETOR", "SDR", "CONTROLADOR_CHAVES"].includes(u.role));

/** Excluir usuário: some das listas e perde o acesso; leads e clientes passam para quem for escolhido. */
export function ExcluirUsuario({ u, onDone }: { u: any; onDone: () => void }) {
  const { user: me, can, meta } = useAuth();
  const [p, setP] = useState<any>(null);
  const [dest, setDest] = useState("");
  const [busy, setBusy] = useState(false);
  if (!can("usuarios.excluir") || !podeExcluir(me, u)) return null;
  const abrir = async () => {
    try { const d = await api.get(`/users/${u.id}/exclusao`); setDest(""); setP(d); } catch (e) { toast.error(errMsg(e)); }
  };
  const excluir = async () => {
    setBusy(true);
    try { await api.post(`/users/${u.id}/excluir`, { destino_id: dest || null }); toast.success(`${u.name} foi excluído(a)`); setP(null); onDone(); } catch (e) { toast.error(errMsg(e)); } finally { setBusy(false); }
  };
  const c = p?.contagem;
  const carteira = c ? [c.leads && n(c.leads, "lead", "leads"), c.clientes && n(c.clientes, "cliente", "clientes"), c.agendamentos && n(c.agendamentos, "agendamento", "agendamentos")].filter(Boolean).join(", ") : "";
  const posse = c ? [c.chaves && n(c.chaves, "retirada de chaves em aberto", "retiradas de chaves em aberto"), c.materiais && n(c.materiais, "material", "materiais")].filter(Boolean).join(" e ") : "";
  return (
    <>
      <Btn small variant="ghost" label="Excluir usuário" icon={<Trash2 size={14} color={C.error} />} onPress={abrir} testID={`user-excluir-${u.id}`} style={{ alignSelf: "flex-start" }} />
      <Sheet visible={!!p} onClose={() => { if (!busy) setP(null); }} title={`Excluir ${u.name}?`} testID="excluir-usuario-dialog">
        <P>O usuário perde o acesso na hora e sai das listas, da roleta e da escala. Vendas, propostas e histórico continuam registrados com o nome dele.</P>
        {!!p?.precisa_destino && <Text style={[s.p, s.bold]} testID="excluir-usuario-carteira">Hoje com ele: {carteira}.</Text>}
        {!!p?.precisa_destino && <Select label="Quem assume" value={dest} onChange={setDest} searchable options={p.destinos.map((d: any) => ({ value: d.id, label: `${d.name} (${meta?.role_label?.[d.role] || d.role})` }))} testID="excluir-usuario-destino" />}
        {c?.plantoes > 0 && <P>{n(c.plantoes, "plantão futuro ficará vago", "plantões futuros ficarão vagos")} na escala.</P>}
        {c?.equipe > 0 && <P>{n(c.equipe, "pessoa da equipe dele passa", "pessoas da equipe dele passam")} para o superior dele.</P>}
        {!!posse && <Text style={[s.p, s.bold, { color: C.warning }]} testID="excluir-usuario-posse">Atenção: ainda está com {posse}. Combine a devolução.</Text>}
        <Btn label={busy ? "Excluindo…" : "Excluir usuário"} loading={busy} disabled={!!p?.precisa_destino && !dest} onPress={excluir} style={{ backgroundColor: C.error, borderColor: C.error }} testID="excluir-usuario-confirmar" />
        <Btn variant="outline" label="Cancelar" onPress={() => setP(null)} testID="excluir-usuario-cancelar" />
      </Sheet>
    </>
  );
}

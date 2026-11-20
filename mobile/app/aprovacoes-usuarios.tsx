import { useState } from "react";
import { Text, View } from "react-native";
import { api, errMsg } from "@/src/api";
import { useAuth } from "@/src/auth";
import { useLoad } from "@/src/hooks";
import { maskCEP, maskCPF, maskPhone } from "@/src/format";
import { C } from "@/src/theme";
import { toast } from "@/src/toast";
import { ConviteCorretores } from "@/src/components/ConviteCorretores";
import { Btn, Card, Empty, H, Input, Loading, P, Screen, Select, Sheet, s } from "@/src/ui";

const SUP: Record<string, string[]> = { CORRETOR: ["SUPERVISOR", "GERENTE"], SDR: ["CORRETOR", "SUPERVISOR", "GERENTE"], SUPERVISOR: ["GERENTE"], GERENTE: ["DIRETOR"] };
const ACAO: Record<string, string> = { "usuario.cadastro_concluido": "Cadastro concluído", "usuario.autocadastro_aprovado": "Aprovado", "usuario.devolvido": "Devolvido", "usuario.autocadastro_recusado": "Recusado" };
const dBR = (x?: string) => (x ? new Date(x).toLocaleDateString("pt-BR") : "");

function Pedido({ u, sups, reload }: { u: any; sups: any[]; reload: () => void }) {
  const { meta, user } = useAuth();
  const [role, setRole] = useState(u.role || "CORRETOR");
  const [sup, setSup] = useState(u.superior_id || "");
  const [dlg, setDlg] = useState<"" | "devolver" | "recusar">("");
  const [motivo, setMotivo] = useState("");
  const act = async (fn: () => Promise<any>, msg: string) => { try { await fn(); toast.success(msg); setDlg(""); reload(); } catch (e) { toast.error(errMsg(e)); } };
  const roles = user?.role === "ADMIN" ? ["CORRETOR", "SDR", "SUPERVISOR", "GERENTE", "DIRETOR", "GERENTE_ADM"] : ["CORRETOR", "SDR", "SUPERVISOR"];
  const e = u.endereco || {};
  const completo = u.cadastro_completo === true && u.cadastro_status !== "devolvido";
  const incompleto = u.faltando?.length > 0;
  const minimos: string[] = u.minimos || [];
  const [confInc, setConfInc] = useState(false);
  const aprovar = () => act(() => api.post(`/users/${u.id}/aprovar`, { role, superior_id: sup || null }), incompleto ? "Usuário aprovado — completará o cadastro no primeiro acesso" : "Usuário aprovado");
  const L = (l: string, v: string) => <Text style={s.p}><Text style={s.muted}>{l}: </Text>{v || "—"}</Text>;
  return (
    <Card testID={`aprov-${u.id}`}>
      <Text style={s.bold}>{u.name}</Text>
      {incompleto && <Text style={{ alignSelf: "flex-start", backgroundColor: "#fee2e2", color: "#b91c1c", fontWeight: "700", fontSize: 11, paddingHorizontal: 8, paddingVertical: 2, borderRadius: 99 }} testID={`aprov-incompleto-${u.id}`}>CADASTRO INCOMPLETO</Text>}
      <P muted>{u.email} · enviado {dBR(u.cadastro_enviado_em || u.created_at)}</P>
      <Text style={[s.p, s.bold, { color: u.cadastro_status === "devolvido" ? C.error : completo ? C.warning : C.muted }]} testID={`aprov-status-${u.id}`}>{u.cadastro_status === "devolvido" ? `Devolvido: ${u.devolvido_motivo}` : completo ? "Aguardando aprovação" : "Aguardando aprovação (cadastro incompleto)"}</Text>
      {L("CPF", u.cpf ? maskCPF(u.cpf) : "")}{L("Nascimento", u.birth_date ? u.birth_date.split("-").reverse().join("/") : "")}{L("WhatsApp", u.phone || u.whatsapp || u.telefone ? maskPhone(String(u.phone || u.whatsapp || u.telefone)) : "")}
      {L("CRECI", u.creci)}{L("Pix", u.pix ? `${u.pix.tipo} ${u.pix.chave}` : "")}{L("Perfil de atendimento", [].concat(u.perfil_atendimento || []).join(", "))}
      {L("Endereço", [e.logradouro, e.numero, e.bairro, e.cidade, e.uf, e.cep && maskCEP(e.cep)].filter(Boolean).join(", "))}
      {u.faltando?.length > 0 && <Text style={[s.p, { color: C.error }]} testID={`aprov-faltando-${u.id}`}>Faltando: {u.faltando.join(", ")}</Text>}
      {minimos.length > 0 && <Text style={[s.p, s.bold, { color: C.error }]} testID={`aprov-minimos-${u.id}`}>Faltam dados mínimos para aprovar: {minimos.join(", ")}</Text>}
      {<View style={{ gap: 8 }}>
        <Select label="Perfil" value={role} allowEmpty={false} onChange={(v) => { setRole(v); setSup(""); }} options={roles.map((r) => ({ value: r, label: meta?.role_label?.[r] || r }))} testID={`aprov-role-${u.id}`} />
        <Select label="Superior imediato" value={sup} placeholder="—" onChange={setSup} testID={`aprov-sup-${u.id}`}
          options={sups.filter((x) => (SUP[role] || []).includes(x.role)).map((x) => ({ value: x.id, label: `${x.name} · ${meta?.role_label?.[x.role] || x.role}` }))} />
        <Btn label="Aprovar" disabled={minimos.length > 0} onPress={() => (incompleto ? setConfInc(true) : aprovar())} testID={`aprov-aprovar-${u.id}`} />
        {minimos.length > 0 && <Text style={[s.p, { color: C.error }]} testID={`aprov-minimos-motivo-${u.id}`}>Faltam dados mínimos para aprovar: {minimos.join(", ")}</Text>}
        <View style={s.row}>
          <Btn style={s.flex} small variant="outline" label="Devolver para correção" onPress={() => setDlg("devolver")} testID={`aprov-devolver-${u.id}`} />
          <Btn style={s.flex} small variant="danger" label="Recusar" onPress={() => setDlg("recusar")} testID={`aprov-recusar-${u.id}`} />
        </View>
      </View>}
      <Sheet visible={confInc} onClose={() => setConfInc(false)} title="Aprovar com cadastro incompleto" testID="aprov-incompleto-dialog">
        <P testID="aprov-incompleto-aviso">Este usuário será obrigado a completar o cadastro no primeiro acesso.</P>
        <Text style={[s.p, { color: C.error }]}>Faltando: {(u.faltando || []).join(", ")}</Text>
        <Btn label="Confirmar aprovação" onPress={() => { setConfInc(false); aprovar(); }} testID="aprov-incompleto-confirmar" />
        <Btn variant="outline" label="Cancelar" onPress={() => setConfInc(false)} testID="aprov-incompleto-cancelar" />
      </Sheet>
      <Sheet visible={!!dlg} onClose={() => setDlg("")} title={dlg === "devolver" ? "Devolver para correção" : "Recusar cadastro"} testID="aprov-dialog">
        {dlg === "devolver" ? <Input label="Motivo" multiline value={motivo} onChange={setMotivo} testID="aprov-motivo" /> : <P>O usuário perde o acesso. Confirmar?</P>}
        <Btn label="Confirmar" disabled={dlg === "devolver" && !motivo.trim()} testID="aprov-confirmar"
          onPress={() => act(() => (dlg === "devolver" ? api.post(`/users/${u.id}/devolver`, { motivo }) : api.post(`/users/${u.id}/recusar`)), dlg === "devolver" ? "Devolvido" : "Recusado")} />
      </Sheet>
    </Card>
  );
}

export default function AprovacoesUsuarios() {
  const [d, load] = useLoad(() => api.get("/usuarios/aprovacoes"), []);
  const [sups] = useLoad(() => api.get("/users/options").then((r: any[]) => r.filter((u) => u.active !== false && ["GERENTE", "SUPERVISOR", "DIRETOR", "CORRETOR"].includes(u.role))), []);
  return (
    <Screen back title="Aprovações de usuários" sub="Primeiro acesso: o usuário troca a senha, completa os dados e aguarda aqui a sua aprovação." onRefresh={load} testID="aprovacoes-page">
      <ConviteCorretores />
      {!d ? <Loading /> : <>
        {!d.pendentes.length ? <Empty testID="aprov-vazio">Nenhum cadastro pendente.</Empty> : d.pendentes.map((u: any) => <Pedido key={u.id} u={u} sups={sups || []} reload={load} />)}
        <H>Histórico</H>
        <Card testID="aprov-historico">{!d.historico.length ? <P muted>Sem registros.</P> : d.historico.map((h: any) => (
          <View key={h.id} style={{ paddingVertical: 6, borderTopWidth: 1, borderTopColor: C.border }}>
            <Text style={s.p}><Text style={s.bold}>{ACAO[h.action]}</Text> · {h.details?.nome || h.entity_id}</Text>
            <Text style={[s.p, s.muted, { fontSize: 12 }]}>{new Date(h.created_at).toLocaleString("pt-BR")} · por {h.actor_name}{h.details?.motivo || h.details?.role ? ` · ${h.details?.motivo || h.details?.role}` : ""}</Text>
          </View>
        ))}</Card>
      </>}
    </Screen>
  );
}

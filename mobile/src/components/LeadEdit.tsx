import { useState } from "react";
import { Alert, Text, View } from "react-native";
import { Lock, Pencil } from "lucide-react-native";
import { api, errMsg } from "@/src/api";
import { maskPhone } from "@/src/format";
import { LEAD_STATUS } from "@/src/leads";
import { C } from "@/src/theme";
import { Btn, Input, P, Select, Sheet, s } from "@/src/ui";
import { useAuth } from "@/src/auth";
import { useOrigens } from "@/src/components/EquipeCfg";
import { PhoneInput } from "@/src/components/PhoneInput";
import { toast } from "@/src/toast";

/** Editar lead: corretor (lead próprio, telefone com trava) e demais perfis conforme o alcance. */
export function EditarLeadBtn({ lid, onDone }: { lid: string; onDone?: () => void }) {
  const [d, setD] = useState<any>(null);
  const [f, setF] = useState<any>({});
  const { user } = useAuth();
  const podeOrigem = ["GERENTE", "DIRETOR", "ADMIN"].includes(user?.role || "");
  const origens = useOrigens(f.origem);
  const [prods, setProds] = useState<any[]>([]);
  const [ped, setPed] = useState<any>(null);
  const abrir = async () => {
    try {
      const r = await api.get(`/leads/${lid}/edicao`);
      const l = r.lead;
      setF({ ...l, telefone: maskPhone(l.telefone), produto_id: l.produto?.id || "" }); setD(r); setPed(null);
      if (!r.so_nome && !prods.length) setProds(await api.get("/produtos"));
    } catch (e) { toast.error(errMsg(e)); }
  };
  const sv = (k: string) => (v: any) => setF((x: any) => ({ ...x, [k]: v }));
  const salvar = async (confirmar = false): Promise<void> => {
    const body = d.so_nome ? { nome: f.nome } : { nome: f.nome, email: f.email || "", produto_id: f.produto_id, tipo_imovel: f.tipo_imovel || "", ...(podeOrigem ? { origem: f.origem || "" } : {}),
      confirmar_duplicado: confirmar, ...(d.telefone_bloqueado ? {} : { telefone: f.telefone }), ...(d.pode_status ? { status: f.status } : {}) };
    try {
      const r = await api.put(`/leads/${lid}/editar`, body);
      toast.success(r.alterados.length ? "Lead atualizado" : "Nada foi alterado"); setD(null); onDone?.();
    } catch (e: any) {
      if (e?.status === 409 && !confirmar && d.pode_status) {
        Alert.alert("Duplicidade", errMsg(e), [{ text: "Cancelar" }, { text: "Salvar mesmo assim", onPress: () => salvar(true) }]);
        return;
      }
      toast.error(errMsg(e));
    }
  };
  const pedir = async () => {
    try { await api.post(`/leads/${lid}/solicitar-telefone`, ped); toast.success("Pedido enviado ao gerente"); abrir(); } catch (e) { toast.error(errMsg(e)); }
  };
  return (
    <>
      <Btn variant="outline" label="Editar lead" icon={<Pencil size={16} color={C.onSurface} />} onPress={abrir} testID="lead-editar-btn" />
      <Sheet visible={!!d} onClose={() => setD(null)} title={d?.so_nome ? "Editar nome do lead" : "Editar lead"} testID="lead-editar-sheet">
        {!!d && <View style={{ gap: 10 }}>
          <Input label="Nome" value={f.nome} onChange={(v) => sv("nome")(v.toUpperCase())} autoCapitalize="characters" testID="lead-editar-nome" />
          {d.so_nome ? <P muted testID="lead-editar-so-nome">Você pode corrigir o nome somente hoje, no dia em que recebeu o lead.</P> : <>
            {d.telefone_bloqueado ? (
              <View style={{ backgroundColor: "#FFFBEB", borderRadius: 10, padding: 10 }} testID="lead-editar-tel-bloqueado">
                <Text style={{ fontWeight: "700", color: "#92400E" }}><Lock size={14} color="#92400E" /> {maskPhone(d.lead.telefone)}</Text>
                <P muted>{d.motivo_trava}</P>
                {d.pedido_telefone?.status === "pendente" ? <P testID="lead-pedido-tel-pendente">Pedido pendente com o gerente.</P>
                  : !ped && <Btn small variant="outline" label="Solicitar alteração do telefone" onPress={() => setPed({ telefone: "", motivo: "" })} testID="lead-solicitar-tel-btn" />}
              </View>
            ) : <PhoneInput label="Telefone / WhatsApp" value={f.telefone} onChange={sv("telefone")} testID="lead-editar-telefone" />}
            {!!ped && <View style={{ gap: 8 }} testID="lead-pedido-tel">
              <PhoneInput label="Novo telefone" value={ped.telefone} onChange={(v) => setPed({ ...ped, telefone: v })} testID="lead-pedido-tel-numero" />
              <Input label="Motivo" value={ped.motivo} onChange={(v) => setPed({ ...ped, motivo: v })} testID="lead-pedido-tel-motivo" />
              <Btn label="Enviar pedido ao gerente" onPress={pedir} testID="lead-pedido-tel-enviar" />
            </View>}
            <Input label="E-mail" value={f.email} onChange={sv("email")} keyboardType="email-address" autoCapitalize="none" testID="lead-editar-email" />
            <Select label="Produto de interesse" value={f.produto_id} onChange={sv("produto_id")} options={prods.map((p) => ({ value: p.id, label: p.nome }))} testID="lead-editar-produto" />
            <Input label="Tipo de imóvel" value={f.tipo_imovel} onChange={(v) => sv("tipo_imovel")(v.toUpperCase())} testID="lead-editar-tipo" />
            {podeOrigem ? <Select label="Origem" value={f.origem} onChange={sv("origem")} options={origens} testID="lead-editar-origem" />
              : <Text style={s.p} testID="lead-editar-origem-bloqueada">🔒 Origem: {f.origem || "—"} (só Gerente, Diretor e Administrador alteram)</Text>}
            {d.pode_status && <Select label="Status" value={f.status} onChange={sv("status")} options={Object.entries(LEAD_STATUS).map(([value, x]: any) => ({ value, label: x.label || x }))} testID="lead-editar-status" />}
          </>}
          <Btn label="Salvar alterações" onPress={() => salvar()} testID="lead-editar-salvar" />
        </View>}
      </Sheet>
    </>
  );
}

export function PedidoTelGerente({ ld, onDone }: { ld: any; onDone?: () => void }) {
  const p = ld.pedido_telefone;
  if (p?.status !== "pendente") return null;
  const go = async (aprovar: boolean, motivo = "") => {
    try { await api.post(`/leads/${ld.id}/pedido-telefone/decidir`, { aprovar, motivo }); toast.success(aprovar ? "Telefone alterado" : "Pedido recusado"); onDone?.(); }
    catch (e: any) {
      if (e?.status === 409) Alert.alert("Duplicidade", errMsg(e), [{ text: "Cancelar" }, { text: "Aprovar mesmo assim", onPress: () => go(true, "Aprovado ciente da duplicidade") }]);
      else toast.error(errMsg(e));
    }
  };
  return (
    <View style={{ backgroundColor: "#FFFBEB", borderRadius: 10, padding: 10, gap: 8 }} testID="lead-pedido-tel-gerente">
      <P>{p.por_nome} pediu para trocar o telefone para {maskPhone(p.telefone)}. Motivo: {p.motivo}</P>
      <Btn small label="Aprovar" onPress={() => go(true)} testID="lead-pedido-tel-aprovar" />
      <Btn small variant="outline" label="Recusar" onPress={() => go(false, "Recusado pelo gerente")} testID="lead-pedido-tel-recusar" />
    </View>
  );
}

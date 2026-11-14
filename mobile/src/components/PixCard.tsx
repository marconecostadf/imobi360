import { useState } from "react";
import { Text, View } from "react-native";
import { api, errMsg } from "@/src/api";
import { Btn, Card, H, Input, Select, s } from "@/src/ui";
import { useLoad } from "@/src/hooks";
import { toast } from "@/src/toast";

const TIPOS = [["cpf", "CPF"], ["cnpj", "CNPJ"], ["email", "E-mail"], ["telefone", "Telefone"], ["aleatoria", "Aleatória"]].map(([value, label]) => ({ value, label }));

export function PixCard({ alvo, proprio }: { alvo: any; proprio?: boolean }) {
  const [f, setF] = useState({ tipo: alvo.pix?.tipo || "cpf", chave: alvo.pix?.chave || "", titular: alvo.pix?.titular || alvo.name || "", titular_doc: alvo.pix?.titular_doc || alvo.cpf || "" });
  const [hist, reload] = useLoad(() => api.get(`/users/${alvo.id}/pix-historico`), [alvo.id]);
  const [busy, setBusy] = useState(false);
  const save = async () => {
    setBusy(true);
    try { await api.put(proprio ? "/me/pix" : `/users/${alvo.id}/pix`, f); toast.success("Chave Pix salva"); reload(); } catch (e) { toast.error(errMsg(e)); } finally { setBusy(false); }
  };
  return (
    <Card testID="pix-card">
      <H>Chave Pix (recebimento de comissões)</H>
      <Select label="Tipo da chave" value={f.tipo} allowEmpty={false} options={TIPOS} onChange={(v) => setF({ ...f, tipo: v })} testID="pix-tipo" />
      <Input label="Chave Pix" value={f.chave} onChange={(v) => setF({ ...f, chave: v })} testID="pix-chave" />
      <Input label="Nome do titular" value={f.titular} onChange={(v) => setF({ ...f, titular: v })} testID="pix-titular" />
      <Input label="CPF/CNPJ do titular" value={f.titular_doc} keyboardType="numeric" onChange={(v) => setF({ ...f, titular_doc: v })} testID="pix-titular-doc" />
      <Text style={[s.p, s.muted]}>O titular deve ser o próprio corretor. Toda alteração avisa o gerente e fica no histórico.</Text>
      <Btn label="Salvar chave Pix" onPress={save} loading={busy} testID="pix-salvar" />
      {!!hist?.length && <View testID="pix-historico">{hist.map((h: any, i: number) => <Text key={i} style={[s.p, s.muted]}>{new Date(h.em).toLocaleString("pt-BR")} · {h.por}: {h.de} → {h.para}</Text>)}</View>}
    </Card>
  );
}

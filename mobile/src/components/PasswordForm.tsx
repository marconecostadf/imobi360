import { useState } from "react";
import { Text, View } from "react-native";
import { Banner, Btn, Input, confirm, s } from "@/src/ui";
import { errMsg } from "@/src/api";
import { toast } from "@/src/toast";

export function PasswordForm({ onSubmit, askCurrent, currentLabel = "Senha atual" }: { onSubmit: (p: string, cur: string) => Promise<any>; askCurrent?: boolean; currentLabel?: string }) {
  const [cur, setCur] = useState("");
  const [p1, setP1] = useState("");
  const [p2, setP2] = useState("");
  const [busy, setBusy] = useState(false);
  const [ok, setOk] = useState(false);
  const submit = async () => {
    if (p1 !== p2) return toast.error("As senhas não conferem");
    if (!(await confirm("Nova senha", "Deseja realmente criar uma nova senha?"))) return;
    setBusy(true);
    try { await onSubmit(p1, cur); setCur(""); setP1(""); setP2(""); setOk(true); } catch (e) { toast.error(errMsg(e)); } finally { setBusy(false); }
  };
  return (
    <View style={{ gap: 14 }}>
      {ok && <Banner tone="success" testID="pw-sucesso"><Text style={[s.p, s.bold]}>Senha alterada com sucesso. A partir de agora entre com a NOVA senha.</Text></Banner>}
      {askCurrent && <Input label={currentLabel} value={cur} onChange={setCur} password testID="pw-current-input" />}
      <Input label="Nova senha" value={p1} onChange={setP1} password testID="pw-new-input" />
      <Input label="Confirmar nova senha" value={p2} onChange={setP2} password testID="pw-confirm-input" />
      <Text style={[s.p, s.muted]}>Mínimo 8 caracteres, com letras e números.</Text>
      <Btn label={busy ? "Salvando…" : "Salvar senha"} onPress={submit} loading={busy} disabled={!p1 || (askCurrent && !cur)} testID="pw-submit-btn" />
    </View>
  );
}


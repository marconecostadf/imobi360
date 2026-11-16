import { useState } from "react";
import { Text, View } from "react-native";
import { api, errMsg } from "@/src/api";
import { Btn, Card, H, Toggle, s } from "@/src/ui";
import { PixCampos, pixBloqueia, pixErro } from "@/src/components/PixCampos";
import { useAuth } from "@/src/auth";
import { useLoad } from "@/src/hooks";
import { toast } from "@/src/toast";


export function PixCard({ alvo, proprio, onSaved }: { alvo: any; proprio?: boolean; onSaved?: (pix: any) => void }) {
  const [f, setF] = useState({ tipo: alvo.pix?.tipo || "cpf", chave: alvo.pix?.chave || "", titular: alvo.pix?.titular || alvo.name || "", titular_doc: alvo.pix?.titular_doc || alvo.cpf || "" });
  const [hist, reload] = useLoad(() => api.get(`/users/${alvo.id}/pix-historico`), [alvo.id]);
  const [busy, setBusy] = useState(false);
  const { user, refresh } = useAuth() as any;
  const [lib, setLib] = useState(!!alvo.pix_liberado);
  const liberar = async (v: boolean) => { try { await api.put(`/pix-liberacao/usuario/${alvo.id}`, { liberado: v }); setLib(v); } catch (e) { toast.error(errMsg(e)); } };
  const save = async () => {
    setBusy(true);
    try {
      if (pixErro(f)) throw new Error(pixErro(f));
      const r: any = await api.put(proprio ? "/me/pix" : `/users/${alvo.id}/pix`, f);
      const d = r?.data ?? r;
      if (d?.pix) setF((x) => ({ ...x, ...d.pix }));
      toast.success(d?.sem_alteracao ? "Nenhuma alteração na chave Pix" : "Cadastro salvo com sucesso");
      reload();
      if (proprio) refresh?.(); else onSaved?.(d?.pix);
    } catch (e) { toast.error(errMsg(e)); } finally { setBusy(false); }
  };
  return (
    <Card testID="pix-card">
      <H>Chave Pix (recebimento de comissões)</H>
      <PixCampos v={f} set={(p) => setF((x) => ({ ...x, ...p }))} doc={alvo.cpf || alvo.cnpj} nome={alvo.name} isento={lib} prefix="pix" />
      {user?.role === "ADMIN" && !proprio && <Toggle label="Liberar titular diferente do cadastro (gerente master)" value={lib} onChange={liberar} testID="pix-liberar-titular" />}
      <Text style={[s.p, s.muted]}>O titular deve ser o próprio corretor. Toda alteração avisa o gerente e fica no histórico.</Text>
      <Btn label="Salvar chave Pix" onPress={save} loading={busy} disabled={pixBloqueia(f, alvo.cpf || alvo.cnpj, alvo.name, lib) || !!pixErro(f)} testID="pix-salvar" />
      {!!hist?.length && <View testID="pix-historico">{hist.map((h: any, i: number) => <Text key={i} style={[s.p, s.muted]}>{new Date(h.em).toLocaleString("pt-BR")} · {h.por}: {h.de} → {h.para}</Text>)}</View>}
    </Card>
  );
}

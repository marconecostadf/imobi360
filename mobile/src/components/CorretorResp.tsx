import { useEffect, useState } from "react";
import { View } from "react-native";
import { api, errMsg } from "@/src/api";
import { toast } from "@/src/toast";
import { useAuth } from "@/src/auth";
import { Btn, Input, P, Select, Sheet } from "@/src/ui";

type Dados = { obrigatorio: boolean; opcoes: { id: string; name: string }[] };

/** Gestor (gerente, supervisor, diretor, admin): corretores da equipe e se a escolha é obrigatória. Corretor: obrigatorio=false. */
export function useCorretorResp(ativo = true): Dados {
  const [d, setD] = useState<Dados>({ obrigatorio: false, opcoes: [] });
  useEffect(() => { if (ativo) api.get("/corretor-responsavel/opcoes").then(setD).catch(() => {}); }, [ativo]);
  return d;
}

/** "Corretor responsável": só para gestores. A venda fica no perfil do corretor escolhido (pode ser o próprio gestor). */
export function CorretorResp({ dados, value, onChange, testID = "corretor-resp-select" }: { dados: Dados; value?: string; onChange: (v: string) => void; testID?: string }) {
  const { user } = useAuth();
  if (!dados?.obrigatorio) return null;
  return (
    <View>
      <Select label="Corretor responsável (obrigatório)" value={value || ""} onChange={onChange} testID={testID} placeholder="Escolha de quem é a venda…" searchable
        options={dados.opcoes.map((u) => ({ value: u.id, label: u.id === user?.id ? `${u.name} (eu)` : u.name }))} />
      <P muted>A venda fica no perfil deste corretor. Pode ser você mesmo.</P>
    </View>
  );
}

/** Troca do corretor da venda na proposta (também depois de aprovada pela loteadora). */
export function TrocarCorretor({ p, onDone }: { p: any; onDone?: () => void }) {
  const dados = useCorretorResp();
  const [open, setOpen] = useState(false);
  const [cid, setCid] = useState<string>(p.corretor_id || "");
  const [motivo, setMotivo] = useState("");
  const [busy, setBusy] = useState(false);
  if (!dados.obrigatorio || p.status === "cancelada") return null;
  const go = async () => {
    setBusy(true);
    try {
      const d = await api.post(`/propostas/${p.id}/corretor`, { corretor_id: cid, motivo });
      toast.success(`Venda agora no perfil de ${d.corretor_nome}` + (d.comissoes_revisar ? ` · ${d.comissoes_revisar} comissão(ões) já liberada(s) marcada(s) para o financeiro revisar` : ""));
      setOpen(false); setMotivo("");
      onDone?.();
    } catch (e) { toast.error(errMsg(e)); } finally { setBusy(false); }
  };
  return (
    <>
      <Btn variant="outline" label="Trocar corretor" onPress={() => { setCid(p.corretor_id || ""); setOpen(true); }} testID="prop-trocar-corretor-btn" />
      <Sheet visible={open} onClose={() => setOpen(false)} title={`Corretor da venda – proposta nº ${p.numero}`} testID="prop-trocar-corretor-dialog">
        <P muted>A venda, a reserva, as parcelas e as comissões previstas passam para o corretor escolhido. Comissões já liberadas ou pagas ficam marcadas para o financeiro revisar.</P>
        <CorretorResp dados={dados} value={cid} onChange={setCid} testID="prop-trocar-corretor-select" />
        <Input label="Motivo (opcional)" value={motivo} onChange={setMotivo} testID="prop-trocar-corretor-motivo" />
        <Btn label="Confirmar" onPress={go} loading={busy} disabled={!cid || cid === p.corretor_id} testID="prop-trocar-corretor-confirmar" />
      </Sheet>
    </>
  );
}

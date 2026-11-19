import { useEffect, useState } from "react";
import { Pressable, Text } from "react-native";
import { AuthShell } from "@/src/components/AuthShell";
import { CadastroCorretor } from "@/src/components/CadastroCorretor";
import { api } from "@/src/api";
import { useAuth } from "@/src/auth";
import { toast } from "@/src/toast";
import { C } from "@/src/theme";
import { Banner, s } from "@/src/ui";

// Primeiro acesso obrigatório (todos os usuários): completar os dados; devolvido → mostra o motivo e reenviar.
export default function CompletarCadastro() {
  const { user, refresh, logout } = useAuth();
  const [op, setOp] = useState<any>(null);
  useEffect(() => { api.get("/me/cadastro-opcoes").then(setOp).catch(() => {}); }, []);
  if (!user) return null;
  const ativo = !user.pending && user.cadastro_status !== "devolvido";
  return (
    <AuthShell title="Complete seu cadastro" sub={ativo ? "Para continuar usando o sistema, complete os dados obrigatórios do seu cadastro." : "Antes de liberar o acesso, preencha todos os seus dados. Depois, o seu gerente analisa e aprova."} testID="completar-cadastro-page">
      {!!(user.devolvido_motivo || op?.motivo) && <Banner testID="completar-motivo"><Text style={s.p}><Text style={s.bold}>Cadastro devolvido para correção: </Text>{user.devolvido_motivo || op?.motivo}</Text></Banner>}
      {op?.faltando?.length > 0 && <Text style={[s.p, s.muted]} testID="completar-faltando">Faltam: {op.faltando.join(", ")}.</Text>}
      {op && <CadastroCorretor primeiroAcesso user={op.rascunho ? { ...user, ...op.rascunho, termos_aceitos_em: user.termos_aceitos_em } : user} onFoto={refresh} submitLabel={ativo ? "Salvar e continuar" : "Enviar para aprovação"}
        onDraft={(d) => { api.put("/me/cadastro-rascunho", d).catch(() => {}); }} onSave={async (d) => {
        const r: any = await api.post("/me/completar-cadastro", d);
        toast.success(r?.message || (ativo ? "Cadastro atualizado" : "Cadastro enviado para análise"));
        await refresh();
      }} />}
      <Pressable onPress={logout} testID="completar-logout" style={{ minHeight: 44, justifyContent: "center" }}><Text style={{ textAlign: "center", color: C.muted }}>Sair</Text></Pressable>
    </AuthShell>
  );
}

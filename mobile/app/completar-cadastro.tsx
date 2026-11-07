import { Pressable, Text } from "react-native";
import { AuthShell } from "@/src/components/AuthShell";
import { CadastroCorretor } from "@/src/components/CadastroCorretor";
import { api } from "@/src/api";
import { useAuth } from "@/src/auth";
import { toast } from "@/src/toast";
import { C } from "@/src/theme";

// Primeiro acesso do autocadastro: completar todos os dados antes de liberar qualquer tela.
export default function CompletarCadastro() {
  const { user, refresh, logout } = useAuth();
  if (!user) return null;
  return (
    <AuthShell title="Complete seu cadastro" sub="Antes de liberar o acesso, preencha todos os seus dados. Depois, o gerente master analisa o pedido." testID="completar-cadastro-page">
      <CadastroCorretor user={user} submitLabel="Enviar para aprovação" onSave={async (d) => {
        await api.post("/me/completar-cadastro", d);
        toast.success("Cadastro enviado para análise");
        await refresh();
      }} />
      <Pressable onPress={logout} testID="completar-logout" style={{ minHeight: 44, justifyContent: "center" }}><Text style={{ textAlign: "center", color: C.muted }}>Sair</Text></Pressable>
    </AuthShell>
  );
}

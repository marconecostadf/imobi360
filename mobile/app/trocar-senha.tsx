import { Pressable, Text } from "react-native";
import { AuthShell } from "@/src/components/AuthShell";
import { PasswordForm } from "@/src/components/PasswordForm";
import { api } from "@/src/api";
import { useAuth } from "@/src/auth";
import { toast } from "@/src/toast";
import { C } from "@/src/theme";

export default function TrocarSenha() {
  const { user, refresh, logout } = useAuth();
  return (
    <AuthShell title="Troque sua senha" sub="Por segurança, defina uma nova senha no primeiro acesso." testID="force-change-screen">
      <PasswordForm askCurrent={!user?.must_change_password} onSubmit={async (p, cur) => {
        await api.post("/auth/change-password", { ...(user?.must_change_password ? {} : { current_password: cur }), new_password: p });
        toast.success("Senha alterada");
        await refresh();
      }} />
      <Pressable onPress={logout} testID="force-change-logout" style={{ minHeight: 44, justifyContent: "center" }}><Text style={{ textAlign: "center", color: C.muted }}>Sair</Text></Pressable>
    </AuthShell>
  );
}

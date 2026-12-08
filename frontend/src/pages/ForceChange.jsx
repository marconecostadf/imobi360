import { toast } from "sonner";
import { api } from "@/lib/api";
import { useAuth } from "@/context/Auth";
import { AuthShell } from "@/pages/Login";
import { PasswordForm } from "@/pages/FirstAccess";

export default function ForceChange() {
  const { user, refresh, logout } = useAuth();
  return (
    <AuthShell title="Troque sua senha" sub="Por segurança, defina uma nova senha no primeiro acesso.">
      <div data-testid="force-change-screen">
        <PasswordForm askCurrent={!user?.must_change_password} onSubmit={async (p, cur) => {
          await api.post("/auth/change-password", { ...(user?.must_change_password ? {} : { current_password: cur }), new_password: p });
          toast.success("Senha alterada");
          await refresh();
        }} />
        <button onClick={logout} className="mt-4 w-full text-center text-sm text-muted-foreground hover:underline">Sair</button>
      </div>
    </AuthShell>
  );
}

import { useAuth } from "@/context/Auth";
import { Logo } from "@/components/Marca";

export default function BoasVindas({ children }) {
  const { user, meta } = useAuth();
  const nome = user.role === "ADMIN" && !user.name ? "Administrador" : user.name.split(" ")[0];
  const perfil = meta?.role_label?.[user.perfil || user.role] || user.role;
  const h = new Date().toLocaleDateString("pt-BR", { weekday: "long", day: "2-digit", month: "long" });
  const hoje = h.charAt(0).toUpperCase() + h.slice(1);
  return (
    <div data-testid="boas-vindas">
      <div className="-mx-4 -mt-6 mb-6 flex items-center justify-between gap-4 bg-[#0D3B2A] px-5 pb-6 pt-[max(1.25rem,env(safe-area-inset-top))] text-white sm:hidden" data-testid="boas-vindas-mobile">
        <div>
          <p className="font-display text-2xl font-bold" data-testid="boas-vindas-nome">Olá, {nome}</p>
          <p className="text-sm text-emerald-100/80" data-testid="boas-vindas-perfil">{perfil}</p>
          <p className="mt-1 text-xs text-amber-300">{hoje}</p>
        </div>
        <Logo escuro className="h-10 max-w-[110px]" testid="boas-vindas-logo" />
      </div>
      <div className="mb-6 hidden items-center justify-between gap-4 rounded-xl border bg-gradient-to-r from-emerald-50 to-transparent px-5 py-3 sm:flex" data-testid="boas-vindas-desktop">
        <div><p className="font-display text-lg font-semibold">Olá, {nome}</p><p className="text-xs text-muted-foreground">{perfil} · <span>{hoje}</span></p></div>
        {children}
      </div>
    </div>
  );
}

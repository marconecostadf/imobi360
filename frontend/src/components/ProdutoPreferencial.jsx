import { useCallback, useEffect, useState } from "react";
import { toast } from "sonner";
import { Star } from "lucide-react";
import { api, errMsg } from "@/lib/api";

// Produto preferencial do espelho (somente um, salvo no servidor) — espelhado em mobile/src/components/ProdutoPreferencial.tsx
export function usePreferencial() {
  const [st, setSt] = useState(null);
  useEffect(() => { api.get("/me/produto-preferencial").then((r) => { setSt(r.data); if (r.data.aviso) toast.warning(r.data.aviso, { id: "pref-aviso" }); }).catch(() => setSt({ id: null, permitidos: null })); }, []);
  const salvar = useCallback(async (id) => {
    try { const { data } = await api.put("/me/produto-preferencial", { id }); setSt(data); toast.success(id ? "Produto preferencial salvo" : "Produto preferencial removido"); } catch (e) { toast.error(errMsg(e)); }
  }, []);
  return { pref: st?.id || null, loaded: !!st, pode: (id) => !!id && (!st?.permitidos || st.permitidos.includes(id)), salvar };
}

export const ordenarPref = (options, pref) => {
  const p = options.find((o) => o.value === pref);
  return p ? [{ ...p, label: `★ ${p.label}` }, ...options.filter((o) => o.value !== pref)] : options;
};

export function EstrelaPref({ lid, pref, pode, salvar }) {
  const on = !!lid && pref === lid;
  const ok = pode(lid);
  return (
    <button type="button" disabled={!ok} onClick={() => salvar(on ? null : lid)} title={!ok ? "Você só pode escolher um produto que vende" : on ? "Remover produto preferencial" : "Definir como meu produto preferencial"}
      className={`flex h-9 items-center gap-1 rounded-full border px-3 text-xs font-semibold transition-colors disabled:cursor-not-allowed disabled:opacity-40 ${on ? "border-amber-400 bg-amber-50 text-amber-800" : "hover:bg-secondary"}`} data-testid="espelho-pref-estrela" aria-pressed={on}>
      <Star className={`h-4 w-4 ${on ? "fill-amber-400 text-amber-500" : ""}`} />{on ? "Meu produto preferencial" : "Definir como meu produto preferencial"}
    </button>
  );
}

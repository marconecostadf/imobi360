import { useCallback, useEffect, useState } from "react";
import { Pressable, Text } from "react-native";
import { Star } from "lucide-react-native";
import { api, errMsg } from "@/src/api";
import { C, F } from "@/src/theme";
import { toast } from "@/src/toast";

// Produto preferencial do espelho (somente um, salvo no servidor) — espelha frontend/src/components/ProdutoPreferencial.jsx
export function usePreferencial() {
  const [st, setSt] = useState<any>(null);
  useEffect(() => { api.get("/me/produto-preferencial").then((d: any) => { setSt(d); if (d.aviso) toast.info(d.aviso); }).catch(() => setSt({ id: null, permitidos: null })); }, []);
  const salvar = useCallback(async (id: string | null) => {
    try { const d = await api.put("/me/produto-preferencial", { id }); setSt(d); toast.success(id ? "Produto preferencial salvo" : "Produto preferencial removido"); } catch (e) { toast.error(errMsg(e)); }
  }, []);
  return { pref: (st?.id as string) || null, loaded: !!st, pode: (id?: string) => !!id && (!st?.permitidos || st.permitidos.includes(id)), salvar };
}

export const ordenarPref = (options: { value: string; label: string }[], pref: string | null) => {
  const p = options.find((o) => o.value === pref);
  return p ? [{ ...p, label: `★ ${p.label}` }, ...options.filter((o) => o.value !== pref)] : options;
};

export function EstrelaPref({ lid, pref, pode, salvar }: { lid: string; pref: string | null; pode: (id?: string) => boolean; salvar: (id: string | null) => void }) {
  const on = !!lid && pref === lid;
  const ok = pode(lid);
  return (
    <Pressable disabled={!ok} onPress={() => salvar(on ? null : lid)} hitSlop={8} accessibilityLabel={on ? "Remover produto preferencial" : "Definir como meu produto preferencial"} accessibilityState={{ selected: on, disabled: !ok }}
      style={{ opacity: ok ? 1 : 0.35, flexDirection: "row", alignItems: "center", gap: 4, paddingHorizontal: 6 }} testID="espelho-pref-estrela">
      <Star size={22} color={on ? "#F59E0B" : C.muted} fill={on ? "#FBBF24" : "transparent"} />
      {on && <Text style={{ fontFamily: F.bodyBold, fontSize: 11, color: "#92400E" }}>Preferido</Text>}
    </Pressable>
  );
}

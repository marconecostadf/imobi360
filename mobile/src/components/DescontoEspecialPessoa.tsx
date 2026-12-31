import { useState } from "react";
import { api, errMsg } from "@/src/api";
import { useAuth } from "@/src/auth";
import { Toggle } from "@/src/ui";
import { toast } from "@/src/toast";

const P = "desconto.especial";

/** Gerente liga ou desliga, só para esta pessoa, o desconto especial do Unique sem pedir autorização (o servidor confere a equipe). */
export function DescontoEspecialPessoa({ u, onDone }: { u: any; onDone?: (v: boolean) => void }) {
  const { user: me, can } = useAuth();
  const [on, setOn] = useState(!!u.permissoes_extras?.includes(P));
  if (!can("orcamento.autorizar") || u.id === me?.id || ["ADMIN", "GERENTE_ADM", "CONTROLADOR_CHAVES"].includes(u.role)) return null;
  const mudar = async (v: boolean) => {
    try { await api.put(`/users/${u.id}/desconto-especial`, { ligado: v }); setOn(v); toast.success(v ? "Liberado: dá desconto especial sem pedir, só com o alerta" : "Volta a pedir autorização para o desconto especial"); onDone?.(v); } catch (e) { toast.error(errMsg(e)); }
  };
  return <Toggle label="Desconto especial na simulação (Unique): autorizado, não precisa pedir ao gerente, só aparece o alerta" value={on} onChange={mudar} testID="user-desconto-especial" />;
}

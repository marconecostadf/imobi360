import { useState } from "react";
import { toast } from "sonner";
import { api, errMsg } from "@/lib/api";
import { useAuth } from "@/context/Auth";
import { Field } from "@/components/Kit";
import { Switch } from "@/components/ui/switch";

const P = "desconto.especial";

/** Gerente liga ou desliga, só para esta pessoa, o desconto especial do Unique sem pedir autorização (o servidor confere a equipe). */
export function DescontoEspecialPessoa({ u, onDone, className }) {
  const { user: me, can } = useAuth();
  const [on, setOn] = useState(!!u.permissoes_extras?.includes(P));
  const [busy, setBusy] = useState(false);
  if (!can("orcamento.autorizar") || u.id === me?.id || ["ADMIN", "GERENTE_ADM", "CONTROLADOR_CHAVES"].includes(u.role)) return null;
  const mudar = async (v) => {
    setBusy(true);
    try { await api.put(`/users/${u.id}/desconto-especial`, { ligado: v }); setOn(v); toast.success(v ? "Liberado: dá desconto especial sem pedir, só com o alerta" : "Volta a pedir autorização para o desconto especial"); onDone?.(v); } catch (e) { toast.error(errMsg(e)); } finally { setBusy(false); }
  };
  return (
    <Field label="Desconto especial na simulação (Unique)" className={className}>
      <div className="flex min-h-9 items-center gap-2"><Switch checked={on} disabled={busy} onCheckedChange={mudar} data-testid="user-desconto-especial" /><span className="text-sm">{on ? "Autorizado: não precisa pedir ao gerente, só aparece o alerta de desconto fora do padrão." : "Não autorizado: precisa pedir autorização ao gerente."}</span></div>
    </Field>
  );
}

import { useEffect, useState } from "react";
import { toast } from "sonner";
import { BellRing } from "lucide-react";
import { Button } from "@/components/ui/button";
import { ativarPush, estadoPush } from "@/lib/push";

export default function PushToggle() {
  const [est, setEst] = useState(estadoPush());
  useEffect(() => { setEst(estadoPush()); }, []);
  if (est === "unsupported") return null;
  const on = est === "granted";
  const ativar = async () => {
    try { await ativarPush(); toast.success("Notificações ativadas neste aparelho"); } catch (e) { toast.error(e.message); }
    setEst(estadoPush());
  };
  return (
    <Button size="sm" variant={on ? "ghost" : "outline"} onClick={ativar} data-testid="push-toggle-btn" title={on ? "Notificações ativas neste aparelho" : "Ativar notificações"}>
      <BellRing className={`h-4 w-4 ${on ? "text-emerald-600" : ""}`} /><span className="ml-1 hidden md:inline">{on ? "Push ativo" : "Ativar avisos"}</span>
    </Button>
  );
}

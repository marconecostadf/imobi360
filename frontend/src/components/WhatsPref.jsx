import { useEffect, useState } from "react";
import { toast } from "sonner";
import { MessageCircle } from "lucide-react";
import { api, errMsg } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Card, NativeSelect } from "@/components/Kit";
import { useAuth } from "@/context/Auth";

const CEL = [["auto", "Identificar automaticamente (app Android)"], ["whatsapp", "WhatsApp"], ["business", "WhatsApp Business"], ["perguntar", "Perguntar sempre"]];
const PC = [["web", "WhatsApp Web (navegador)"], ["app", "Aplicativo do WhatsApp instalado no computador"]];

// Seção "WHATSAPP QUE USO" – Meu perfil (próprio) e cadastro do usuário (Gerente/Administrador)
export function WhatsPrefCard({ alvo, proprio }) {
  const { refresh } = useAuth();
  const [p, setP] = useState(null);
  useEffect(() => {
    if (proprio) setP(alvo.whatsapp_pref || {});
    else api.get(`/users/${alvo.id}/whatsapp-pref`).then((r) => setP(r.data)).catch(() => setP({}));
  }, [alvo.id]); // eslint-disable-line
  if (!p) return null;
  const salvar = async () => {
    try {
      const { data } = await api.put(proprio ? "/me/whatsapp-pref" : `/users/${alvo.id}/whatsapp-pref`, { celular: p.celular || "auto", computador: p.computador || "web" });
      setP(data); toast.success("Preferência do WhatsApp salva"); if (proprio) refresh?.();
    } catch (e) { toast.error(errMsg(e)); }
  };
  return (
    <Card className="space-y-3 p-5" data-testid="whats-pref-card">
      <p className="flex items-center gap-2 font-semibold"><MessageCircle className="h-4 w-4 text-[#1fa855]" />WHATSAPP QUE USO</p>
      <div className="grid gap-3 md:grid-cols-2">
        <NativeSelect label="NO CELULAR" value={p.celular || "auto"} onChange={(v) => setP({ ...p, celular: v })} options={CEL.map(([value, label]) => ({ value, label }))} testid="whats-pref-celular" />
        <NativeSelect label="NO COMPUTADOR" value={p.computador || "web"} onChange={(v) => setP({ ...p, computador: v })} options={PC.map(([value, label]) => ({ value, label }))} testid="whats-pref-computador" />
      </div>
      <p className="text-xs text-muted-foreground" data-testid="whats-pref-obs">No app Android o sistema identifica os aplicativos instalados. No navegador/PWA do Android vale a escolha acima ("Identificar automaticamente" pergunta a cada envio). No iPhone, o aparelho escolhe qual WhatsApp abrir.</p>
      {p.atualizado_em && <p className="text-xs text-muted-foreground" data-testid="whats-pref-info">Gravado {p.origem === "deteccao" ? "pela identificação automática do app" : `por ${p.atualizado_por}`} em {new Date(p.atualizado_em).toLocaleString("pt-BR")}</p>}
      <Button onClick={salvar} data-testid="whats-pref-salvar">Salvar</Button>
    </Card>
  );
}

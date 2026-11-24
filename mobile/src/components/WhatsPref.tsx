import { useEffect, useState } from "react";
import { Platform } from "react-native";
import { api, errMsg } from "@/src/api";
import { useAuth } from "@/src/auth";
import { Btn, Card, P, Select } from "@/src/ui";
import { toast } from "@/src/toast";
import { setWhatsUser } from "@/src/whats";

const CEL = [["auto", "Identificar automaticamente (app Android)"], ["whatsapp", "WhatsApp"], ["business", "WhatsApp Business"], ["perguntar", "Perguntar sempre"]];
const PC = [["web", "WhatsApp Web (navegador)"], ["app", "Aplicativo do WhatsApp no computador"]];

export function WhatsPrefCard({ alvo, proprio }: { alvo: any; proprio?: boolean }) {
  const { refresh } = useAuth();
  const [p, setP] = useState<any>(null);
  useEffect(() => {
    if (proprio) setP(alvo.whatsapp_pref || {});
    else api.get(`/users/${alvo.id}/whatsapp-pref`).then(setP).catch(() => setP({}));
  }, [alvo.id]); // eslint-disable-line
  if (!p) return null;
  const salvar = async () => {
    try {
      const d = await api.put(proprio ? "/me/whatsapp-pref" : `/users/${alvo.id}/whatsapp-pref`, { celular: p.celular || "auto", computador: p.computador || "web" });
      setP(d); toast.success("Preferência do WhatsApp salva");
      if (proprio) { setWhatsUser({ ...alvo, whatsapp_pref: d }); refresh(); }
    } catch (e) { toast.error(errMsg(e)); }
  };
  return (
    <Card testID="whats-pref-card">
      <P style={{ fontWeight: "700" }}>WHATSAPP QUE USO</P>
      <Select label="NO CELULAR" value={p.celular || "auto"} onChange={(v) => setP({ ...p, celular: v })} allowEmpty={false} options={CEL.map(([value, label]) => ({ value, label }))} testID="whats-pref-celular" />
      <Select label="NO COMPUTADOR" value={p.computador || "web"} onChange={(v) => setP({ ...p, computador: v })} allowEmpty={false} options={PC.map(([value, label]) => ({ value, label }))} testID="whats-pref-computador" />
      <P muted testID="whats-pref-obs">{Platform.OS === "ios" ? "No iPhone, o aparelho escolhe qual WhatsApp abrir." : "No app Android, \"Identificar automaticamente\" verifica o WhatsApp e o WhatsApp Business instalados. No iPhone, o aparelho escolhe qual WhatsApp abrir."}</P>
      {!!p.atualizado_em && <P muted testID="whats-pref-info">Gravado {p.origem === "deteccao" ? "pela identificação automática" : `por ${p.atualizado_por}`} em {new Date(p.atualizado_em).toLocaleString("pt-BR")}</P>}
      <Btn label="Salvar" onPress={salvar} testID="whats-pref-salvar" />
    </Card>
  );
}

import { useState } from "react";
import { Linking, Platform } from "react-native";
import { FileSignature } from "lucide-react-native";
import { api, errMsg } from "@/src/api";
import { C } from "@/src/theme";
import { Btn } from "@/src/ui";
import { toast } from "@/src/toast";

/** Abre o termo de visita já preenchido (cliente, corretor, imóvel, data e hora) para o cliente assinar com o dedo na tela. */
export function TermoVisitaBtn({ leadId, agendaId, small, label = "Termo de visita (cliente assina)" }: { leadId?: string; agendaId?: string; small?: boolean; label?: string }) {
  const [busy, setBusy] = useState(false);
  const abrir = async () => {
    setBusy(true);
    try {
      const data = await api.post("/termos-visita", { lead_id: leadId || null, agenda_id: agendaId || null });
      if (Platform.OS === "web") window.location.assign(data.url); else await Linking.openURL(data.link);
    } catch (e) { toast.error(errMsg(e)); } finally { setBusy(false); }
  };
  return <Btn small={small} variant="outline" label={label} icon={<FileSignature size={small ? 14 : 16} color={C.onSurface} />} onPress={abrir} loading={busy} testID={`termo-visita-btn-${agendaId || leadId}`} />;
}

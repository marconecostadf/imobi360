import { useEffect, useState } from "react";
import { View } from "react-native";
import { api, errMsg } from "@/src/api";
import { Banner, Btn, P, confirm, s } from "@/src/ui";
import { toast } from "@/src/toast";

/** Espelha frontend/src/components/escala/Pendentes.jsx */
export const usePendentes = (ativo: boolean): [any[], () => void] => {
  const [l, setL] = useState<any[]>([]);
  const load = () => { if (ativo) api.get("/escalas-pendentes").then(setL).catch(() => setL([])); };
  useEffect(load, [ativo]); // eslint-disable-line
  return [l, load];
};

export const celulasPend = (l: any[]) => Object.assign({}, ...l.map((x) => x.celulas || {}));

export function PendentesBanner({ lista, onAplicado }: { lista: any[]; onAplicado?: () => void }) {
  const aplicar = async (c: any, confirmar = false): Promise<void> => {
    try { const d = await api.post(`/escalas/${c.copia_id}/aplicar`, { confirmar, motivo: "" }); toast.success(`Escala publicada atualizada: ${d.alteracoes} alteração(ões)`); onAplicado?.(); }
    catch (e: any) {
      const d = e?.detail;
      if (d?.code === "confirmar_publicacao") { if (await confirm("Atualizar mesmo assim?", `Alertas:\n• ${d.alertas.join("\n• ")}`)) return aplicar(c, true); return; }
      toast.error(errMsg(e));
    }
  };
  if (!lista.length) return null;
  return (
    <View style={{ gap: 6 }} testID="pendentes-banner">
      {lista.map((c) => (
        <Banner key={c.copia_id} testID={`pendentes-${c.origem_id}`}>
          <P style={s.bold} testID={`pendentes-txt-${c.origem_id}`}>Há alterações pendentes ({c.vagas_preenchidas} vaga(s) preenchida(s){c.vagas_abertas ? `, ${c.vagas_abertas} sem corretor` : ""}) – {c.nome}</P>
          <P muted>{c.pode_aplicar ? "Só valem na escala publicada depois de aplicar." : "Aguardando o Gerente Administrativo aplicar."}</P>
          {c.pode_aplicar && <Btn small label="Aplicar alterações" onPress={() => aplicar(c)} testID={`pendentes-aplicar-${c.origem_id}`} />}
        </Banner>
      ))}
    </View>
  );
}

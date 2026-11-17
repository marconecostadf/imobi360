import { useEffect, useState } from "react";
import { Text } from "react-native";
import { Download, RefreshCw } from "lucide-react-native";
import { api } from "@/src/api";
import { APP_VERSAO, PLATAFORMA, INSTRUCAO_APK, baixar, dataBR } from "@/src/versao";
import { Btn, P, Sheet, s } from "@/src/ui";

// Aba Conta: versão instalada x mais recente; Android baixa o APK da pasta fixa do Drive (mesma rotina do "Atualizar agora").
export function AtualizarVersaoSheet({ onClose }: { onClose: () => void }) {
  const [v, setV] = useState<any>(null);
  const [baixou, setBaixou] = useState(false);
  useEffect(() => { api.get("/app/versao", { plataforma: PLATAFORMA, versao: APP_VERSAO }).then((r: any) => setV(r || {})).catch(() => setV({})); }, []);
  const ult = v?.nova || v?.atual;
  const go = async () => { if (await baixar(ult)) setBaixou(true); };
  return (
    <Sheet visible onClose={onClose} title="Atualizar versão" testID="atualizar-versao-dialog">
      <Text style={s.p}>Versão instalada: <Text style={s.bold} testID="atualizar-versao-instalada">{APP_VERSAO}</Text></Text>
      <Text style={s.p}>Mais recente: <Text style={s.bold} testID="atualizar-versao-recente">{!v ? "verificando…" : ult ? `${ult.numero}${ult.publicada_em ? ` – publicada em ${dataBR(ult.publicada_em)}` : ""}` : APP_VERSAO}</Text></Text>
      <P muted>{v?.nova ? "Há uma versão nova disponível." : "Você já está na versão mais recente."} {PLATAFORMA === "android" ? INSTRUCAO_APK : ""}</P>
      {!!v && (PLATAFORMA !== "android" || ult) && <Btn label={baixou ? "Baixar de novo" : PLATAFORMA === "android" ? (v?.nova ? "Atualizar agora" : "Baixar o APK atual") : "Atualizar agora"}
        icon={PLATAFORMA === "android" ? <Download size={18} color="#fff" /> : <RefreshCw size={18} color="#fff" />} onPress={go} testID="atualizar-versao-agora" />}
      {!!v && PLATAFORMA === "android" && !ult && <P muted>Nenhuma versão cadastrada em Versões do App.</P>}
    </Sheet>
  );
}

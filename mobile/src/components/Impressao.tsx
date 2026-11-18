import { useState } from "react";
import { Text, View } from "react-native";
import { Printer } from "lucide-react-native";
import { errMsg, printPdf, shareFile, postPdf } from "@/src/api";
import { C } from "@/src/theme";
import { Btn, Sheet, s } from "@/src/ui";

// Impressão nativa (Android Print Framework/Mopria, AirPrint) — espelha frontend/src/components/Impressao.jsx
export const AJUDA: [string, string[]][] = [
  ["Celular Android", ["Abra Configurações → Dispositivos conectados → Preferências de conexão → Impressão.", "Ative o \"Serviço de impressão padrão\" ou instale o \"Mopria Print Service\" (ou o plugin da marca: HP, Epson, Canon, Brother) pela Play Store.", "O celular precisa estar no MESMO Wi-Fi do roteador onde a impressora está ligada — vale também para impressora ligada ao roteador por CABO.", "Se a impressora não aparecer: no serviço de impressão, toque em \"Adicionar impressora\" → \"Adicionar por endereço IP\" e digite o IP da impressora (veja no painel/relatório de configuração da impressora ou no roteador)."]],
  ["iPhone / iPad", ["Use uma impressora compatível com AirPrint na mesma rede Wi-Fi (por Wi-Fi ou cabo no roteador).", "Toque em IMPRIMIR e escolha a impressora."]],
  ["Computador", ["A impressora deve estar instalada no Windows ou no Mac. Impressora de rede por cabo: \"Adicionar impressora\" → se não aparecer, \"Adicionar por endereço IP/TCP-IP\".", "Ao clicar em IMPRIMIR abre a janela de impressão do navegador; marque \"Gráficos de fundo\" para sair com as cores."]],
];

export function AjudaImpressao() {
  return (
    <View style={{ gap: 10 }} testID="ajuda-impressao">
      {AJUDA.map(([t, itens]) => (
        <View key={t}><Text style={[s.p, s.bold]}>{t}</Text>{itens.map((x) => <Text key={x} style={[s.p, { color: C.muted }]}>• {x}</Text>)}</View>
      ))}
    </View>
  );
}

export function ImprimirBtn({ path, body, testID, label = "IMPRIMIR", disabled, small, style, nomePdf = "documento.pdf" }: { path: string | (() => string); body?: any; testID: string; label?: string; disabled?: boolean; small?: boolean; style?: any; nomePdf?: string }) {
  const [busy, setBusy] = useState(false);
  const [erro, setErro] = useState("");
  const [ajuda, setAjuda] = useState(false);
  const p = () => (typeof path === "function" ? path() : path);
  const b = () => (typeof body === "function" ? body() : body);
  const go = async () => { setBusy(true); try { await printPdf(p(), b(), nomePdf); } catch (e) { setErro(errMsg(e)); } finally { setBusy(false); } };
  const baixar = () => (body ? postPdf(p(), b(), nomePdf) : shareFile(p(), nomePdf)).catch(() => {});
  return (
    <>
      <Btn small={small} style={style} variant="outline" label={label} icon={<Printer size={16} color={C.onSurface} />} onPress={go} loading={busy} disabled={disabled} testID={testID} />
      <Sheet visible={!!erro} onClose={() => { setErro(""); setAjuda(false); }} title="Não foi possível imprimir" testID={`${testID}-erro`}>
        <Text style={s.p}>Nenhuma impressora encontrada. Verifique se o celular e a impressora estão na mesma rede Wi-Fi.</Text>
        {ajuda && <AjudaImpressao />}
        <Btn variant="outline" label="Ver como ativar a impressão" onPress={() => setAjuda(!ajuda)} testID={`${testID}-ajuda`} />
        <Btn label="Baixar PDF" onPress={baixar} testID={`${testID}-baixar`} />
      </Sheet>
    </>
  );
}

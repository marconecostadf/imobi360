import { Linking, Platform, Text, View } from "react-native";
import { Download, Mail, MessageCircle, RefreshCw } from "lucide-react-native";
import { api, BASE } from "@/src/api";
import { useLoad, openWhatsApp } from "@/src/hooks";
import { C } from "@/src/theme";
import { Btn, Card, H, Loading, P, Screen, s } from "@/src/ui";
import { Logo } from "@/src/marca";
import { toast } from "@/src/toast";
import Constants from "expo-constants";
import { CODIGO_ID } from "@/src/build-info";
import { APP_VERSAO, INSTRUCAO_APK, PLATAFORMA, PLAT_LABEL, baixar, dataBR } from "@/src/versao";

const abrir = (u: string) => (Platform.OS === "web" ? window.open(u, "_blank") : Linking.openURL(u));
const Linha = ({ l, v, testID }: { l: string; v?: string | null; testID?: string }) => (v ? <Text style={s.p} testID={testID}><Text style={s.muted}>{l}: </Text>{v}</Text> : null);

/** Sobre o app: versão em uso e publicação, nova versão, plataforma, imobiliária, suporte, termos e usuário. */
export default function Sobre() {
  const [d] = useLoad(() => api.get("/sobre", { plataforma: PLATAFORMA, versao: APP_VERSAO }), []);
  if (!d) return <Screen back title="Sobre"><Loading /></Screen>;
  const v = d.versao || {}, e = d.empresa || {}, n = v.nova;
  const end = typeof e.endereco === "string" ? e.endereco : [e.endereco?.logradouro, e.endereco?.numero, e.endereco?.bairro, e.endereco?.cidade, e.endereco?.uf].filter(Boolean).join(", ");
  return (
    <Screen back title="Sobre" sub={d.app} testID="sobre-page">
      <Card>
        <View style={[s.row, { justifyContent: "center", paddingVertical: 8 }]}><Logo size={56} testID="sobre-logo" /></View>
        <H>{d.app}</H>
        <Linha l="Versão instalada" v={`${APP_VERSAO}${v.atual?.publicada_em ? ` – publicada em ${dataBR(v.atual.publicada_em)}` : ""}`} testID="sobre-versao" />
        {PLATAFORMA !== "web" && <Linha l="Versão do pacote (Android/iOS)" v={`${(Constants as any).nativeAppVersion || "-"} (build ${(Constants as any).nativeBuildVersion || "-"})`} testID="sobre-versao-nativa" />}
        <Linha l="Código do app" v={CODIGO_ID} testID="sobre-codigo" />
        <Linha l="Plataforma" v={PLAT_LABEL[PLATAFORMA]} testID="sobre-plataforma" />
        <Text style={[s.p, s.bold, { color: n ? C.warning : C.success }]} testID="sobre-situacao">{n ? `Nova versão ${n.numero} disponível – publicada em ${dataBR(n.publicada_em)}` : "App atualizado"}</Text>
        {!!n?.notas && <P muted>{n.notas}</P>}
        {n && (PLATAFORMA === "web"
          ? <Btn label="Atualizar agora" icon={<RefreshCw size={18} color="#fff" />} onPress={() => baixar(n)} testID="sobre-atualizar" />
          : <Btn label="Atualizar agora" icon={<Download size={18} color="#fff" />} onPress={async () => { if (await baixar(n)) toast.success(INSTRUCAO_APK); }} testID="sobre-baixar" />)}
        {!!v.atual?.notas && <><Text style={[s.p, s.bold]}>Notas desta versão</Text><P muted testID="sobre-notas">{v.atual.notas}</P></>}
      </Card>
      <Card testID="sobre-empresa">
        <H>Imobiliária</H>
        <Linha l="Razão social" v={e.razao_social || e.nome} />
        <Linha l="CNPJ" v={e.cnpj} />
        <Linha l="CRECI jurídico" v={e.creci} />
        <Linha l="Endereço" v={end} />
      </Card>
      <Card testID="sobre-suporte">
        <H>Suporte</H>
        <Linha l="WhatsApp" v={d.suporte_whatsapp} />
        <Linha l="E-mail" v={d.suporte_email} />
        {!d.suporte_whatsapp && !d.suporte_email && <P muted>Contato de suporte não configurado.</P>}
        <View style={[s.row, { flexWrap: "wrap" }]}>
          {!!d.suporte_whatsapp && <Btn small label="WhatsApp" icon={<MessageCircle size={16} color="#fff" />} onPress={() => openWhatsApp(d.suporte_whatsapp, "Olá! Preciso de ajuda com o app Central de Vendas.")} testID="sobre-whatsapp" />}
          {!!d.suporte_email && <Btn small variant="outline" label="E-mail" icon={<Mail size={16} color={C.onSurface} />} onPress={() => Linking.openURL(`mailto:${d.suporte_email}`)} testID="sobre-email" />}
        </View>
      </Card>
      <Card>
        <View style={[s.row, { flexWrap: "wrap" }]}>
          <Btn small variant="outline" label="Termos de Uso" onPress={() => abrir(d.termos_url || `${BASE}/termos`)} testID="sobre-termos" />
          <Btn small variant="outline" label="Política de Privacidade" onPress={() => abrir(d.privacidade_url || `${BASE}/privacidade`)} testID="sobre-privacidade" />
        </View>
        <Linha l="Usuário" v={`${d.usuario?.nome || ""} · ${d.usuario?.perfil || ""}`} testID="sobre-usuario" />
      </Card>
    </Screen>
  );
}

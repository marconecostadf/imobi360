import { comMarca } from "@/src/marca";
import { ReactNode, RefObject } from "react";
import { Logo } from "@/src/marca";
import { ImageBackground, KeyboardAvoidingView, Platform, ScrollView, StyleSheet, Text, View } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { C, F } from "@/src/theme";

const BG = "https://static.prod-images.emergentagent.com/jobs/c0ed8e16-edb0-4c57-bc3e-069d385d79f3/images/3861a63aa9bc93630376edf50a599794cc5e6f4b647e926122e6e29cb66bf40e.jpeg";

export function AuthShell({ title, sub, children, testID, scrollRef }: { title: string; sub?: string; children: ReactNode; testID?: string; scrollRef?: RefObject<any> }) {
  const insets = useSafeAreaInsets();
  return (
    <View style={st.root} testID={testID}>
      <ImageBackground source={{ uri: BG }} style={[st.hero, { paddingTop: insets.top + 20 }]} imageStyle={st.heroImg}>
        <View style={st.shade} />
        <View style={st.brandRow}>
          <Logo escuro size={44} testID="auth-logo" />
          <View>
            <Text style={st.brand}>Imobi360</Text>
            <Text style={st.brandSub}>{comMarca("LUH IMÓVEIS")}</Text>
          </View>
        </View>
        <Text style={st.tag}>Cada lote, cada cliente, num só lugar.</Text>
      </ImageBackground>
      <KeyboardAvoidingView style={st.flex} behavior={Platform.OS === "ios" ? "padding" : "height"}>
        <ScrollView ref={scrollRef} contentContainerStyle={[st.body, { paddingBottom: insets.bottom + 32 }]} keyboardShouldPersistTaps="handled">
          <Text style={st.title}>{title}</Text>
          {!!sub && <Text style={st.sub}>{sub}</Text>}
          <View style={st.form}>{children}</View>
        </ScrollView>
      </KeyboardAvoidingView>
    </View>
  );
}

const st = StyleSheet.create({
  root: { flex: 1, backgroundColor: C.surface },
  flex: { flex: 1 },
  hero: { height: 230, paddingHorizontal: 24, justifyContent: "space-between", paddingBottom: 22, backgroundColor: C.brand },
  heroImg: { opacity: 0.9 },
  shade: { position: "absolute", top: 0, left: 0, right: 0, bottom: 0, backgroundColor: "rgba(6,48,31,0.55)" },
  brandRow: { flexDirection: "row", alignItems: "center", gap: 12 },
  logo: { width: 44, height: 44, borderRadius: 12, backgroundColor: C.accent, alignItems: "center", justifyContent: "center" },
  logoTxt: { fontFamily: F.display, fontSize: 24, color: C.brand },
  brand: { fontFamily: F.display, fontSize: 20, color: "#FFFFFF" },
  brandSub: { fontFamily: F.bodyBold, fontSize: 11, letterSpacing: 3, color: C.accent },
  tag: { fontFamily: F.display, fontSize: 26, lineHeight: 30, color: "#FFFFFF", maxWidth: 300 },
  body: { padding: 24, borderTopLeftRadius: 28, borderTopRightRadius: 28, marginTop: -20, backgroundColor: C.surface },
  title: { fontFamily: F.display, fontSize: 28, color: C.onSurface },
  sub: { fontFamily: F.body, fontSize: 14, color: C.muted, marginTop: 4 },
  form: { marginTop: 24, gap: 14 },
});

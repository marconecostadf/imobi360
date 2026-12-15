import { Tabs } from "expo-router";
import { Calculator, FileSignature, Grid3x3, LayoutDashboard, Menu } from "lucide-react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { useAuth } from "@/src/auth";
import { C, F } from "@/src/theme";
import { OfertaBiometria } from "@/src/components/Biometria";
import { useEspelhoAtivo } from "@/src/hooks";

export default function TabsLayout() {
  const { can } = useAuth();
  const insets = useSafeAreaInsets();
  const espelhoAtivo = useEspelhoAtivo(can("espelho.ver"));
  const tab = (title: string, Icon: any, perm?: string, testID?: string) => ({
    title,
    href: perm && !can(perm) ? null : undefined,
    tabBarIcon: ({ color, focused }: any) => <Icon size={22} color={color} strokeWidth={focused ? 2.4 : 1.8} />,
    tabBarButtonTestID: testID,
  });
  return (
    <>
    <Tabs screenOptions={{
      headerShown: false,
      tabBarActiveTintColor: C.brandPrimary,
      tabBarInactiveTintColor: C.muted,
      tabBarLabelStyle: { fontFamily: F.bodyBold, fontSize: 10 },
      tabBarStyle: { backgroundColor: C.surfaceSecondary, borderTopColor: C.border, height: 62 + insets.bottom, paddingTop: 6, paddingBottom: insets.bottom + 6 },
      sceneStyle: { backgroundColor: C.surface },
    }}>
      <Tabs.Screen name="index" options={tab("Painel", LayoutDashboard, undefined, "tab-painel") as any} />
      <Tabs.Screen name="espelho" options={{ ...tab("Espelho", Grid3x3, "espelho.ver", "tab-espelho"), ...(espelhoAtivo ? {} : { href: null }) } as any} />
      <Tabs.Screen name="orcamentos" options={tab("Simulações", Calculator, "orcamento.criar", "tab-orcamentos") as any} />
      <Tabs.Screen name="propostas" options={tab("Propostas", FileSignature, "propostas.emitir", "tab-propostas") as any} />
      <Tabs.Screen name="mais" options={tab("Mais", Menu, undefined, "tab-mais") as any} />
    </Tabs>
    <OfertaBiometria />
    </>
  );
}

import { AvisoVersao, useVersao } from "@/src/versao";
import { useEffect, useRef, useState } from "react";
import { ActivityIndicator, LogBox, Platform, StyleSheet, View } from "react-native";
import { QueryClientProvider } from "@tanstack/react-query";
import { Stack, useRouter, useSegments } from "expo-router";
import { StatusBar } from "expo-status-bar";
import { GestureHandlerRootView } from "react-native-gesture-handler";
import { KeyboardProvider } from "react-native-keyboard-controller";
import { SafeAreaProvider } from "react-native-safe-area-context";
import * as Notifications from "expo-notifications";
import { useFonts, Outfit_600SemiBold, Outfit_700Bold } from "@expo-google-fonts/outfit";
import { DMSans_400Regular, DMSans_500Medium, DMSans_700Bold } from "@expo-google-fonts/dm-sans";

import { ErrorBoundary } from "@/src/components/error-boundary";
import { queryClient } from "@/src/query-client";
import { AuthProvider, useAuth } from "@/src/auth";
import { ToastHost } from "@/src/toast";
import { C } from "@/src/theme";
import { mapLink } from "@/src/format";
import { PushPrompt } from "@/src/components/PushPrompt";
import { instalarWhats } from "@/src/whats";
import { AgendaVencidaHost } from "@/src/components/AgendaVencida";

instalarWhats();

LogBox.ignoreAllLogs(true);

// Notificações (fora dos componentes): mostrar com o app aberto + canal Android "default" com importância máxima.
if (Platform.OS !== "web") {
  Notifications.setNotificationHandler({
    handleNotification: async () => ({ shouldShowBanner: true, shouldShowList: true, shouldPlaySound: true, shouldSetBadge: true }),
  });
  if (Platform.OS === "android") {
    Notifications.setNotificationChannelAsync("default", { name: "Avisos da Imobi360", importance: Notifications.AndroidImportance.MAX, vibrationPattern: [0, 250, 250, 250], lightColor: "#C9A227" }).catch(() => {});
  }
}

const PUBLIC = ["login", "esqueci-senha", "criar-conta", "cadastro-imobiliaria"];
const HOLD = ["trocar-senha", "completar-cadastro", "em-analise", "aceite-termos"];
/** Mesma ordem do web: troca de senha → completar cadastro → cadastro em análise → app. */
const holdFor = (u: any) => ({ senha: "trocar-senha", completar: "completar-cadastro", analise: "em-analise", termos: "aceite-termos" } as Record<string, string>)[u.cadastro_status] || (u.must_change_password ? "trocar-senha" : "");

function Gate() {
  const { user, loadNotifs } = useAuth();
  const seg = useSegments() as string[];
  const router = useRouter();
  const pending = useRef<string | null>(null);
  const handled = useRef<string | null>(null);
  const [tick, setTick] = useState(0);
  const first = seg[0] || "";
  // Versão do app: consultada a cada abertura/login, depois das telas obrigatórias (o backend bloqueia antes disso).
  const versao = useVersao(!!user && !holdFor(user));
  useEffect(() => {
    if (user === null) return;
    const isPublic = PUBLIC.includes(first);
    const hold = user ? holdFor(user) : "";
    if (!user && !isPublic) router.replace("/login");
    else if (user && hold && first !== hold) router.replace(`/${hold}` as any);
    else if (user && !hold && (isPublic || HOLD.includes(first))) router.replace("/");
  }, [user, first]); // eslint-disable-line

  useEffect(() => {
    if (Platform.OS === "web") return;
    const go = (r: Notifications.NotificationResponse | null) => {
      const id = r?.notification.request.identifier;
      if (!r || !id || handled.current === id) return;
      handled.current = id;
      const data = (r.notification.request.content.data || {}) as any;
      const to = mapLink(data.action_url || data.link || data.url);
      loadNotifs();
      if (to) { pending.current = to; setTick((t) => t + 1); }
    };
    // App aberto pelo toque no aviso (estava fechado) + toques com o app aberto/em segundo plano.
    Notifications.getLastNotificationResponseAsync().then(go).catch(() => {});
    const sub = Notifications.addNotificationResponseReceivedListener(go);
    return () => sub.remove();
  }, [loadNotifs]);

  // Só navega para o destino do aviso (ex.: Meu CRM) depois do login e das telas obrigatórias.
  useEffect(() => {
    if (!pending.current || !user || holdFor(user) || PUBLIC.includes(first) || HOLD.includes(first)) return;
    const to = pending.current;
    pending.current = null;
    router.push(to as any);
  }, [user, first, tick]); // eslint-disable-line

  return (
    <>
      <Stack screenOptions={{ headerShown: false, contentStyle: { backgroundColor: C.surface } }} />
      <AvisoVersao v={versao} />
      {!!user && !holdFor(user) && !versao?.bloqueado && <PushPrompt user={user} />}
      {user === null && <View style={styles.splash} testID="app-loading"><ActivityIndicator color={C.accent} size="large" /></View>}
    </>
  );
}

export default function RootLayout() {
  const [loaded] = useFonts({ Outfit_600SemiBold, Outfit_700Bold, DMSans_400Regular, DMSans_500Medium, DMSans_700Bold });
  return (
    <GestureHandlerRootView style={styles.root}>
      <SafeAreaProvider>
        <ErrorBoundary>
          <QueryClientProvider client={queryClient}>
            <KeyboardProvider>
              <StatusBar style="dark" />
              {loaded ? <AuthProvider><Gate /><AgendaVencidaHost /><ToastHost /></AuthProvider> : <View style={styles.splash}><ActivityIndicator color={C.accent} size="large" /></View>}
            </KeyboardProvider>
          </QueryClientProvider>
        </ErrorBoundary>
      </SafeAreaProvider>
    </GestureHandlerRootView>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1, backgroundColor: C.surface },
  splash: { position: "absolute", top: 0, left: 0, right: 0, bottom: 0, backgroundColor: C.brand, alignItems: "center", justifyContent: "center" },
});

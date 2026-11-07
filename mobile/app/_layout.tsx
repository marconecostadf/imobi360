import { useEffect } from "react";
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

LogBox.ignoreAllLogs(true);

const PUBLIC = ["login", "esqueci-senha", "criar-conta"];
const HOLD = ["trocar-senha", "completar-cadastro", "em-analise"];
/** Mesma ordem do web: troca de senha → completar cadastro → cadastro em análise → app. */
const holdFor = (u: any) => (u.must_change_password ? "trocar-senha" : u.pending && u.cadastro_completo === false ? "completar-cadastro" : u.pending ? "em-analise" : "");

function Gate() {
  const { user, loadNotifs } = useAuth();
  const seg = useSegments() as string[];
  const router = useRouter();
  const first = seg[0] || "";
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
    const sub = Notifications.addNotificationResponseReceivedListener((r) => {
      const to = mapLink((r.notification.request.content.data as any)?.link);
      loadNotifs();
      if (to) router.push(to as any);
    });
    return () => sub.remove();
  }, [loadNotifs, router]);

  return (
    <>
      <Stack screenOptions={{ headerShown: false, contentStyle: { backgroundColor: C.surface } }} />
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
              {loaded ? <AuthProvider><Gate /><ToastHost /></AuthProvider> : <View style={styles.splash}><ActivityIndicator color={C.accent} size="large" /></View>}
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

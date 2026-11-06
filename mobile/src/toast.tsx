import { useEffect, useRef, useState } from "react";
import { Animated, StyleSheet, Text } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { C, F } from "@/src/theme";

type T = { msg: string; kind: "success" | "error" | "info"; id: number };
let push: ((t: T) => void) | null = null;
let seq = 0;
const show = (kind: T["kind"]) => (msg: string) => push?.({ msg, kind, id: ++seq });
export const toast = { success: show("success"), error: show("error"), info: show("info") };

export function ToastHost() {
  const [t, setT] = useState<T | null>(null);
  const op = useRef(new Animated.Value(0)).current;
  const insets = useSafeAreaInsets();
  useEffect(() => {
    push = (x) => setT(x);
    return () => { push = null; };
  }, []);
  useEffect(() => {
    if (!t) return;
    Animated.timing(op, { toValue: 1, duration: 180, useNativeDriver: true }).start();
    const h = setTimeout(() => Animated.timing(op, { toValue: 0, duration: 220, useNativeDriver: true }).start(() => setT(null)), 3200);
    return () => clearTimeout(h);
  }, [t, op]);
  if (!t) return null;
  const bg = t.kind === "error" ? C.error : t.kind === "success" ? C.brand : C.surfaceInverse;
  return (
    <Animated.View pointerEvents="none" testID="toast" style={[s.box, { bottom: insets.bottom + 84, backgroundColor: bg, opacity: op, transform: [{ translateY: op.interpolate({ inputRange: [0, 1], outputRange: [16, 0] }) }] }]}>
      <Text style={s.txt} testID={`toast-${t.kind}`}>{t.msg}</Text>
    </Animated.View>
  );
}

const s = StyleSheet.create({
  box: { position: "absolute", left: 16, right: 16, borderRadius: 14, paddingVertical: 14, paddingHorizontal: 16, shadowColor: "#000", shadowOpacity: 0.2, shadowRadius: 12, shadowOffset: { width: 0, height: 6 }, elevation: 8 },
  txt: { color: C.onBrand, fontFamily: F.bodyMed, fontSize: 14 },
});

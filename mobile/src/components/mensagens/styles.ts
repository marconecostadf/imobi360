import { StyleSheet } from "react-native";
import { C, F } from "@/src/theme";

export const st = StyleSheet.create({
  gap: { gap: 12 },
  wrap: { flexDirection: "row", flexWrap: "wrap", gap: 6 },
  row2: { flexDirection: "row", gap: 8 },
  half: { flex: 1 },
  fotos: { flexDirection: "row", flexWrap: "wrap", gap: 8, alignItems: "center" },
  foto: { width: 64, height: 64, borderRadius: 8, backgroundColor: C.surfaceTertiary },
  fotoSm: { width: 40, height: 40, borderRadius: 6, backgroundColor: C.surfaceTertiary },
  fotoX: { position: "absolute", top: -6, right: -6, width: 24, height: 24, borderRadius: 12, backgroundColor: C.error, alignItems: "center", justifyContent: "center" },
  addFoto: { width: 64, height: 64, borderRadius: 8, borderWidth: 1.5, borderStyle: "dashed", borderColor: C.borderStrong, alignItems: "center", justifyContent: "center" },
  sec: { fontFamily: F.bodyBold, fontSize: 12, letterSpacing: 1, color: C.muted, textTransform: "uppercase", marginTop: 4 },
  pill: { alignSelf: "flex-start", borderRadius: 999, paddingHorizontal: 10, paddingVertical: 3, overflow: "hidden", fontFamily: F.bodyBold, fontSize: 11 },
  on: { backgroundColor: "#D1FAE5", color: "#065F46" },
  off: { backgroundColor: C.surfaceTertiary, color: C.muted },
  acts: { flexDirection: "row", flexWrap: "wrap", gap: 6 },
  linha: { paddingVertical: 10, borderBottomWidth: StyleSheet.hairlineWidth, borderBottomColor: C.borderStrong, gap: 2 },
  prevImg: { width: "100%", height: 220, borderRadius: 10, backgroundColor: C.surfaceTertiary },
  warn: { color: C.warning },
});

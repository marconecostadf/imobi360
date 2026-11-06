// Design tokens — Central de Vendas LUH IMÓVEIS (light only, from /app/design_guidelines.json).
import { Appearance, StyleSheet } from "react-native";

export type ColorScheme = "light" | "dark";

const light = {
  surface: "#F8F8F5",
  onSurface: "#0F1A14",
  surfaceSecondary: "#FFFFFF",
  onSurfaceSecondary: "#1F2A24",
  surfaceTertiary: "#EEF1EC",
  onSurfaceTertiary: "#4B5A52",
  surfaceInverse: "#0B3B27",
  onSurfaceInverse: "#FFFFFF",
  muted: "#6B7A72",

  brand: "#0B3B27",
  onBrand: "#FFFFFF",
  brandPrimary: "#0D5C3A",
  onBrandPrimary: "#FFFFFF",
  brandSecondary: "#D1FAE5",
  onBrandSecondary: "#064E3B",
  brandTertiary: "#ECFDF5",
  onBrandTertiary: "#065F46",

  accent: "#F59E0B",
  accentDeep: "#D97706",
  accentSoft: "#FEF3C7",
  onAccentSoft: "#92400E",

  success: "#047857",
  onSuccess: "#FFFFFF",
  successSoft: "#ECFDF5",
  warning: "#B45309",
  onWarning: "#FFFFFF",
  warningSoft: "#FFFBEB",
  error: "#B91C1C",
  onError: "#FFFFFF",
  errorSoft: "#FEF2F2",
  info: "#1D4ED8",
  onInfo: "#FFFFFF",
  whatsapp: "#1FA855",

  border: "#E3E7E1",
  borderStrong: "#C9D1C9",
  divider: "#ECEFEA",
  overlay: "rgba(6, 30, 20, 0.45)",
};

export type ThemeColors = typeof light;
export const C = light;

export const STATUS_COLORS: Record<string, { bg: string; border: string; text: string }> = {
  disponivel: { bg: "rgba(16,185,129,0.12)", border: "rgba(16,185,129,0.40)", text: "#047857" },
  reservado: { bg: "rgba(245,158,11,0.14)", border: "rgba(245,158,11,0.45)", text: "#B45309" },
  vendido: { bg: "rgba(239,68,68,0.11)", border: "rgba(239,68,68,0.38)", text: "#B91C1C" },
  indisponivel: { bg: "rgba(100,116,139,0.10)", border: "rgba(100,116,139,0.32)", text: "#475569" },
  bloqueado: { bg: "rgba(100,116,139,0.10)", border: "rgba(100,116,139,0.32)", text: "#475569" },
  suspenso: { bg: "rgba(100,116,139,0.10)", border: "rgba(100,116,139,0.32)", text: "#475569" },
};

export const F = {
  display: "Outfit_700Bold",
  displaySemi: "Outfit_600SemiBold",
  body: "DMSans_400Regular",
  bodyMed: "DMSans_500Medium",
  bodyBold: "DMSans_700Bold",
};

export const defaultScheme = "light" satisfies ColorScheme;
export const themes: { light: ThemeColors; dark?: ThemeColors } = { light };

export function setColorScheme(scheme: ColorScheme | null) {
  Appearance.setColorScheme?.(scheme ?? "unspecified");
}
setColorScheme?.(defaultScheme);

export function useTheme(): { scheme: ColorScheme; colors: ThemeColors } {
  return { scheme: "light", colors: light };
}

export function makeStyles(factory: (colors: ThemeColors) => any): () => any {
  const sheet = StyleSheet.create(factory(light));
  return () => sheet;
}

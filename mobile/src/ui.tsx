import { ComponentRef, ReactNode, useEffect, useRef, useState } from "react";
import {
  ActivityIndicator, Alert, FlatList, KeyboardAvoidingView, Modal, Platform, Pressable, RefreshControl,
  ScrollView, StyleSheet, Switch, Text, TextInput, TextInputProps, View, ViewStyle,
} from "react-native";
import { KeyboardAvoidingView as TecladoView, KeyboardEvents } from "react-native-keyboard-controller";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { useRouter } from "expo-router";
import { Bell, ChevronDown, ChevronLeft, Check, Eye, EyeOff, Info, Search, X } from "lucide-react-native";
import { CalendarButton, TimeButton, dateBlocked } from "@/src/components/DatePicker";
import { Image } from "expo-image";
import { C, F, STATUS_COLORS } from "@/src/theme";
import { useAuth } from "@/src/auth";
import { fileUrl } from "@/src/api";
import { brToISO, isoToBR, maskDateBR, STATUS_LABEL } from "@/src/format";
import { NotifBell } from "@/src/components/NotifBell";
import { BuscaSistema } from "@/src/components/BuscaSistema";

export function HeaderActions() {
  const { user, can } = useAuth();
  const router = useRouter();
  if (!user) return null;
  return (
    <View style={s.row}>
      <BuscaSistema btnStyle={s.iconBtn} />
      {can("notificacoes.ver") && (
        <NotifBell btnStyle={s.iconBtn} badgeStyle={s.badge} badgeTxtStyle={s.badgeTxt} />
      )}
      <Pressable testID="nav-perfil" onPress={() => router.push("/perfil")} style={s.avatarBtn}>
        {user.photo_id ? <Image source={{ uri: fileUrl(user.photo_id) }} style={s.avatar} /> : <View style={[s.avatar, s.avatarFb]}><Text style={s.avatarTxt}>{user.name?.[0]}</Text></View>}
      </Pressable>
    </View>
  );
}

type ScreenP = { title: string; sub?: string; back?: boolean; right?: ReactNode; children: ReactNode; scroll?: boolean; onRefresh?: () => Promise<any> | void; testID?: string; footer?: ReactNode; banner?: (topInset: number) => ReactNode; onScroll?: () => void; scrollEnabled?: boolean };
export function Screen({ title, sub, back, right, children, scroll = true, onRefresh, testID, footer, banner, onScroll, scrollEnabled = true }: ScreenP) {
  const insets = useSafeAreaInsets();
  const router = useRouter();
  const [ref, setRef] = useState(false);
  const doRefresh = async () => { setRef(true); try { await onRefresh?.(); } finally { setRef(false); } };
  return (
    <View style={[s.screen, { paddingTop: banner ? 0 : insets.top }]} testID={testID}>
      {banner ? banner(insets.top) : <View style={s.header}>
        {(back || router.canGoBack()) && <Pressable testID="header-back-btn" onPress={() => (router.canGoBack() ? router.back() : router.replace("/"))} style={s.iconBtn} hitSlop={8}><ChevronLeft size={26} color={C.onSurface} /></Pressable>}
        <View style={s.flex}>
          <Text style={s.title} numberOfLines={2} testID="screen-title">{title}</Text>
          {!!sub && <Text style={s.sub} numberOfLines={2}>{sub}</Text>}
        </View>
        {right ?? (!back && <HeaderActions />)}
      </View>}
      <KeyboardAvoidingView style={s.flex} behavior={Platform.OS === "ios" ? "padding" : "height"}>
        {scroll ? (
          <ScrollView contentContainerStyle={[s.content, { paddingBottom: insets.bottom + 32 }]} keyboardShouldPersistTaps="handled" onScrollBeginDrag={onScroll} scrollEnabled={scrollEnabled}
            refreshControl={onRefresh ? <RefreshControl refreshing={ref} onRefresh={doRefresh} tintColor={C.brandPrimary} /> : undefined}>
            {children}
          </ScrollView>
        ) : <View style={s.flex}>{children}</View>}
        {footer && <View style={[s.footer, { paddingBottom: insets.bottom + 12 }]}>{footer}</View>}
      </KeyboardAvoidingView>
    </View>
  );
}

export const Card = ({ children, style, testID }: { children: ReactNode; style?: ViewStyle | ViewStyle[]; testID?: string }) => <View style={[s.card, style as any]} testID={testID}>{children}</View>;
export const H = ({ children, style }: { children: ReactNode; style?: any }) => <Text style={[s.h, style]}>{children}</Text>;
export const P = ({ children, muted, style, testID }: { children: ReactNode; muted?: boolean; style?: any; testID?: string }) => <Text testID={testID} style={[s.p, muted && s.muted, style]}>{children}</Text>;
export const Label = ({ children }: { children: ReactNode }) => <Text style={s.label}>{children}</Text>;

type BtnP = { label: string; onPress?: () => any; variant?: "primary" | "outline" | "ghost" | "danger" | "whatsapp" | "amber"; icon?: ReactNode; disabled?: boolean; loading?: boolean; testID?: string; small?: boolean; style?: any; iconOnly?: boolean };
/** iconOnly: só o ícone, centralizado; o texto vira accessibilityLabel (botões de foto, PDF e imagem). */
export function Btn({ label, onPress, variant = "primary", icon, disabled, loading, testID, small, style, iconOnly }: BtnP) {
  const v = BTN[variant];
  return (
    <Pressable testID={testID} disabled={disabled || loading} onPress={onPress} accessibilityRole="button" accessibilityLabel={label || undefined}
      style={({ pressed }) => [s.btn, small && s.btnSm, iconOnly && s.btnIcon, { backgroundColor: v.bg, borderColor: v.border }, (disabled || loading) && s.disabled, pressed && s.pressed, style]}>
      {loading ? <ActivityIndicator color={v.fg} size="small" /> : icon}
      {!iconOnly && <Text style={[s.btnTxt, small && s.btnTxtSm, { color: v.fg }]}>{label}</Text>}
    </Pressable>
  );
}
const BTN = {
  primary: { bg: C.brandPrimary, fg: C.onBrandPrimary, border: C.brandPrimary },
  outline: { bg: C.surfaceSecondary, fg: C.onSurface, border: C.borderStrong },
  ghost: { bg: "transparent", fg: C.brandPrimary, border: "transparent" },
  danger: { bg: C.error, fg: C.onError, border: C.error },
  whatsapp: { bg: C.whatsapp, fg: "#FFFFFF", border: C.whatsapp },
  amber: { bg: C.accentSoft, fg: C.onAccentSoft, border: C.accent },
};

type InputP = Omit<TextInputProps, "onChange" | "style"> & { label?: string; onChange?: (v: string) => void; testID?: string; style?: any; mask?: (v: string) => string; password?: boolean; right?: ReactNode };
export function Input({ label, value, onChange, mask, style, password, right, ...rest }: InputP) {
  const [show, setShow] = useState(false);
  const field = (
    <TextInput placeholderTextColor={C.muted} value={value == null ? "" : String(value)} onChangeText={(t) => onChange?.(mask ? mask(t) : t)}
      style={[s.input, rest.multiline && s.inputMulti, rest.editable === false && s.inputOff, password && s.inputPw, !!right && s.inputGrow]}
      {...(password ? { secureTextEntry: !show, autoCapitalize: "none" as const, autoCorrect: false } : {})} {...rest} />
  );
  return (
    <View style={[s.field, style]}>
      {!!label && <Label>{label}</Label>}
      {password ? (
        <View>
          {field}
          <Pressable onPress={() => setShow((v) => !v)} style={s.eye} testID={rest.testID ? `${rest.testID}-toggle` : undefined} accessibilityLabel={show ? "Ocultar senha" : "Mostrar senha"} hitSlop={6}>
            {show ? <EyeOff size={20} color={C.muted} /> : <Eye size={20} color={C.muted} />}
          </Pressable>
        </View>
      ) : right ? <View style={s.row}>{field}{right}</View> : field}
    </View>
  );
}

/** Data dd/mm/aaaa (digitação) + calendário; valor ISO (aaaa-mm-dd) para a API. min/max em ISO; allowedDays = dias do mês permitidos. */
type DateP = { label?: string; value?: string; onChange: (iso: string) => void; testID?: string; style?: any; min?: string; max?: string; allowedDays?: number[] };
export function DateInput({ label, value, onChange, testID, style, min, max, allowedDays }: DateP) {
  const [t, setT] = useState(isoToBR(value));
  const [err, setErr] = useState("");
  useEffect(() => { if (brToISO(t) !== (value || "")) { setT(isoToBR(value)); setErr(""); } }, [value]); // eslint-disable-line
  const accept = (iso: string) => {
    if (iso && dateBlocked(iso, min, max, allowedDays)) {
      setErr(min && iso < min ? `Data não pode ser anterior a ${isoToBR(min)}.` : max && iso > max ? `Data não pode ser posterior a ${isoToBR(max)}.` : "Dia não permitido para este loteamento.");
      return;
    }
    setErr(""); onChange(iso);
  };
  return (
    <View style={style}>
      <Input label={label} value={t} placeholder="dd/mm/aaaa" keyboardType="number-pad" testID={testID}
        onChange={(v) => { const m = maskDateBR(v); setT(m); const iso = brToISO(m); if (iso || !m) accept(iso); else setErr(""); }}
        right={<CalendarButton value={value} min={min} max={max} allowedDays={allowedDays} testID={testID} Sheet={Sheet} onPick={(iso) => { setT(isoToBR(iso)); accept(iso); }} />} />
      {!!err && <Text style={s.fieldErr} testID={testID ? `${testID}-error` : undefined}>{err}</Text>}
    </View>
  );
}

/** Horário HH:MM (digitação) + seletor de hora. */
export function TimeInput({ label, value, onChange, testID, style }: { label?: string; value?: string; onChange: (v: string) => void; testID?: string; style?: any }) {
  const mask = (v: string) => { const d = v.replace(/\D/g, "").slice(0, 4); return d.length > 2 ? `${d.slice(0, 2)}:${d.slice(2)}` : d; };
  return <Input label={label} value={value} placeholder="hh:mm" keyboardType="number-pad" testID={testID} style={style} onChange={(v) => onChange(mask(v))}
    right={<TimeButton value={value} testID={testID} Sheet={Sheet} onPick={onChange} />} />;
}

export { todayISO } from "@/src/format";

/** `search`: texto extra só para a busca (ex.: CPF e telefone completos, só dígitos). */
type Opt = string | { value: string; label: string; search?: string };
type SelectP = { label?: string; value?: string | null; onChange: (v: string) => void; options: Opt[]; testID?: string; placeholder?: string; style?: any; allowEmpty?: boolean; searchable?: boolean; searchPlaceholder?: string; disabled?: boolean };
const norm = (x: string) => (x || "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
export function Select({ label, value, onChange, options, testID, placeholder = "Selecione…", style, allowEmpty = true, searchable, searchPlaceholder = "Buscar…", disabled }: SelectP) {
  const [open, setOpen] = useState(false);
  const [q, setQ] = useState("");
  const opts: { value: string; label: string; search?: string }[] = options.map((o) => (typeof o === "string" ? { value: o, label: o } : o));
  const cur = opts.find((o) => o.value === value);
  const t = norm(q), dq = q.replace(/\D/g, "");
  const list = [...(allowEmpty && !q ? [{ value: "", label: placeholder }] : []), ...opts].filter((o) => !q || norm(o.label).includes(t) || (!!dq && (o.search || "").includes(dq)));
  return (
    <View style={[s.field, style]}>
      {!!label && <Label>{label}</Label>}
      <Pressable testID={testID} disabled={disabled} onPress={() => setOpen(true)} style={[s.select, disabled && s.disabled]}>
        <Text style={[s.selectTxt, !cur && s.muted]} numberOfLines={1}>{cur?.label || placeholder}</Text>
        <ChevronDown size={18} color={C.muted} />
      </Pressable>
      <Sheet visible={open} onClose={() => { setOpen(false); setQ(""); }} title={label || placeholder} scroll={false} testID={testID ? `${testID}-sheet` : undefined}>
        {(searchable || opts.length > 8) && (
          <View style={s.search}><Search size={16} color={C.muted} /><TextInput testID={testID ? `${testID}-search` : undefined} placeholder={searchPlaceholder} placeholderTextColor={C.muted} value={q} onChangeText={setQ} style={s.searchInput} /></View>
        )}
        {!!q && <Text style={[s.p, s.muted]} testID={testID ? `${testID}-contagem` : undefined}>{list.length} encontrado(s)</Text>}
        <FlatList data={list} keyExtractor={(o, i) => `${o.value}-${i}`} keyboardShouldPersistTaps="handled" style={s.optList}
          renderItem={({ item, index }) => (
            <Pressable testID={testID ? `${testID}-opt-${index}` : undefined} onPress={() => { onChange(item.value); setOpen(false); setQ(""); }} style={({ pressed }) => [s.opt, pressed && s.optPressed]}>
              <Text style={[s.optTxt, item.value === (value || "") && s.optSel]}>{item.label}</Text>
              {item.value === (value || "") && <Check size={18} color={C.brandPrimary} />}
            </Pressable>
          )} />
      </Sheet>
    </View>
  );
}

/** Conteúdo rolável da janela: com o teclado aberto, rola até o campo em edição (o iPhone não faz isso sozinho). */
function SheetScroll({ children }: { children: ReactNode }) {
  const rolo = useRef<ComponentRef<typeof ScrollView>>(null);
  const conteudo = useRef<ComponentRef<typeof View>>(null);
  const y = useRef(0);
  const altura = useRef(0);
  useEffect(() => {
    const ouvir = KeyboardEvents.addListener("keyboardDidShow", () => requestAnimationFrame(() => {
      const campo = TextInput.State.currentlyFocusedInput();
      if (!campo || !conteudo.current) return;
      campo.measureLayout(conteudo.current, (_x: number, cy: number, _w: number, ch: number) => {
        const fim = cy + ch + 16;
        if (fim > y.current + altura.current) rolo.current?.scrollTo({ y: fim - altura.current, animated: true });
      }, () => {});
    }));
    return () => ouvir.remove();
  }, []);
  return (
    <ScrollView ref={rolo} keyboardShouldPersistTaps="handled" scrollEventThrottle={16} onScroll={(e) => { y.current = e.nativeEvent.contentOffset.y; }} onLayout={(e) => { altura.current = e.nativeEvent.layout.height; }}>
      <View ref={conteudo} collapsable={false} style={s.sheetBody}>{children}</View>
    </ScrollView>
  );
}

export function Sheet({ visible, onClose, title, children, testID, scroll = true }: { visible: boolean; onClose: () => void; title?: string; children: ReactNode; testID?: string; scroll?: boolean }) {
  const insets = useSafeAreaInsets();
  return (
    <Modal visible={visible} transparent animationType="slide" onRequestClose={onClose}>
      {/* Dentro de um Modal, com o KeyboardProvider, só o desta biblioteca recebe a altura do teclado no Android */}
      <TecladoView style={s.flex} behavior="padding">
        <Pressable style={s.overlay} onPress={onClose} testID={testID ? `${testID}-overlay` : undefined} />
        <View style={[s.sheet, { paddingBottom: insets.bottom + 16 }]} testID={testID}>
          <View style={s.grab} />
          <View style={s.sheetHead}>
            <Text style={s.sheetTitle} numberOfLines={2}>{title}</Text>
            <Pressable onPress={onClose} hitSlop={10} testID={testID ? `${testID}-close` : "sheet-close"} style={s.iconBtn}><X size={22} color={C.onSurface} /></Pressable>
          </View>
          {scroll ? <SheetScroll>{children}</SheetScroll> : <View style={[s.sheetBody, s.flexShrink]}>{children}</View>}
        </View>
      </TecladoView>
    </Modal>
  );
}

export function Chip({ label, active, onPress, onLongPress, testID, status }: { label: string; active?: boolean; onPress?: () => void; onLongPress?: () => void; testID?: string; status?: string }) {
  const st = status ? STATUS_COLORS[status] : null;
  return (
    <Pressable testID={testID} onPress={onPress} onLongPress={onLongPress} style={({ pressed }) => [s.chip, st && { backgroundColor: st.bg, borderColor: st.border },
      active && !st && s.chipActive, active && st && { borderColor: st.text, borderWidth: 2 }, pressed && s.pressed]}>
      <Text style={[s.chipTxt, st && { color: st.text }, active && !st && s.chipTxtActive]}>{label}</Text>
    </Pressable>
  );
}

export const Chips = ({ children }: { children: ReactNode }) => <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={s.chips}>{children}</ScrollView>;

export function StatusPill({ status, label, testID }: { status: string; label?: string; testID?: string }) {
  const st = STATUS_COLORS[status] || STATUS_COLORS.indisponivel;
  return <View testID={testID} style={[s.pill, { backgroundColor: st.bg, borderColor: st.border }]}><Text style={[s.pillTxt, { color: st.text }]}>{label || STATUS_LABEL[status] || status}</Text></View>;
}

export const Empty = ({ children, testID }: { children: ReactNode; testID?: string }) => <View style={s.empty} testID={testID}><Text style={s.emptyTxt}>{children}</Text></View>;
export const Loading = ({ label = "Carregando…" }: { label?: string }) => <View style={s.loading} testID="loading"><ActivityIndicator color={C.brandPrimary} /><Text style={s.muted}>{label}</Text></View>;

export const KV = ({ k, v, testID, bold }: { k: string; v: ReactNode; testID?: string; bold?: boolean }) => (
  <View style={s.kv}><Text style={s.kvK}>{k}</Text><Text style={[s.kvV, bold && s.bold]} testID={testID}>{v}</Text></View>
);

// hint: dica opcional exibida ao tocar/pressionar o rótulo (ex.: condições do Plano Fácil), fora do texto do botão.
export const Toggle = ({ label, value, onChange, testID, disabled, hint }: { label: string; value: boolean; onChange: (v: boolean) => void; testID?: string; disabled?: boolean; hint?: string }) => {
  const [tip, setTip] = useState(false);
  return (
    <View>
      <View style={s.toggle}>
        <Pressable style={[s.flex, s.row]} disabled={!hint} onPress={() => setTip((v) => !v)} onLongPress={() => setTip(true)} testID={testID && hint ? `${testID}-label` : undefined} accessibilityHint={hint}>
          <Text style={[s.p, s.flexShrink, disabled && { color: C.muted }]}>{label}</Text>{!!hint && <Info size={15} color={C.muted} />}
        </Pressable>
        <Switch testID={testID} value={!!value} disabled={disabled} onValueChange={onChange} trackColor={{ true: C.brandPrimary, false: C.borderStrong }} thumbColor="#FFFFFF" />
      </View>
      {tip && !!hint && <Text style={[s.p, s.muted]} testID={testID ? `${testID}-tip` : undefined}>{hint}</Text>}
    </View>
  );
};

export const Banner = ({ children, tone = "warning", testID }: { children: ReactNode; tone?: "warning" | "error" | "success"; testID?: string }) => {
  const t = { warning: [C.warningSoft, C.warning, C.accent], error: [C.errorSoft, C.error, "#FCA5A5"], success: [C.successSoft, C.success, "#6EE7B7"] }[tone];
  return <View testID={testID} style={[s.banner, { backgroundColor: t[0], borderColor: t[2] }]}>{typeof children === "string" ? <Text style={[s.p, { color: t[1] }]}>{children}</Text> : children}</View>;
};

export function confirm(title: string, msg: string): Promise<boolean> {
  if (Platform.OS === "web") return Promise.resolve(window.confirm(`${title}\n\n${msg}`));
  return new Promise((res) => Alert.alert(title, msg, [{ text: "Cancelar", style: "cancel", onPress: () => res(false) }, { text: "Confirmar", onPress: () => res(true) }]));
}

export const s = StyleSheet.create({
  flex: { flex: 1 },
  flexShrink: { flexShrink: 1 },
  row: { flexDirection: "row", alignItems: "center", gap: 8 },
  screen: { flex: 1, backgroundColor: C.surface },
  header: { flexDirection: "row", alignItems: "center", gap: 8, paddingHorizontal: 16, paddingTop: 8, paddingBottom: 12 },
  title: { fontFamily: F.display, fontSize: 26, lineHeight: 31, color: C.onSurface, letterSpacing: -0.4, flexShrink: 1 },
  sub: { fontFamily: F.body, fontSize: 13, color: C.muted, marginTop: 2 },
  content: { paddingHorizontal: 16, gap: 14 },
  footer: { paddingHorizontal: 16, paddingTop: 12, borderTopWidth: 1, borderTopColor: C.border, backgroundColor: C.surfaceSecondary, gap: 8 },
  iconBtn: { minWidth: 44, minHeight: 44, alignItems: "center", justifyContent: "center" },
  badge: { position: "absolute", top: 4, right: 2, minWidth: 18, height: 18, borderRadius: 9, backgroundColor: C.accent, alignItems: "center", justifyContent: "center", paddingHorizontal: 4 },
  badgeTxt: { color: "#FFFFFF", fontFamily: F.bodyBold, fontSize: 10 },
  avatarBtn: { minWidth: 44, minHeight: 44, alignItems: "center", justifyContent: "center" },
  avatar: { width: 34, height: 34, borderRadius: 17 },
  avatarFb: { backgroundColor: C.brandPrimary, alignItems: "center", justifyContent: "center" },
  avatarTxt: { color: C.onBrand, fontFamily: F.bodyBold, fontSize: 14 },
  card: { backgroundColor: C.surfaceSecondary, borderRadius: 18, borderWidth: 1, borderColor: C.border, padding: 16, gap: 10 },
  h: { fontFamily: F.displaySemi, fontSize: 18, color: C.onSurface },
  p: { fontFamily: F.body, fontSize: 14, color: C.onSurfaceSecondary, lineHeight: 20 },
  muted: { color: C.muted },
  bold: { fontFamily: F.bodyBold },
  label: { fontFamily: F.bodyBold, fontSize: 11, color: C.muted, letterSpacing: 0.8, textTransform: "uppercase", marginBottom: 6 },
  btn: { minHeight: 48, borderRadius: 999, paddingHorizontal: 20, flexDirection: "row", alignItems: "center", justifyContent: "center", gap: 8, borderWidth: 1 },
  btnSm: { minHeight: 40, paddingHorizontal: 14 },
  btnIcon: { minWidth: 48, minHeight: 48, paddingHorizontal: 12, gap: 0 },
  btnTxt: { fontFamily: F.bodyBold, fontSize: 15, flexShrink: 1, textAlign: "center" },
  btnTxtSm: { fontSize: 13 },
  disabled: { opacity: 0.45 },
  pressed: { opacity: 0.75, transform: [{ scale: 0.98 }] },
  field: { gap: 0 },
  input: { minHeight: 48, borderRadius: 12, borderWidth: 1, borderColor: C.border, backgroundColor: C.surfaceSecondary, paddingHorizontal: 14, fontFamily: F.body, fontSize: 15, color: C.onSurface },
  inputMulti: { minHeight: 96, paddingTop: 12, textAlignVertical: "top" },
  inputOff: { backgroundColor: C.surfaceTertiary, color: C.muted },
  inputPw: { paddingRight: 52 },
  between: { flexDirection: "row", alignItems: "center", justifyContent: "space-between", gap: 8 },
  inputGrow: { flex: 1, minWidth: 0, width: 0, paddingHorizontal: 10 },
  eye: { position: "absolute", right: 2, top: 0, bottom: 0, width: 48, alignItems: "center", justifyContent: "center" },
  fieldErr: { fontFamily: F.body, fontSize: 12, color: C.error, marginTop: 4 },
  select: { minHeight: 48, borderRadius: 12, borderWidth: 1, borderColor: C.border, backgroundColor: C.surfaceSecondary, paddingHorizontal: 14, flexDirection: "row", alignItems: "center", justifyContent: "space-between", gap: 8 },
  selectTxt: { flex: 1, fontFamily: F.body, fontSize: 15, color: C.onSurface },
  overlay: { flex: 1, backgroundColor: C.overlay },
  sheet: { backgroundColor: C.surface, borderTopLeftRadius: 26, borderTopRightRadius: 26, maxHeight: "88%", paddingTop: 8 },
  grab: { alignSelf: "center", width: 44, height: 5, borderRadius: 3, backgroundColor: C.borderStrong },
  sheetHead: { flexDirection: "row", alignItems: "center", paddingLeft: 20, paddingRight: 8, paddingTop: 4 },
  sheetTitle: { flex: 1, fontFamily: F.display, fontSize: 20, color: C.onSurface },
  sheetBody: { paddingHorizontal: 20, paddingBottom: 8, gap: 12 },
  search: { flexDirection: "row", alignItems: "center", gap: 8, borderWidth: 1, borderColor: C.border, borderRadius: 12, paddingHorizontal: 12, backgroundColor: C.surfaceSecondary },
  searchInput: { flex: 1, minHeight: 44, fontFamily: F.body, fontSize: 15, color: C.onSurface },
  optList: { maxHeight: 460 },
  opt: { minHeight: 50, flexDirection: "row", alignItems: "center", justifyContent: "space-between", borderBottomWidth: 1, borderBottomColor: C.divider, paddingVertical: 10 },
  optPressed: { backgroundColor: C.surfaceTertiary },
  optTxt: { flex: 1, fontFamily: F.body, fontSize: 15, color: C.onSurface },
  optSel: { fontFamily: F.bodyBold, color: C.brandPrimary },
  chips: { gap: 8, paddingVertical: 2 },
  chip: { minHeight: 38, borderRadius: 999, borderWidth: 1, borderColor: C.border, backgroundColor: C.surfaceSecondary, paddingHorizontal: 14, justifyContent: "center" },
  chipActive: { backgroundColor: C.brandPrimary, borderColor: C.brandPrimary },
  chipTxt: { fontFamily: F.bodyBold, fontSize: 12, color: C.onSurfaceSecondary },
  chipTxtActive: { color: C.onBrandPrimary },
  pill: { alignSelf: "flex-start", borderRadius: 999, borderWidth: 1, paddingHorizontal: 10, paddingVertical: 4 },
  pillTxt: { fontFamily: F.bodyBold, fontSize: 11 },
  empty: { borderWidth: 1, borderStyle: "dashed", borderColor: C.borderStrong, borderRadius: 18, padding: 28, alignItems: "center" },
  emptyTxt: { fontFamily: F.body, fontSize: 14, color: C.muted, textAlign: "center" },
  loading: { padding: 40, alignItems: "center", gap: 10 },
  kv: { flexDirection: "row", justifyContent: "space-between", gap: 12, paddingVertical: 8, borderBottomWidth: 1, borderBottomColor: C.divider },
  kvK: { fontFamily: F.body, fontSize: 14, color: C.muted, flexShrink: 1 },
  kvV: { fontFamily: F.bodyMed, fontSize: 14, color: C.onSurface, textAlign: "right", flexShrink: 1 },
  toggle: { flexDirection: "row", alignItems: "center", gap: 12, minHeight: 48 },
  banner: { borderRadius: 14, borderWidth: 1, padding: 12, gap: 6 },
  grid2: { flexDirection: "row", flexWrap: "wrap", gap: 10 },
  half: { flexBasis: "47%", flexGrow: 1 },
});

import { useState } from "react";
import { Platform, Pressable, StyleSheet, Text, View } from "react-native";
import DateTimePicker, { DateTimePickerAndroid } from "@react-native-community/datetimepicker";
import { CalendarDays, ChevronLeft, ChevronRight, Clock } from "lucide-react-native";
import { C, F } from "@/src/theme";

// Calendário dos campos de data: nativo no iPhone/Android; no navegador (pré-visualização) um calendário simples.
export const isoOf = (d: Date) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
export const toDate = (iso?: string | null) => { if (!iso) return undefined; const [y, m, d] = iso.slice(0, 10).split("-").map(Number); return new Date(y, m - 1, d, 12); };
export const dateBlocked = (iso: string, min?: string, max?: string, allowedDays?: number[]) =>
  (!!min && iso < min) || (!!max && iso > max) || (!!allowedDays?.length && !allowedDays.includes(Number(iso.slice(8, 10))));

type P = { value?: string; min?: string; max?: string; allowedDays?: number[]; onPick: (iso: string) => void; testID?: string; Sheet: any };
const MESES = ["Janeiro", "Fevereiro", "Março", "Abril", "Maio", "Junho", "Julho", "Agosto", "Setembro", "Outubro", "Novembro", "Dezembro"];
const pad2 = (n: number) => String(n).padStart(2, "0");
const SLOTS = Array.from({ length: 30 }, (_, i) => `${pad2(7 + Math.floor(i / 2))}:${i % 2 ? "30" : "00"}`);

/** Seletor de hora: nativo no iPhone/Android; no navegador, grade de horários de 30 em 30 min. */
export function TimeButton({ value, onPick, testID, Sheet }: { value?: string; onPick: (hhmm: string) => void; testID?: string; Sheet: any }) {
  const [open, setOpen] = useState(false);
  const [h, m] = (value || "09:00").split(":").map(Number);
  const initial = new Date(2000, 0, 1, h || 9, m || 0);
  const fmt = (d: Date) => `${pad2(d.getHours())}:${pad2(d.getMinutes())}`;
  const press = () => {
    if (Platform.OS === "android") DateTimePickerAndroid.open({ value: initial, mode: "time", is24Hour: true, onChange: (e, d) => { if (e.type === "set" && d) onPick(fmt(d)); } });
    else setOpen(true);
  };
  return (
    <>
      <Pressable onPress={press} style={st.btn} testID={testID ? `${testID}-clock-btn` : undefined} accessibilityLabel="Escolher horário" hitSlop={4}>
        <Clock size={20} color={C.onSurface} />
      </Pressable>
      {open && (
        <Sheet visible onClose={() => setOpen(false)} title="Escolha o horário" testID={testID ? `${testID}-clock` : undefined}>
          {Platform.OS === "ios" ? <IOSTime initial={initial} onPick={(x) => { onPick(fmt(x)); setOpen(false); }} /> : (
            <View style={st.slots}>
              {SLOTS.map((t) => (
                <Pressable key={t} onPress={() => { onPick(t); setOpen(false); }} style={[st.slot, t === value && st.cellSel]} testID={`${testID || "time"}-slot-${t.replace(":", "")}`}>
                  <Text style={[st.day, t === value && st.daySel]}>{t}</Text>
                </Pressable>
              ))}
            </View>
          )}
        </Sheet>
      )}
    </>
  );
}

function IOSTime({ initial, onPick }: { initial: Date; onPick: (d: Date) => void }) {
  const [d, setD] = useState(initial);
  return (
    <View style={{ gap: 12 }}>
      <DateTimePicker value={d} mode="time" display="spinner" locale="pt-BR" is24Hour minuteInterval={5} onChange={(_, x) => x && setD(x)} />
      <Pressable onPress={() => onPick(d)} style={st.ok} testID="time-confirm-btn"><Text style={st.okTxt}>Confirmar</Text></Pressable>
    </View>
  );
}

export function CalendarButton({ value, min, max, allowedDays, onPick, testID, Sheet }: P) {
  const [open, setOpen] = useState(false);
  const initial = toDate(value) || toDate(min) || (max ? new Date(new Date().getFullYear() - 30, 0, 1, 12) : new Date());
  const press = () => {
    if (Platform.OS === "android") {
      DateTimePickerAndroid.open({ value: initial, mode: "date", minimumDate: toDate(min), maximumDate: toDate(max),
        onChange: (e, d) => { if (e.type === "set" && d) onPick(isoOf(d)); } });
    } else setOpen(true);
  };
  return (
    <>
      <Pressable onPress={press} style={st.btn} testID={testID ? `${testID}-calendar-btn` : undefined} accessibilityLabel="Abrir calendário" hitSlop={4}>
        <CalendarDays size={20} color={C.onSurface} />
      </Pressable>
      {open && (
        <Sheet visible onClose={() => setOpen(false)} title="Escolha a data" testID={testID ? `${testID}-calendar` : undefined}>
          {Platform.OS === "ios"
            ? <IOSPicker initial={initial} min={min} max={max} onPick={(iso) => { onPick(iso); setOpen(false); }} />
            : <MonthGrid initial={initial} min={min} max={max} allowedDays={allowedDays} testID={testID} onPick={(iso) => { onPick(iso); setOpen(false); }} />}
        </Sheet>
      )}
    </>
  );
}

function IOSPicker({ initial, min, max, onPick }: { initial: Date; min?: string; max?: string; onPick: (iso: string) => void }) {
  const [d, setD] = useState(initial);
  return (
    <View style={{ gap: 12 }}>
      <DateTimePicker value={d} mode="date" display="inline" locale="pt-BR" themeVariant="light" accentColor={C.brandPrimary}
        minimumDate={toDate(min)} maximumDate={toDate(max)} onChange={(_, x) => x && setD(x)} />
      <Pressable onPress={() => onPick(isoOf(d))} style={st.ok} testID="calendar-confirm-btn"><Text style={st.okTxt}>Confirmar</Text></Pressable>
    </View>
  );
}

function MonthGrid({ initial, min, max, allowedDays, onPick, testID }: { initial: Date; min?: string; max?: string; allowedDays?: number[]; onPick: (iso: string) => void; testID?: string }) {
  const [ym, setYm] = useState({ y: initial.getFullYear(), m: initial.getMonth() });
  const first = new Date(ym.y, ym.m, 1).getDay();
  const days = new Date(ym.y, ym.m + 1, 0).getDate();
  const cells = [...Array(first).fill(null), ...Array.from({ length: days }, (_, i) => i + 1)];
  const go = (dm: number) => setYm(({ y, m }) => ({ y: y + Math.floor((m + dm) / 12), m: (((m + dm) % 12) + 12) % 12 }));
  const sel = isoOf(initial);
  return (
    <View style={{ gap: 10 }}>
      <View style={st.head}>
        <Pressable onPress={() => go(-12)} style={st.nav} testID="calendar-prev-year"><Text style={st.navTxt}>«</Text></Pressable>
        <Pressable onPress={() => go(-1)} style={st.nav} testID="calendar-prev-month"><ChevronLeft size={20} color={C.onSurface} /></Pressable>
        <Text style={st.title} testID="calendar-month-label">{MESES[ym.m]} {ym.y}</Text>
        <Pressable onPress={() => go(1)} style={st.nav} testID="calendar-next-month"><ChevronRight size={20} color={C.onSurface} /></Pressable>
        <Pressable onPress={() => go(12)} style={st.nav} testID="calendar-next-year"><Text style={st.navTxt}>»</Text></Pressable>
      </View>
      <View style={st.grid}>
        {["D", "S", "T", "Q", "Q", "S", "S"].map((w, i) => <Text key={i} style={st.wk}>{w}</Text>)}
        {cells.map((d, i) => {
          if (!d) return <View key={i} style={st.cell} />;
          const iso = isoOf(new Date(ym.y, ym.m, d, 12));
          const off = dateBlocked(iso, min, max, allowedDays);
          return (
            <Pressable key={i} disabled={off} onPress={() => onPick(iso)} style={[st.cell, iso === sel && st.cellSel]} testID={`${testID || "calendar"}-day-${d}`}>
              <Text style={[st.day, off && st.dayOff, iso === sel && st.daySel]}>{d}</Text>
            </Pressable>
          );
        })}
      </View>
    </View>
  );
}

const st = StyleSheet.create({
  btn: { width: 48, height: 48, borderRadius: 12, borderWidth: 1, borderColor: C.border, backgroundColor: C.surfaceSecondary, alignItems: "center", justifyContent: "center" },
  ok: { minHeight: 48, borderRadius: 999, backgroundColor: C.brandPrimary, alignItems: "center", justifyContent: "center" },
  okTxt: { color: C.onBrandPrimary, fontFamily: F.bodyBold, fontSize: 15 },
  head: { flexDirection: "row", alignItems: "center", gap: 4 },
  nav: { width: 44, height: 44, alignItems: "center", justifyContent: "center" },
  navTxt: { fontFamily: F.bodyBold, fontSize: 20, color: C.onSurface },
  title: { flex: 1, textAlign: "center", fontFamily: F.displaySemi, fontSize: 17, color: C.onSurface },
  grid: { flexDirection: "row", flexWrap: "wrap" },
  wk: { width: `${100 / 7}%`, textAlign: "center", fontFamily: F.bodyBold, fontSize: 11, color: C.muted, paddingVertical: 6 },
  cell: { width: `${100 / 7}%`, height: 44, alignItems: "center", justifyContent: "center", borderRadius: 22 },
  cellSel: { backgroundColor: C.brandPrimary },
  day: { fontFamily: F.bodyMed, fontSize: 15, color: C.onSurface },
  dayOff: { color: C.borderStrong, textDecorationLine: "line-through" },
  daySel: { color: C.onBrandPrimary, fontFamily: F.bodyBold },
  slots: { flexDirection: "row", flexWrap: "wrap", gap: 8 },
  slot: { width: "22%", height: 44, borderRadius: 12, borderWidth: 1, borderColor: C.border, alignItems: "center", justifyContent: "center" },
});

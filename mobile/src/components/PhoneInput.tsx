import { View } from "react-native";
import { Input, Select } from "@/src/ui";
import { PAISES, splitPhone, maskPhone } from "@/src/format";

type P = { label?: string; value?: string; onChange: (v: string) => void; testID?: string; style?: any; editable?: boolean; right?: any };
/** Telefone com país: Brasil (+55) mascarado (71) 99999-9999; demais países gravados como "+CC número". */
export function PhoneInput({ label, value, onChange, testID, style, editable, right }: P) {
  const [cc, n] = splitPhone(value);
  const emit = (c: string, num: string) => onChange(c === "55" ? maskPhone(num) : maskPhone(`+${c}${String(num).replace(/\D/g, "")}`));
  return (
    <View style={[{ gap: 6 }, style]}>
      <Select label={label ? `${label} – país` : "País"} value={cc} onChange={(c) => emit(c || "55", n)} allowEmpty={false} searchable
        options={PAISES.map(([c, nome]) => ({ value: c, label: `+${c} ${nome}` }))} testID={`${testID}-pais`} />
      <Input label={label} value={cc === "55" ? maskPhone(n) : n.replace(/(\d{3})(?=\d)/g, "$1 ")} onChange={(t) => emit(cc, t)} keyboardType="phone-pad"
        placeholder={cc === "55" ? "(00) 00000-0000" : "número"} editable={editable} right={right} testID={testID} />
    </View>
  );
}

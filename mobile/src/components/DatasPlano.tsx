import { useState } from "react";
import { Text, View } from "react-native";
import { acharParte } from "@/src/components/ParcelasImob";
import { aplicarDia, comDia, diasDe, erroData, hojeISO, pad, proxPermitido, toISO } from "@/src/datasPlano";
import { Btn, DateInput, Select, confirm, s } from "@/src/ui";

/** Espelha frontend/src/components/DatasPlano.jsx */
const base = (parte: any, value: any[]) => (value?.length ? value : (parte?.parcelas || []).map((x: any) => ({ valor: x.valor, vencimento: toISO(x.vencimento), editada: false })));

export function DatasPlano({ res, regras, f, setF }: { res: any; regras: any; f: any; setF: (v: any) => void }) {
  const hoje = hojeISO();
  const dias = diasDe(regras);
  const [aviso, setAviso] = useState("");
  const [erro, setErro] = useState("");
  const pLot = acharParte(res, regras, "lot");
  const pImob = acharParte(res, regras, "imob");
  if (!pLot && !pImob) return null;
  const lot = base(pLot, f.parcelas_lot);
  const imob = base(pImob, f.parcelas_imob);
  const ini = (l: any[]) => (l[0] && (l[0].vencimento || "") <= hoje ? 1 : 0);
  const ref = lot.length > ini(lot) ? lot : imob;
  const primeira0 = f.primeiro_vencimento || ref[ini(ref)]?.vencimento || proxPermitido(hoje, dias);
  const dia0 = Number(f.dia_vencimento || primeira0.split("-")[2]);
  const aplicar = (dia: number, primeira: string, sobrescrever = false) => {
    const e = erroData(primeira, 1, dias, hoje);
    if (e) { setErro(e); return; }
    setErro("");
    const o = { dia, primeira, hoje, sobrescrever };
    setF({ ...f, dia_vencimento: dia, primeiro_vencimento: primeira, ...(pLot ? { parcelas_lot: aplicarDia(lot, o) } : {}), ...(pImob && !pImob.datas_urba ? { parcelas_imob: aplicarDia(imob, o) } : {}) });
    setAviso(`Datas atualizadas com o dia ${pad(dia)} em todas as parcelas`);
  };
  const reaplicar = async () => {
    const tem = [...lot, ...imob].some((x: any) => x.data_ajustada);
    aplicar(dia0, primeira0, tem && (await confirm("Reaplicar o mesmo dia", "Sobrescrever também as datas ajustadas manualmente?")));
  };
  return (
    <View style={{ gap: 6, borderWidth: 1, borderColor: "#CBD5E1", borderRadius: 12, padding: 10 }} testID="datas-plano">
      <Text style={s.bold}>Datas do plano de pagamento</Text>
      <Select label="DIA DE VENCIMENTO" value={String(dia0)} allowEmpty={false} options={(dias.length ? dias : Array.from({ length: 31 }, (_, i) => i + 1)).map((d: number) => ({ value: String(d), label: pad(d) }))}
        onChange={(v) => aplicar(Number(v), comDia(primeira0, Number(v), hoje))} testID="datas-plano-dia" />
      <DateInput label="1ª PARCELA APÓS O ATO" value={primeira0} onChange={(v) => v && aplicar(Number(v.split("-")[2]), v)} testID="datas-plano-primeira" />
      <Btn small variant="outline" label="Reaplicar o mesmo dia em todas" onPress={reaplicar} testID="datas-plano-reaplicar" />
      <Text style={s.p}>Dias permitidos: {dias.length ? dias.map(pad).join(", ") : "livre"} · o financiamento segue o mesmo dia</Text>
      {!!erro && <Text style={[s.p, { color: "#DC2626", fontWeight: "700" }]} testID="datas-plano-erro">{erro}</Text>}
      {!!aviso && !erro && <Text style={[s.p, { color: "#047857" }]} testID="datas-plano-aviso">{aviso}</Text>}
    </View>
  );
}

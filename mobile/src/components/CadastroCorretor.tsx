import { useEffect, useRef, useState } from "react";
import { PhoneInput } from "@/src/components/PhoneInput";
import { Pressable, StyleSheet, Text, View } from "react-native";
import { Check } from "lucide-react-native";
import { errMsg } from "@/src/api";
import { digits, maskCEP, maskCPF, maskPhone, validCPF, viaCep } from "@/src/format";
import { useProdutos } from "@/src/leads";
import { C, F } from "@/src/theme";
import { Btn, Chip, DateInput, Input, Label, s, TimeInput, todayISO } from "@/src/ui";
import { toast } from "@/src/toast";
import { ExtrasPrimeiroAcesso, extrasDe } from "@/src/components/PrimeiroAcesso";
import { PixCampos, pixBloqueia, pixErro } from "@/src/components/PixCampos";

const fromUser = (u: any) => ({
  name: u.name || "", cpf: maskCPF(u.cpf || ""), birth_date: u.birth_date || "", phone: maskPhone(u.phone || ""), creci: u.creci || "",
  endereco: { logradouro: "", numero: "", complemento: "", bairro: "", cidade: "", uf: "", ...(u.endereco || {}), cep: maskCEP(u.endereco?.cep || "") },
  produto: u.produto || { modo: "todos", itens: [] },
  notif_horario: { inicio: "08:00", fim: "18:00", ...(u.notif_horario || {}) },
});

/** Cadastro do corretor (Minha equipe, primeiro acesso): CPF, nascimento, WhatsApp, CRECI, endereço com CEP automático e produto. */
export function CadastroCorretor({ user, onSave, onDraft, submitLabel = "Salvar cadastro", sdr = user?.role === "SDR", primeiroAcesso = false, onFoto, comPix = false }: { comPix?: boolean; user: any; onSave: (d: any) => Promise<any>; onDraft?: (d: any) => void; submitLabel?: string; sdr?: boolean; primeiroAcesso?: boolean; onFoto?: () => void }) {
  const produtos = useProdutos();
  const [f, setF] = useState<any>(() => ({ ...fromUser(user), pix: { tipo: user.pix?.tipo || "cpf", chave: user.pix?.chave || "", titular: user.pix?.titular || user.name || "", titular_doc: user.pix?.titular_doc || user.cpf || "" }, ...(primeiroAcesso ? extrasDe(user) : {}) }));
  const [busy, setBusy] = useState(false);
  const [erro, setErro] = useState("");
  const primeira = useRef(true);
  useEffect(() => { if (!onDraft) return undefined; if (primeira.current) { primeira.current = false; return undefined; } const t = setTimeout(() => onDraft({ ...f, cpf: digits(f.cpf) }), 1500); return () => clearTimeout(t); }, [f]); // eslint-disable-line
  const sv = (k: string) => (v: any) => setF((x: any) => ({ ...x, [k]: v }));
  const se = (k: string) => async (v: string) => {
    const val = k === "cep" ? maskCEP(v) : v;
    setF((x: any) => ({ ...x, endereco: { ...x.endereco, [k]: val } }));
    if (k === "cep" && digits(val).length === 8) {
      const r = await viaCep(val).catch(() => null);
      if (r && !r.erro) setF((x: any) => ({ ...x, endereco: { ...x.endereco, logradouro: r.logradouro, bairro: r.bairro, cidade: r.localidade, uf: r.uf } }));
      else toast.error("CEP não encontrado");
    }
  };
  const toggle = (id: string) => setF((x: any) => ({ ...x, produto: { ...x.produto, itens: x.produto.itens.includes(id) ? x.produto.itens.filter((i: string) => i !== id) : [...x.produto.itens, id] } }));
  const submit = async () => {
    setErro("");
    if (!validCPF(f.cpf)) { setErro("CPF inválido"); return toast.error("CPF inválido"); }
    const usaPix = primeiroAcesso || (comPix && !!f.pix?.chave);
    if (usaPix && f.pix && pixErro(f.pix)) return toast.error(`Chave Pix: ${pixErro(f.pix)}`);
    if (usaPix && pixBloqueia(f.pix, f.cpf, f.name, !!user?.pix_liberado)) return toast.error("O titular do Pix deve ser o próprio cadastrado");
    setBusy(true);
    const { email, perfil_atendimento, pix, aceite_termos, ...base } = f;
    try { await onSave({ ...base, cpf: digits(f.cpf), ...(usaPix ? { pix } : {}), ...(primeiroAcesso ? { email, perfil_atendimento, aceite_termos } : {}) }); } catch (e) { setErro(errMsg(e)); toast.error(errMsg(e)); }
    setBusy(false);
  };
  const E = (k: string, l: string, style?: any, kb?: any) => <Input style={style} label={l} value={f.endereco[k]} onChange={se(k)} keyboardType={kb} testID={`cad-${k}`} />;
  return (
    <View style={{ gap: 12 }} testID="cadastro-corretor-form">
      {!!erro && <Text style={{ color: C.error, borderWidth: 1, borderColor: C.error, borderRadius: 8, padding: 8 }} testID="cad-erro">{erro}</Text>}
      <Input label="Nome completo" value={f.name} onChange={sv("name")} testID="cad-name" />
      <View style={s.grid2}>
        <Input style={s.half} label="CPF" value={f.cpf} onChange={(v) => sv("cpf")(maskCPF(v))} keyboardType="number-pad" testID="cad-cpf" />
        <DateInput style={s.half} label="Data de nascimento" value={f.birth_date} onChange={sv("birth_date")} max={todayISO()} testID="cad-birth" />
        <PhoneInput style={s.half} label="WhatsApp" value={f.phone} onChange={sv("phone")} testID="cad-phone" />
        {!sdr && <Input style={s.half} label="CRECI" value={f.creci} onChange={sv("creci")} testID="cad-creci" />}
      </View>
      <Label>Endereço (CEP preenche automaticamente)</Label>
      <View style={s.grid2}>
        {E("cep", "CEP", s.half, "number-pad")}
        {E("numero", "Número", s.half)}
      </View>
      {E("logradouro", "Logradouro")}
      <View style={s.grid2}>
        {E("complemento", "Complemento", s.half)}
        {E("bairro", "Bairro", s.half)}
        {E("cidade", "Cidade", s.half)}
        {E("uf", "UF", s.half)}
      </View>
      {comPix && !sdr && <>
        <Label>Horário de recebimento de notificações</Label>
        <View style={s.grid2}>
          <TimeInput style={s.half} label="Das" value={f.notif_horario.inicio} onChange={(v) => setF((x: any) => ({ ...x, notif_horario: { ...x.notif_horario, inicio: v } }))} testID="cad-notif-inicio" />
          <TimeInput style={s.half} label="Até" value={f.notif_horario.fim} onChange={(v) => setF((x: any) => ({ ...x, notif_horario: { ...x.notif_horario, fim: v } }))} testID="cad-notif-fim" />
        </View>
      </>}
      <Label>Produtos que vende</Label>
      <View style={s.row}>
        {[["todos", "Todos"], ["focado", "Focado"]].map(([k, l]) => (
          <Chip key={k} label={l} active={f.produto.modo === k} onPress={() => setF((x: any) => ({ ...x, produto: { ...x.produto, modo: k } }))} testID={`cad-produto-${k}`} />
        ))}
      </View>
      {f.produto.modo === "focado" && (
        <View style={st.box} testID="cad-produtos-lista">
          {produtos.map((p) => {
            const on = f.produto.itens.includes(p.id);
            return (
              <Pressable key={p.id} onPress={() => toggle(p.id)} style={st.opt} testID={`cad-produto-item-${p.id}`} accessibilityRole="checkbox" accessibilityState={{ checked: on }}>
                <View style={[st.chk, on && st.chkOn]}>{on && <Check size={14} color={C.onBrandPrimary} strokeWidth={3} />}</View>
                <Text style={st.optTxt}>{p.nome}</Text>
              </Pressable>
            );
          })}
        </View>
      )}
      {primeiroAcesso && <ExtrasPrimeiroAcesso f={f} setF={setF} temFoto={!!user.photo_id} onFoto={onFoto} />}
      {comPix && !primeiroAcesso && <View style={{ gap: 6 }}>
        <Label>Chave Pix (recebimento de comissões — titular deve ser o próprio corretor)</Label>
        <PixCampos v={f.pix} set={(p) => setF((x: any) => ({ ...x, pix: { ...x.pix, ...p } }))} doc={f.cpf} nome={f.name} prefix="cad-pix" />
      </View>}
      <Btn label={busy ? "Salvando…" : submitLabel} onPress={submit} loading={busy} testID="cad-submit-btn" />
    </View>
  );
}

const st = StyleSheet.create({
  box: { borderWidth: 1, borderColor: C.border, borderRadius: 14, padding: 8 },
  opt: { flexDirection: "row", alignItems: "center", gap: 10, minHeight: 44, paddingHorizontal: 6 },
  chk: { width: 22, height: 22, borderRadius: 6, borderWidth: 1.5, borderColor: C.borderStrong, alignItems: "center", justifyContent: "center" },
  chkOn: { backgroundColor: C.brandPrimary, borderColor: C.brandPrimary },
  optTxt: { fontFamily: F.bodyMed, fontSize: 14, color: C.onSurface },
});

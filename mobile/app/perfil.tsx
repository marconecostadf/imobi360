import { WhatsPrefCard } from "@/src/components/WhatsPref";
import { useState } from "react";
import { PhoneInput } from "@/src/components/PhoneInput";
import { useRouter } from "expo-router";
import { Pressable, StyleSheet, Text, View } from "react-native";
import { Image } from "expo-image";
import { api, errMsg, fileUrl, upload } from "@/src/api";
import { useAuth } from "@/src/auth";
import { fmtDate, maskCEP, maskCPF, maskPhone } from "@/src/format";
import { produtoResumo, useProdutos } from "@/src/leads";
import { pickFile } from "@/src/pick";
import { C, F } from "@/src/theme";
import { Btn, Card, H, Input, KV, Screen, Select, s } from "@/src/ui";
import { NotifPrefs } from "@/src/components/NotifPrefs";
import { usePreferencial } from "@/src/components/ProdutoPreferencial";
import { useLeaves } from "@/src/hooks";
import { PasswordForm } from "@/src/components/PasswordForm";
import { BiometriaCard } from "@/src/components/Biometria";
import { PixCard } from "@/src/components/PixCard";
import { toast } from "@/src/toast";
import { MinhasSessoes } from "@/src/components/Rodada11b";
import { SessoesLista } from "@/src/components/RodadaAval";

export default function Perfil() {
  const router = useRouter();
  const { user, refresh, meta, logout, can } = useAuth();
  const [phone, setPhone] = useState(maskPhone(user?.phone));
  const [genero, setGenero] = useState(user?.genero || "");
  const [nomeGuerra, setNomeGuerra] = useState(user?.nome_guerra || "");
  const produtos = useProdutos();
  if (!user) return null;
  const save = async () => { try { await api.put("/me/profile", { phone, genero, nome_guerra: nomeGuerra }); toast.success("Dados atualizados"); refresh(); } catch (e) { toast.error(errMsg(e)); } };
  const photo = async () => {
    try { const f = await pickFile({ pdf: false }); if (!f) return; await upload("/me/photo", f); toast.success("Foto atualizada"); refresh(); } catch (e) { toast.error(errMsg(e)); }
  };
  return (
    <Screen back title="Meu perfil" sub="Você pode alterar seu telefone e sua foto. Demais dados são mantidos pelo administrador." testID="perfil-page">
      <Card>
        <View style={s.row}>
          {user.photo_id ? <Image source={{ uri: fileUrl(user.photo_id) }} style={st.av} /> : <View style={[st.av, st.avFb]}><Text style={st.avTxt}>{user.name[0]}</Text></View>}
          <Pressable onPress={photo} testID="perfil-photo-btn" style={st.link}><Text style={st.linkTxt}>Alterar foto</Text></Pressable>
        </View>
        <KV k="Nome" v={user.name} /><KV k="E-mail" v={user.email} /><KV k="CPF" v={maskCPF(user.cpf)} />
        <KV k="CRECI" v={user.creci || "-"} /><KV k="Perfil" v={meta?.role_label?.[user.role]} testID="user-role-badge" /><KV k="Nascimento" v={fmtDate(user.birth_date)} />
        <KV k="Endereço" testID="perfil-endereco" v={user.endereco ? `${user.endereco.logradouro}, ${user.endereco.numero}${user.endereco.complemento ? " " + user.endereco.complemento : ""} · ${user.endereco.bairro} · ${user.endereco.cidade}/${user.endereco.uf} · CEP ${maskCEP(user.endereco.cep)}` : "-"} />
        <KV k="Produto" v={produtoResumo(user.produto, produtos)} testID="produto-resumo" />
        <Input label="Nome de guerra (opcional)" value={nomeGuerra} onChange={setNomeGuerra} testID="perfil-nome-guerra-input" />
        <PhoneInput label="Telefone / WhatsApp" value={phone} onChange={setPhone} testID="perfil-phone-input" />
        <Select label={`Cargo nas mensagens aos clientes (${user.cargo || "-"})`} value={genero} onChange={setGenero} placeholder="Não informar"
          options={[{ value: "F", label: "Feminino (ex.: Corretora)" }, { value: "M", label: "Masculino (ex.: Corretor)" }, { value: "N", label: "Prefiro não informar" }]} testID="perfil-genero" />
        <Btn label="Salvar" onPress={save} testID="perfil-save-btn" />
      </Card>
      <Card>
        <H>Alterar senha</H>
        <PasswordForm askCurrent onSubmit={async (p, cur) => { await api.post("/auth/change-password", { current_password: cur, new_password: p }); toast.success("Senha alterada"); }} />
      </Card>
      {can("espelho.ver") && <PrefPerfil />}
      <NotifPrefs />
      <BiometriaCard />
      <MinhasSessoes />
      <SessoesLista />
      <Btn variant="outline" label="Sobre o app" onPress={() => router.push("/sobre" as any)} testID="perfil-sobre-btn" />
      <Btn variant="outline" label="Sair" onPress={logout} testID="perfil-logout-btn" />
      <PixCard alvo={user} proprio />
      <WhatsPrefCard alvo={user} proprio />
    </Screen>
  );
}

const st = StyleSheet.create({
  av: { width: 72, height: 72, borderRadius: 36 },
  avFb: { backgroundColor: C.brandPrimary, alignItems: "center", justifyContent: "center" },
  avTxt: { fontFamily: F.display, fontSize: 28, color: C.onBrand },
  link: { minHeight: 44, justifyContent: "center", paddingHorizontal: 8 },
  linkTxt: { fontFamily: F.bodyBold, color: C.brandPrimary, fontSize: 15 },
});

function PrefPerfil() {
  const { options } = useLeaves();
  const pf = usePreferencial();
  return (
    <Card testID="perfil-produto-preferencial">
      <H>Produto preferencial do espelho</H>
      <Select label="O espelho abre direto neste produto (só um)" value={pf.pref || ""} onChange={(v) => pf.salvar(v || null)} options={options.filter((o) => pf.pode(o.value))} placeholder="Nenhum (abrir como hoje)" testID="perfil-produto-preferencial-select" />
    </Card>
  );
}

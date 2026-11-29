import { WhatsPrefCard } from "@/components/WhatsPref";
import { NovoAcessoAviso, SessoesLista } from "@/components/RodadaAval";
import { ehCelular } from "@/version";
import { useState } from "react";
import { PhoneField } from "@/components/PhoneField";
import { Link } from "react-router-dom";
import { toast } from "sonner";
import { api, errMsg, maskPhone, fileUrl, maskCPF, maskCEP, fmtDate } from "@/lib/api";
import { ProdutoResumo, useProdutos } from "@/components/CadastroCorretor";
import { useAuth } from "@/context/Auth";
import { PageHead, Card, TextField, NativeSelect } from "@/components/Kit";
import { BiometriaCard } from "@/components/Biometria";
import { PixCard } from "@/components/PixCard";
import { usePreferencial } from "@/components/ProdutoPreferencial";
import { useLeaves } from "@/pages/Tabelas";
import { Button } from "@/components/ui/button";
import { PasswordForm } from "@/pages/FirstAccess";
import { NotifPerfil } from "@/components/NotifPerfil";
import { InstalarAppMenu } from "@/components/OfertaInstalacao";
import { MinhasSessoes } from "@/components/Rodada11b";

export default function MeuPerfil() {
  return <><NovoAcessoAviso /><MeuPerfil0 /><div className="mt-6 max-w-2xl"><SessoesLista /></div></>;
}

function MeuPerfil0() {
  const { user, refresh, meta, can } = useAuth();
  const produtos = useProdutos();
  const [phone, setPhone] = useState(maskPhone(user.phone));
  const [genero, setGenero] = useState(user.genero || "");
  const [guerra, setGuerra] = useState(user.nome_guerra ?? "");
  const save = async () => {
    try {
      await api.put("/me/profile", { phone, genero, nome_guerra: guerra });
      toast.success("Dados atualizados");
      refresh();
    } catch (e) { toast.error(errMsg(e)); }
  };
  const photo = async (f) => {
    const fd = new FormData();
    fd.append("file", f);
    try { await api.post("/me/photo", fd); toast.success("Foto atualizada"); refresh(); } catch (e) { toast.error(errMsg(e)); }
  };
  return (
    <div data-testid="perfil-page">
      <PageHead title="Meu perfil" sub="Você pode alterar seu telefone e sua foto. Demais dados são mantidos pelo administrador.">
        <Button asChild variant="outline" className="rounded-full" data-testid="perfil-sobre"><Link to="/sobre">Sobre o app</Link></Button>
      </PageHead>
      <div className="grid gap-6 lg:grid-cols-2 [&>*]:min-w-0">
        <PixCard alvo={user} proprio />
        <WhatsPrefCard alvo={user} proprio />
        <Card className="space-y-4">
          <div className="flex items-center gap-4">
            {user.photo_id ? <img src={fileUrl(user.photo_id)} alt="" className="h-20 w-20 rounded-full object-cover" /> : <div className="grid h-20 w-20 place-items-center rounded-full bg-primary text-2xl font-bold text-white">{user.name[0]}</div>}
            <label className="cursor-pointer text-sm font-semibold text-primary hover:underline">
              Alterar foto
              <input type="file" accept="image/*" className="hidden" data-testid="perfil-photo-input" onChange={(e) => e.target.files[0] && photo(e.target.files[0])} />
            </label>
          </div>
          <dl className="grid grid-cols-2 gap-3 text-sm">
            {[["Nome", user.name], ["E-mail", user.email], ["CPF", maskCPF(user.cpf)], ["CRECI", user.creci || "-"], ["Perfil", meta?.role_label?.[user.role]], ["Nascimento", fmtDate(user.birth_date)],
              ["Endereço", user.endereco ? `${user.endereco.logradouro}, ${user.endereco.numero}${user.endereco.complemento ? " " + user.endereco.complemento : ""} · ${user.endereco.bairro} · ${user.endereco.cidade}/${user.endereco.uf} · CEP ${maskCEP(user.endereco.cep)}` : "-"],
              ["Produto", <ProdutoResumo key="p" produto={user.produto} produtos={produtos} />]].map(([k, v]) => (
              <div key={k} className={k === "Endereço" ? "col-span-2" : ""}><dt className="text-xs uppercase text-muted-foreground">{k}</dt><dd className="font-medium">{v}</dd></div>
            ))}
          </dl>
          <div className="flex flex-wrap items-end gap-2 [&>*]:min-w-0 max-sm:[&>*]:basis-full">
            <PhoneField className="flex-1" label="Telefone / WhatsApp" value={phone} onChange={setPhone} testid="perfil-phone-input" />
            <NativeSelect className="w-56" label={`Cargo: ${user.cargo || "-"}`} value={genero} onChange={setGenero} placeholder="Não informar" options={[{ value: "F", label: "Feminino (ex.: Corretora)" }, { value: "M", label: "Masculino (ex.: Corretor)" }, { value: "N", label: "Prefiro não informar" }]} testid="perfil-genero-select" />
            <TextField label="Nome de guerra (nos orçamentos)" value={guerra} onChange={setGuerra} testid="perfil-nome-guerra" />
            <Button onClick={save} data-testid="perfil-save-btn">Salvar</Button>
          </div>
        </Card>
        <Card>
          <h3 className="mb-4 font-display text-lg font-semibold">Alterar senha</h3>
          <PasswordForm askCurrent onSubmit={async (p, cur) => { await api.post("/auth/change-password", { current_password: cur, new_password: p }); toast.success("Senha alterada"); }} />
        </Card>
        {ehCelular() && <BiometriaCard />}
        <InstalarAppMenu className="w-fit" />
        {can("espelho.ver") && <PrefPerfil />}
        <NotifPerfil />
        <MinhasSessoes />
      </div>
    </div>
  );
}

function PrefPerfil() {
  const { options } = useLeaves();
  const pf = usePreferencial();
  return (
    <Card className="max-w-xl space-y-2" data-testid="perfil-produto-preferencial">
      <h3 className="font-display text-lg font-semibold">Produto preferencial do espelho</h3>
      <p className="text-xs text-muted-foreground">O espelho abre direto neste produto. Só um por vez.</p>
      <NativeSelect label="" value={pf.pref || ""} onChange={(v) => pf.salvar(v || null)} options={options.filter((o) => pf.pode(o.value))} placeholder="Nenhum (abrir como hoje)" testid="perfil-produto-preferencial-select" />
    </Card>
  );
}

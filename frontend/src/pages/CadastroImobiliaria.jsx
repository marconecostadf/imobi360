import { useState } from "react";
import { Link } from "react-router-dom";
import { CheckCircle2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { AuthShell } from "@/pages/Login";
import { api, errMsg } from "@/lib/api";
import { PasswordInput } from "@/components/Inputs";
import { PhoneInput } from "@/components/PhoneField";

const CAMPOS = [["nome", "Nome da imobiliária *"], ["cnpj", "CNPJ"], ["email", "E-mail da imobiliária *"], ["cidade", "Cidade"], ["uf", "UF"], ["resp_nome", "Seu nome (responsável) *"], ["resp_email", "Seu e-mail (será o seu login) *"]];

export default function CadastroImobiliaria() {
  const [f, setF] = useState({ nome: "", cnpj: "", email: "", telefone: "", cidade: "", uf: "", resp_nome: "", resp_email: "", resp_whatsapp: "", senha: "" });
  const [ok, setOk] = useState("");
  const [erro, setErro] = useState("");
  const [busy, setBusy] = useState(false);
  const enviar = async (e) => {
    e.preventDefault(); setErro(""); setBusy(true);
    try { setOk((await api.post("/public/imobiliarias/cadastro", f)).data.message); } catch (err) { setErro(errMsg(err)); }
    setBusy(false);
  };
  if (ok) return (
    <AuthShell title="Cadastro recebido">
      <div className="space-y-4 text-center" data-testid="cad-imob-ok"><CheckCircle2 className="mx-auto h-12 w-12 text-emerald-600" /><p>{ok}</p><Link to="/login" className="font-semibold text-primary">Voltar ao login</Link></div>
    </AuthShell>
  );
  return (
    <AuthShell title="Cadastrar minha imobiliária" sub="Use o Imobi360 na sua imobiliária. Após a aprovação, você configura logo, produtos e usuários.">
      <form onSubmit={enviar} className="space-y-3" data-testid="cad-imob-form">
        {CAMPOS.map(([k, l]) => <div key={k} className="space-y-1"><Label>{l}</Label><Input value={f[k]} onChange={(e) => setF({ ...f, [k]: e.target.value })} data-testid={`cad-imob-${k}`} /></div>)}
        <div className="space-y-1"><Label>Seu WhatsApp *</Label><PhoneInput value={f.resp_whatsapp} onChange={(v) => setF({ ...f, resp_whatsapp: v })} testid="cad-imob-resp_whatsapp" /></div>
        <div className="space-y-1"><Label>Senha (8+ caracteres, letras e números) *</Label><PasswordInput value={f.senha} onChange={(e) => setF({ ...f, senha: e.target.value })} testid="cad-imob-senha" /></div>
        {erro && <p className="rounded-lg bg-red-50 p-2 text-sm text-red-700" data-testid="cad-imob-erro">{erro}</p>}
        <Button type="submit" className="w-full" disabled={busy} data-testid="cad-imob-enviar">{busy ? "Enviando..." : "Enviar cadastro"}</Button>
        <p className="text-center text-sm"><Link to="/login" className="text-primary" data-testid="cad-imob-voltar">Voltar ao login</Link></p>
      </form>
    </AuthShell>
  );
}

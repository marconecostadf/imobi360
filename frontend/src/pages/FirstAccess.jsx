import { useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { api, errMsg } from "@/lib/api";
import { AuthShell } from "@/pages/Login";
import { PasswordInput, DateInput } from "@/components/Inputs";

export function PasswordForm({ onSubmit, askCurrent, currentLabel = "Senha atual" }) {
  const [cur, setCur] = useState("");
  const [p1, setP1] = useState("");
  const [p2, setP2] = useState("");
  const [busy, setBusy] = useState(false);
  const [ok, setOk] = useState(false);
  const submit = async (e) => {
    e.preventDefault();
    if (p1 !== p2) return toast.error("As senhas não conferem");
    if (!window.confirm("Deseja realmente criar uma nova senha?")) return;
    setBusy(true);
    try {
      await onSubmit(p1, cur);
      setOk(true); setCur(""); setP1(""); setP2("");
    } catch (err) {
      toast.error(errMsg(err));
    } finally {
      setBusy(false);
    }
  };
  return (
    <form onSubmit={submit} className="space-y-4">
      {ok && <div className="rounded-lg border border-emerald-300 bg-emerald-50 p-3 text-sm font-semibold text-emerald-800" data-testid="pw-sucesso">Senha alterada com sucesso. A partir de agora entre com a NOVA senha.</div>}
      {askCurrent && (
        <div className="space-y-1.5"><Label>{currentLabel}</Label><PasswordInput testid="pw-current-input" value={cur} onChange={(e) => setCur(e.target.value)} required /></div>
      )}
      <div className="space-y-1.5"><Label>Nova senha</Label><PasswordInput testid="pw-new-input" value={p1} onChange={(e) => setP1(e.target.value)} required /></div>
      <div className="space-y-1.5"><Label>Confirmar nova senha</Label><PasswordInput testid="pw-confirm-input" value={p2} onChange={(e) => setP2(e.target.value)} required /></div>
      <p className="text-xs text-muted-foreground">Mínimo 8 caracteres, com letras e números.</p>
      <Button className="h-11 w-full rounded-full" disabled={busy} data-testid="pw-submit-btn">{busy ? "Salvando…" : "Salvar senha"}</Button>
    </form>
  );
}

export default function FirstAccess() {
  const [sp] = useSearchParams();
  const nav = useNavigate();
  return (
    <AuthShell title="Primeiro acesso" sub="Defina sua senha para entrar na Central de Vendas.">
      <PasswordForm onSubmit={async (p) => {
        await api.post("/auth/first-access", { token: sp.get("token"), new_password: p });
        toast.success("Senha definida! Faça login.");
        nav("/login");
      }} />
    </AuthShell>
  );
}

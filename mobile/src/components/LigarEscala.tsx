import { useEffect, useState } from "react";
import { Text, View } from "react-native";
import { router } from "expo-router";
import { api, errMsg } from "@/src/api";
import { useAuth } from "@/src/auth";
import { Btn, Card, Chip, Input, Label, P, Select, Toggle, s } from "@/src/ui";
import { toast } from "@/src/toast";

// Campo "LIGAR À ESCALA" no editor da roleta comum
export function LigarEscala({ r, setR, erro }: { r: any; setR: (f: (x: any) => any) => void; erro?: any }) {
  const { can, user } = useAuth();
  const [locais, setLocais] = useState<any[]>([]);
  const [ver, setVer] = useState<any>(null);
  const e = r.escala || {};
  const pode = can("roleta.escala") || user?.role === "ADMIN";
  useEffect(() => { if (r.produto_id) api.get("/roletas/escala/locais", { produto_id: r.produto_id }).then(setLocais).catch(() => {}); }, [r.produto_id]);
  const verificar = async (esc: any) => { try { setVer(await api.post("/roletas/escala/verificar", { produto_id: r.produto_id, locais: esc.locais || [] })); } catch (x) { toast.error(errMsg(x)); } };
  const set = (patch: any) => { const n = { ...e, ...patch }; setR((x: any) => ({ ...x, escala: n })); if (n.ativo && r.produto_id) verificar(n); else setVer(null); };
  useEffect(() => { if (e.ativo && r.produto_id) verificar(e); }, [r.produto_id]); // eslint-disable-line
  const v = erro || ver;
  return (
    <Card testID="roleta-ligar-escala">
      <Toggle label={`LIGAR À ESCALA: ${e.ativo ? "Ligado (só quem está de plantão)" : "Desligado"}`} value={!!e.ativo} onChange={(x) => pode && r.produto_id && set({ ativo: x, participantes: e.participantes || "todos", locais: e.locais || [] })} testID="roleta-ligar-escala-switch" />
      {!!e.ativo && <>
        <Label>Escala(s)/local(is) de plantão (vazio = todos do produto)</Label>
        <View style={[s.row, { flexWrap: "wrap" }]}>{locais.map((l) => <Chip key={l.id} label={`${l.nome}${l.do_produto ? "" : " (outro produto)"}`} active={(e.locais || []).includes(l.id)}
          onPress={() => set({ locais: (e.locais || []).includes(l.id) ? e.locais.filter((i: string) => i !== l.id) : [...(e.locais || []), l.id] })} testID={`roleta-escala-local-${l.id}`} />)}</View>
        <Select label="Corretores participantes" value={e.participantes || "todos"} onChange={(x) => set({ participantes: x })} allowEmpty={false}
          options={[{ value: "todos", label: "Todos os escalados no plantão" }, { value: "marcados", label: "Somente os escalados marcados nesta roleta" }]} testID="roleta-escala-participantes" />
        {!!v && <View style={{ backgroundColor: v.ok ? "#ECFDF5" : "#FEF2F2", borderRadius: 8, padding: 8, gap: 4 }} testID="roleta-escala-verificacao">
          <Text style={[s.p, s.bold]} testID="roleta-escala-msg">{v.mensagem}</Text>
          {!!v.aviso_fim && <Text style={[s.p, { color: "#92400E" }]} testID="roleta-escala-aviso-fim">{v.aviso_fim}</Text>}
          {!!v.aviso_inicio && <Text style={[s.p, { color: "#92400E" }]} testID="roleta-escala-aviso-inicio">{v.aviso_inicio}</Text>}
          {!v.ok && <Btn small variant="outline" label="Ir para a escala" onPress={() => router.push("/escala" as any)} testID="roleta-escala-ir" />}
        </View>}
      </>}
    </Card>
  );
}

export function StatusEscala({ id, tick }: { id: string; tick: number }) {
  const [x, setX] = useState<any>(null);
  useEffect(() => { api.get(`/roletas/${id}/escala`).then(setX).catch(() => setX(null)); }, [id, tick]);
  if (!x) return null;
  const v = x.verificacao || {};
  return (
    <Card testID="roleta-escala-status">
      <Text style={[s.p, s.bold]} testID="roleta-escala-selo">Ligada à escala: {x.locais.join(", ") || "locais do produto"}{x.participantes === "marcados" ? " · somente os marcados" : ""}</Text>
      <P testID="roleta-escala-periodo">{v.ok ? `${v.escala.nome} · ${v.escala.inicio.split("-").reverse().join("/")} a ${v.escala.fim.split("-").reverse().join("/")}` : v.mensagem}</P>
      {!!v.aviso_fim && <P>{v.aviso_fim}</P>}
      {!!v.aviso_inicio && <P testID="roleta-escala-status-aviso-inicio">{v.aviso_inicio}</P>}
      <P testID="roleta-escala-turno">Turno atual: {x.turno ? `${x.turno.locais.join(", ")} – ${x.turno.inicio}–${x.turno.fim}` : x.vaga_vazia ? `vaga do plantão vazia (${x.vaga_vazia.inicio}–${x.vaga_vazia.fim}) – leads aguardam distribuição pelo SDR` : "fora do horário de plantão"}</P>
      <P testID="roleta-escala-de-plantao">De plantão agora: {x.de_plantao.map((d: any) => d.nome).join(", ") || "ninguém"}</P>
      {x.fora.length > 0 && <P muted>Fora – não está de plantão: {x.fora.join(", ")}</P>}
      <P testID="roleta-escala-proxima">Próxima troca: {x.proxima_troca ? `${x.proxima_troca.hora} – entram ${x.proxima_troca.entram.join(", ")}` : "sem mais trocas hoje"}</P>
    </Card>
  );
}

export function EscalaRoletaCfg() {
  const { can, user } = useAuth();
  const [c, setC] = useState<any>(null);
  const [rs, setRs] = useState<any[]>([]);
  useEffect(() => { api.get("/roletas/escala/config").then(setC).catch(() => {}); api.get("/roletas").then(setRs).catch(() => {}); }, []);
  if (!c) return null;
  const pode = can("roleta.escala_config") || user?.role === "ADMIN";
  const salvar = () => api.put("/roletas/escala/config", { ...c, aviso_dias: Number(c.aviso_dias) }).then(() => toast.success("Configuração salva")).catch((e) => toast.error(errMsg(e)));
  return (
    <Card testID="roleta-escala-cfg">
      <Select label="Fora do horário de plantão / sem escala" value={c.fora} onChange={(v) => setC({ ...c, fora: v })} allowEmpty={false}
        options={[{ value: "aguardar", label: "Aguardando distribuição + aviso ao SDR/Gerente" }, { value: "todos", label: "Distribuir para todos os participantes" }, { value: "reserva", label: "Distribuir pela roleta reserva" }]} testID="roleta-escala-cfg-fora" />
      {c.fora === "reserva" && <Select label="Roleta reserva" value={c.reserva_id || ""} onChange={(v) => setC({ ...c, reserva_id: v })} options={rs.map((r) => ({ value: r.id, label: r.nome }))} testID="roleta-escala-cfg-reserva" />}
      <Input label="Avisar quando a escala terminar em menos de (dias)" keyboardType="number-pad" value={String(c.aviso_dias)} onChange={(v) => setC({ ...c, aviso_dias: v })} testID="roleta-escala-cfg-dias" />
      {pode && <Btn label="Salvar" onPress={salvar} testID="roleta-escala-cfg-salvar" />}
    </Card>
  );
}

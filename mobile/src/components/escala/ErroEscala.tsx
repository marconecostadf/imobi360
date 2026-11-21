import { useEffect, useState } from "react";
import { Pressable, Text, View } from "react-native";
import { useRouter } from "expo-router";
import { api, errMsg } from "@/src/api";
import { useAuth } from "@/src/auth";
import { C } from "@/src/theme";
import { Btn, Card, Chip, Chips, DateInput, Input, P, Sheet, s } from "@/src/ui";
import { toast } from "@/src/toast";

const subs = new Set<(d: any) => void>();

/** Erro da escala: estruturado (problemas / código) abre o quadro com o que aconteceu, onde e como resolver; os demais viram aviso simples. */
export function erroEscala(e: any) {
  const d = e?.detail;
  if (d && typeof d === "object" && (d.problemas || d.codigo)) subs.forEach((f) => f(d));
  else if (!e?.status && !e?.detail) toast.error(e?.message || "Sem conexão com o servidor. Tente de novo – nada do que está na tela foi perdido.");
  else toast.error(errMsg(e));
}

export function ErroEscalaSheet() {
  const [d, setD] = useState<any>(null);
  const [tec, setTec] = useState(false);
  const { user } = useAuth();
  const router = useRouter();
  useEffect(() => { const f = (x: any) => { setTec(false); setD(x); }; subs.add(f); return () => { subs.delete(f); }; }, []);
  if (!d) return null;
  const admin = user?.role === "ADMIN";
  return (
    <Sheet visible onClose={() => setD(null)} title={d.code === "erro_inesperado" ? "Erro inesperado" : "Não foi possível concluir"} testID="erro-escala-dialog">
      <Text style={[s.p, s.bold]} testID="erro-escala-mensagem">{d.message}</Text>
      {(d.problemas || []).map((p: any, i: number) => (
        <View key={i} style={{ borderLeftWidth: 4, borderLeftColor: C.warning, backgroundColor: "#FFFBEB", borderRadius: 8, padding: 10, gap: 4 }} testID={`erro-escala-problema-${i}`}>
          <Text style={[s.p, s.bold]}>{p.o_que}</Text>
          {!!p.onde && <P>Onde: {p.onde}</P>}
          {!!p.como && <P>Como resolver: {p.como}</P>}
          {!!p.link && <Btn small variant="outline" label={p.link_label || "Abrir"} onPress={() => { setD(null); router.push(p.link); }} testID={`erro-escala-abrir-${i}`} style={{ alignSelf: "flex-start" }} />}
        </View>
      ))}
      {admin && d.code === "erro_inesperado" && <View>
        <Pressable onPress={() => setTec(!tec)} testID="erro-escala-tecnico-toggle"><Text style={[s.p, { textDecorationLine: "underline", color: C.muted }]}>{tec ? "Ocultar" : "Ver"} detalhes técnicos</Text></Pressable>
        {tec && <Text style={{ fontFamily: "monospace", fontSize: 11 }} testID="erro-escala-tecnico">{`Código: ${d.codigo}\nData/hora: ${new Date(d.em).toLocaleString("pt-BR")}${d.tecnico ? `\nMensagem técnica: ${d.tecnico}` : ""}`}</Text>}
      </View>}
      {(!admin || d.code !== "erro_inesperado") && !!d.codigo && <P muted testID="erro-escala-codigo">Código: {d.codigo}</P>}
      <Btn label="Entendi" onPress={() => setD(null)} testID="erro-escala-fechar" />
    </Sheet>
  );
}

const ACOES = ["", "abrir", "gerar", "completar vagas", "salvar", "validar", "publicar", "editar publicada", "excluir", "duplicar"];

export function LogErrosEscala() {
  const [f, setF] = useState({ local: "", inicio: "", fim: "", acao: "" });
  const [xs, setXs] = useState<any[]>([]);
  const [erro, setErro] = useState("");
  useEffect(() => { api.get("/escala/erros", Object.fromEntries(Object.entries(f).filter(([, v]) => v))).then((r: any) => { setErro(""); setXs(r); }).catch((e) => { setXs([]); setErro(errMsg(e)); }); }, [f]);
  return (
    <Card testID="log-erros-escala">
      <Input label="Local" value={f.local} onChange={(v: string) => setF({ ...f, local: v })} testID="log-erros-local" />
      <DateInput label="De" value={f.inicio} onChange={(v: string) => setF({ ...f, inicio: v })} testID="log-erros-inicio" />
      <DateInput label="Até" value={f.fim} onChange={(v: string) => setF({ ...f, fim: v })} testID="log-erros-fim" />
      <Chips>{ACOES.map((a) => <Chip key={a || "todas"} label={a || "Todas"} active={f.acao === a} onPress={() => setF({ ...f, acao: a })} testID={`log-erros-acao-${a || "todas"}`} />)}</Chips>
      {xs.map((x) => (
        <View key={x.id} style={{ borderTopWidth: 1, borderTopColor: C.divider, paddingTop: 6, gap: 2 }} testID={`log-erro-${x.codigo}`}>
          <Text style={[s.p, s.bold]}>{x.codigo} · {new Date(x.em).toLocaleString("pt-BR")}</Text>
          <P>{x.usuario} · {x.local || "-"} · {x.acao} · {x.tipo === "validacao" ? "Problema de dados" : "Inesperado"}</P>
          <P>{x.mensagem}</P>
          <P muted>{x.tecnico}</P>
        </View>
      ))}
      {erro ? <P testID="log-erros-falha">{erro}</P> : !xs.length && <P muted testID="log-erros-vazio">Nenhum erro registrado.</P>}
    </Card>
  );
}

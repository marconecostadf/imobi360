import { useEffect, useRef, useState } from "react";
import { AppState, Image, Linking, Modal, Pressable, Text, TextInput, View } from "react-native";
import { useLocalSearchParams, router } from "expo-router";
import * as ImagePicker from "expo-image-picker";
import * as Location from "expo-location";
import { Camera, Image as ImgIco, Minus, Plus, X, Check } from "lucide-react-native";
import { api, errMsg, BASE, getToken } from "@/src/api";
import { brl, fmtDateTime } from "@/src/format";
import { C } from "@/src/theme";
import { Btn, Card, Input, P, Screen, Select, confirm, s } from "@/src/ui";
import { toast } from "@/src/toast";
import { abrirWhats } from "@/src/whats";
import { guardarFoto, lerLocal, salvarLocal, sincronizar } from "@/src/fichaOffline";

const TIPOS = ["Casa", "Apartamento", "Sobrado", "Lote/Terreno", "Chácara", "Comercial", "Outro"];
const CONSERV = ["Novo", "Bom", "Regular", "Precisa de reforma"];
const DOCS = [["quitado", "Quitado"], ["financiado", "Financiado"], ["escriturado", "Escriturado"], ["registrado", "Registrado em matrícula"], ["averbada", "Construção averbada"], ["pendencias", "Com pendências"]];
const COMODOS = [["sala_tv", "Sala de TV"], ["sala_estar", "Sala de estar"], ["sala_jantar", "Sala de jantar"], ["hall", "Hall"], ["cozinha", "Cozinha"], ["quartos", "Quartos"], ["suite", "Suíte"],
  ["banheiro", "Banheiro social"], ["lavabo", "Lavabo"], ["lavanderia", "Lavanderia"], ["varanda", "Varanda/Área gourmet"], ["escritorio", "Escritório"], ["quintal", "Quintal"],
  ["lazer", "Área de lazer"], ["garagem", "Garagem"], ["segunda_casa", "Segunda casa"]];
const num = (v: any) => { if (v === "" || v == null) return null; const t = String(v).replace(/[^\d,.-]/g, ""); const n = Number(t.includes(",") || /^-?\d{1,3}(\.\d{3})+$/.test(t) ? t.replace(/\./g, "").replace(",", ".") : t); return Number.isFinite(n) ? n : null; };
function diferenca(p0: any, a0: any) {
  const p = num(p0); const a = num(a0); if (!p || !a) return null;
  const d = p - a; const pct = (d / a) * 100; const ab = Math.abs(pct);
  return { valor: d, pct, cor: ab <= 10 ? "verde" : ab <= 20 ? "amarelo" : "vermelho", texto: d ? `Pretendido ${Math.round(ab)}% ${d > 0 ? "acima" : "abaixo"} da avaliação` : "Pretendido igual à avaliação" };
}
const COR: any = { verde: ["#DCFCE7", "#166534"], amarelo: ["#FEF3C7", "#92400E"], vermelho: ["#FEE2E2", "#991B1B"] };
const temConteudo = (l: any) => (l.fotos || []).length || (l.desc || "").trim();

function Caixa({ on, label, onPress, testID }: any) {
  return <Pressable onPress={onPress} testID={testID} style={{ flexDirection: "row", alignItems: "center", gap: 8, paddingVertical: 6 }}>
    <View style={{ width: 22, height: 22, borderRadius: 5, borderWidth: 2, borderColor: C.brandPrimary, backgroundColor: on ? C.brandPrimary : "transparent", alignItems: "center", justifyContent: "center" }}>{on && <Check size={14} color="#fff" />}</View>
    <Text style={{ color: C.onSurface, fontSize: 14 }}>{label}</Text></Pressable>;
}

function Fotos({ lista = [], set, zoom, testID }: any) {
  const add = async (cam: boolean) => {
    try {
      if (cam) { const p = await ImagePicker.requestCameraPermissionsAsync(); if (!p.granted) return toast.error("Permita o uso da câmera"); }
      const r = cam ? await ImagePicker.launchCameraAsync({ quality: 0.5, mediaTypes: ["images"], cameraType: ImagePicker.CameraType.back })
        : await ImagePicker.launchImageLibraryAsync({ quality: 0.5, mediaTypes: ["images"], allowsMultipleSelection: true });
      if (r.canceled) return;
      const novas = []; for (const x of r.assets) novas.push(await guardarFoto(x.uri));
      set([...lista, ...novas]);
    } catch (e) { toast.error(errMsg(e)); }
  };
  const ico = (I: any, on: () => void, id: string, lbl: string) => <Pressable onPress={on} testID={id} accessibilityLabel={lbl} style={{ padding: 8, borderWidth: 1, borderColor: C.border, borderRadius: 8 }}><I size={18} color={C.onSurface} /></Pressable>;
  return (
    <View style={{ flexDirection: "row", flexWrap: "wrap", gap: 6, alignItems: "center" }}>
      {ico(Camera, () => add(true), `${testID}-camera`, "Câmera")}{ico(ImgIco, () => add(false), `${testID}-galeria`, "Galeria")}
      {lista.map((f: any, i: number) => {
        const uri = f.local || `${BASE}/api/files/${f.fid}?auth=${getToken()}`;
        return <View key={f.uid}><Pressable onPress={() => zoom(uri)}><Image source={{ uri }} style={{ width: 52, height: 52, borderRadius: 8 }} /></Pressable>
          <Pressable onPress={async () => (await confirm("Excluir foto", "Excluir esta foto?")) && set(lista.filter((_: any, j: number) => j !== i))} testID={`${testID}-foto-${i}-excluir`} style={{ position: "absolute", right: -6, top: -6, backgroundColor: "#DC2626", borderRadius: 10, padding: 2 }}><X size={12} color="#fff" /></Pressable>
          {!f.fid && <Text style={{ position: "absolute", bottom: 0, left: 0, fontSize: 8, backgroundColor: "#F59E0B", color: "#fff", paddingHorizontal: 2 }}>aparelho</Text>}</View>;
      })}
    </View>
  );
}

function Comodo({ k, label, it = {}, set, zoom }: any) {
  const linhas = it.linhas || [];
  const marcar = async () => { if (it.on && linhas.some(temConteudo) && !(await confirm(`Desmarcar ${label}`, "As fotos e descrições deste item serão apagadas."))) return; set(it.on ? { on: false, linhas: [] } : { on: true, linhas: [{ desc: "", fotos: [] }] }); };
  const qtd = async (n: number) => { if (n < 1) return; if (n < linhas.length && temConteudo(linhas[linhas.length - 1]) && !(await confirm("Retirar linha", "A última linha tem foto/descrição. Retirar mesmo assim?"))) return; set({ ...it, linhas: n > linhas.length ? [...linhas, { desc: "", fotos: [] }] : linhas.slice(0, n) }); };
  const L = (i: number, v: any) => set({ ...it, linhas: linhas.map((l: any, j: number) => (j === i ? { ...l, ...v } : l)) });
  return (
    <View style={{ borderBottomWidth: 1, borderColor: C.border, paddingVertical: 4 }} testID={`ficha-comodo-${k}`}>
      <View style={{ flexDirection: "row", alignItems: "center", justifyContent: "space-between" }}>
        <Caixa on={!!it.on} label={label} onPress={marcar} testID={`ficha-comodo-${k}-check`} />
        {it.on && <View style={{ flexDirection: "row", alignItems: "center", gap: 8 }}>
          <Pressable onPress={() => qtd(linhas.length - 1)} testID={`ficha-comodo-${k}-menos`} style={{ padding: 6, borderWidth: 1, borderColor: C.border, borderRadius: 8 }}><Minus size={14} color={C.onSurface} /></Pressable>
          <Text style={[s.bold, { minWidth: 20, textAlign: "center" }]} testID={`ficha-comodo-${k}-qtd`}>{linhas.length}</Text>
          <Pressable onPress={() => qtd(linhas.length + 1)} testID={`ficha-comodo-${k}-mais`} style={{ padding: 6, borderWidth: 1, borderColor: C.border, borderRadius: 8 }}><Plus size={14} color={C.onSurface} /></Pressable>
          {k === "garagem" && <Text style={{ fontSize: 11, color: C.muted }}>vagas</Text>}</View>}
      </View>
      {it.on && linhas.map((l: any, i: number) => <View key={i} style={{ marginLeft: 12, marginVertical: 4, gap: 4 }} testID={`ficha-comodo-${k}-linha-${i}`}>
        <Fotos lista={l.fotos} set={(fotos: any) => L(i, { fotos })} zoom={zoom} testID={`ficha-comodo-${k}-${i}`} />
        <TextInput value={l.desc || ""} onChangeText={(v) => L(i, { desc: v })} placeholder={`${i + 1}. Descrição${k === "quartos" ? ' (ex.: "Suíte master")' : ""}`} placeholderTextColor={C.muted}
          style={{ borderWidth: 1, borderColor: C.border, borderRadius: 8, paddingHorizontal: 8, paddingVertical: 6, color: C.onSurface }} testID={`ficha-comodo-${k}-${i}-desc`} /></View>)}
    </View>
  );
}

export default function FichaAvaliacaoApp() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const [a, setA] = useState<any>(null);
  const [srv, setSrv] = useState<any>(null);
  const [d, setD] = useState<any>(null);
  const [sinc, setSinc] = useState<string>("");
  const [zoom, setZoom] = useState<string | null>(null);
  const rev = useRef(0);
  const [reabrindo, setReabrindo] = useState(false);
  const enviar = async () => {
    setSinc("enviando");
    try { const r = await sincronizar(id); if (r) setSrv(r); const l = await lerLocal(id); setSinc(l?.pendente ? "pendente" : "enviado"); return true; } catch (e: any) { setSinc("pendente"); if (e?.status) toast.error(errMsg(e)); return false; }
  };
  useEffect(() => {
    (async () => {
      const loc = await lerLocal(id);
      try {
        const [lista, fi] = await Promise.all([api.get("/avaliacoes"), api.get(`/avaliacoes/${id}/ficha`)]);
        const av = (lista as any[]).find((x) => x.id === id) || { id, proprietario: {} };
        setA(av); setSrv(fi);
        const usaLocal = loc && (loc.pendente || (loc.rev || 0) >= (fi.rev || 0));
        setD(usaLocal ? loc.dados : fi.dados || {}); rev.current = Math.max(loc?.rev || 0, fi.rev || 0);
        if (loc?.pendente) enviar();
      } catch {
        if (!loc) return toast.error("Sem internet e sem rascunho desta avaliação no aparelho");
        setA(loc.avaliacao || { id, proprietario: {} }); setD(loc.dados); rev.current = loc.rev || 0; setSinc(loc.pendente ? "pendente" : "");
      }
    })();
    const t = setInterval(() => lerLocal(id).then((l) => l?.pendente && enviar()), 30000);
    const sub = AppState.addEventListener("change", (st) => st === "active" && lerLocal(id).then((l) => l?.pendente && enviar()));
    return () => { clearInterval(t); sub.remove(); };
  }, [id]); // eslint-disable-line
  const mudar = (patch: any) => (srv?.status === "concluida" && !reabrindo) ? toast.info("Avaliação concluída. Toque em REABRIR PARA EDITAR.") : setD((x: any) => { const n = { ...x, ...patch }; rev.current = Date.now(); salvarLocal(id, { dados: n, rev: rev.current, pendente: true, avaliacao: a, reabrir: reabrindo }); setSinc("pendente"); return n; });
  if (!d || !a) return <Screen back title="Ficha de avaliação" testID="ficha-avaliacao-page"><P muted>Carregando ficha…</P></Screen>;
  const doc = d.doc || {}; const e = d.endereco || {}; const geo = d.geo || {};
  const E = (k: string) => (v: string) => mudar({ endereco: { ...e, [k]: v } });
  const cep = async (v: string) => { E("cep")(v); const n = v.replace(/\D/g, ""); if (n.length === 8) { try { const r = await fetch(`https://viacep.com.br/ws/${n}/json/`).then((x) => x.json()); if (!r.erro) mudar({ endereco: { ...e, cep: v, rua: r.logradouro, bairro: r.bairro, cidade: r.localidade, uf: r.uf } }); } catch { toast.info("Sem internet: preencha o endereço manualmente"); } } };
  const gps = async () => {
    try { const p = await Location.requestForegroundPermissionsAsync(); if (!p.granted) return toast.error("Permita a localização");
      const l = await Location.getCurrentPositionAsync({ accuracy: Location.Accuracy.High }); const lat = l.coords.latitude.toFixed(6); const lng = l.coords.longitude.toFixed(6);
      mudar({ geo: { lat, lng, maps: `https://www.google.com/maps?q=${lat},${lng}` } }); toast.success("Localização gravada"); } catch (er) { toast.error(errMsg(er)); }
  };
  const coord = (v: string) => { const m = v.match(/(-?\d+\.\d+)\s*,\s*(-?\d+\.\d+)/); mudar({ geo: m ? { lat: m[1], lng: m[2], maps: `https://www.google.com/maps?q=${m[1]},${m[2]}`, texto: v } : { ...geo, texto: v } }); };
  const dif = diferenca(d.preco_pretendido, d.preco_avaliacao);
  const concluida = srv?.status === "concluida";
  const concluir = async () => {
    if (!(d.fachada || []).length) return toast.error("Para concluir, tire ou escolha a FOTO DA FACHADA");
    if (!d.tipo) return toast.error("Informe o tipo do imóvel");
    if (!d.preco_estudar && !num(d.preco_avaliacao)) return toast.error("Informe o preço de avaliação ou marque Preço a estudar");
    if (!(await enviar())) return toast.info("Sem internet: a ficha está salva no aparelho. Conclua quando a conexão voltar.");
    try { const r = await api.post(`/avaliacoes/${id}/ficha/concluir`, { dados: (await lerLocal(id))?.dados || d, rev: rev.current }); setSrv(r); setReabrindo(false); const l = await lerLocal(id); if (l) await salvarLocal(id, { ...l, reabrir: false }); toast.success("Avaliação concluída"); } catch (er) { toast.error(errMsg(er)); }
  };
  const pdf = async (whats: boolean) => {
    if (!(await enviar())) return toast.info("Sem internet: gere o PDF quando a conexão voltar");
    try { const { url } = await api.post(`/avaliacoes/${id}/ficha/pdf-link`); whats ? abrirWhats(`https://wa.me/?text=${encodeURIComponent(`Ficha de avaliação do imóvel – ${a.proprietario?.nome || ""}: ${url}`)}`) : Linking.openURL(url); } catch (er) { toast.error(errMsg(er)); }
  };
  const SINC: any = { pendente: ["Avaliação salva no aparelho – será enviada quando houver internet", "#FEF3C7", "#92400E"], enviando: ["Enviando…", "#E0F2FE", "#075985"], enviado: ["Enviado", "#DCFCE7", "#166534"] };
  return (
    <Screen back title="Ficha de avaliação" sub={`${a.proprietario?.nome || ""}${concluida ? ` · concluída por ${srv.avaliado_por} em ${fmtDateTime(srv.avaliado_em)}` : " · rascunho"}`} testID="ficha-avaliacao-page">
      {!!sinc && <Text testID="ficha-sinc" style={{ backgroundColor: SINC[sinc][1], color: SINC[sinc][2], padding: 8, borderRadius: 10, fontWeight: "700", fontSize: 12 }}>{SINC[sinc][0]}</Text>}
      <Card>
        <Text style={s.bold}>Dados gerais</Text>
        <Select label="Tipo do imóvel" value={d.tipo || ""} onChange={(v: string) => mudar({ tipo: v })} options={TIPOS.map((t) => ({ value: t, label: t }))} testID="ficha-tipo" />
        <Select label="Estado de conservação" value={d.conservacao || ""} onChange={(v: string) => mudar({ conservacao: v })} options={CONSERV.map((t) => ({ value: t, label: t }))} testID="ficha-conservacao" />
        <Input label="Idade aproximada (anos)" value={d.idade || ""} onChange={(v: string) => mudar({ idade: v.replace(/\D/g, "") })} keyboardType="numeric" testID="ficha-idade" />
        <Text style={s.bold}>Documentação</Text>
        {DOCS.map(([k, l]) => <Caixa key={k} on={!!doc[k]} label={l} onPress={() => mudar({ doc: { ...doc, [k]: !doc[k] } })} testID={`ficha-doc-${k}`} />)}
        {doc.financiado && <Input label="Saldo devedor aproximado (R$)" value={doc.saldo || ""} onChange={(v: string) => mudar({ doc: { ...doc, saldo: v } })} keyboardType="numeric" testID="ficha-doc-saldo" />}
        {doc.pendencias && <Input label="Descreva as pendências" value={doc.pendencias_txt || ""} onChange={(v: string) => mudar({ doc: { ...doc, pendencias_txt: v } })} testID="ficha-doc-pendencias-txt" />}
        <Text style={s.bold}>FOTO DA FACHADA *</Text>
        <Fotos lista={d.fachada} set={(v: any) => mudar({ fachada: v })} zoom={setZoom} testID="ficha-fachada" />
      </Card>
      <Card><Text style={s.bold}>Cômodos e itens</Text>{COMODOS.map(([k, l]) => <Comodo key={k} k={k} label={l} it={(d.comodos || {})[k]} zoom={setZoom} set={(v: any) => mudar({ comodos: { ...(d.comodos || {}), [k]: v } })} />)}</Card>
      <Card>
        <Text style={s.bold}>Imóvel</Text>
        <Input label="Área construída (m²)" value={d.area_construida || ""} onChange={(v: string) => mudar({ area_construida: v })} keyboardType="numeric" testID="ficha-area-construida" />
        <Input label="Área total (m²)" value={d.area_total || ""} onChange={(v: string) => mudar({ area_total: v })} keyboardType="numeric" testID="ficha-area-total" />
        <Input label="CEP" value={e.cep || ""} onChange={cep} keyboardType="numeric" testID="ficha-cep" />
        {[["rua", "Rua"], ["numero", "Número"], ["complemento", "Complemento"], ["bairro", "Bairro"], ["cidade", "Cidade"], ["uf", "UF"]].map(([k, l]) => <Input key={k} label={l} value={e[k] || ""} onChange={E(k)} testID={`ficha-${k}`} />)}
        <Btn variant="outline" label="Usar minha localização" onPress={gps} testID="ficha-gps" />
        <Input label="Ou cole as coordenadas/link do ponto no mapa" value={geo.texto || (geo.lat ? `${geo.lat}, ${geo.lng}` : "")} onChange={coord} testID="ficha-coordenadas" />
        <Pressable onPress={() => Linking.openURL(geo.maps || `https://www.google.com/maps/search/?api=1&query=${encodeURIComponent([e.rua, e.numero, e.bairro, e.cidade, e.uf].filter(Boolean).join(", "))}`)} testID="ficha-mapa-link"><Text style={{ color: C.brandPrimary, textDecorationLine: "underline" }}>{geo.maps ? "Ver no Google Maps" : "Abrir o mapa para marcar"}</Text></Pressable>
        <Input label="Preço pretendido (R$)" value={d.preco_pretendido || ""} onChange={(v: string) => mudar({ preco_pretendido: v })} keyboardType="numeric" testID="ficha-preco-pretendido" />
        <Input label={`Preço de avaliação (R$)${d.preco_estudar ? " – opcional" : ""}`} value={d.preco_avaliacao || ""} onChange={(v: string) => mudar({ preco_avaliacao: v })} keyboardType="numeric" testID="ficha-preco-avaliacao" />
        <Caixa on={!!d.preco_estudar} label="PREÇO A ESTUDAR" onPress={() => mudar({ preco_estudar: !d.preco_estudar })} testID="ficha-preco-estudar" />
        {dif && <Text testID="ficha-diferenca" style={{ backgroundColor: COR[dif.cor][0], color: COR[dif.cor][1], padding: 10, borderRadius: 10, fontWeight: "800" }}>Diferença: {brl(dif.valor)} ({dif.pct > 0 ? "+" : ""}{dif.pct.toFixed(1).replace(".", ",")}%) – {dif.texto}</Text>}
        <Input label="Observações" value={d.obs || ""} onChange={(v: string) => mudar({ obs: v })} multiline numberOfLines={5} testID="ficha-obs" />
      </Card>
      {(!concluida || reabrindo) && <Btn variant="outline" label="SALVAR RASCUNHO" onPress={async () => { const ok = await enviar(); toast.success(ok ? "Rascunho salvo" : "Avaliação salva no aparelho – será enviada quando houver internet"); }} testID="ficha-rascunho" />}
      {(!concluida || reabrindo) && <Btn label="CONCLUIR AVALIAÇÃO" onPress={concluir} testID="ficha-concluir" />}
      {concluida && !reabrindo && <Btn variant="outline" label="REABRIR PARA EDITAR" onPress={() => setReabrindo(true)} testID="ficha-reabrir" />}
      <Btn variant="outline" label="GERAR PDF (baixar/imprimir)" onPress={() => pdf(false)} testID="ficha-pdf" />
      <Btn variant="whatsapp" label="Enviar PDF pelo WhatsApp" onPress={() => pdf(true)} testID="ficha-pdf-whatsapp" />
      <Btn variant="ghost" label="Voltar às avaliações" onPress={() => router.back()} testID="ficha-voltar" />
      <Modal visible={!!zoom} transparent onRequestClose={() => setZoom(null)}><Pressable style={{ flex: 1, backgroundColor: "#000c", justifyContent: "center" }} onPress={() => setZoom(null)} testID="ficha-foto-zoom">{zoom && <Image source={{ uri: zoom }} style={{ width: "100%", height: "80%" }} resizeMode="contain" />}</Pressable></Modal>
    </Screen>
  );
}

// GPS de alta precisão (celular no local): devolve {lat, lng, precisao}.
// Escuta o GPS por até `maxMs` e fica com a posição mais precisa (para ao chegar a `alvo` metros): a 1ª posição
// que o aparelho entrega costuma vir do Wi-Fi/antena (±100 a 500 m) antes de o GPS travar nos satélites.
export const pegarGps = ({ alvo = 20, maxMs = 20000 } = {}) => new Promise((ok, falha) => {
  if (!navigator.geolocation) { falha(new Error("Este aparelho não informa a localização.")); return; }
  let melhor = null, fim = false, id = null;
  const terminar = (e) => {
    if (fim) return; fim = true; clearTimeout(t); if (id != null) navigator.geolocation.clearWatch(id);
    if (melhor) ok({ lat: +melhor.latitude.toFixed(6), lng: +melhor.longitude.toFixed(6), precisao: Math.round(melhor.accuracy) });
    else falha(new Error(e?.code === 1 ? "Localização bloqueada: libere a localização para este site no navegador." : "Não foi possível obter a localização deste aparelho."));
  };
  const t = setTimeout(() => terminar(), maxMs);
  id = navigator.geolocation.watchPosition((p) => {
    if (!melhor || p.coords.accuracy < melhor.accuracy) melhor = p.coords;
    if (p.coords.accuracy <= alvo) terminar();
  }, (e) => { if (e.code === 1 || !melhor) terminar(e); }, { enableHighAccuracy: true, timeout: maxMs, maximumAge: 0 });
});

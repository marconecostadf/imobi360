// GPS de alta precisão (celular no local): devolve {lat, lng, precisao}
export const pegarGps = () => new Promise((ok, falha) => {
  if (!navigator.geolocation) { falha(new Error("Este aparelho não informa a localização.")); return; }
  navigator.geolocation.getCurrentPosition((p) => ok({ lat: +p.coords.latitude.toFixed(6), lng: +p.coords.longitude.toFixed(6), precisao: Math.round(p.coords.accuracy) }),
    (e) => falha(new Error(e.code === 1 ? "Localização bloqueada: libere a localização para este site no navegador." : "Não foi possível obter a localização deste aparelho.")),
    { enableHighAccuracy: true, timeout: 20000, maximumAge: 0 });
});

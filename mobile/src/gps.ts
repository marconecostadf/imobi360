import { Platform } from "react-native";
import * as Location from "expo-location";

// GPS preciso no celular. O getCurrentPositionAsync devolve a PRIMEIRA posição que o aparelho tiver, que muitas
// vezes vem do Wi-Fi/antena (±100 a 500 m) ou do cache, antes de o GPS travar nos satélites. Aqui o app escuta o
// GPS por até `maxMs`, ignora posição antiga (cache) e fica com a mais precisa; para assim que chegar a `alvo` metros.
export type Fix = { lat: number; lng: number; precisao: number | null };

export async function precisaoAproximada(perm: Location.LocationPermissionResponse) {
  // Android 12+: o usuário pode liberar só a "localização aproximada" (erro de km). O iPhone não informa isso ao app.
  return Platform.OS === "android" && (perm as any)?.android?.accuracy === "coarse";
}

export function gpsPreciso({ alvo = 20, maxMs = 20000 }: { alvo?: number; maxMs?: number } = {}): Promise<Fix> {
  const inicio = Date.now();
  return new Promise((ok, falha) => {
    let melhor: Location.LocationObject | null = null;
    let sub: Location.LocationSubscription | null = null;
    let fim = false;
    const prec = (p: Location.LocationObject) => (p.coords.accuracy == null ? 99999 : p.coords.accuracy);
    const terminar = (erro?: unknown) => {
      if (fim) return;
      fim = true;
      clearTimeout(timer);
      sub?.remove();
      if (melhor) ok({ lat: melhor.coords.latitude, lng: melhor.coords.longitude, precisao: melhor.coords.accuracy == null ? null : Math.round(melhor.coords.accuracy) });
      else falha(erro || new Error("Não foi possível obter a localização"));
    };
    const timer = setTimeout(() => terminar(), maxMs);
    Location.watchPositionAsync({ accuracy: Location.Accuracy.BestForNavigation, timeInterval: 1000, distanceInterval: 0, mayShowUserSettingsDialog: true }, (p) => {
      if (p.timestamp && p.timestamp < inicio - 3000) return;  // posição guardada de antes do toque (cache)
      if (!melhor || prec(p) < prec(melhor)) melhor = p;
      if (prec(p) <= alvo) terminar();
    }).then((s) => { sub = s; if (fim) s.remove(); }).catch((e) => terminar(e));
  });
}

import { requireOptionalNativeModule } from "expo";

type Nativo = { instalados(): string[]; abrir(pkg: string, url: string): boolean };
// null fora do app Android nativo (iPhone, web, Expo Go)
export const WhatsDetect = requireOptionalNativeModule<Nativo>("WhatsDetect");

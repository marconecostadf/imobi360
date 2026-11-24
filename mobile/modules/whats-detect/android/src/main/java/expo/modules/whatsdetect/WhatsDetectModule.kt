package expo.modules.whatsdetect

import android.content.Intent
import android.content.pm.PackageManager
import android.net.Uri
import android.os.Build
import expo.modules.kotlin.modules.Module
import expo.modules.kotlin.modules.ModuleDefinition

class WhatsDetectModule : Module() {
  private fun instalado(pkg: String): Boolean {
    val pm = appContext.reactContext?.packageManager ?: return false
    return try {
      if (Build.VERSION.SDK_INT >= 33) pm.getPackageInfo(pkg, PackageManager.PackageInfoFlags.of(0)) else @Suppress("DEPRECATION") pm.getPackageInfo(pkg, 0)
      true
    } catch (e: PackageManager.NameNotFoundException) {
      false
    }
  }

  override fun definition() = ModuleDefinition {
    Name("WhatsDetect")

    // Quais WhatsApp estão instalados: "com.whatsapp" e/ou "com.whatsapp.w4b"
    Function("instalados") {
      listOf("com.whatsapp", "com.whatsapp.w4b").filter { instalado(it) }
    }

    // Abre a conversa direto no aplicativo escolhido (intent direcionada ao pacote)
    Function("abrir") { pkg: String, url: String ->
      val ctx = appContext.reactContext ?: return@Function false
      if (!instalado(pkg)) return@Function false
      val i = Intent(Intent.ACTION_VIEW, Uri.parse(url)).setPackage(pkg).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
      try {
        ctx.startActivity(i)
        true
      } catch (e: Exception) {
        false
      }
    }
  }
}

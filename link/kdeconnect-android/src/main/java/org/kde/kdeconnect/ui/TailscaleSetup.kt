package org.kde.kdeconnect.ui

import android.content.ActivityNotFoundException
import android.content.Context
import android.content.Intent
import android.net.ConnectivityManager
import android.net.NetworkCapabilities
import android.net.Uri
import androidx.appcompat.app.AlertDialog
import androidx.appcompat.app.AppCompatActivity
import androidx.core.content.edit

/**
 * UltronLink setup step: the link to the laptop runs over Tailscale. Until Tailscale is embedded in this
 * app (stage 2), ask to install / turn it on. Snoozes for a day when dismissed.
 */
object TailscaleSetup {
    private const val PKG = "com.tailscale.ipn"
    private const val PREFS = "ultronlink_setup"
    private const val SNOOZE_MS = 24L * 60 * 60 * 1000

    private fun installed(ctx: Context) = try {
        ctx.packageManager.getPackageInfo(PKG, 0); true
    } catch (_: Exception) { false }

    private fun vpnActive(ctx: Context): Boolean {
        val cm = ctx.getSystemService(Context.CONNECTIVITY_SERVICE) as ConnectivityManager
        return cm.allNetworks.any { cm.getNetworkCapabilities(it)?.hasTransport(NetworkCapabilities.TRANSPORT_VPN) == true }
    }

    fun checkAndPrompt(activity: AppCompatActivity) {
        val prefs = activity.getSharedPreferences(PREFS, Context.MODE_PRIVATE)
        if (System.currentTimeMillis() < prefs.getLong("snooze_until", 0)) return
        val hasApp = installed(activity)
        if (hasApp && vpnActive(activity)) return
        val snooze = { prefs.edit { putLong("snooze_until", System.currentTimeMillis() + SNOOZE_MS) } }
        val b = AlertDialog.Builder(activity)
            .setTitle("Sentinel needs Tailscale")
            .setNegativeButton("Later") { _, _ -> snooze() }
            .setOnCancelListener { snooze() }
        if (!hasApp) {
            b.setMessage("Sentinel reaches your laptop through Tailscale, from anywhere. Install Tailscale and sign in to the same account as the laptop.")
                .setPositiveButton("Install") { _, _ ->
                    try { activity.startActivity(Intent(Intent.ACTION_VIEW, Uri.parse("market://details?id=$PKG"))) }
                    catch (_: ActivityNotFoundException) {
                        activity.startActivity(Intent(Intent.ACTION_VIEW, Uri.parse("https://tailscale.com/download/android")))
                    }
                }
        } else {
            b.setMessage("Tailscale is installed but not connected. Turn it on so Sentinel can reach your laptop.")
                .setPositiveButton("Open Tailscale") { _, _ ->
                    activity.packageManager.getLaunchIntentForPackage(PKG)?.let { activity.startActivity(it) }
                }
        }
        b.show()
    }
}

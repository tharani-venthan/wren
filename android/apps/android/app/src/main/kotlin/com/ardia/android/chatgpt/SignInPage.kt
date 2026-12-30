package com.ardia.android.chatgpt

import android.app.Activity
import android.app.Application
import android.content.ComponentName
import android.content.Intent
import android.content.pm.PackageManager
import android.net.Uri
import android.os.Bundle
import kotlinx.coroutines.CompletableDeferred
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.delay
import kotlinx.coroutines.job
import kotlinx.coroutines.launch

private const val CUSTOM_TABS_SERVICE = "android.support.customtabs.action.CustomTabsService"
private const val CUSTOM_TABS_SESSION = "android.support.customtabs.extra.SESSION"
private const val CUSTOM_TABS_SHARE_STATE = "androidx.browser.customtabs.extra.SHARE_STATE"
private const val CUSTOM_TABS_SHARE_STATE_OFF = 2
private const val CUSTOM_TABS_TITLE_VISIBILITY = "android.support.customtabs.extra.TITLE_VISIBILITY"
private const val CUSTOM_TABS_SHOW_PAGE_TITLE = 1
private const val RETURN_GRACE_MS = 2_000L

/** Whether there is a browser on the phone besides Wren. Some people turn Chrome off. */
internal fun hasOtherBrowser(activity: Activity): Boolean {
    val view = Intent(Intent.ACTION_VIEW, Uri.parse("https://www.example.com")).addCategory(Intent.CATEGORY_BROWSABLE)
    return runCatching { activity.packageManager.queryIntentActivities(view, PackageManager.MATCH_ALL) }.getOrDefault(emptyList()).any { it.activityInfo.packageName != activity.packageName }
}

/** Opens a sign-in page in the phone's other browser, over Wren where that works. False when there is none. */
internal fun openSignInPage(activity: Activity, url: String, chooserTitle: String): Boolean {
    val uri = Uri.parse(url)
    val view = Intent(Intent.ACTION_VIEW, uri).addCategory(Intent.CATEGORY_BROWSABLE)
    val tab = Intent(view)
        .putExtras(Bundle().apply { putBinder(CUSTOM_TABS_SESSION, null) })
        .putExtra(CUSTOM_TABS_SHARE_STATE, CUSTOM_TABS_SHARE_STATE_OFF)
        .putExtra(CUSTOM_TABS_TITLE_VISIBILITY, CUSTOM_TABS_SHOW_PAGE_TITLE)
    val packages = activity.packageManager
    val own = activity.packageName
    val tabProviders = runCatching { packages.queryIntentServices(Intent(CUSTOM_TABS_SERVICE), 0).map { it.serviceInfo.packageName } }.getOrDefault(emptyList()).filter { it != own }
    val browsers = runCatching { packages.queryIntentActivities(view, PackageManager.MATCH_ALL).map { it.activityInfo.packageName } }.getOrDefault(emptyList()).filter { it != own }.distinct()
    val preferred = tabProviders.firstOrNull { it in browsers } ?: browsers.firstOrNull()
    if (preferred != null && runCatching { activity.startActivity(Intent(tab).setPackage(preferred)) }.isSuccess) return true
    val chooser = Intent.createChooser(tab, chooserTitle).putExtra(Intent.EXTRA_EXCLUDE_COMPONENTS, arrayOf(ComponentName(activity, activity.javaClass)))
    return runCatching { activity.startActivity(chooser) }.isSuccess
}

/** Notices when someone comes back to Wren without signing in. */
internal class BrowserReturn(private val activity: Activity) : Application.ActivityLifecycleCallbacks {
    val cameBackEmpty = CompletableDeferred<Unit>()
    private var left = false
    private var waiting: Job? = null
    private val scope = CoroutineScope(SupervisorJob() + Dispatchers.Main.immediate)

    init {
        activity.application.registerActivityLifecycleCallbacks(this)
    }

    fun stop() {
        activity.application.unregisterActivityLifecycleCallbacks(this)
        scope.coroutineContext.job.cancel()
    }

    override fun onActivityPaused(paused: Activity) {
        if (paused === activity) left = true
        waiting?.cancel()
    }

    override fun onActivityResumed(resumed: Activity) {
        if (resumed !== activity || !left) return
        waiting = scope.launch {
            delay(RETURN_GRACE_MS)
            cameBackEmpty.complete(Unit)
        }
    }

    override fun onActivityCreated(created: Activity, savedInstanceState: Bundle?) = Unit
    override fun onActivityStarted(started: Activity) = Unit
    override fun onActivityStopped(stopped: Activity) = Unit
    override fun onActivitySaveInstanceState(saved: Activity, outState: Bundle) = Unit
    override fun onActivityDestroyed(destroyed: Activity) {
        if (destroyed === activity) cameBackEmpty.complete(Unit)
    }
}

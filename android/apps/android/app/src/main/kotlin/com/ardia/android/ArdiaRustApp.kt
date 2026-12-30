package com.ardia.android

import android.app.Application
import android.content.ComponentCallbacks2
import android.content.Intent
import android.content.res.Configuration
import android.util.Log
import android.view.Choreographer
import androidx.webkit.WebViewCompat
import androidx.webkit.WebViewStartUpConfig
import com.ardia.android.browse.Browser
import com.ardia.android.browse.DownloadCenter
import com.ardia.android.browse.TabPictures
import com.ardia.android.core.CoreStore
import com.ardia.android.filtering.AndroidBlocking
import com.ardia.android.sync.AndroidSync
import com.ardia.android.sync.SyncOwner
import com.ardia.android.system.AppLinkPreferences
import com.ardia.android.system.SystemEntryPoints
import com.ardia.android.ui.FaviconCache
import com.ardia.browser.DevelopmentWebViewEngine
import com.ardia.mobile.SettingKey
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.launch
import kotlinx.coroutines.suspendCancellableCoroutine
import kotlinx.coroutines.withContext
import kotlinx.coroutines.withTimeoutOrNull
import kotlin.coroutines.resume

sealed interface Launch {
    data object Opening : Launch
    data class Ready(val browser: Browser) : Launch
    data class Failed(val reason: String) : Launch
}

private const val FIRST_FRAME_WAIT_MS = 500L

class ArdiaRustApp : Application(), SyncOwner {
    val scope = CoroutineScope(SupervisorJob() + Dispatchers.Main.immediate)
    private val launchState = MutableStateFlow<Launch>(Launch.Opening)
    val launch: StateFlow<Launch> = launchState.asStateFlow()
    // Wren does not offer sync with a computer: this stays null, and every screen hides sync while it is null.
    private val syncState = MutableStateFlow<AndroidSync?>(null)
    val sync: StateFlow<AndroidSync?> = syncState.asStateFlow()
    private val devicesState = MutableStateFlow<com.ardia.android.devices.Devices?>(null)
    /** Syncing with the person's other devices. Null until Wren is open, and while it isn't offered. */
    internal val devices: StateFlow<com.ardia.android.devices.Devices?> = devicesState.asStateFlow()
    private val settledState = MutableStateFlow(false)
    val settled: StateFlow<Boolean> = settledState.asStateFlow()
    internal val pendingIntent = MutableStateFlow<Intent?>(null)
    internal var launchSearchDecided = false

    internal fun opensSearchOnLaunch(browser: Browser): Boolean {
        if (launchSearchDecided) return false
        launchSearchDecided = true
        val action = pendingIntent.value?.action
        return (action == null || action == Intent.ACTION_MAIN) && !browser.hasSomethingOpen &&
            browser.store.flag(SettingKey.AUTO_OPEN_KEYBOARD) && browser.store.flag(SettingKey.FINISHED_ONBOARDING)
    }

    override suspend fun awaitSync(): AndroidSync? {
        settled.first { it }
        return syncState.value
    }

    override fun onCreate() {
        super.onCreate()
        com.ardia.android.support.CrashReports.install(this)
        com.ardia.logins.NativeLogins.install(this)
        FaviconCache.install(this)
        com.ardia.browser.SystemTrust.watch(this)
        warmUpWebViewEarly()
        open()
    }

    private fun warmUpWebViewEarly() {
        runCatching {
            val config = WebViewStartUpConfig.Builder(java.util.concurrent.Executors.newSingleThreadExecutor()).build()
            WebViewCompat.startUpWebView(this, config, WebViewCompat.WebViewStartUpCallback {})
        }
    }

    fun open() {
        settledState.value = false
        launchState.value = Launch.Opening
        scope.launch {
            val browser = try {
                val (store, pictures, blocking) = withContext(Dispatchers.IO) {
                    this.launch { SettingsFiles.load(this@ArdiaRustApp) }
                    val opened = CoreStore.open(this@ArdiaRustApp, scope)
                    opened.start()
                    Triple(opened, TabPictures(this@ArdiaRustApp), AndroidBlocking(this@ArdiaRustApp, opened, scope))
                }
                val engine = DevelopmentWebViewEngine(this@ArdiaRustApp, AppLinkPreferences(store))
                val downloads = DownloadCenter(this@ArdiaRustApp, store, { engine }, scope)
                val browser = Browser(this@ArdiaRustApp, store, engine, downloads, pictures, blocking, scope)
                browser.blocking.startPreparing()
                engine.warmUp()
                browser.clearLeftFromLastSession()
                browser.start()
                browser
            } catch (error: Throwable) {
                Log.e("ArdiaRust", "core failed to open", error)
                launchState.value = Launch.Failed(error.message ?: error.javaClass.simpleName)
                settledState.value = true
                return@launch
            }
            launchState.value = Launch.Ready(browser)
            try {
                awaitFirstFrames()
                settle(browser)
            } catch (error: Throwable) {
                Log.e("ArdiaRust", "post-launch setup failed", error)
            } finally {
                settledState.value = true
            }
        }
    }

    private suspend fun awaitFirstFrames() {
        withTimeoutOrNull(FIRST_FRAME_WAIT_MS) {
            val choreographer = Choreographer.getInstance()
            repeat(2) {
                suspendCancellableCoroutine { cont ->
                    val callback = Choreographer.FrameCallback { if (cont.isActive) cont.resume(Unit) }
                    choreographer.postFrameCallback(callback)
                    cont.invokeOnCancellation { choreographer.removeFrameCallback(callback) }
                }
            }
        }
    }

    private suspend fun settle(browser: Browser) {
        val store = browser.store
        browser.blocking.startBackgroundWork()
        browser.reading.warmUp(this, store)
        if (store.expoUpgrade.expoDataLeftBehind) {
            browser.notice("Wren couldn’t import your previous browser data. The original files are still on this phone.")
        }
        SystemEntryPoints.watch(this, store, scope)
        scope.launch(Dispatchers.Default) { dropUnlistedIcons(browser) }
        scope.launch { store.maintain() }
        if (com.ardia.android.devices.Dropbox.isAvailable && devicesState.value == null) {
            devicesState.value = com.ardia.android.devices.Devices(this, store).also { it.start() }
        }
        scope.launch {
            val update = com.ardia.android.support.AppUpdates.checkQuietly(this@ArdiaRustApp) ?: return@launch
            browser.notice("Wren ${update.version} is out. Get it in Settings.")
        }
        browser.runAutoArchive()
        browser.engine.prepareNewWebView()
    }

    private suspend fun dropUnlistedIcons(browser: Browser) {
        FaviconCache.followDeletes(browser.store) {
            browser.store.history.listedIcons(emptyList(), browser.sitePermissions.grants.value.map { it.origin })
        }
    }

    override fun onConfigurationChanged(newConfig: Configuration) {
        super.onConfigurationChanged(newConfig)
        SystemEntryPoints.configurationChanged(this, newConfig.uiMode, scope)
    }

    override fun onTrimMemory(level: Int) {
        super.onTrimMemory(level)
        trimMemory(level)
    }

    @Deprecated("Deprecated in Android")
    override fun onLowMemory() {
        super.onLowMemory()
        trimMemory(ComponentCallbacks2.TRIM_MEMORY_COMPLETE)
    }

    private fun trimMemory(level: Int) {
        FaviconCache.trimImages(level)
        val ready = launchState.value as? Launch.Ready ?: return
        ready.browser.pictures.trimImages(level)
        scope.launch(Dispatchers.IO) { ready.browser.store.core.trimMemory() }
        if (level >= ComponentCallbacks2.TRIM_MEMORY_BACKGROUND) ready.browser.engine.discardBackgroundPages()
    }
}

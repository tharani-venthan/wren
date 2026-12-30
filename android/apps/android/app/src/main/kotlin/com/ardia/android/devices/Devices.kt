package com.ardia.android.devices

import android.app.Activity
import android.app.Application
import android.os.Build
import androidx.lifecycle.DefaultLifecycleObserver
import androidx.lifecycle.LifecycleOwner
import androidx.lifecycle.ProcessLifecycleOwner
import com.ardia.android.BuildConfig
import com.ardia.android.browse.LocalBookmarks
import com.ardia.android.chatgpt.BrowserReturn
import com.ardia.android.chatgpt.ChatGPTSecrets
import com.ardia.android.chatgpt.hasOtherBrowser
import com.ardia.android.chatgpt.openSignInPage
import com.ardia.android.core.CoreStore
import java.io.File
import java.io.IOException
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.drop
import kotlinx.coroutines.isActive
import kotlinx.coroutines.launch
import kotlinx.coroutines.selects.select
import kotlinx.coroutines.withContext
import kotlinx.coroutines.withTimeoutOrNull

/** Syncing with the person's other devices, for the whole app. */
internal class Devices(private val app: Application, private val store: CoreStore) : PhoneData, SyncStore, DefaultLifecycleObserver {
    val scope = CoroutineScope(SupervisorJob() + Dispatchers.Default)
    private val secrets = ChatGPTSecrets("Wren Sync Key") { File(app.filesDir, FOLDER) }
    private val memory = File(app.filesDir, "$FOLDER/memory.json")
    val sync = PhoneSync(scope, this, this, Build.MODEL.ifBlank { "Android phone" }, BuildConfig.VERSION_NAME, ::Dropbox, Dispatchers.IO)
    private var ticking: Job? = null
    private var signingIn: Job? = null

    fun start() {
        scope.launch {
            sync.start()
            store.bookmarkRevision.drop(1).collect { sync.changed() }
        }
        ProcessLifecycleOwner.get().lifecycle.addObserver(this)
    }

    override fun onStart(owner: LifecycleOwner) {
        ticking?.cancel()
        ticking = scope.launch {
            delay(AFTER_START_MS)
            while (isActive) {
                // In its own job, so that leaving the app doesn't stop it halfway.
                scope.launch { sync.sync() }
                delay(TICK_MS)
            }
        }
    }

    override fun onStop(owner: LifecycleOwner) {
        ticking?.cancel()
        // The other devices then see what was left open here.
        scope.launch { sync.sync() }
    }

    override suspend fun exchangeBookmarks(change: (SyncItems) -> SyncItems?): SyncItems = PhoneBookmarks.toItems(
        LocalBookmarks.exchange(store.bookmarks) { kept -> change(PhoneBookmarks.toItems(kept))?.let(PhoneBookmarks::fromItems) },
    )

    override fun openTabs(): List<SharedTab> = store.snapshot.value.open.filter { !it.isPrivate && it.archivedAtMs == null && (it.url.startsWith("https://") || it.url.startsWith("http://")) }
        .sortedByDescending { it.lastActiveMs }.map { SharedTab(it.title, it.url) }

    override fun loadSecrets(): String? = secrets.load(SECRETS)?.toString(Charsets.UTF_8)

    override fun saveSecrets(text: String?): Boolean {
        if (text != null) return secrets.save(text.toByteArray(), SECRETS)
        secrets.delete(SECRETS)
        return true
    }

    override fun loadMemory(): String? = runCatching { android.util.AtomicFile(memory).readFully().toString(Charsets.UTF_8) }.getOrNull()

    override fun saveMemory(text: String?) {
        val file = android.util.AtomicFile(memory)
        if (text == null) return file.delete()
        memory.parentFile?.mkdirs()
        val stream = runCatching { file.startWrite() }.getOrNull() ?: return
        runCatching {
            stream.write(text.toByteArray())
            file.finishWrite(stream)
        }.onFailure { file.failWrite(stream) }
    }

    /** Opens Dropbox's page and waits for the answer. */
    fun connect(activity: Activity, openHere: (String) -> PageInWren) {
        if (signingIn?.isActive == true) return
        signingIn = scope.launch(Dispatchers.Main.immediate) {
            sync.signingIn()
            var problem: String? = null
            try {
                problem = signIn(activity, openHere)
            } catch (failed: CloudProblem) {
                problem = if (failed.result == CloudResult.Offline) "Wren can’t reach Dropbox. Check your connection." else "Dropbox didn’t finish the sign-in. Try again."
            } finally {
                if (sync.state.value.stage == SyncStage.Off || sync.state.value.stage == SyncStage.SignedOut) sync.signInEnded(problem ?: sync.state.value.problem)
            }
        }
    }

    /** Dropbox's page in a tab of Wren itself. `closed` ends when the person closes that tab. */
    class PageInWren(val closed: Job, val finish: () -> Unit)

    private suspend fun signIn(activity: Activity, openHere: (String) -> PageInWren): String? {
        val request = Dropbox.SignIn()
        val server = try {
            withContext(Dispatchers.IO) { SignInReturn.start(request.state) }
        } catch (error: IOException) {
            return "Another app on this phone is in the way of signing in. Restart the phone and try again."
        }
        val returned = BrowserReturn(activity)
        val page = if (hasOtherBrowser(activity)) null else openHere(request.page)
        val code = try {
            if (page == null && !openSignInPage(activity, request.page, "Sign in to Dropbox with")) return "Wren found no browser to open Dropbox in."
            val answer = withTimeoutOrNull(SIGN_IN_TIMEOUT_MS) {
                select<String?> {
                    server.code.onAwait { it }
                    if (page == null) returned.cameBackEmpty.onAwait { null } else page.closed.onJoin { null }
                }
            }
            answer ?: if (server.code.isCompleted) server.code.await() else null
        } finally {
            returned.stop()
            server.stop()
            page?.finish?.invoke()
        } ?: return null
        val token = request.finish(code)
        withContext(Dispatchers.Default) { sync.connected(token) }
        return null
    }

    fun cancel() {
        signingIn?.cancel()
        scope.launch { sync.disconnect() }
    }

    private companion object {
        const val FOLDER = "wren-sync"
        const val SECRETS = "connection"
        const val AFTER_START_MS = 8_000L
        const val TICK_MS = 5 * 60_000L
        const val SIGN_IN_TIMEOUT_MS = 10 * 60_000L
    }
}

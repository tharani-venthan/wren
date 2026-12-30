package com.ardia.android.support

import android.content.Context
import android.content.Intent
import androidx.core.content.FileProvider
import com.ardia.android.BuildConfig
import java.io.File
import java.security.MessageDigest
import java.util.concurrent.TimeUnit
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.ensureActive
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.withContext
import okhttp3.CookieJar
import okhttp3.OkHttpClient
import okhttp3.Request
import org.json.JSONObject

internal data class AppUpdate(val version: String, val code: Int, val url: String, val sha256: String, val size: Long) {
    companion object {
        /** The newest version in the list, or null when this phone already has it or the list makes no sense. */
        fun parse(text: String, installed: Int, downloads: String = WrenAddresses.DOWNLOADS): AppUpdate? = runCatching {
            val json = JSONObject(text)
            val update = AppUpdate(json.getString("version"), json.getInt("code"), json.getString("url"), json.getString("sha256").lowercase(), json.getLong("size"))
            update.takeIf { it.code > installed && it.url.startsWith(downloads) && it.sha256.matches(Regex("[0-9a-f]{64}")) && it.size in 1..MAX_BYTES }
        }.getOrNull()

        private const val MAX_BYTES = 300L * 1024 * 1024
    }
}

/**
 * Tells people about a newer Wren, and downloads it when they ask. Android shows its own install screen, and only
 * accepts an update that was signed with the same key as the Wren already on the phone.
 */
internal object AppUpdates {
    sealed interface State {
        data object Unknown : State
        data object Checking : State
        data object UpToDate : State
        data class Available(val update: AppUpdate, val problem: String? = null) : State
        data class Downloading(val update: AppUpdate, val share: Float) : State
        data class Ready(val update: AppUpdate, val file: File) : State
        data object Unreachable : State
    }

    private val mutableState = MutableStateFlow<State>(State.Unknown)
    val state: StateFlow<State> = mutableState.asStateFlow()

    val waiting: AppUpdate?
        get() = when (val now = mutableState.value) {
            is State.Available -> now.update
            is State.Ready -> now.update
            is State.Downloading -> now.update
            else -> null
        }

    /** A list and a file on the computer next to it, in test copies of the app only. */
    private val testServer: String? = TestServers.address("updates")
    private val list = testServer?.let { "$it/latest.json" } ?: WrenAddresses.UPDATES
    private val downloads = testServer?.let { "$it/" } ?: WrenAddresses.DOWNLOADS

    private val client: OkHttpClient by lazy {
        com.ardia.browser.SystemTrust.client().cookieJar(CookieJar.NO_COOKIES).cache(null).connectTimeout(20, TimeUnit.SECONDS).readTimeout(30, TimeUnit.SECONDS).build()
    }

    private fun memory(context: Context) = context.getSharedPreferences("wren-updates", Context.MODE_PRIVATE)

    /** Looks at most once a day on its own. Returns a newer version the first time it is seen. */
    suspend fun checkQuietly(context: Context, now: Long = System.currentTimeMillis()): AppUpdate? {
        val memory = memory(context)
        if (now - memory.getLong(CHECKED_AT, 0) in 0 until DAY) return null
        val update = check(context, now) ?: return null
        if (memory.getInt(TOLD_CODE, 0) == update.code) return null
        memory.edit().putInt(TOLD_CODE, update.code).apply()
        return update
    }

    suspend fun check(context: Context, now: Long = System.currentTimeMillis()): AppUpdate? {
        waiting?.let { return it }
        if (mutableState.value == State.Checking) return null
        mutableState.value = State.Checking
        val text = withContext(Dispatchers.IO) {
            runCatching {
                client.newCall(Request.Builder().url(list).build()).execute().use { response ->
                    // Until the first update is out there is no list.
                    if (response.code == 404) return@use ""
                    if (!response.isSuccessful) return@use null
                    response.body?.source()?.let { source ->
                        source.request(MAX_LIST_BYTES)
                        source.buffer.readUtf8(minOf(source.buffer.size, MAX_LIST_BYTES))
                    }
                }
            }.getOrNull()
        }
        if (text == null) {
            mutableState.value = State.Unreachable
            return null
        }
        memory(context).edit().putLong(CHECKED_AT, now).apply()
        val update = AppUpdate.parse(text, BuildConfig.VERSION_CODE, downloads)
        mutableState.value = if (update == null) State.UpToDate else State.Available(update)
        return update
    }

    suspend fun download(context: Context) {
        val update = (mutableState.value as? State.Available)?.update ?: return
        mutableState.value = State.Downloading(update, 0f)
        val file = try {
            withContext(Dispatchers.IO) { fetch(context, update) { share -> mutableState.value = State.Downloading(update, share) } }
        } catch (error: Exception) {
            mutableState.value = State.Available(update, "The update didn’t download. Check your connection and try again.")
            if (error is kotlinx.coroutines.CancellationException) throw error
            return
        }
        mutableState.value = State.Ready(update, file)
    }

    private suspend fun fetch(context: Context, update: AppUpdate, onShare: (Float) -> Unit): File {
        val folder = File(context.cacheDir, "shared/updates")
        folder.deleteRecursively()
        check(folder.mkdirs())
        val file = File(folder, "Wren-${update.code}.apk")
        val digest = MessageDigest.getInstance("SHA-256")
        client.newCall(Request.Builder().url(update.url).build()).execute().use { response ->
            check(response.isSuccessful)
            val input = checkNotNull(response.body).byteStream()
            val buffer = ByteArray(64 * 1024)
            var done = 0L
            file.outputStream().use { output ->
                while (true) {
                    kotlin.coroutines.coroutineContext.ensureActive()
                    val count = input.read(buffer)
                    if (count < 0) break
                    done += count
                    check(done <= update.size)
                    digest.update(buffer, 0, count)
                    output.write(buffer, 0, count)
                    onShare(done.toFloat() / update.size)
                }
            }
        }
        val sum = digest.digest().joinToString("") { "%02x".format(it) }
        if (sum != update.sha256) {
            file.delete()
            error("the file is not the one that was published")
        }
        return file
    }

    /** Android asks once whether Wren may install apps, then shows its own Update button. */
    fun install(context: Context): Boolean {
        val ready = mutableState.value as? State.Ready ?: return false
        if (!ready.file.exists()) {
            mutableState.value = State.Available(ready.update)
            return false
        }
        val uri = FileProvider.getUriForFile(context, "${context.packageName}.files", ready.file)
        val intent = Intent(Intent.ACTION_VIEW).setDataAndType(uri, "application/vnd.android.package-archive")
            .addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION or Intent.FLAG_ACTIVITY_NEW_TASK)
        return runCatching { context.startActivity(intent) }.isSuccess
    }

    private const val CHECKED_AT = "checkedAt"
    private const val TOLD_CODE = "toldCode"
    private const val DAY = 24L * 60 * 60 * 1000
    private const val MAX_LIST_BYTES = 64L * 1024
}

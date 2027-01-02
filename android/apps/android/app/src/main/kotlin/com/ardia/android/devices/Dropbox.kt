package com.ardia.android.devices

import com.ardia.android.support.TestServers
import com.ardia.android.support.WrenAddresses
import com.ardia.browser.SystemTrust
import java.io.IOException
import java.security.MessageDigest
import java.security.SecureRandom
import java.time.Instant
import java.util.Base64
import java.util.concurrent.TimeUnit
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import okhttp3.CookieJar
import okhttp3.FormBody
import okhttp3.HttpUrl.Companion.toHttpUrl
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.RequestBody
import okhttp3.RequestBody.Companion.toRequestBody
import org.json.JSONObject

/** Wren's own folder in the person's Dropbox. It can't see anything else there. */
internal class Dropbox(private val token: String) : Cloud {
    private var access = ""
    private var accessEnds = 0L

    override suspend fun list(): List<CloudFile> {
        val files = ArrayList<CloudFile>()
        var page = ask("/2/files/list_folder", JSONObject().put("path", "").put("recursive", true).put("limit", 1000))
        while (true) {
            val entries = page.optJSONArray("entries") ?: throw CloudProblem(CloudResult.Failed)
            for (index in 0 until entries.length()) {
                val file = entries.optJSONObject(index) ?: continue
                if (file.optString(".tag") != "file") continue
                val changed = runCatching { Instant.parse(file.optString("server_modified")).toEpochMilli() }.getOrDefault(0)
                files += CloudFile(file.optString("path_lower"), file.optString("rev"), changed)
            }
            if (!page.optBoolean("has_more") || files.size >= MOST_FILES) return files
            page = ask("/2/files/list_folder/continue", JSONObject().put("cursor", page.optString("cursor")))
        }
    }

    override suspend fun download(path: String): ByteArray =
        send(content("/2/files/download", JSONObject().put("path", path)).post(ByteArray(0).toRequestBody(null)).build())

    override suspend fun upload(path: String, body: ByteArray, replace: Boolean) {
        val query = JSONObject().put("path", path).put("mode", if (replace) "overwrite" else "add").put("strict_conflict", !replace).put("mute", true)
        send(content("/2/files/upload", query).post(body.toRequestBody("application/octet-stream".toMediaType())).build())
    }

    override suspend fun delete(path: String) {
        ask("/2/files/delete_v2", JSONObject().put("path", path))
    }

    override suspend fun signOut() {
        val request = Request.Builder().url("$api/2/auth/token/revoke").header("Authorization", "Bearer ${access()}")
        send(request.post(ByteArray(0).toRequestBody(null)).build())
    }

    private suspend fun content(method: String, query: JSONObject): Request.Builder =
        Request.Builder().url(content + method).header("Authorization", "Bearer ${access()}").header("Dropbox-API-Arg", query.toString())

    private suspend fun ask(method: String, query: JSONObject): JSONObject {
        val request = Request.Builder().url(api + method).header("Authorization", "Bearer ${access()}")
        return json(send(request.post(query.toString().toRequestBody(jsonType)).build()))
    }

    private suspend fun access(): String {
        if (access.isNotEmpty() && System.currentTimeMillis() < accessEnds) return access
        val form = FormBody.Builder().add("grant_type", "refresh_token").add("refresh_token", token).add("client_id", appKey).build()
        val reply = json(send(tokenRequest(form)))
        access = reply.optString("access_token").ifEmpty { throw CloudProblem(CloudResult.Failed) }
        accessEnds = System.currentTimeMillis() + (reply.optLong("expires_in", 0) - 300).coerceAtLeast(60) * 1000
        return access
    }

    /** What the person agrees to on Dropbox's own page. */
    internal class SignIn {
        private val verifier = randomText()
        val state = randomText()

        val page: String = "${testServer ?: "https://www.dropbox.com"}/oauth2/authorize".toHttpUrl().newBuilder()
            .addQueryParameter("client_id", appKey)
            .addQueryParameter("response_type", "code")
            .addQueryParameter("redirect_uri", RETURN_ADDRESS)
            .addQueryParameter("token_access_type", "offline")
            // Only what Wren uses. Without this Dropbox asks for everything ticked for the app,
            // and a team permission shuts out people with a personal account.
            .addQueryParameter("scope", "files.metadata.read files.content.read files.content.write")
            .addQueryParameter("code_challenge", text(MessageDigest.getInstance("SHA-256").digest(verifier.toByteArray())))
            .addQueryParameter("code_challenge_method", "S256")
            .addQueryParameter("state", state)
            .build().toString()

        /** The lasting sign-in, to be kept locked on the phone. */
        suspend fun finish(code: String): String {
            val form = FormBody.Builder().add("grant_type", "authorization_code").add("code", code).add("client_id", appKey)
                .add("redirect_uri", RETURN_ADDRESS).add("code_verifier", verifier).build()
            return json(send(tokenRequest(form))).optString("refresh_token").ifEmpty { throw CloudProblem(CloudResult.Failed) }
        }
    }

    companion object {
        const val RETURN_PORT = 47613
        const val RETURN_PATH = "/wren"
        private const val RETURN_ADDRESS = "http://localhost:$RETURN_PORT$RETURN_PATH"
        private const val MOST_FILES = 5000
        private const val LARGEST_FILE = 32L * 1024 * 1024
        private val jsonType = "application/json".toMediaType()

        /** A pretend Dropbox, in test copies of the app only: `adb shell setprop debug.wren.sync http://10.0.2.2:9700`. */
        private val testServer: String? = TestServers.address("sync")
        private val api = testServer ?: "https://api.dropboxapi.com"
        private val content = testServer ?: "https://content.dropboxapi.com"
        private val appKey = if (testServer != null) "test" else WrenAddresses.DROPBOX_APP_KEY

        val isAvailable: Boolean get() = appKey.isNotEmpty()

        private val client: OkHttpClient by lazy {
            SystemTrust.client().followRedirects(false).followSslRedirects(false).cookieJar(CookieJar.NO_COOKIES).cache(null)
                .callTimeout(90, TimeUnit.SECONDS).readTimeout(60, TimeUnit.SECONDS).build()
        }

        private fun text(bytes: ByteArray): String = Base64.getUrlEncoder().withoutPadding().encodeToString(bytes)

        private fun randomText(): String = text(ByteArray(32).also(SecureRandom()::nextBytes))

        private fun tokenRequest(form: RequestBody): Request = Request.Builder().url("$api/oauth2/token").post(form).build()

        private fun json(body: ByteArray): JSONObject = runCatching { JSONObject(body.toString(Charsets.UTF_8)) }.getOrElse { throw CloudProblem(CloudResult.Failed) }

        private suspend fun send(request: Request): ByteArray = withContext(Dispatchers.IO) {
            val (status, body) = try {
                client.newCall(request).execute().use { response ->
                    val source = response.body?.source() ?: throw CloudProblem(CloudResult.Failed)
                    if (source.request(LARGEST_FILE + 1)) throw CloudProblem(CloudResult.Failed)
                    response.code to source.readByteArray()
                }
            } catch (error: IOException) {
                throw CloudProblem(CloudResult.Offline)
            }
            val result = resultOf(status, if (status in 200..299) "" else body.toString(Charsets.UTF_8))
            if (result != CloudResult.Done) throw CloudProblem(result)
            body
        }

        internal fun resultOf(status: Int, body: String): CloudResult = when {
            status in 200..299 -> CloudResult.Done
            status == 401 || (status == 400 && "invalid_grant" in body) -> CloudResult.SignedOut
            status == 409 && "not_found" in body -> CloudResult.NotFound
            status == 409 && "insufficient_space" in body -> CloudResult.Full
            status == 409 && "conflict" in body -> CloudResult.Exists
            status == 409 && "too_many_write_operations" in body -> CloudResult.Busy
            status == 429 || status >= 500 -> CloudResult.Busy
            else -> CloudResult.Failed
        }
    }
}

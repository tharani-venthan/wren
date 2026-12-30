package com.ardia.android.support

import java.io.ByteArrayOutputStream
import java.util.UUID
import java.util.concurrent.TimeUnit
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import okhttp3.CookieJar
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.Request
import okhttp3.RequestBody.Companion.toRequestBody
import org.json.JSONArray
import org.json.JSONObject

/** What goes with every report: Wren's version and the kind of phone. Nothing about the pages someone visits. */
internal data class ReportFacts(val version: String, val android: String, val phone: String)

internal class ReportPicture(val name: String, val type: String, val bytes: ByteArray)

/** Builds what is sent to Sentry, in its envelope format. */
internal object Reports {
    fun newId(): String = UUID.randomUUID().toString().replace("-", "")

    fun feedback(id: String, atMillis: Long, facts: ReportFacts, message: String, email: String, picture: ReportPicture?): ByteArray {
        val feedback = JSONObject().put("message", message.trim()).put("source", "wren-settings")
        if (email.isNotBlank()) feedback.put("contact_email", email.trim())
        val event = event(id, atMillis, facts)
        event.getJSONObject("contexts").put("feedback", feedback)
        return envelope(id, "feedback", event, picture)
    }

    fun crash(id: String, atMillis: Long, facts: ReportFacts, error: Throwable): JSONObject {
        val causes = generateSequence(error) { it.cause?.takeIf { cause -> cause !== it } }.take(MAX_CAUSES).toList()
        val values = JSONArray()
        // Sentry wants the first cause first, and each trace with its newest call last.
        for (cause in causes.asReversed()) {
            val frames = JSONArray()
            for (frame in cause.stackTrace.take(MAX_FRAMES).asReversed()) {
                frames.put(
                    JSONObject().put("module", frame.className).put("function", frame.methodName).put("filename", frame.fileName ?: "")
                        .put("lineno", frame.lineNumber.coerceAtLeast(0)).put("in_app", frame.className.startsWith("com.ardia")),
                )
            }
            // The error's own words can hold a web address, so only its kind is kept.
            values.put(JSONObject().put("type", cause.javaClass.simpleName).put("module", cause.javaClass.`package`?.name ?: "").put("stacktrace", JSONObject().put("frames", frames)))
        }
        return event(id, atMillis, facts).put("level", "fatal").put("exception", JSONObject().put("values", values))
    }

    fun crashEnvelope(event: JSONObject): ByteArray = envelope(event.getString("event_id"), "event", event, null)

    private fun event(id: String, atMillis: Long, facts: ReportFacts): JSONObject = JSONObject()
        .put("event_id", id)
        .put("timestamp", atMillis / 1000.0)
        .put("platform", "java")
        .put("release", "wren@${facts.version}")
        .put("contexts", JSONObject().put("os", JSONObject().put("name", "Android").put("version", facts.android)).put("device", JSONObject().put("model", facts.phone)))

    private fun envelope(id: String, type: String, event: JSONObject, picture: ReportPicture?): ByteArray {
        val out = ByteArrayOutputStream()
        fun line(text: String) = out.write((text + "\n").toByteArray(Charsets.UTF_8))
        val body = event.toString().toByteArray(Charsets.UTF_8)
        line(JSONObject().put("event_id", id).toString())
        line(JSONObject().put("type", type).put("length", body.size).toString())
        out.write(body)
        line("")
        if (picture != null) {
            line(JSONObject().put("type", "attachment").put("length", picture.bytes.size).put("filename", picture.name).put("content_type", picture.type).toString())
            out.write(picture.bytes)
            line("")
        }
        return out.toByteArray()
    }

    suspend fun send(envelope: ByteArray): Boolean {
        if (!WrenAddresses.hasSentry) return false
        return withContext(Dispatchers.IO) {
            runCatching {
                val client = com.ardia.browser.SystemTrust.client().cookieJar(CookieJar.NO_COOKIES).cache(null).callTimeout(60, TimeUnit.SECONDS).build()
                val body = envelope.toRequestBody("application/x-sentry-envelope".toMediaType())
                client.newCall(Request.Builder().url(WrenAddresses.envelope).post(body).build()).execute().use { it.isSuccessful }
            }.getOrDefault(false)
        }
    }

    private const val MAX_CAUSES = 5
    private const val MAX_FRAMES = 100
}

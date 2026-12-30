package com.ardia.android.support

import org.json.JSONObject
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class ReportsTest {
    private val facts = ReportFacts("0.2.0", "16", "Test Phone")

    /** Reads an envelope back by its stated lengths, the way Sentry does. */
    private fun items(envelope: ByteArray): List<Pair<JSONObject, ByteArray>> {
        var at = 0
        fun line(): String {
            val end = (at until envelope.size).first { envelope[it] == '\n'.code.toByte() }
            return String(envelope, at, end - at, Charsets.UTF_8).also { at = end + 1 }
        }
        line()
        val found = mutableListOf<Pair<JSONObject, ByteArray>>()
        while (at < envelope.size) {
            val header = JSONObject(line())
            val length = header.getInt("length")
            found += header to envelope.copyOfRange(at, at + length)
            at += length + 1
        }
        return found
    }

    @Test
    fun feedbackHoldsWhatWasWrittenAndThePicture() {
        val picture = ReportPicture("picture.png", "image/png", byteArrayOf(1, 10, 2, 10, 3))
        val items = items(Reports.feedback("a".repeat(32), 1_000, facts, " Größer, bitte 👍\nDanke ", "", picture))
        assertEquals(listOf("feedback", "attachment"), items.map { it.first.getString("type") })
        val event = JSONObject(String(items[0].second, Charsets.UTF_8))
        val feedback = event.getJSONObject("contexts").getJSONObject("feedback")
        assertEquals("Größer, bitte 👍\nDanke", feedback.getString("message"))
        assertFalse(feedback.has("contact_email"))
        assertEquals("wren@0.2.0", event.getString("release"))
        assertTrue(items[1].second.contentEquals(picture.bytes))
    }

    @Test
    fun aCrashKeepsTheTraceButNotTheErrorsOwnWords() {
        val error = IllegalStateException("https://private.example/page", IllegalArgumentException("secret"))
        val event = Reports.crash("b".repeat(32), 1_000, facts, error)
        val values = event.getJSONObject("exception").getJSONArray("values")
        assertEquals("IllegalArgumentException", values.getJSONObject(0).getString("type"))
        assertEquals("IllegalStateException", values.getJSONObject(1).getString("type"))
        val frames = values.getJSONObject(1).getJSONObject("stacktrace").getJSONArray("frames")
        assertEquals("aCrashKeepsTheTraceButNotTheErrorsOwnWords", frames.getJSONObject(frames.length() - 1).getString("function"))
        val sent = String(Reports.crashEnvelope(event), Charsets.UTF_8)
        assertFalse(sent.contains("private.example") || sent.contains("secret"))
    }

    private fun list(code: Int = 9, url: String = WrenAddresses.DOWNLOADS + "v0.2.0/Wren.apk", sum: String = "A".repeat(64), size: Long = 50) =
        """{"version":"0.2.0","code":$code,"url":"$url","sha256":"$sum","size":$size}"""

    @Test
    fun onlyANewerWrenFromWrensOwnDownloadsIsOffered() {
        assertEquals(AppUpdate("0.2.0", 9, WrenAddresses.DOWNLOADS + "v0.2.0/Wren.apk", "a".repeat(64), 50), AppUpdate.parse(list(), 8))
        assertNull(AppUpdate.parse(list(), 9))
        assertNull(AppUpdate.parse(list(url = "https://github.com/someone-else/wren/releases/download/x.apk"), 8))
        assertNull(AppUpdate.parse(list(sum = "short"), 8))
        assertNull(AppUpdate.parse(list(size = 0), 8))
        assertNull(AppUpdate.parse("", 8))
        assertNull(AppUpdate.parse("<html>", 8))
    }
}

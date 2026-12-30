package com.ardia.android.devices

import java.util.Base64
import org.json.JSONObject
import org.junit.Assert.assertArrayEquals
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Test

class SyncBoxTest {
    private val secret = ByteArray(16) { it.toByte() }
    private val key = SyncBox.keyOf(secret)

    @Test
    fun opensAFileThatWasLockedElsewhere() {
        assertEquals("96f4b592033033cbe31e7dfbafcbe91adb72a8e8ed6a14f50cee22b5cadb45c5", key.joinToString("") { "%02x".format(it) })
        val text = SyncBox.open(key, "bookmarks/desk", Base64.getDecoder().decode(SEALED))
        val items = SyncBox.fromJson(JSONObject(text!!).getJSONObject("items"))
        assertEquals(SyncItem(1767052800000, "desk", false, 1.5, mapOf("parent" to "bar", "title" to "Größe 🔖", "url" to "https://example.com/")), items["b1"])
        assertEquals(SyncItem(1767052800001, "desk", deleted = true), items["b2"])
    }

    @Test
    fun onlyTheRightKeyAndNameOpenAFile() {
        val sealed = SyncBox.seal(key, "tabs/phone", "hello")
        assertEquals("hello", SyncBox.open(key, "tabs/phone", sealed))
        assertNull(SyncBox.open(key, "tabs/other", sealed))
        assertNull(SyncBox.open(SyncBox.keyOf(ByteArray(16)), "tabs/phone", sealed))
        assertNull(SyncBox.open(key, "tabs/phone", sealed.copyOf(sealed.size - 1)))
        assertNull(SyncBox.open(key, "tabs/phone", "WREN".toByteArray()))
    }

    @Test
    fun wordsAreTheStandardOnes() {
        assertEquals(List(11) { "abandon" } + "about", SyncBox.wordsOf(ByteArray(16)))
        assertEquals("legal winner thank year wave sausage worth useful legal winner thank yellow", SyncBox.wordsOf(ByteArray(16) { 0x7f }).joinToString(" "))
        assertEquals("zoo zoo zoo zoo zoo zoo zoo zoo zoo zoo zoo wrong", SyncBox.wordsOf(ByteArray(16) { -1 }).joinToString(" "))
    }

    @Test
    fun wordsCanBeTypedLoosely() {
        val made = SyncBox.newSecret()
        val words = SyncBox.wordsOf(made)
        assertArrayEquals(made, SyncBox.secretOf(words.joinToString(" ")))
        assertArrayEquals(made, SyncBox.secretOf(words.withIndex().joinToString("\n") { "${it.index + 1}. ${it.value.uppercase()}," }))
        assertArrayEquals(made, SyncBox.secretOf(words.joinToString(" ") { it.take(4) }))
        assertNull(SyncBox.secretOf(words.drop(1).joinToString(" ")))
        assertNull(SyncBox.secretOf("abandon ".repeat(12)))
        assertNull(SyncBox.secretOf(""))
    }

    @Test
    fun readsTheCodeOnAComputer() {
        val words = SyncBox.wordsOf(secret)
        assertNotNull(SyncBox.wordsInCode("wren-sync:1:" + words.joinToString("-")))
        assertNull(SyncBox.wordsInCode("https://example.com"))
        assertNull(SyncBox.wordsInCode("wren-sync:1:not-the-words"))
    }

    @Test
    fun skipsWhatItCannotUnderstand() {
        val text = """{"a":{"t":-1,"d":"x","f":{}},"b":{"t":1,"f":{}},"c":{"t":1,"d":"x"},"d":7,"e":{"t":5,"d":"x","o":2,"f":{"title":"ok","n":3}}}"""
        assertEquals(mapOf("e" to SyncItem(5, "x", false, 2.0, mapOf("title" to "ok"))), SyncBox.fromJson(JSONObject(text)))
    }

    private companion object {
        const val SEALED = "V1JFTjEKCwwNDg8QERITFBX3MGzuhkE3joH+Hy9gAPBgtPLy8jEqI1KwJ6Trus5aKhT1aEOinU/Oos9DAuhVdcF8ntkPQzZxT5HM5btvf3/lWupb9c36tknr0l3jmYXh3CWFRdlVh6NuLxQ8gCSZdsZrnI0eK4jLlRBt+8Xo4+nYlZwJYWhM38IgwZwqBs7vicuKpwLS7dd8qjSsKuKjmtD0ClB59/+mBpwQENArk1/PTsRRKl66tA=="
    }
}

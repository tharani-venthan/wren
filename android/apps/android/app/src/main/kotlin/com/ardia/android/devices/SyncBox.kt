package com.ardia.android.devices

import com.ardia.sync.core.Wordlist
import java.io.ByteArrayInputStream
import java.io.ByteArrayOutputStream
import java.security.GeneralSecurityException
import java.security.MessageDigest
import java.security.SecureRandom
import java.util.zip.GZIPInputStream
import java.util.zip.GZIPOutputStream
import javax.crypto.Cipher
import javax.crypto.Mac
import javax.crypto.spec.GCMParameterSpec
import javax.crypto.spec.SecretKeySpec
import org.json.JSONObject

/** Locks and opens the files in the shared folder. The same as wren_sync_box.cc on Mac and Windows. */
internal object SyncBox {
    const val SECRET_BYTES = 16
    private const val WORD_COUNT = 12
    private const val BITS_PER_WORD = 11
    private const val NONCE_BYTES = 12
    private const val TAG_BITS = 128
    private const val LARGEST_TEXT = 64 * 1024 * 1024
    private const val CODE_START = "wren-sync:1:"
    private val mark = "WREN1".toByteArray()
    private val random = SecureRandom()

    fun newSecret(): ByteArray = ByteArray(SECRET_BYTES).also(random::nextBytes)

    /** HKDF-SHA256, one block. */
    fun keyOf(secret: ByteArray): ByteArray = hmac(hmac("wren-sync-1".toByteArray(), secret), "files".toByteArray() + 1)

    private fun hmac(key: ByteArray, data: ByteArray): ByteArray = Mac.getInstance("HmacSHA256").run {
        init(SecretKeySpec(key, "HmacSHA256"))
        doFinal(data)
    }

    private fun sha256(data: ByteArray): ByteArray = MessageDigest.getInstance("SHA-256").digest(data)

    private fun ByteArray.bit(index: Int): Int = (this[index / 8].toInt() shr (7 - index % 8)) and 1

    fun wordsOf(secret: ByteArray): List<String> {
        val bytes = secret + sha256(secret)[0]
        return (0 until WORD_COUNT).map { word ->
            Wordlist.english[(0 until BITS_PER_WORD).fold(0) { index, offset -> index * 2 + bytes.bit(word * BITS_PER_WORD + offset) }]
        }
    }

    /** Accepts any case, spacing, punctuation and numbering. The first four letters of a word are enough. */
    fun secretOf(text: String): ByteArray? {
        val typed = text.lowercase().split(notLetters).filter { it.isNotEmpty() }
        if (typed.size != WORD_COUNT) return null
        val bytes = ByteArray(SECRET_BYTES + 1)
        typed.forEachIndexed { word, letters ->
            val index = indexOf(letters) ?: return null
            for (offset in 0 until BITS_PER_WORD) {
                if ((index shr (BITS_PER_WORD - 1 - offset)) and 1 == 0) continue
                val bit = word * BITS_PER_WORD + offset
                bytes[bit / 8] = (bytes[bit / 8].toInt() or (1 shl (7 - bit % 8))).toByte()
            }
        }
        val secret = bytes.copyOf(SECRET_BYTES)
        return secret.takeIf { (sha256(it)[0].toInt() and 0xf0) == (bytes[SECRET_BYTES].toInt() and 0xf0) }
    }

    private val notLetters = Regex("[^a-z]+")

    private fun indexOf(letters: String): Int? {
        val found = Wordlist.english.binarySearch(letters)
        if (found >= 0) return found
        val next = -found - 1
        return next.takeIf { letters.length >= 4 && it < Wordlist.english.size && Wordlist.english[it].startsWith(letters) }
    }

    /** The words in the code that Mac and Windows show, or null for any other code. */
    fun wordsInCode(payload: String): String? = payload.takeIf { it.startsWith(CODE_START) }?.removePrefix(CODE_START)?.takeIf { secretOf(it) != null }

    fun seal(key: ByteArray, name: String, text: String): ByteArray {
        val packed = ByteArrayOutputStream().also { out -> GZIPOutputStream(out).use { it.write(text.toByteArray()) } }.toByteArray()
        val nonce = ByteArray(NONCE_BYTES).also(random::nextBytes)
        val locked = cipher(Cipher.ENCRYPT_MODE, key, nonce, name).doFinal(packed)
        return mark + nonce + locked
    }

    fun open(key: ByteArray, name: String, sealed: ByteArray): String? {
        val start = mark.size + NONCE_BYTES
        if (sealed.size < start || !sealed.copyOf(mark.size).contentEquals(mark)) return null
        val packed = try {
            cipher(Cipher.DECRYPT_MODE, key, sealed.copyOfRange(mark.size, start), name).doFinal(sealed, start, sealed.size - start)
        } catch (error: GeneralSecurityException) {
            return null
        }
        return runCatching {
            GZIPInputStream(ByteArrayInputStream(packed)).use { input ->
                val out = ByteArrayOutputStream()
                val chunk = ByteArray(16 * 1024)
                while (true) {
                    val count = input.read(chunk)
                    if (count < 0) break
                    out.write(chunk, 0, count)
                    if (out.size() > LARGEST_TEXT) return null
                }
                out.toByteArray().toString(Charsets.UTF_8)
            }
        }.getOrNull()
    }

    private fun cipher(mode: Int, key: ByteArray, nonce: ByteArray, name: String): Cipher = Cipher.getInstance("AES/GCM/NoPadding").apply {
        init(mode, SecretKeySpec(key, "AES"), GCMParameterSpec(TAG_BITS, nonce))
        updateAAD(name.toByteArray())
    }

    fun toJson(items: SyncItems): JSONObject {
        val value = JSONObject()
        // In order, so the same items always give the same text.
        for ((id, item) in java.util.TreeMap(items)) {
            val entry = JSONObject().put("t", item.time).put("d", item.device)
            if (item.deleted) {
                entry.put("x", 1)
            } else {
                val fields = JSONObject()
                for ((name, text) in java.util.TreeMap(item.fields)) fields.put(name, text)
                entry.put("o", item.order).put("f", fields)
            }
            value.put(id, entry)
        }
        return value
    }

    fun fromJson(value: JSONObject): SyncItems {
        val items = HashMap<String, SyncItem>()
        for (id in value.keys()) {
            val entry = value.optJSONObject(id) ?: continue
            val time = entry.optDouble("t", -1.0)
            val device = entry.opt("d") as? String
            if (id.isEmpty() || device == null || !time.isFinite() || time < 0 || time > 9e15) continue
            if (entry.has("x")) {
                items[id] = SyncItem(time.toLong(), device, deleted = true)
                continue
            }
            val order = entry.optDouble("o", 0.0)
            val fields = entry.optJSONObject("f")
            if (fields == null || !order.isFinite()) continue
            items[id] = SyncItem(time.toLong(), device, false, order, buildMap { for (name in fields.keys()) (fields.opt(name) as? String)?.let { put(name, it) } })
        }
        return items
    }
}

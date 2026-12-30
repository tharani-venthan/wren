package com.ardia.browser

import org.json.JSONArray

/**
 * Closes the empty box that a blocked ad leaves on a page. Filter lists hide the ads they know by name; this takes
 * care of the rest, by looking at what is left around a picture or frame that was not allowed to load, and at the
 * places a blocked script would have filled.
 */
internal class BlockedBoxes {
    private val waiting = LinkedHashSet<String>()

    // The places for ads are looked at once for each page, after its first blocked script.
    private var slotsWaiting = false
    private var slotsDone = false

    /** Called from WebView's network threads. */
    fun note(url: String, accept: String?) = synchronized(waiting) {
        if (accept != null && SHOWN.any { accept.contains(it, ignoreCase = true) }) {
            // Only pictures and frames take up room themselves.
            if (waiting.size < LIMIT) waiting += url
        } else if (accept != null && !slotsDone) {
            slotsWaiting = true
        }
    }

    fun clear() = synchronized(waiting) {
        waiting.clear()
        slotsWaiting = false
        slotsDone = false
    }

    /** The script that closes the boxes noted since last time, or null when there are none. */
    fun takeScript(): String? {
        val urls = synchronized(waiting) {
            if (waiting.isEmpty() && !slotsWaiting) return null
            slotsWaiting = false
            slotsDone = true
            waiting.toList().also { waiting.clear() }
        }
        return if (SCRIPT.isEmpty()) null else "($SCRIPT)(${JSONArray(urls)});"
    }

    companion object {
        private const val LIMIT = 200
        private val SHOWN = listOf("image/", "text/html")

        internal val SCRIPT: String by lazy {
            BlockedBoxes::class.java.getResourceAsStream("/com/ardia/blocking/close-boxes.js")
                ?.bufferedReader(Charsets.UTF_8)?.use { it.readText() }?.trim().orEmpty()
        }
    }
}

package com.ardia.browser

import org.json.JSONArray

/**
 * Closes the empty box that a blocked ad leaves on a page. Filter lists hide the ads they know by name; this takes
 * care of the rest, by looking at what is left around a picture or frame that was not allowed to load.
 */
internal class BlockedBoxes {
    private val waiting = LinkedHashSet<String>()

    /** Only pictures and frames take up room. Called from WebView's network threads. */
    fun note(url: String, accept: String?) {
        if (accept == null || SHOWN.none { accept.contains(it, ignoreCase = true) }) return
        synchronized(waiting) { if (waiting.size < LIMIT) waiting += url }
    }

    fun clear() = synchronized(waiting) { waiting.clear() }

    /** The script that closes the boxes noted since last time, or null when there are none. */
    fun takeScript(): String? {
        val urls = synchronized(waiting) { waiting.toList().also { waiting.clear() } }
        return if (urls.isEmpty() || SCRIPT.isEmpty()) null else "($SCRIPT)(${JSONArray(urls)});"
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

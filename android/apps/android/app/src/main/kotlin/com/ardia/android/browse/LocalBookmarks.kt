package com.ardia.android.browse

import com.ardia.mobile.Bookmark
import com.ardia.mobile.BookmarkKind
import com.ardia.mobile.Bookmarks
import java.util.UUID
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock

/** Bookmarks kept on this phone. The original app only saved them through a synced computer, which Wren does not have. */
object LocalBookmarks {
    private val changing = Mutex()

    /** False when the page is already bookmarked. */
    suspend fun add(bookmarks: Bookmarks, url: String, title: String): Boolean = changing.withLock {
        val kept = all(bookmarks)
        if (kept.any { it.url == url }) return@withLock false
        val last = kept.filter { it.parentId == null }.maxOfOrNull { it.position } ?: 0.0
        val added = Bookmark(UUID.randomUUID().toString(), null, null, BookmarkKind.BOOKMARK, title.ifBlank { url }, url, last + 1.0, System.currentTimeMillis())
        bookmarks.replaceSpace(null, kept + added)
        true
    }

    suspend fun remove(bookmarks: Bookmarks, id: String): Unit = changing.withLock {
        val kept = all(bookmarks)
        if (kept.any { it.id == id }) bookmarks.replaceSpace(null, kept.filterNot { it.id == id })
    }

    /** Takes in what the person's other devices changed. [change] gets what is here now and gives what should be, or null to leave it. Returns what is here after that. */
    internal suspend fun exchange(bookmarks: Bookmarks, change: (List<Bookmark>) -> List<Bookmark>?): List<Bookmark> = changing.withLock {
        val kept = all(bookmarks)
        val wanted = change(kept) ?: return@withLock kept
        bookmarks.replaceSpace(null, wanted)
        all(bookmarks)
    }

    private suspend fun all(bookmarks: Bookmarks): List<Bookmark> {
        val found = ArrayList<Bookmark>()
        val folders = ArrayDeque<String?>(listOf(null))
        val seen = HashSet<String>()
        while (folders.isNotEmpty()) {
            for (item in bookmarks.children(null, folders.removeFirst())) {
                if (!seen.add(item.id)) continue
                found += item
                if (item.kind == BookmarkKind.FOLDER) folders += item.id
            }
        }
        return found
    }
}

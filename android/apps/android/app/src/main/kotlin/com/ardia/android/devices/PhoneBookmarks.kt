package com.ardia.android.devices

import com.ardia.mobile.Bookmark
import com.ardia.mobile.BookmarkKind

/**
 * Bookmarks between the phone and the shared list. The phone's top level is the bookmarks bar of a computer. What a computer
 * keeps under "Other bookmarks" is in a folder of that name here.
 */
internal object PhoneBookmarks {
    private const val OTHER_FOLDER = "wren-other"
    private const val MOBILE_FOLDER = "wren-mobile"

    fun toItems(bookmarks: List<Bookmark>): SyncItems = bookmarks.filterNot { it.id == OTHER_FOLDER || it.id == MOBILE_FOLDER }.associate { kept ->
        val parent = when (val folder = kept.parentId) {
            null -> SyncRules.BAR
            OTHER_FOLDER -> SyncRules.OTHER
            MOBILE_FOLDER -> SyncRules.MOBILE
            else -> folder
        }
        val fields = mapOf("parent" to parent, "title" to kept.title)
        val url = kept.url
        kept.id to SyncItem(order = kept.position, fields = if (kept.kind == BookmarkKind.BOOKMARK && url != null) fields + ("url" to url) else fields)
    }

    fun fromItems(items: SyncItems): List<Bookmark> {
        val placed = SyncRules.topDown(items)
        val found = placed.map { place ->
            val item = items.getValue(place.id)
            val url = item.fields["url"]
            val parent = when (place.parent) {
                SyncRules.BAR -> null
                SyncRules.OTHER -> OTHER_FOLDER
                SyncRules.MOBILE -> MOBILE_FOLDER
                else -> place.parent
            }
            Bookmark(place.id, parent, null, if (url == null) BookmarkKind.FOLDER else BookmarkKind.BOOKMARK, item.fields["title"].orEmpty(), url, item.order, item.time)
        }
        val last = found.filter { it.parentId == null }.maxOfOrNull { it.position } ?: 0.0
        fun folder(id: String, title: String, place: Int) = if (found.any { it.parentId == id }) {
            listOf(Bookmark(id, null, null, BookmarkKind.FOLDER, title, null, last + place, 0))
        } else {
            emptyList()
        }
        return folder(OTHER_FOLDER, "Other bookmarks", 1) + folder(MOBILE_FOLDER, "Mobile bookmarks", 2) + found
    }
}

package com.ardia.android.devices

import com.ardia.mobile.BookmarkKind
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class PhoneBookmarksTest {
    @Test
    fun theBarIsTheTopLevelAndTheRestHasItsOwnFolder() {
        fun item(parent: String, title: String, url: String? = null, order: Double = 1.0) =
            SyncItem(7, "desk", false, order, mapOf("parent" to parent, "title" to title) + (if (url == null) emptyMap() else mapOf("url" to url)))
        val items = mapOf("f" to item("bar", "Folder"), "a" to item("f", "A", "https://a/"), "b" to item("other", "B", "https://b/", 3.0))
        val bookmarks = PhoneBookmarks.fromItems(items).associateBy { it.id }
        assertNull(bookmarks.getValue("f").parentId)
        assertEquals(BookmarkKind.FOLDER, bookmarks.getValue("f").kind)
        assertEquals("f", bookmarks.getValue("a").parentId)
        val other = bookmarks.values.first { it.title == "Other bookmarks" }
        assertEquals(other.id, bookmarks.getValue("b").parentId)
        assertEquals(4, bookmarks.size)
        assertEquals(items.mapValues { it.value.copy(time = 0, device = "") }, PhoneBookmarks.toItems(bookmarks.values.toList()))
    }
}

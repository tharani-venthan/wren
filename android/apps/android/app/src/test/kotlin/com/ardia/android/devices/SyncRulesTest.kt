package com.ardia.android.devices

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

/** The same cases that Mac and Windows are checked with. */
class SyncRulesTest {
    private fun page(parent: String, title: String, url: String, order: Double = 1.0, time: Long = 1, device: String = "a") =
        SyncItem(time, device, false, order, mapOf("parent" to parent, "title" to title, "url" to url))

    private fun folder(parent: String, title: String, order: Double = 1.0, time: Long = 1) = SyncItem(time, "a", false, order, mapOf("parent" to parent, "title" to title))

    @Test
    fun theLastChangeWinsInAnyOrder() {
        val a = mapOf("x" to page("bar", "old", "u", time = 1), "y" to page("bar", "tie", "u", time = 5, device = "a"))
        val b = mapOf("x" to page("bar", "new", "u", time = 2), "y" to page("bar", "tie b", "u", time = 5, device = "b"))
        assertEquals(SyncRules.merge(a, b), SyncRules.merge(b, a))
        assertEquals("new", SyncRules.merge(a, b).getValue("x").fields["title"])
        assertEquals("tie b", SyncRules.merge(a, b).getValue("y").fields["title"])
    }

    @Test
    fun aDeletionStaysDeleted() {
        val state = mapOf("x" to page("bar", "t", "u", time = 10))
        val deleted = SyncRules.noteLocalChanges(state, emptyMap(), 20, "me")
        assertTrue(deleted.getValue("x").deleted)
        assertTrue(SyncRules.merge(deleted, state).getValue("x").deleted)
        assertEquals(1, SyncRules.forgetOldDeletions(deleted, 21).size)
        assertEquals(0, SyncRules.forgetOldDeletions(deleted, 21 + SyncRules.KEEP_DELETED_MS).size)
    }

    @Test
    fun aClockThatIsBehindStillCounts() {
        val state = mapOf("x" to page("bar", "t", "u", time = 1000))
        val changed = SyncRules.noteLocalChanges(state, mapOf("x" to page("bar", "mine", "u")), 5, "me")
        assertEquals(1001L, changed.getValue("x").time)
    }

    @Test
    fun aNewOrderDoesNotBringBackWhatWasRemoved() {
        val state = mapOf("x" to page("bar", "t", "u", time = 10))
        val removed = SyncRules.noteLocalChanges(state, emptyMap(), 20, "other")
        val moved = SyncRules.noteLocalChanges(state, mapOf("x" to state.getValue("x").copy(order = 5.0)), 30, "me")
        assertEquals(5.0, moved.getValue("x").order)
        assertEquals(11L, moved.getValue("x").time)
        assertTrue(SyncRules.merge(moved, removed).getValue("x").deleted)
        assertTrue(SyncRules.merge(removed, moved).getValue("x").deleted)
    }

    @Test
    fun joiningKeepsBothAndFindsTwins() {
        val theirs = mapOf("f1" to folder("bar", "Work"), "b1" to page("f1", "Site", "https://a/"))
        val mine = mapOf("f2" to folder("bar", "Work"), "b2" to page("f2", "Site", "https://a/"), "b3" to page("f2", "Mine", "https://b/"))
        val matched = SyncRules.matchExisting(mine, theirs)
        assertEquals(setOf("f1", "b1", "b3"), matched.keys)
        assertEquals("f1", matched.getValue("b3").fields["parent"])
        val joined = SyncRules.join(theirs, matched, 50, "me")
        assertEquals(3, joined.size)
        assertEquals("a", joined.getValue("b1").device)
        assertEquals("me", joined.getValue("b3").device)
    }

    @Test
    fun foldersComeBeforeWhatIsInThem() {
        val items = mapOf(
            "b" to page("f", "two", "u2", 2.0), "a" to page("f", "one", "u1", 1.0), "f" to folder("bar", "Folder", 5.0),
            "lost" to page("nowhere", "lost", "u3"), "loop1" to folder("loop2", "1"), "loop2" to folder("loop1", "2"),
        )
        val placed = SyncRules.topDown(items)
        assertEquals(items.keys, placed.map { it.id }.toSet())
        assertEquals(items.size, placed.size)
        val at = placed.associate { it.id to it.parent }
        assertEquals("other", at["lost"])
        assertEquals("other", at["loop1"])
        assertEquals("loop1", at["loop2"])
        val order = placed.map { it.id }
        assertTrue(order.indexOf("f") < order.indexOf("a") && order.indexOf("a") < order.indexOf("b"))
    }

    @Test
    fun whatThePhoneCannotHoldIsNotDeleted() {
        val state = mapOf("ok" to page("bar", " spaced ", "https://a/"), "odd" to page("bar", "Settings", "chrome://settings"), "gone" to page("bar", "gone", "https://c/"))
        val given = mapOf("ok" to page("bar", "spaced", "https://a/", time = 0, device = ""), "gone" to page("bar", "gone", "https://c/", time = 0, device = ""))
        val held = given - "gone"
        val noted = SyncRules.noteLocalChanges(state, SyncRules.asChanged(state, given, held), 99, "me")
        assertEquals(state["ok"], noted["ok"])
        assertEquals(state["odd"], noted["odd"])
        assertTrue(noted.getValue("gone").deleted)
        val renamed = held + ("ok" to given.getValue("ok").copy(fields = given.getValue("ok").fields + ("title" to "new")))
        val again = SyncRules.noteLocalChanges(state, SyncRules.asChanged(state, given, renamed), 99, "me").getValue("ok")
        assertEquals("new", again.fields["title"])
        assertEquals("me", again.device)
        assertFalse(again.deleted)
    }
}

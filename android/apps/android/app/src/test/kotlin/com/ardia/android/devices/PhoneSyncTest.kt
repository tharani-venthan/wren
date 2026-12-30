package com.ardia.android.devices

import java.util.Base64
import kotlin.coroutines.EmptyCoroutineContext
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.runBlocking
import org.json.JSONObject
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class PhoneSyncTest {
    private var clock = 1_767_052_800_000L

    private inner class FakeDropbox {
        val files = HashMap<String, Pair<ByteArray, Int>>()
        var revision = 0
        var broken: CloudResult? = null
        var brokenPart: String? = null
        var calls = 0
        var signedOut = 0

        fun connect(): Cloud = object : Cloud {
            private fun check(path: String = "") {
                calls++
                val part = brokenPart
                broken?.let { if (part == null || part in path) throw CloudProblem(it) }
            }

            override suspend fun list(): List<CloudFile> {
                check()
                return files.map { CloudFile(it.key, it.value.second.toString(), clock) }
            }

            override suspend fun download(path: String): ByteArray {
                check(path)
                return files[path]?.first ?: throw CloudProblem(CloudResult.NotFound)
            }

            override suspend fun upload(path: String, body: ByteArray, replace: Boolean) {
                check(path)
                if (!replace && path in files) throw CloudProblem(CloudResult.Exists)
                files[path] = body to ++revision
            }

            override suspend fun delete(path: String) {
                check(path)
                files.remove(path) ?: throw CloudProblem(CloudResult.NotFound)
            }

            override suspend fun signOut() {
                signedOut++
            }
        }
    }

    private inner class Phone(val dropbox: FakeDropbox, name: String, version: String = "1") : PhoneData, SyncStore {
        var bookmarks: SyncItems = emptyMap()
        var tabs = emptyList<SharedTab>()
        var secrets: String? = null
        var memory: String? = null
        var writes = 0
        val sync = PhoneSync(CoroutineScope(EmptyCoroutineContext), this, this, name, version, { dropbox.connect() }, EmptyCoroutineContext) { clock }
        val state get() = sync.state.value

        // As the real one: names are trimmed and only web pages are kept.
        override suspend fun exchangeBookmarks(change: (SyncItems) -> SyncItems?): SyncItems {
            change(bookmarks)?.let { wanted ->
                writes++
                bookmarks = SyncRules.topDown(wanted).mapNotNull { place ->
                    val item = wanted.getValue(place.id)
                    if (item.fields["url"]?.startsWith("http") == false) return@mapNotNull null
                    place.id to SyncItem(order = item.order, fields = item.fields + mapOf("parent" to place.parent, "title" to item.fields["title"].orEmpty().trim()))
                }.toMap()
            }
            return bookmarks
        }

        override fun openTabs() = tabs
        override fun loadSecrets() = secrets
        override fun saveSecrets(text: String?) = true.also { secrets = text }
        override fun loadMemory() = memory
        override fun saveMemory(text: String?) {
            memory = text
        }

        fun add(id: String, title: String, url: String? = "https://$id.example/", parent: String = "bar", order: Double = 1.0) {
            val fields = mapOf("parent" to parent, "title" to title)
            bookmarks = bookmarks + (id to SyncItem(order = order, fields = if (url == null) fields else fields + ("url" to url)))
        }

        fun titles() = bookmarks.values.map { it.fields["title"] }.toSet()

        suspend fun first(): String {
            sync.connected("token")
            assertEquals(SyncStage.NewWords, state.stage)
            val words = state.words.joinToString(" ")
            sync.wordsAreKept()
            assertEquals(SyncStage.On, state.stage)
            return words
        }

        suspend fun joins(words: String) {
            sync.connected("token")
            assertEquals(SyncStage.NeedsWords, state.stage)
            assertTrue(sync.useWords(words))
            assertEquals(SyncStage.On, state.stage)
        }

        suspend fun sync() {
            clock += 1000
            sync.syncNow()
        }

        fun again(version: String = "1") = Phone(dropbox, "again", version).also {
            it.bookmarks = bookmarks
            it.secrets = secrets
            it.memory = memory
        }
    }

    private fun twoPhones(run: suspend (Phone, Phone, FakeDropbox) -> Unit) = runBlocking {
        val dropbox = FakeDropbox()
        val one = Phone(dropbox, "Pixel")
        val two = Phone(dropbox, "Galaxy")
        one.add("a", "From one")
        two.add("b", "From two")
        val words = one.first()
        two.joins(words)
        one.sync()
        run(one, two, dropbox)
    }

    @Test
    fun twoPhonesEndUpTheSame() = twoPhones { one, two, dropbox ->
        assertEquals(setOf("From one", "From two"), one.titles())
        assertEquals(one.titles(), two.titles())
        assertEquals(setOf("Pixel", "Galaxy"), one.state.devices.map { it.name }.toSet())
        assertEquals("Pixel", one.state.devices.first { it.isThis }.name)
        assertTrue(dropbox.files.values.none { "From one" in String(it.first) || "example" in String(it.first) })
    }

    @Test
    fun changesAndDeletionsTravel() = twoPhones { one, two, _ ->
        one.add("a", "Renamed")
        two.bookmarks = two.bookmarks - "b"
        one.sync()
        two.sync()
        one.sync()
        assertEquals(setOf("Renamed"), one.titles())
        assertEquals(setOf("Renamed"), two.titles())
    }

    @Test
    fun nothingIsSentOrWrittenWhenNothingChanged() = twoPhones { one, two, dropbox ->
        two.sync()
        one.sync()
        two.sync()
        val before = Triple(dropbox.revision, one.writes, two.writes)
        val calls = dropbox.calls
        repeat(3) {
            one.sync()
            two.sync()
        }
        assertEquals(before, Triple(dropbox.revision, one.writes, two.writes))
        assertEquals(calls + 6, dropbox.calls)
    }

    @Test
    fun whatOnePhoneCannotShowIsKept() = twoPhones { one, two, dropbox ->
        val desk = dropbox.files.keys.first { it.startsWith("/v1/bookmarks/") }
        val key = SyncBox.keyOf(SyncBox.secretOf(one.sync.words().joinToString(" "))!!)
        fun desktop(items: SyncItems) {
            dropbox.files["/v1/bookmarks/desk.wren"] = SyncBox.seal(key, "bookmarks/desk", JSONObject().put("items", SyncBox.toJson(items)).put("v", 1).toString()) to ++dropbox.revision
        }
        desktop(mapOf("s" to SyncItem(clock, "desk", false, 9.0, mapOf("parent" to "bar", "title" to "Settings", "url" to "chrome://settings/")), "t" to SyncItem(clock, "desk", false, 8.0, mapOf("parent" to "other", "title" to " Spaces ", "url" to "https://t/"))))
        one.sync()
        two.sync()
        one.sync()
        assertEquals(setOf("From one", "From two", "Spaces"), one.titles())
        val shared = SyncBox.fromJson(JSONObject(SyncBox.open(key, desk.removePrefix("/v1/").removeSuffix(".wren"), dropbox.files.getValue(desk).first)!!).getJSONObject("items"))
        assertFalse(shared.getValue("s").deleted)
        assertEquals(" Spaces ", shared.getValue("t").fields["title"])
        assertEquals("desk", shared.getValue("t").device)
    }

    @Test
    fun wrongWordsAreRefused() = runBlocking {
        val dropbox = FakeDropbox()
        val one = Phone(dropbox, "Pixel")
        one.first()
        val two = Phone(dropbox, "Galaxy")
        two.sync.connected("token")
        assertFalse(two.sync.useWords("abandon ".repeat(11) + "about"))
        assertFalse(two.sync.useWords("hello"))
        assertEquals(SyncStage.NeedsWords, two.state.stage)
    }

    @Test
    fun carriesOnAfterARestart() = twoPhones { one, two, _ ->
        val later = one.again()
        later.sync.start()
        assertEquals(SyncStage.On, later.state.stage)
        assertEquals(2, later.state.devices.size)
        later.bookmarks = later.bookmarks - "a"
        later.sync()
        two.sync()
        assertEquals(setOf("From two"), two.titles())
        assertEquals(2, two.state.devices.size)
    }

    @Test
    fun problemsLoseNothing() = twoPhones { one, two, dropbox ->
        one.add("c", "Offline")
        dropbox.broken = CloudResult.Offline
        one.sync()
        assertTrue(one.state.problem!!.contains("reach Dropbox"))
        dropbox.broken = null
        two.bookmarks = two.bookmarks - "b"
        two.sync()
        // One of the files can't be read: nothing is applied.
        dropbox.broken = CloudResult.Busy
        dropbox.brokenPart = "bookmarks"
        one.sync()
        assertTrue("From two" in one.titles())
        dropbox.broken = null
        one.sync()
        two.sync()
        assertNull(one.state.problem)
        assertEquals(setOf("From one", "Offline"), one.titles())
        assertEquals(one.titles(), two.titles())
    }

    @Test
    fun aRemovedPhoneStopsAndKeepsItsBookmarks() = twoPhones { one, two, dropbox ->
        two.sync()
        one.sync.remove(one.state.devices.first { !it.isThis }.id)
        assertEquals(1, one.state.devices.size)
        // An update in between doesn't bring it back.
        val later = two.again(version = "2")
        later.sync.start()
        later.sync()
        assertEquals(SyncStage.Off, later.state.stage)
        assertTrue(later.state.problem!!.contains("removed"))
        assertNull(later.secrets)
        assertEquals(setOf("From one", "From two"), later.titles())
        one.sync()
        assertEquals(1, one.state.devices.size)
        assertEquals(1, dropbox.signedOut)
    }

    @Test
    fun stoppingLeavesTheOthersAlone() = twoPhones { one, two, _ ->
        two.sync.disconnect()
        assertEquals(SyncStage.Off, two.state.stage)
        one.sync()
        assertEquals(listOf("Pixel"), one.state.devices.map { it.name })
        assertEquals(setOf("From one", "From two"), one.titles())
        two.joins(one.sync.words().joinToString(" "))
        one.sync()
        assertEquals(2, one.state.devices.size)
        assertEquals(2, one.bookmarks.size)
    }

    @Test
    fun tabsPinsAndNamesAreShown() = twoPhones { one, two, dropbox ->
        two.tabs = listOf(SharedTab("News", "https://news.example/"), SharedTab("Odd", "javascript:alert(1)"))
        two.sync()
        val key = SyncBox.keyOf(SyncBox.secretOf(one.sync.words().joinToString(" "))!!)
        val pins = JSONObject().put("items", SyncBox.toJson(mapOf("p" to SyncItem(5, "desk", false, 1.0, mapOf("url" to "https://www.mail.example/"))))).put("v", 1)
        dropbox.files["/v1/pins/desk.wren"] = SyncBox.seal(key, "pins/desk", pins.toString()) to ++dropbox.revision
        one.sync()
        val other = one.state.devices.first { !it.isThis }
        assertEquals(listOf(SharedWindow("", listOf(SharedTab("News", "https://news.example/")))), other.windows)
        assertEquals(listOf(SharedTab("mail.example", "https://www.mail.example/")), one.state.pins)
        one.sync.rename(other.id, "  My Galaxy ")
        two.sync()
        assertEquals("My Galaxy", two.state.devices.first { it.isThis }.name)
    }

    @Test
    fun anEmptiedFolderIsFilledAgain() = twoPhones { one, two, dropbox ->
        dropbox.files.clear()
        one.sync()
        two.sync()
        one.sync()
        assertTrue("/v1/vault.json" in dropbox.files)
        assertEquals(setOf("From one", "From two"), one.titles())
        assertEquals(2, one.state.devices.size)
        val check = Base64.getDecoder().decode(JSONObject(String(dropbox.files.getValue("/v1/vault.json").first)).getString("check"))
        assertEquals("wren", SyncBox.open(SyncBox.keyOf(SyncBox.secretOf(two.sync.words().joinToString(" "))!!), "vault", check))
    }

    @Test
    fun aSignInThatEndedCanBeRenewed() = twoPhones { one, two, dropbox ->
        dropbox.broken = CloudResult.SignedOut
        one.sync()
        assertEquals(SyncStage.SignedOut, one.state.stage)
        dropbox.broken = null
        one.add("c", "While signed out")
        one.sync.connected("new token")
        assertEquals(SyncStage.On, one.state.stage)
        two.sync()
        assertTrue("While signed out" in two.titles())
        assertEquals(2, two.state.devices.size)
    }
}

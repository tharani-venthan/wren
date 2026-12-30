package com.ardia.android.devices

import java.util.Base64
import java.util.UUID
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Job
import kotlinx.coroutines.NonCancellable
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import kotlinx.coroutines.withContext
import org.json.JSONArray
import org.json.JSONObject

internal data class SharedTab(val title: String, val url: String)

/** The tabs of one window on a computer. [space] is the space's name, or empty. */
internal data class SharedWindow(val space: String, val tabs: List<SharedTab>)

internal data class SharedDevice(val id: String, val name: String, val type: String, val isThis: Boolean, val lastSync: Long, val windows: List<SharedWindow>)

internal enum class SyncStage { Off, Connecting, NeedsWords, NewWords, On, SignedOut }

internal data class PhoneSyncState(
    val stage: SyncStage = SyncStage.Off,
    val problem: String? = null,
    val busy: Boolean = false,
    val lastSync: Long = 0,
    /** Only while the person has to keep them. */
    val words: List<String> = emptyList(),
    val devices: List<SharedDevice> = emptyList(),
    /** Tabs that are pinned on the person's computers. */
    val pins: List<SharedTab> = emptyList(),
)

/** What the phone shares and takes in. */
internal interface PhoneData {
    /** [change] gets the bookmarks that are here now and gives what should be here, or null to leave them. Returns what the phone then holds. */
    suspend fun exchangeBookmarks(change: (SyncItems) -> SyncItems?): SyncItems
    fun openTabs(): List<SharedTab>
}

/** Where sync keeps its things on the phone. */
internal interface SyncStore {
    /** The sign-in and the recovery phrase, locked by the phone. */
    fun loadSecrets(): String?
    fun saveSecrets(text: String?): Boolean
    /** What was last synced. */
    fun loadMemory(): String?
    fun saveMemory(text: String?)
}

/**
 * Keeps this phone the same as the person's other devices, through locked files in their own Dropbox. It does nothing until
 * they connect Dropbox. Mac and Windows have the same in wren_sync_service.cc.
 */
internal class PhoneSync(
    private val scope: CoroutineScope,
    private val data: PhoneData,
    private val store: SyncStore,
    private val phoneName: String,
    private val version: String,
    private val connect: (token: String) -> Cloud,
    private val io: kotlin.coroutines.CoroutineContext,
    private val now: () -> Long = System::currentTimeMillis,
) {
    private val mutable = MutableStateFlow(PhoneSyncState())
    val state: StateFlow<PhoneSyncState> = mutable.asStateFlow()

    private val turn = Mutex()
    @Volatile private var soon: Job? = null
    private var token = ""
    private var secret: ByteArray? = null
    private var key: ByteArray? = null
    private var device = ""
    private var cloud: Cloud? = null
    private var vault: ByteArray = ByteArray(0)

    // What was last synced, by kind, and what the phone held after that.
    private var items = HashMap<String, SyncItems>()
    private var given: SyncItems = emptyMap()
    private var joined = false
    private var read = HashMap<String, String>()
    private var written = HashMap<String, String>()
    private var tabs = HashMap<String, List<SharedWindow>>()
    private var seen = HashMap<String, Long>()
    private var busyCount = 0
    private var lastTry = 0L

    /** Carries on where the app left off. */
    suspend fun start() = turn.withLock {
        val secrets = withContext(io) { store.loadSecrets() }?.let { runCatching { JSONObject(it) }.getOrNull() } ?: return@withLock
        val kept = runCatching { Base64.getDecoder().decode(secrets.optString("secret")) }.getOrNull()
        if (kept?.size != SyncBox.SECRET_BYTES || secrets.optString("token").isEmpty()) return@withLock
        token = secrets.optString("token")
        secret = kept
        key = SyncBox.keyOf(kept)
        device = secrets.optString("device").ifEmpty { newDevice() }
        cloud = connect(token)
        withContext(io) { store.loadMemory() }?.let(::remember)
        show(SyncStage.On)
    }

    /** The person said yes on Dropbox's page. */
    suspend fun connected(newToken: String) {
        turn.withLock { signedIn(newToken) }
        if (state.value.stage == SyncStage.On) syncNow()
    }

    private suspend fun signedIn(newToken: String) {
        val cloud = connect(newToken)
        token = newToken
        this.cloud = cloud
        if (secret != null && state.value.stage == SyncStage.SignedOut) {
            turnOn()
            return
        }
        show(SyncStage.Connecting)
        try {
            if (cloud.list().any { it.path == VAULT }) {
                needWords(cloud)
            } else {
                secret = SyncBox.newSecret()
                show(SyncStage.NewWords)
            }
        } catch (problem: CloudProblem) {
            forget()
            show(SyncStage.Off, problemOf(problem.result))
        }
    }

    fun signingIn() = mutable.update { it.copy(problem = null, busy = true) }

    fun signInEnded(problem: String?) = mutable.update { it.copy(problem = problem, busy = false) }

    private suspend fun needWords(cloud: Cloud) {
        val check = runCatching { JSONObject(cloud.download(VAULT).toString(Charsets.UTF_8)).getString("check") }.getOrElse { throw it as? CloudProblem ?: CloudProblem(CloudResult.Failed) }
        vault = runCatching { Base64.getDecoder().decode(check) }.getOrElse { throw CloudProblem(CloudResult.Failed) }
        secret = null
        show(SyncStage.NeedsWords)
    }

    /** Whether these are the words of the other devices. */
    suspend fun useWords(words: String): Boolean {
        val right = turn.withLock {
            if (state.value.stage != SyncStage.NeedsWords) return@withLock false
            val typed = SyncBox.secretOf(words) ?: return@withLock false
            if (SyncBox.open(SyncBox.keyOf(typed), VAULT_NAME, vault) != VAULT_TEXT) return@withLock false
            secret = typed
            turnOn()
            true
        }
        if (right) syncNow()
        return right
    }

    suspend fun wordsAreKept() {
        turn.withLock {
            val cloud = cloud
            val made = secret
            if (state.value.stage != SyncStage.NewWords || cloud == null || made == null) return@withLock
            show(SyncStage.Connecting)
            try {
                cloud.upload(VAULT, vaultFor(SyncBox.keyOf(made)), replace = false)
                turnOn()
            } catch (problem: CloudProblem) {
                if (problem.result == CloudResult.Exists) {
                    // Another device was first, at the same moment. Its words count.
                    try {
                        needWords(cloud)
                    } catch (again: CloudProblem) {
                        forget()
                        show(SyncStage.Off, problemOf(again.result))
                    }
                } else {
                    show(SyncStage.NewWords, problemOf(problem.result))
                }
            }
        }
        if (state.value.stage == SyncStage.On) syncNow()
    }

    /** The words again, to add another device. */
    fun words(): List<String> = secret?.takeIf { state.value.stage == SyncStage.On }?.let(SyncBox::wordsOf).orEmpty()

    private fun vaultFor(key: ByteArray): ByteArray =
        JSONObject().put("v", 1).put("check", Base64.getEncoder().encodeToString(SyncBox.seal(key, VAULT_NAME, VAULT_TEXT))).toString().toByteArray()

    private suspend fun turnOn() {
        val kept = secret ?: return
        key = SyncBox.keyOf(kept)
        if (device.isEmpty()) device = newDevice()
        val text = JSONObject().put("token", token).put("secret", Base64.getEncoder().encodeToString(kept)).put("device", device).toString()
        if (!withContext(io) { store.saveSecrets(text) }) {
            forget()
            show(SyncStage.Off, "This phone couldn’t keep the sign-in safely, so syncing stays off.")
            return
        }
        show(SyncStage.On)
    }

    // A device that joins again later is a new one.
    private fun newDevice() = UUID.randomUUID().toString()

    /** Something changed here. Several changes are sent together. */
    fun changed() {
        if (state.value.stage == SyncStage.On) syncIn(AFTER_CHANGE_MS)
    }

    fun syncIn(delayMillis: Long) {
        soon?.cancel()
        soon = scope.launch {
            delay(delayMillis)
            // From here on a newer change waits for its own turn.
            soon = null
            sync()
        }
    }

    suspend fun syncNow() {
        busyCount = 0
        sync()
    }

    suspend fun sync() = turn.withLock {
        val cloud = cloud
        val key = key
        if (state.value.stage != SyncStage.On || cloud == null || key == null) return@withLock
        // After "slow down", every try waits twice as long as the last.
        if (busyCount > 0 && now() - lastTry < 30_000L shl busyCount.coerceAtMost(7)) return@withLock
        lastTry = now()
        mutable.update { it.copy(busy = true) }
        var problem: CloudResult? = null
        var removed = false
        try {
            removed = !run(cloud, key)
            busyCount = 0
        } catch (failed: CloudProblem) {
            problem = failed.result
            busyCount = if (failed.result == CloudResult.Busy) busyCount + 1 else 0
        } catch (stopped: CancellationException) {
            mutable.update { it.copy(busy = false) }
            throw stopped
        } catch (error: Exception) {
            problem = CloudResult.Failed
        }
        if (removed) {
            leave(tellOthers = false)
            show(SyncStage.Off, "This phone was removed on another device, so it stopped syncing.")
            return@withLock
        }
        if (problem == null) mutable.update { it.copy(lastSync = now()) }
        // Changes that were noted aren't lost when sending them failed.
        val memory = memory()
        withContext(NonCancellable + io) { store.saveMemory(memory) }
        show(if (problem == CloudResult.SignedOut) SyncStage.SignedOut else SyncStage.On, problem?.let(::problemOf))
    }

    /** False when this phone was taken off the list on another device. */
    private suspend fun run(cloud: Cloud, key: ByteArray): Boolean {
        val files = cloud.list()
        val there = HashSet<String>()
        val newRevisions = HashMap<String, String>()
        val incoming = HashMap<String, MutableList<SyncItems>>()
        val newTabs = HashMap(tabs)
        for (file in files) {
            val name = file.path.removePrefix(FOLDER).removeSuffix(ENDING)
            val parts = name.split('/')
            if (!file.path.startsWith(FOLDER) || !file.path.endsWith(ENDING) || parts.size != 2) continue
            val (kind, owner) = parts
            there += name
            if (kind == DEVICES) seen[owner] = file.changed
            if (owner == device || (kind != TABS && kind !in readKinds) || read[name] == file.revision) continue
            val body = try {
                cloud.download(file.path)
            } catch (problem: CloudProblem) {
                if (problem.result == CloudResult.NotFound) continue
                // Nothing is applied from half of the files: a device that joins has to know everything first.
                throw problem
            }
            // A file that can't be read isn't tried again until it changes.
            newRevisions[name] = file.revision
            val content = withContext(io) { SyncBox.open(key, name, body)?.let { runCatching { JSONObject(it) }.getOrNull() } } ?: continue
            if (kind == TABS) newTabs[owner] = windowsOf(content.optJSONArray("windows")) else content.optJSONObject("items")?.let { incoming.getOrPut(kind) { ArrayList() } += SyncBox.fromJson(it) }
        }
        // What someone deleted in Dropbox is written again.
        written.keys.retainAll(there)
        read.keys.retainAll(there)
        newTabs.keys.retainAll { "$TABS/$it" in there }
        tabs = newTabs

        val at = now()
        fun others(kind: String, own: SyncItems) = incoming[kind].orEmpty().fold(own, SyncRules::merge)
        val devices = SyncRules.forgetOldDeletions(others(DEVICES, items[DEVICES].orEmpty()), at)
        items[PINS] = SyncRules.forgetOldDeletions(others(PINS, items[PINS].orEmpty()), at)
        // Looked at before this phone says anything about itself, which would undo the removal.
        if (devices[device]?.deleted == true) return false
        items[DEVICES] = named(devices, at)

        val before = items[BOOKMARKS].orEmpty()
        var after = before
        given = data.exchangeBookmarks { held ->
            val noted = if (joined) SyncRules.noteLocalChanges(before, SyncRules.asChanged(before, given, held), at, device) else before
            val merged = others(BOOKMARKS, noted)
            after = SyncRules.forgetOldDeletions(if (joined) merged else SyncRules.join(merged, SyncRules.matchExisting(held, merged), at, device), at)
            // The phone has its own changes already.
            if (joined && merged == noted) null else after
        }
        items[BOOKMARKS] = after
        joined = true
        read.putAll(newRevisions)

        send(cloud, key, files, at)
        return true
    }

    private fun named(known: SyncItems, at: Long): SyncItems {
        val self = known[device]
        val fields = mapOf("name" to (self?.fields?.get("name") ?: phoneName), "type" to "android", "version" to version)
        if (self != null && self.fields == fields) return known
        return known + (device to SyncItem(maxOf(at, (self?.time ?: 0) + 1), device, fields = fields))
    }

    private suspend fun send(cloud: Cloud, key: ByteArray, files: List<CloudFile>, at: Long) {
        if (files.none { it.path == VAULT }) {
            // The folder was emptied. This phone still has everything.
            try {
                cloud.upload(VAULT, vaultFor(key), replace = false)
            } catch (problem: CloudProblem) {
                if (problem.result != CloudResult.Exists) throw problem
            }
        }
        // The files of devices that were removed.
        for ((id, item) in items[DEVICES].orEmpty()) {
            if (!item.deleted) continue
            tabs.remove(id)
            for (file in files) {
                if (!file.path.endsWith("/$id$ENDING")) continue
                try {
                    cloud.delete(file.path)
                } catch (problem: CloudProblem) {
                    if (problem.result != CloudResult.NotFound) throw problem
                }
                read.remove(file.path.removePrefix(FOLDER).removeSuffix(ENDING))
            }
        }
        for (kind in listOf(BOOKMARKS, DEVICES)) {
            val text = withContext(io) { JSONObject().put("v", 1).put("items", SyncBox.toJson(items[kind].orEmpty())).toString() }
            // Now and then anyway: its date is how the others know when this phone last synced.
            val due = kind == DEVICES && at - (seen[device] ?: 0) >= STILL_HERE_MS
            upload(cloud, key, kind, text, due)
        }
        upload(cloud, key, TABS, JSONObject().put("v", 1).put("windows", ownTabs()).toString(), false)
    }

    private suspend fun upload(cloud: Cloud, key: ByteArray, kind: String, text: String, due: Boolean) {
        val name = "$kind/$device"
        val print = fingerprint(text)
        if (written[name] == print && !due) return
        cloud.upload(FOLDER + name + ENDING, withContext(io) { SyncBox.seal(key, name, text) }, replace = true)
        written[name] = print
        if (kind == DEVICES) seen[device] = now()
    }

    private fun fingerprint(text: String): String = Base64.getEncoder().encodeToString(java.security.MessageDigest.getInstance("SHA-256").digest(text.toByteArray()))

    private fun ownTabs(): JSONArray {
        val open = data.openTabs().take(MOST_TABS)
        if (open.isEmpty()) return JSONArray()
        val list = JSONArray()
        open.forEach { list.put(JSONObject().put("t", it.title).put("u", it.url)) }
        return JSONArray().put(JSONObject().put("space", "").put("tabs", list))
    }

    private fun windowsOf(list: JSONArray?): List<SharedWindow> = (0 until (list?.length() ?: 0)).mapNotNull { index ->
        val window = list?.optJSONObject(index) ?: return@mapNotNull null
        val open = window.optJSONArray("tabs") ?: JSONArray()
        val shared = (0 until open.length()).mapNotNull { at ->
            val tab = open.optJSONObject(at)
            // Another device wrote these, so only ordinary pages are shown.
            tab?.optString("u")?.takeIf(::isPage)?.let { SharedTab(tab.optString("t").ifBlank { it }, it) }
        }
        SharedWindow(window.optString("space"), shared).takeIf { shared.isNotEmpty() }
    }

    private fun isPage(url: String) = url.startsWith("https://") || url.startsWith("http://")

    suspend fun rename(id: String, name: String) {
        val clean = name.trim().take(60)
        if (clean.isEmpty() || !changeDevice(id) { it.copy(fields = it.fields + ("name" to clean)) }) return
        syncNow()
    }

    /** Takes a device off the list. It stops syncing the next time it's online. */
    suspend fun remove(id: String) {
        if (id == device || !changeDevice(id) { SyncItem(deleted = true) }) return
        syncNow()
    }

    private suspend fun changeDevice(id: String, change: (SyncItem) -> SyncItem): Boolean = turn.withLock {
        val devices = items[DEVICES].orEmpty()
        val item = devices[id]
        if (state.value.stage != SyncStage.On || item == null || item.deleted) return@withLock false
        items[DEVICES] = devices + (id to change(item).copy(time = maxOf(now(), item.time + 1), device = device))
        show(SyncStage.On)
        true
    }

    /** Stops syncing on this phone. Everything stays where it is. */
    suspend fun disconnect() = turn.withLock {
        leave(tellOthers = state.value.stage == SyncStage.On)
        show(SyncStage.Off)
    }

    private suspend fun leave(tellOthers: Boolean) {
        soon?.cancel()
        val cloud = cloud
        val key = key
        if (tellOthers && cloud != null && key != null) {
            val devices = items[DEVICES].orEmpty()
            val gone = SyncItem(maxOf(now(), (devices[device]?.time ?: 0) + 1), device, deleted = true)
            val name = "$DEVICES/$device"
            val text = JSONObject().put("v", 1).put("items", SyncBox.toJson(devices + (device to gone))).toString()
            // The others have all of this phone's data already. If this can't be sent, the phone just stays on their lists.
            runCatching { cloud.upload(FOLDER + name + ENDING, SyncBox.seal(key, name, text), replace = true) }
            for (file in written.keys) if (file != name) runCatching { cloud.delete(FOLDER + file + ENDING) }
        }
        if (cloud != null) runCatching { cloud.signOut() }
        forget()
    }

    private suspend fun forget() {
        token = ""
        secret = null
        key = null
        device = ""
        cloud = null
        vault = ByteArray(0)
        items = HashMap()
        given = emptyMap()
        joined = false
        read = HashMap()
        written = HashMap()
        tabs = HashMap()
        seen = HashMap()
        busyCount = 0
        mutable.update { it.copy(lastSync = 0) }
        withContext(NonCancellable + io) {
            store.saveSecrets(null)
            store.saveMemory(null)
        }
    }

    private fun show(stage: SyncStage, problem: String? = null) = mutable.update { shown ->
        val devices = if (stage != SyncStage.On && stage != SyncStage.SignedOut) emptyList() else items[DEVICES].orEmpty().filterNot { it.value.deleted }.map { (id, item) ->
            val synced = if (id == device) shown.lastSync else seen[id] ?: 0
            SharedDevice(id, item.fields["name"].orEmpty(), item.fields["type"].orEmpty(), id == device, synced, tabs[id].orEmpty())
        }.sortedWith(compareByDescending<SharedDevice> { it.isThis }.thenBy { it.name.lowercase() }.thenBy { it.id })
        val pins = if (stage != SyncStage.On) emptyList() else items[PINS].orEmpty().entries.filterNot { it.value.deleted }.sortedWith(compareBy({ it.value.order }, { it.key }))
            .mapNotNull { (_, item) -> item.fields["url"]?.takeIf(::isPage)?.let { SharedTab(it.substringAfter("://").removePrefix("www.").trimEnd('/'), it) } }
        shown.copy(
            stage = stage, problem = problem, busy = stage == SyncStage.Connecting, devices = devices, pins = pins,
            words = if (stage == SyncStage.NewWords) secret?.let(SyncBox::wordsOf).orEmpty() else emptyList(),
        )
    }

    private fun problemOf(result: CloudResult): String? = when (result) {
        CloudResult.Done, CloudResult.SignedOut -> null
        CloudResult.Offline -> "Wren can’t reach Dropbox. It tries again by itself."
        CloudResult.Full -> "Your Dropbox is full. Make some room and Wren carries on."
        CloudResult.Busy -> "Dropbox asked Wren to slow down. It tries again by itself."
        else -> "Dropbox had a problem. Wren tries again by itself."
    }

    private fun memory(): String {
        val kinds = JSONObject()
        for ((kind, held) in items) kinds.put(kind, SyncBox.toJson(held))
        val open = JSONObject()
        for ((id, windows) in tabs) {
            val list = JSONArray()
            for (window in windows) {
                val pages = JSONArray()
                window.tabs.forEach { pages.put(JSONObject().put("t", it.title).put("u", it.url)) }
                list.put(JSONObject().put("space", window.space).put("tabs", pages))
            }
            open.put(id, list)
        }
        return JSONObject().put("state", kinds).put("given", SyncBox.toJson(given)).put("joined", joined).put("read", textOf(read))
            .put("written", textOf(written)).put("seen", textOf(seen)).put("tabs", open).put("last", state.value.lastSync).toString()
    }

    private fun textOf(map: Map<String, Any>) = JSONObject().also { for ((name, value) in map) it.put(name, value) }

    private fun remember(text: String) {
        val memory = runCatching { JSONObject(text) }.getOrNull() ?: return
        memory.optJSONObject("state")?.let { kinds -> for (kind in kinds.keys()) kinds.optJSONObject(kind)?.let { items[kind] = SyncBox.fromJson(it) } }
        memory.optJSONObject("given")?.let { given = SyncBox.fromJson(it) }
        joined = memory.optBoolean("joined")
        memory.optJSONObject("read")?.let { for (name in it.keys()) read[name] = it.optString(name) }
        memory.optJSONObject("written")?.let { for (name in it.keys()) written[name] = it.optString(name) }
        memory.optJSONObject("seen")?.let { for (name in it.keys()) seen[name] = it.optLong(name) }
        memory.optJSONObject("tabs")?.let { for (name in it.keys()) tabs[name] = windowsOf(it.optJSONArray(name)) }
        mutable.update { it.copy(lastSync = memory.optLong("last")) }
    }

    private companion object {
        const val BOOKMARKS = "bookmarks"
        const val DEVICES = "devices"
        const val PINS = "pins"
        const val TABS = "tabs"
        val readKinds = setOf(BOOKMARKS, DEVICES, PINS)
        const val FOLDER = "/v1/"
        const val ENDING = ".wren"
        const val VAULT = "/v1/vault.json"
        const val VAULT_NAME = "vault"
        const val VAULT_TEXT = "wren"
        const val AFTER_CHANGE_MS = 6_000L
        const val STILL_HERE_MS = 6L * 60 * 60 * 1000
        const val MOST_TABS = 300
    }
}

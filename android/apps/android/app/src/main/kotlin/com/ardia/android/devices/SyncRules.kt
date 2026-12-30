package com.ardia.android.devices

import java.util.TreeMap

/**
 * The rules of Wren's sync, without anything about files, networks or the app. Mac and Windows have the same rules in
 * wren_sync_core.cc; keep the two in step.
 *
 * Every device keeps a list of items for each kind of data and puts its own copy in the shared folder. A device reads the
 * others' lists and keeps, for every item, the version that was changed last.
 */
internal data class SyncItem(
    /** When it was last changed, in milliseconds since 1970, and on which device. */
    val time: Long = 0,
    val device: String = "",
    /** A deleted item is remembered for a while, so a device that was off doesn't bring it back. */
    val deleted: Boolean = false,
    /** Its place among its siblings. */
    val order: Double = 0.0,
    val fields: Map<String, String> = emptyMap(),
)

internal typealias SyncItems = Map<String, SyncItem>

internal class Placed(val id: String, val parent: String)

internal object SyncRules {
    const val BAR = "bar"
    const val OTHER = "other"
    const val MOBILE = "mobile"
    const val KEEP_DELETED_MS = 180L * 24 * 60 * 60 * 1000

    fun isRoot(id: String): Boolean = id == BAR || id == OTHER || id == MOBILE

    /** Two changes at the same moment are settled by the device's id, so every device picks the same one. */
    fun isNewer(a: SyncItem, b: SyncItem): Boolean = if (a.time != b.time) a.time > b.time else a.device > b.device

    fun merge(into: SyncItems, from: SyncItems): SyncItems {
        val merged = HashMap(into)
        for ((id, item) in from) {
            val held = merged[id]
            if (held == null || isNewer(item, held)) merged[id] = item
        }
        return merged
    }

    /**
     * Compares what the phone holds with what was last synced, and records the differences as changes made here. An item
     * that only got another place counts as barely changed, so that a new order never undoes a new name or a removal from
     * another device.
     */
    fun noteLocalChanges(state: SyncItems, local: SyncItems, now: Long, device: String): SyncItems {
        val noted = HashMap(state)
        for ((id, held) in local) {
            val item = noted[id]
            if (item != null && !item.deleted && item.order == held.order && item.fields == held.fields) continue
            val onlyMoved = item != null && !item.deleted && item.fields == held.fields
            val time = if (item != null && onlyMoved) item.time + 1 else maxOf(now, (item?.time ?: 0) + 1)
            noted[id] = SyncItem(time, device, false, held.order, held.fields)
        }
        for ((id, item) in state) {
            if (item.deleted || id in local) continue
            noted[id] = SyncItem(maxOf(now, item.time + 1), device, deleted = true)
        }
        return noted
    }

    /** The first time there is nothing to compare with: the others win, and what only this phone has is added. */
    fun join(state: SyncItems, local: SyncItems, now: Long, device: String): SyncItems {
        val joined = HashMap(state)
        for ((id, held) in local) if (id !in joined) joined[id] = held.copy(time = now, device = device, deleted = false)
        return joined
    }

    fun forgetOldDeletions(state: SyncItems, now: Long): SyncItems = state.filterNot { it.value.deleted && it.value.time < now - KEEP_DELETED_MS }

    /** The bookmarks that exist, parents before children and siblings in order. One whose folder is gone, or that would be inside itself, goes to "other". */
    fun topDown(items: SyncItems): List<Placed> {
        val children = HashMap<String, MutableList<String>>()
        for ((id, item) in items) {
            if (item.deleted) continue
            val parent = item.fields["parent"].orEmpty()
            val folder = items[parent]
            val isFolder = folder != null && !folder.deleted && "url" !in folder.fields
            children.getOrPut(if (isRoot(parent) || isFolder) parent else OTHER) { ArrayList() } += id
        }
        for (inside in children.values) inside.sortWith(compareBy<String> { items.getValue(it).order }.thenBy { it })
        val placed = ArrayList<Placed>()
        val done = HashSet<String>()
        fun place(root: String) {
            val open = ArrayDeque(listOf(root))
            while (open.isNotEmpty()) {
                val folder = open.removeLast()
                for (child in children[folder].orEmpty()) {
                    if (done.add(child)) {
                        placed += Placed(child, folder)
                        open += child
                    }
                }
            }
        }
        place(BAR)
        place(OTHER)
        place(MOBILE)
        // Whatever is left is a folder inside itself. Two devices can make one by each moving a folder into the other.
        for ((id, item) in TreeMap(items)) {
            if (!item.deleted && done.add(id)) {
                placed += Placed(id, OTHER)
                place(id)
            }
        }
        return placed
    }

    /** Gives bookmarks that the others have too, with the same address, name and folder, the id that the others use. */
    fun matchExisting(local: SyncItems, existing: SyncItems): SyncItems {
        val byPath = HashMap<String, String>()
        for ((id, item) in TreeMap(existing)) {
            if (item.deleted || id in local) continue
            val path = pathOf(existing, id)
            if (path.isNotEmpty() && path !in byPath) byPath[path] = id
        }
        val renamed = HashMap<String, String>()
        for (id in TreeMap(local).keys) {
            if (id in existing) continue
            byPath.remove(pathOf(local, id))?.let { renamed[id] = it }
        }
        return local.entries.associate { (id, item) ->
            val parent = item.fields["parent"]?.let { renamed[it] }
            (renamed[id] ?: id) to if (parent == null) item else item.copy(fields = item.fields + ("parent" to parent))
        }
    }

    private fun pathOf(items: SyncItems, id: String): String {
        var path = ""
        val seen = HashSet<String>()
        var at = id
        while (true) {
            val item = items[at]
            if (item == null || item.deleted) return at + path
            if (!seen.add(at)) return ""
            path = "\u0000" + item.fields["title"].orEmpty() + "\u0001" + item.fields["url"].orEmpty() + path
            at = item.fields["parent"].orEmpty()
            if (at.isEmpty()) return path
        }
    }

    /**
     * What the phone holds, seen through what it was given. The phone can shorten a name or leave out an address it can't
     * open; neither is a change that someone made, so neither is sent to the others.
     */
    fun asChanged(state: SyncItems, given: SyncItems, held: SyncItems): SyncItems {
        val local = HashMap<String, SyncItem>()
        for ((id, item) in held) {
            val synced = state[id]
            local[id] = if (synced != null && !synced.deleted && given[id] == item) synced else item
        }
        for ((id, item) in state) if (!item.deleted && id !in given && id !in held) local[id] = item
        return local
    }
}

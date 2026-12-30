package com.ardia.android.ui

import android.content.ClipData
import android.content.ClipboardManager
import android.content.Context
import android.text.format.DateUtils
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.FilledTonalButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableLongStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.input.KeyboardCapitalization
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import com.ardia.android.ArdiaRustApp
import com.ardia.android.browse.Browser
import com.ardia.android.devices.Devices
import com.ardia.android.devices.PhoneSyncState
import com.ardia.android.devices.SharedDevice
import com.ardia.android.devices.SyncBox
import com.ardia.android.devices.SyncStage
import com.ardia.android.reading.findActivity
import com.ardia.android.sync.CodeScanner
import com.ardia.android.sync.offersSyncCodeScan
import com.ardia.android.theme.MaterialType
import com.ardia.design.ArdiaSymbols
import com.ardia.design.Corners
import com.ardia.mobile.TabOrigin
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch

/** "Sync & Devices": connects Dropbox, shows the 12 words, and lists the person's devices with what is open on them. */
@Composable
internal fun DevicesPane(browser: Browser) {
    val context = LocalContext.current
    val devices = (context.applicationContext as ArdiaRustApp).devices.collectAsState().value ?: return
    val state by devices.sync.state.collectAsState()
    // Whoever opens this page wants to see the latest.
    LaunchedEffect(devices) { devices.scope.launch { devices.sync.sync() } }
    when (state.stage) {
        SyncStage.Off, SyncStage.SignedOut -> ConnectPart(devices, state, browser)
        SyncStage.Connecting -> SettingsGroup { item { SettingsButtonRow("Connecting…", busy = true) {} } }
        SyncStage.NewWords -> NewWordsPart(devices, state)
        SyncStage.NeedsWords -> TypeWordsPart(devices)
        SyncStage.On -> DevicesPart(devices, state, browser)
    }
}

@Composable
private fun ConnectPart(devices: Devices, state: PhoneSyncState, browser: Browser) {
    val context = LocalContext.current
    val connect: () -> Unit = {
        context.findActivity()?.let { activity ->
            devices.connect(activity) { page ->
                val tab = browser.openTab(page, TabOrigin.LINK, false)
                browser.closeSettings()
                val closed = devices.scope.launch { while (tab != null && browser.tab(tab) != null) delay(500) }
                Devices.PageInWren(closed) {
                    closed.cancel()
                    tab?.let { browser.closeTab(it) }
                    SettingsNav.request(SettingsPane.Devices)
                    browser.openSettings()
                }
            }
        }
    }
    val again = state.stage == SyncStage.SignedOut
    SettingsHero(
        title = if (again) "Sign In Again" else "The Same on Every Device",
        subtitle = if (again) "Dropbox needs you to sign in again. Nothing is lost." else "It uses your own Dropbox; a free one is enough. Everything is locked before it leaves this phone, so Dropbox can’t read it.",
        leading = { SettingsHeroTile(ArdiaSymbols.macbookAndIphone, SettingsBadgeTints.teal) },
        action = {
            Button(enabled = !state.busy, onClick = connect, shape = Corners.pill) {
                Text(if (state.busy) "Waiting for Dropbox…" else "Connect Dropbox")
            }
        },
    )
    Problem(state.problem)
    if (again) {
        StopPart(devices)
    } else {
        SettingsGroup {
            item { SettingsNavRow("Bookmarks", detail = "Add one here, find it on your computer", leading = { SettingsIconBadge(ArdiaSymbols.docText, SettingsBadgeTints.peach) }) }
            item { SettingsNavRow("Pinned tabs", detail = "The ones on your computers, one tap away", leading = { SettingsIconBadge(ArdiaSymbols.pinFill, SettingsBadgeTints.amber) }) }
            item { SettingsNavRow("Open tabs", detail = "Carry on with what you left open", leading = { SettingsIconBadge(ArdiaSymbols.squareFillOnSquareFill, SettingsBadgeTints.sky) }) }
        }
    }
}

@Composable
private fun NewWordsPart(devices: Devices, state: PhoneSyncState) {
    val context = LocalContext.current
    var copied by remember { mutableStateOf(false) }
    Column(Modifier.fillMaxWidth().settingsMargins().padding(top = 12.dp), verticalArrangement = Arrangement.spacedBy(16.dp)) {
        Text("Keep These 12 Words", style = MaterialType.headlineSmall, color = MaterialTheme.colorScheme.onSurface)
        Text("They open your synced data on your next device. If you lose them and all your devices, nobody can get the data back, not even Wren.", style = MaterialType.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
        Words(state.words)
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalAlignment = Alignment.CenterVertically) {
            Button(onClick = { devices.scope.launch { devices.sync.wordsAreKept() } }, shape = Corners.pill) { Text("I’ve Saved Them") }
            TextButton(onClick = {
                val clip = ClipData.newPlainText("Wren", state.words.joinToString(" "))
                // Kept out of the clipboard preview.
                clip.description.extras = android.os.PersistableBundle().apply { putBoolean("android.content.extra.IS_SENSITIVE", true) }
                (context.getSystemService(Context.CLIPBOARD_SERVICE) as ClipboardManager).setPrimaryClip(clip)
                copied = true
            }) { Text(if (copied) "Copied" else "Copy") }
            TextButton(onClick = devices::cancel) { Text("Cancel") }
        }
        state.problem?.let { Text(it, style = MaterialType.bodyMedium, color = MaterialTheme.colorScheme.error) }
    }
}

@Composable
private fun TypeWordsPart(devices: Devices) {
    val context = LocalContext.current
    val scope = rememberCoroutineScope()
    var typed by remember { mutableStateOf("") }
    var wrong by remember { mutableStateOf(false) }
    var scanning by remember { mutableStateOf(false) }
    fun use(words: String) {
        scope.launch { wrong = !devices.sync.useWords(words) }
    }
    Column(Modifier.fillMaxWidth().settingsMargins().padding(top = 12.dp), verticalArrangement = Arrangement.spacedBy(16.dp)) {
        Text("Your 12 Words", style = MaterialType.headlineSmall, color = MaterialTheme.colorScheme.onSurface)
        Text("They’re on your other device: Settings, Sync & Devices, Add a device.", style = MaterialType.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
        if (offersSyncCodeScan(context)) FilledTonalButton(onClick = { scanning = true }, shape = Corners.pill) { Text("Scan the Code Instead") }
        OutlinedTextField(
            value = typed,
            onValueChange = {
                typed = it.take(1024)
                wrong = false
            },
            modifier = Modifier.fillMaxWidth(),
            minLines = 3,
            label = { Text("12 words, with spaces between them") },
            isError = wrong,
            supportingText = if (wrong) ({ Text("These aren’t the words of your other device. Check the spelling.") }) else null,
            keyboardOptions = KeyboardOptions(capitalization = KeyboardCapitalization.None, autoCorrectEnabled = false, keyboardType = KeyboardType.Password),
        )
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            Button(enabled = typed.isNotBlank(), onClick = { use(typed) }, shape = Corners.pill) { Text("Continue") }
            TextButton(onClick = devices::cancel) { Text("Cancel") }
        }
    }
    if (scanning) {
        CodeScanner(
            words = 12,
            hint = "On your computer, open Settings, Sync & devices, and press Show my words.",
            rejectedText = "That isn’t a Wren code. Look for the one next to your 12 words.",
            isValid = { SyncBox.wordsInCode(it) != null },
            use = { payload -> SyncBox.wordsInCode(payload)?.let(::use) != null },
            onDone = { scanning = false },
        )
    }
}

@Composable
private fun DevicesPart(devices: Devices, state: PhoneSyncState, browser: Browser) {
    var now by remember { mutableLongStateOf(System.currentTimeMillis()) }
    LaunchedEffect(state) {
        while (true) {
            now = System.currentTimeMillis()
            delay(30_000)
        }
    }
    var open by remember { mutableStateOf<String?>(null) }
    var naming by remember { mutableStateOf<SharedDevice?>(null) }
    var removing by remember { mutableStateOf<SharedDevice?>(null) }
    var words by remember { mutableStateOf(emptyList<String>()) }
    fun show(url: String) {
        browser.openTab(url, TabOrigin.LINK, false)
        browser.closeSettings()
    }
    SettingsHero(
        title = "Sync & Devices",
        subtitle = if (state.lastSync == 0L) "Not synced yet" else "Up to date · ${ago(state.lastSync, now)}",
        leading = { SettingsHeroTile(ArdiaSymbols.macbookAndIphone, SettingsBadgeTints.teal) },
        action = {
            FilledTonalButton(enabled = !state.busy, onClick = { devices.scope.launch { devices.sync.syncNow() } }, shape = Corners.pill) { Text(if (state.busy) "Syncing…" else "Sync Now") }
        },
    )
    Problem(state.problem)
    SettingsGroup(header = "Your Devices") {
        for (device in state.devices) {
            val tabs = device.windows.sumOf { it.tabs.size }
            item {
                val synced = if (device.lastSync == 0L) null else "synced ${ago(device.lastSync, now)}"
                val detail = listOfNotNull(if (device.isThis) "This phone" else synced, if (tabs > 0 && !device.isThis) "$tabs open tab${if (tabs == 1) "" else "s"}" else null).joinToString(" · ")
                val icon = when (device.type) {
                    "android" -> ArdiaSymbols.iphone
                    "mac" -> ArdiaSymbols.macbook
                    else -> ArdiaSymbols.laptopcomputer
                }
                SettingsNavRow(device.name, detail = detail, leading = { SettingsIconBadge(icon, SettingsBadgeTints.teal) }) {
                    if (device.isThis) naming = device else open = device.id.takeIf { open != it }
                }
            }
            if (open == device.id && !device.isThis) {
                for (window in device.windows) for (tab in window.tabs) {
                    item { SettingsNavRow(tab.title, detail = window.space.ifEmpty { null }, opensOutside = true) { show(tab.url) } }
                }
                item { SettingsButtonRow("Rename") { naming = device } }
                item { SettingsButtonRow("Remove", destructive = true) { removing = device } }
            }
        }
    }
    if (state.pins.isNotEmpty()) {
        SettingsGroup(header = "Pinned on Your Computers") {
            for (pin in state.pins) item { SettingsNavRow(pin.title, leading = { SettingsIconBadge(ArdiaSymbols.pinFill, SettingsBadgeTints.amber) }, opensOutside = true) { show(pin.url) } }
        }
    }
    SettingsGroup(header = "Add a Device", footer = "On the other device, open Settings, Sync & Devices, and connect the same Dropbox. Then type these words. Show them to nobody else.") {
        item { SettingsButtonRow(if (words.isEmpty()) "Show My Words" else "Hide My Words") { words = if (words.isEmpty()) devices.sync.words() else emptyList() } }
        if (words.isNotEmpty()) custom { Column(Modifier.padding(16.dp)) { Words(words) } }
    }
    StopPart(devices)

    naming?.let { device ->
        var name by remember(device.id) { mutableStateOf(device.name) }
        AlertDialog(
            onDismissRequest = { naming = null },
            title = { Text("Name") },
            text = { OutlinedTextField(name, { name = it.take(60) }, singleLine = true) },
            confirmButton = {
                TextButton(enabled = name.isNotBlank(), onClick = {
                    devices.scope.launch { devices.sync.rename(device.id, name) }
                    naming = null
                }) { Text("Save") }
            },
            dismissButton = { TextButton(onClick = { naming = null }) { Text("Cancel") } },
        )
    }
    removing?.let { device ->
        AlertDialog(
            onDismissRequest = { removing = null },
            title = { Text("Remove ${device.name}?") },
            text = { Text("It stops syncing the next time it’s online. What it has already stays on it.") },
            confirmButton = {
                TextButton(onClick = {
                    devices.scope.launch { devices.sync.remove(device.id) }
                    removing = null
                    open = null
                }) { Text("Remove") }
            },
            dismissButton = { TextButton(onClick = { removing = null }) { Text("Cancel") } },
        )
    }
}

@Composable
private fun StopPart(devices: Devices) {
    var asking by remember { mutableStateOf(false) }
    SettingsGroup { item { SettingsButtonRow("Stop Syncing on This Phone", destructive = true) { asking = true } } }
    if (asking) {
        AlertDialog(
            onDismissRequest = { asking = false },
            title = { Text("Stop syncing?") },
            text = { Text("Everything stays on this phone and on your other devices.") },
            confirmButton = {
                TextButton(onClick = {
                    asking = false
                    devices.scope.launch { devices.sync.disconnect() }
                }) { Text("Stop") }
            },
            dismissButton = { TextButton(onClick = { asking = false }) { Text("Cancel") } },
        )
    }
}

@Composable
private fun Problem(text: String?) {
    if (text != null) Text(text, Modifier.fillMaxWidth().padding(horizontal = 24.dp), style = MaterialType.bodyMedium, color = MaterialTheme.colorScheme.error, textAlign = TextAlign.Center)
}

@Composable
private fun Words(words: List<String>) {
    val scheme = MaterialTheme.colorScheme
    Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
        words.chunked(2).forEachIndexed { row, pair ->
            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                pair.forEachIndexed { column, word ->
                    Row(Modifier.weight(1f).clip(Corners.field).background(scheme.surfaceContainerHigh).padding(horizontal = 12.dp, vertical = 10.dp)) {
                        Text("${row * 2 + column + 1}", Modifier.width(24.dp), style = MaterialType.bodyMedium, color = scheme.onSurfaceVariant)
                        Text(word, style = MaterialType.titleSmall, color = scheme.onSurface)
                    }
                }
            }
        }
    }
}

private fun ago(at: Long, now: Long): String = if (now - at < DateUtils.MINUTE_IN_MILLIS) "just now" else DateUtils.getRelativeTimeSpanString(at, now, DateUtils.MINUTE_IN_MILLIS).toString()

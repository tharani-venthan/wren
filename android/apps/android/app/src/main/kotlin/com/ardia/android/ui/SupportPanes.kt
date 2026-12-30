package com.ardia.android.ui

import android.content.Context
import android.net.Uri
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.PickVisualMediaRequest
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material3.Button
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.unit.dp
import com.ardia.android.support.AppUpdates
import com.ardia.android.support.ReportPicture
import com.ardia.android.support.Reports
import com.ardia.android.support.reportFacts
import com.ardia.android.theme.MaterialType
import com.ardia.design.ArdiaSymbols
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext

/** The top of About: whether this is the newest Wren, and the one button that matters. */
@Composable
internal fun UpdateGroup() {
    val context = LocalContext.current
    val scope = rememberCoroutineScope()
    val state by AppUpdates.state.collectAsState()
    LaunchedEffect(Unit) { AppUpdates.check(context) }
    val now = state
    val footer = when (now) {
        is AppUpdates.State.Available -> now.problem ?: "Your tabs, bookmarks and settings stay as they are."
        is AppUpdates.State.Ready -> "Android asks before it installs. The first time, allow Wren to install apps."
        AppUpdates.State.Unreachable -> "Wren couldn’t look for updates. Check your connection."
        else -> null
    }
    SettingsGroup(footer = footer) {
        when (now) {
            AppUpdates.State.Unknown, AppUpdates.State.Checking -> item { SettingsButtonRow("Looking for updates…", busy = true) {} }
            AppUpdates.State.UpToDate -> item { SettingsNavRow("You have the newest Wren", leading = { SettingsIconBadge(ArdiaSymbols.checkmarkShieldFill, SettingsBadgeTints.green) }) }
            AppUpdates.State.Unreachable -> item { SettingsButtonRow("Try Again") { scope.launch { AppUpdates.check(context) } } }
            is AppUpdates.State.Available -> {
                item { SettingsNavRow("Update available", value = now.update.version, dot = true) }
                item { SettingsButtonRow("Download the Update") { scope.launch { AppUpdates.download(context) } } }
            }
            is AppUpdates.State.Downloading -> item { SettingsButtonRow("Downloading · ${(now.share * 100).toInt()}%", busy = true) {} }
            is AppUpdates.State.Ready -> {
                item { SettingsNavRow("Ready to install", value = now.update.version, dot = true) }
                item { SettingsButtonRow("Install") { AppUpdates.install(context) } }
            }
        }
    }
}

private const val PICTURE_LIMIT = 8 * 1024 * 1024

private suspend fun readPicture(context: Context, uri: Uri): ReportPicture? = withContext(Dispatchers.IO) {
    runCatching {
        val type = context.contentResolver.getType(uri)?.takeIf { it.startsWith("image/") } ?: return@runCatching null
        val bytes = context.contentResolver.openInputStream(uri)?.use { it.readNBytes(PICTURE_LIMIT + 1) } ?: return@runCatching null
        if (bytes.size > PICTURE_LIMIT) null else ReportPicture("picture." + type.substringAfter('/').substringBefore('+'), type, bytes)
    }.getOrNull()
}

@Composable
internal fun FeedbackPane(tell: (String) -> Unit, done: () -> Unit) {
    val scheme = MaterialTheme.colorScheme
    val context = LocalContext.current
    val scope = rememberCoroutineScope()
    var message by rememberSaveable { mutableStateOf("") }
    var email by rememberSaveable { mutableStateOf("") }
    var picture by remember { mutableStateOf<ReportPicture?>(null) }
    var problem by remember { mutableStateOf<String?>(null) }
    var sending by remember { mutableStateOf(false) }
    val picker = rememberLauncherForActivityResult(ActivityResultContracts.PickVisualMedia()) { uri ->
        if (uri != null) scope.launch {
            picture = readPicture(context, uri)
            problem = if (picture == null) "That picture couldn’t be used. Try one under 8 MB." else null
        }
    }
    Column(Modifier.fillMaxWidth().settingsMargins(), verticalArrangement = Arrangement.spacedBy(12.dp)) {
        OutlinedTextField(
            value = message,
            onValueChange = { if (it.length <= 4000) message = it },
            modifier = Modifier.fillMaxWidth().heightIn(min = 140.dp),
            label = { Text("What went wrong, or what would you like?") },
            enabled = !sending,
        )
        OutlinedTextField(
            value = email,
            onValueChange = { if (it.length <= 200) email = it },
            modifier = Modifier.fillMaxWidth(),
            label = { Text("Your email, if you’d like a reply (optional)") },
            singleLine = true,
            enabled = !sending,
            keyboardOptions = KeyboardOptions(autoCorrectEnabled = false, keyboardType = KeyboardType.Email),
        )
        Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
            TextButton(enabled = !sending, onClick = {
                if (picture != null) picture = null else picker.launch(PickVisualMediaRequest(ActivityResultContracts.PickVisualMedia.ImageOnly))
            }) { Text(if (picture != null) "Remove Picture" else "Add a Picture") }
            Button(enabled = !sending && message.isNotBlank(), onClick = {
                sending = true
                problem = null
                scope.launch {
                    val report = Reports.feedback(Reports.newId(), System.currentTimeMillis(), reportFacts(), message, email, picture)
                    val sent = Reports.send(report)
                    sending = false
                    if (sent) {
                        tell("Thank you. Your feedback was sent.")
                        done()
                    } else {
                        // What was typed stays, so nothing has to be written twice.
                        problem = "That didn’t send. Check your connection and try again."
                    }
                }
            }) { Text(if (sending) "Sending…" else "Send") }
        }
        problem?.let { Text(it, style = MaterialType.bodyMedium, color = scheme.error) }
        Text("Wren sends what you write here, its own version and your phone’s model. Nothing about the pages you visit.", style = MaterialType.bodySmall, color = scheme.onSurfaceVariant)
    }
}

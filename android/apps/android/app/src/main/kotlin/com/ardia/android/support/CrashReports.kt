package com.ardia.android.support

import android.content.Context
import android.os.Build
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.platform.LocalContext
import com.ardia.android.BuildConfig
import java.io.File
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import org.json.JSONObject

internal fun reportFacts() = ReportFacts(BuildConfig.VERSION_NAME, Build.VERSION.RELEASE, "${Build.MANUFACTURER} ${Build.MODEL}")

/** Keeps the trace of a crash on the phone. It is only sent when someone says so the next time Wren opens. */
internal object CrashReports {
    private fun file(context: Context) = File(context.filesDir, "last-crash.json")

    fun install(context: Context) {
        val app = context.applicationContext
        val previous = Thread.getDefaultUncaughtExceptionHandler()
        Thread.setDefaultUncaughtExceptionHandler { thread, error ->
            runCatching { file(app).writeText(Reports.crash(Reports.newId(), System.currentTimeMillis(), reportFacts(), error).toString()) }
            previous?.uncaughtException(thread, error)
        }
    }

    fun isWaiting(context: Context): Boolean = WrenAddresses.hasSentry && file(context).exists()

    fun discard(context: Context) {
        file(context).delete()
    }

    /** A report that couldn't be sent stays for next time. */
    suspend fun send(context: Context): Boolean {
        val event = runCatching { JSONObject(file(context).readText()) }.getOrNull()
        if (event == null || Reports.send(Reports.crashEnvelope(event))) {
            discard(context)
            return event != null
        }
        return false
    }
}

@Composable
internal fun CrashPrompt(tell: (String) -> Unit) {
    val context = LocalContext.current
    val scope = rememberCoroutineScope()
    var asks by remember { mutableStateOf(false) }
    LaunchedEffect(Unit) { asks = withContext(Dispatchers.IO) { CrashReports.isWaiting(context) } }
    if (!asks) return
    val decline = {
        asks = false
        CrashReports.discard(context)
    }
    AlertDialog(
        onDismissRequest = decline,
        title = { Text("Wren closed by itself") },
        text = { Text("Send a crash report so it can be fixed? It has what Wren was doing inside, its version and your phone’s model. It doesn’t have the pages you visited.") },
        confirmButton = {
            TextButton(onClick = {
                asks = false
                scope.launch { tell(if (CrashReports.send(context)) "Thank you. The report was sent." else "The report couldn’t be sent. Wren will ask again.") }
            }) { Text("Send") }
        },
        dismissButton = { TextButton(onClick = decline) { Text("Don’t Send") } },
    )
}

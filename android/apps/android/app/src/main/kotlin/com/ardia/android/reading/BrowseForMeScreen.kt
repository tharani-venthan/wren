package com.ardia.android.reading

import androidx.activity.compose.BackHandler
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.WindowInsets
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.navigationBars
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.statusBars
import androidx.compose.foundation.layout.windowInsetsPadding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.FilledTonalButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.semantics.LiveRegionMode
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.liveRegion
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.dp
import com.ardia.android.theme.MaterialType
import com.ardia.android.ui.Bar
import com.ardia.android.ui.BarIconButton
import com.ardia.design.ArdiaSymbols
import com.ardia.design.Corners

@Composable
fun BrowseForMeScreen(session: BrowseForMe, reading: Reading) {
    val scheme = MaterialTheme.colorScheme
    val context = LocalContext.current
    val phase = session.phase
    val talk by reading.talk.collectAsState()
    val speaking = talk?.talk
    if (speaking != null) WatchesTalkToMe(session, speaking)
    val barRoom = if (speaking != null && listenBarShown(session, speaking)) ListenBarLayout.room else 0.dp
    BackHandler { reading.closeResearch() }
    Box(Modifier.fillMaxSize().background(scheme.surface)) {
        Column(Modifier.fillMaxSize().windowInsetsPadding(WindowInsets.statusBars)) {
            Row(Modifier.fillMaxWidth().height(Bar.topAppBar).padding(horizontal = 4.dp), verticalAlignment = Alignment.CenterVertically) {
                BarIconButton(ArdiaSymbols.xmark, "Close Browse for Me", reading::closeResearch, tint = scheme.onSurface)
                Text(
                    if (session.isPrivate) "Browse for Me · Incognito" else "Browse for Me",
                    modifier = Modifier.weight(1f),
                    style = NoteType.small,
                    color = scheme.onSurfaceVariant,
                    maxLines = 1,
                )
                if (session.isFinished && session.answer.isNotBlank()) {
                    BarIconButton(ArdiaSymbols.docOnDoc, "Copy Answer", { copyText(context, "Answer", session.shareText()) })
                    BarIconButton(ArdiaSymbols.squareAndArrowUp, "Share Answer", { shareText(context, session.shareText(), session.query) })
                }
            }
            Column(
                Modifier
                    .fillMaxWidth()
                    .weight(1f)
                    .verticalScroll(rememberScrollState())
                    .windowInsetsPadding(WindowInsets.navigationBars)
                    .padding(horizontal = 24.dp)
                    .padding(bottom = 24.dp + barRoom),
                verticalArrangement = Arrangement.spacedBy(24.dp),
            ) {
                Text(session.query, modifier = Modifier.padding(top = 4.dp).semantics { heading() }, style = NoteType.question, color = scheme.onSurface)
                Column(Modifier.semantics { liveRegion = LiveRegionMode.Polite }, verticalArrangement = Arrangement.spacedBy(12.dp)) {
                    when (phase) {
                        BrowseForMe.Phase.Searching -> Working("🔎  Searching the web…")
                        is BrowseForMe.Phase.Reading -> Working(if (phase.total == 0) "📖  Reading pages…" else "📖  Reading pages · ${phase.done} of ${phase.total}")
                        BrowseForMe.Phase.Writing -> {
                            if (session.answer.isBlank()) Working(if (session.usesCloud) "✍️  Writing with ChatGPT…" else "✍️  Writing on this phone…") else Answer(session, reading)
                            TextButton(onClick = session::stopEarly) { Text("Stop") }
                        }
                        BrowseForMe.Phase.Done -> Answer(session, reading)
                        is BrowseForMe.Phase.NeedsChatGPT -> {
                            Text("This phone can’t write answers yet.", style = MaterialType.titleMedium, color = scheme.onSurface)
                            Text(listOfNotNull(phase.note, "Browse for Me writes with Gemini Nano on phones that have it, or with your ChatGPT plan once it’s connected.").joinToString(" "), style = MaterialType.bodyMedium, color = scheme.onSurfaceVariant)
                            ConnectChatGPTButton(session, reading)
                            FilledTonalButton(onClick = session::retry) { Text("Try Again") }
                        }
                        is BrowseForMe.Phase.Failed -> {
                            Text(phase.message, style = MaterialType.bodyLarge, color = scheme.onSurfaceVariant)
                            FilledTonalButton(onClick = session::retry) { Text("Try Again") }
                        }
                    }
                }
                if (session.sources.isNotEmpty() || session.links.isNotEmpty()) Sources(session, reading)
                if (session.isFinished) Credits(session)
                if (session.canUseChatGPTOnPrivate) {
                    Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
                        TextButton(onClick = session::useChatGPTOnPrivate) { Text("Use ChatGPT") }
                        Text("This search stayed on your phone because it’s Incognito. Use ChatGPT sends the pages’ text and your question to ChatGPT on your plan.", style = MaterialType.bodySmall, color = scheme.onSurfaceVariant)
                    }
                }
            }
        }
        if (speaking != null) {
            ListenBar(
                session,
                speaking,
                Modifier.align(Alignment.BottomCenter).windowInsetsPadding(WindowInsets.navigationBars).padding(horizontal = 16.dp).padding(bottom = 8.dp),
            )
        }
    }
}

@Composable
private fun ConnectChatGPTButton(session: BrowseForMe, reading: Reading) {
    val account = reading.chatGPT ?: return
    val state by account.state.collectAsState()
    if (state.isConnected) return
    val context = LocalContext.current
    val scheme = MaterialTheme.colorScheme
    FilledTonalButton(
        enabled = !state.isSigningIn,
        onClick = {
            val activity = context.findActivity() ?: return@FilledTonalButton
            reading.connectChatGPT(activity) { connected -> if (connected && !session.isPrivate) session.rewrite() }
        },
    ) { Text(if (state.isSigningIn) "Waiting for ChatGPT…" else "Continue with ChatGPT") }
    state.problem?.let { Text(it, style = MaterialType.bodySmall, color = scheme.error) }
    Text(ChatGPTCopy.NEEDS_PLAN, style = MaterialType.bodySmall, color = scheme.onSurfaceVariant)
}

@Composable
private fun Answer(session: BrowseForMe, reading: Reading) {
    AnswerNote(session.answer, onCite = { number -> session.source(number)?.let { reading.openCited(session, it.url) } })
    // Without a writer the note is only copied lines, so say what would make it a real answer.
    if (session.isFinished && session.writer == BrowseForMe.Writer.Excerpts && !session.isPrivate) ConnectChatGPTCard(session, reading)
}

@Composable
private fun ConnectChatGPTCard(session: BrowseForMe, reading: Reading) {
    val account = reading.chatGPT ?: return
    val state by account.state.collectAsState()
    if (state.isConnected) return
    val scheme = MaterialTheme.colorScheme
    Column(
        Modifier.fillMaxWidth().padding(top = 12.dp).clip(Corners.panel).background(scheme.surfaceContainer).padding(18.dp),
        verticalArrangement = Arrangement.spacedBy(8.dp),
    ) {
        Text("✨  Get a written answer", style = NoteType.title, color = scheme.onSurface)
        Text("This phone has no AI of its own, so these are lines from the pages. Connect ChatGPT and it writes the note for you.", style = NoteType.small, color = scheme.onSurfaceVariant)
        ConnectChatGPTButton(session, reading)
    }
}

/** One quiet line at the end that says who wrote the note. */
@Composable
private fun Credits(session: BrowseForMe) {
    val by = when (session.writer) {
        BrowseForMe.Writer.ChatGPT -> "Written by ChatGPT on your plan, from the pages above."
        BrowseForMe.Writer.OnDevice -> "Written on this phone, from the pages above. Check them for anything important."
        BrowseForMe.Writer.Excerpts, null -> null
    }
    val stopped = if (session.stoppedEarly) "You stopped this note early." else null
    val lines = listOfNotNull(session.note, by, stopped).distinct()
    if (lines.isEmpty()) return
    Text(lines.joinToString(" "), style = NoteType.small, color = MaterialTheme.colorScheme.onSurfaceVariant)
}

@Composable
private fun Sources(session: BrowseForMe, reading: Reading) {
    val sources = if (session.sources.isNotEmpty()) {
        session.sources.map { NoteSource(it.id, it.url, it.siteName.ifBlank { it.title }, it.title) }
    } else {
        session.links.map { NoteSource(null, it.url, it.host, it.title) }
    }
    NoteSources(sources) { reading.openCited(session, it) }
}

package com.ardia.android.reading

import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.text.selection.SelectionContainer
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.semantics.clearAndSetSemantics
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.ardia.android.ui.Monogram
import com.ardia.design.Corners
import com.ardia.research.ResearchNote

/** The type of a Browse for Me note: one family, three sizes, and weight only where it helps to scan. */
internal object NoteType {
    val question = TextStyle(fontSize = 26.sp, lineHeight = 33.sp, fontWeight = FontWeight.SemiBold, letterSpacing = (-0.3).sp)
    val lead = TextStyle(fontSize = 18.sp, lineHeight = 27.sp, fontWeight = FontWeight.Normal, letterSpacing = 0.sp)
    val title = TextStyle(fontSize = 16.sp, lineHeight = 22.sp, fontWeight = FontWeight.SemiBold, letterSpacing = 0.sp)
    val line = TextStyle(fontSize = 16.sp, lineHeight = 24.sp, fontWeight = FontWeight.Normal, letterSpacing = 0.sp)
    val small = TextStyle(fontSize = 13.sp, lineHeight = 18.sp, fontWeight = FontWeight.Normal, letterSpacing = 0.sp)
    val emoji = TextStyle(fontSize = 17.sp, lineHeight = 22.sp)
}

private val emojiRoom = 32.dp

@Composable
internal fun AnswerNote(answer: String, onCite: (Int) -> Unit) {
    val scheme = MaterialTheme.colorScheme
    val note = ResearchNote.of(answer)
    SelectionContainer {
        Column(Modifier.fillMaxWidth(), verticalArrangement = Arrangement.spacedBy(24.dp)) {
            if (note.lead.isNotEmpty()) {
                Column(
                    Modifier.fillMaxWidth().clip(Corners.panel).background(scheme.surfaceContainer).padding(horizontal = 18.dp, vertical = 16.dp),
                    verticalArrangement = Arrangement.spacedBy(8.dp),
                ) {
                    for (line in note.lead) NoteLine(line, NoteType.lead, onCite, inList = note.lead.size > 1)
                }
            }
            for (section in note.sections) {
                Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Text(section.emoji, style = NoteType.emoji, modifier = Modifier.width(emojiRoom).clearAndSetSemantics {})
                        Text(section.title, style = NoteType.title, color = scheme.onSurface, modifier = Modifier.semantics { heading() })
                    }
                    Column(Modifier.padding(start = emojiRoom), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                        for (line in section.lines) NoteLine(line, NoteType.line, onCite, inList = section.lines.size > 1)
                    }
                }
            }
        }
    }
}

@Composable
private fun NoteLine(line: ResearchNote.Line, style: TextStyle, onCite: (Int) -> Unit, inList: Boolean) {
    val scheme = MaterialTheme.colorScheme
    val text = noteText(line.text, scheme.onSurfaceVariant, onCite)
    // One line isn't a list.
    if (!line.isPoint || !inList) {
        Text(text, style = style, color = scheme.onSurface)
        return
    }
    Row(horizontalArrangement = Arrangement.spacedBy(12.dp)) {
        Box(Modifier.padding(top = 10.dp).size(4.dp).clip(CircleShape).background(scheme.onSurfaceVariant))
        Text(text, style = style, color = scheme.onSurface)
    }
}

internal data class NoteSource(val number: Int?, val url: String, val site: String, val title: String)

/** Where the note came from, as a short list under it. */
@Composable
internal fun NoteSources(sources: List<NoteSource>, onOpen: (String) -> Unit) {
    val scheme = MaterialTheme.colorScheme
    Column {
        Row(Modifier.padding(bottom = 6.dp), verticalAlignment = Alignment.CenterVertically) {
            Text("📚", style = NoteType.emoji, modifier = Modifier.width(emojiRoom).clearAndSetSemantics {})
            Text(if (sources.size == 1) "1 page" else "${sources.size} pages", style = NoteType.title, color = scheme.onSurface, modifier = Modifier.semantics { heading() })
        }
        for (source in sources) {
            Row(
                Modifier
                    .fillMaxWidth()
                    .clip(Corners.field)
                    .clickable(enabled = source.number != null) { onOpen(source.url) }
                    .heightIn(min = 48.dp)
                    .padding(vertical = 6.dp),
                verticalAlignment = Alignment.CenterVertically,
            ) {
                Box(Modifier.width(emojiRoom)) { Monogram(source.url, 20.dp) }
                Column(Modifier.weight(1f)) {
                    Text(source.site, style = NoteType.line, color = scheme.onSurface, maxLines = 1, overflow = TextOverflow.Ellipsis)
                    if (source.title.isNotBlank() && source.title != source.site) {
                        Text(source.title, style = NoteType.small, color = scheme.onSurfaceVariant, maxLines = 1, overflow = TextOverflow.Ellipsis)
                    }
                }
                source.number?.let { Text("$it", style = NoteType.small, color = scheme.onSurfaceVariant, modifier = Modifier.padding(horizontal = 8.dp)) }
            }
        }
    }
}

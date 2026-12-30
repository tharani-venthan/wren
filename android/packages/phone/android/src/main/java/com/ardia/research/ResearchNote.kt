package com.ardia.research

/**
 * An answer laid out as a note: the short answer first, then small sections that each have an emoji. The emoji comes
 * from the writer when it gave one, and otherwise from the section's title, so every note looks the same.
 */
data class ResearchNote(val lead: List<Line>, val sections: List<Section>) {
    data class Line(val text: String, val isPoint: Boolean)
    data class Section(val emoji: String, val title: String, val lines: List<Line>)
    data class Heading(val emoji: String?, val title: String)

    companion object {
        const val DEFAULT_EMOJI = "📌"

        private val emojiWords = listOf(
            "💰" to setOf("price", "prices", "pricing", "cost", "costs", "fee", "fees", "money", "budget", "salary", "deal", "deals"),
            "⚠️" to setOf("warning", "warnings", "risk", "risks", "avoid", "careful", "danger", "dangers", "safety", "caution", "side"),
            "👍" to setOf("pros", "benefits", "advantages", "strengths", "good"),
            "👎" to setOf("cons", "drawbacks", "disadvantages", "downsides", "weaknesses", "bad"),
            "⚖️" to setOf("compare", "comparison", "compared", "versus", "vs", "difference", "differences"),
            "🏆" to setOf("best", "top", "winner", "winners", "recommended", "recommendation", "recommendations", "pick", "picks"),
            "🪜" to setOf("steps", "step", "how", "guide", "instructions", "method", "setup"),
            "💡" to setOf("tip", "tips", "advice", "ideas", "idea", "tricks"),
            "🗓️" to setOf("date", "dates", "when", "schedule", "timeline", "release", "history", "timing"),
            "⏱️" to setOf("time", "duration", "speed", "hours", "minutes"),
            "📍" to setOf("where", "location", "locations", "place", "places", "address", "directions"),
            "👤" to setOf("who", "people", "person", "team", "cast", "author", "founder"),
            "🧾" to setOf("ingredients", "materials", "requirements", "need", "needs", "specs", "specifications", "features"),
            "🍳" to setOf("recipe", "cooking", "cook", "food", "taste"),
            "🩺" to setOf("health", "symptoms", "treatment", "causes", "medical"),
            "📊" to setOf("numbers", "stats", "statistics", "data", "size", "results", "facts", "height", "weight"),
            "❓" to setOf("why", "reason", "reasons", "unknown", "questions"),
        )

        fun of(answer: String): ResearchNote {
            val lead = mutableListOf<Line>()
            val sections = mutableListOf<Section>()
            for (block in ResearchAnswer.blocks(answer, keepsBold = true)) {
                if (block is ResearchAnswer.Block.Heading) {
                    val heading = heading(block.text)
                    if (heading.title.isNotEmpty()) sections += Section(heading.emoji ?: emojiFor(heading.title), heading.title, emptyList())
                    continue
                }
                val line = Line(block.text, block is ResearchAnswer.Block.Bullet)
                val last = sections.lastOrNull()
                if (last == null) lead += line else sections[sections.lastIndex] = last.copy(lines = last.lines + line)
            }
            return ResearchNote(lead, sections)
        }

        /** Takes the emoji off the front of a section's title. */
        fun heading(text: String): Heading {
            val plain = text.replace("**", "").trim()
            val first = plain.substringBefore(' ')
            if (!isEmoji(first)) return Heading(null, plain)
            return Heading(first, plain.removePrefix(first).trim())
        }

        fun emojiFor(title: String): String {
            val words = title.lowercase().split(Regex("[^\\p{L}]+")).filter { it.isNotEmpty() }
            for (word in words) emojiWords.firstOrNull { word in it.second }?.let { return it.first }
            return DEFAULT_EMOJI
        }

        private fun isEmoji(text: String): Boolean {
            if (text.isEmpty() || text.length > 14) return false
            val points = text.codePoints().toArray()
            return points.none(Character::isLetter) && points.any { it == 0xFE0F || (it > 0x2100 && Character.getType(it) == Character.OTHER_SYMBOL.toInt()) }
        }
    }
}

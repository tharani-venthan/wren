package com.ardia.android.ui

import com.ardia.phone.AppIconChoices
import java.io.File
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Test

class AppIconPaneTest {
    @Test
    fun `flat suffix maps to paint style and base ids map to minimal style`() {
        assertEquals(AppIconStyle.Minimal, styleOf("default"))
        assertEquals(AppIconStyle.Minimal, styleOf("midnight"))
        assertEquals(AppIconStyle.Paint, styleOf("default-flat"))
        assertEquals(AppIconStyle.Paint, styleOf("midnight-flat"))
    }

    @Test
    fun `paint comes first and reopening shows the chosen icon style unless switched`() {
        val styles = AppIconStyle.entries
        assertEquals(AppIconStyle.Paint, styles.first())
        assertEquals(AppIconStyle.Paint, activeAppIconStyle(AppIconChoices.DEFAULT, null, styles))
        assertEquals(AppIconStyle.Minimal, activeAppIconStyle("midnight", null, styles))
        assertEquals(AppIconStyle.Paint, activeAppIconStyle("midnight-flat", null, styles))
        assertEquals(AppIconStyle.Paint, activeAppIconStyle("midnight", AppIconStyle.Paint, styles))
        assertEquals(AppIconStyle.Minimal, activeAppIconStyle(AppIconChoices.DEFAULT, AppIconStyle.Minimal, styles))
        assertEquals(AppIconStyle.Minimal, activeAppIconStyle("midnight-flat", AppIconStyle.Paint, listOf(AppIconStyle.Minimal)))
        assertEquals(AppIconStyle.Paint, activeAppIconStyle("midnight", null, listOf(AppIconStyle.Paint)))
    }

    @Test
    fun `only Wren's own icon is offered`() {
        assertFalse(AppIconChoices.META_DATA in File("src/main/AndroidManifest.xml").readText())
    }

    @Test
    fun `summaries and spoken names qualify only minimal icons`() {
        assertEquals("Default, Minimal", appIconSummary("default"))
        assertEquals("Default", appIconSummary("default-flat"))
        assertEquals("Midnight, minimal", appIconSpokenName("midnight"))
        assertEquals("Midnight", appIconSpokenName("midnight-flat"))
    }
}

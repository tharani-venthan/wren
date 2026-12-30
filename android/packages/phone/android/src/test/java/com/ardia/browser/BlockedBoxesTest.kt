package com.ardia.browser

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class BlockedBoxesTest {
    private val picture = "image/avif,image/webp,image/apng,image/svg+xml,image/*,*/*;q=0.8"
    private val frame = "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,*/*;q=0.8"

    @Test
    fun onlyThingsThatTakeUpRoomAreNoted() {
        val boxes = BlockedBoxes()
        boxes.note("https://ads.example/beacon", null)
        assertNull(boxes.takeScript())
        boxes.note("https://ads.example/banner.png", picture)
        boxes.note("https://ads.example/frame", frame)
        val script = boxes.takeScript()!!
        assertTrue(script.contains("banner.png") && script.contains("ads.example"))
        assertTrue(script.endsWith("]);"))
    }

    @Test
    fun aBlockedScriptHasItsEmptyPlacesClosedOncePerPage() {
        val boxes = BlockedBoxes()
        boxes.note("https://ads.example/tag.js", "*/*")
        val script = boxes.takeScript()!!
        assertTrue(script.endsWith("([]);"))
        boxes.note("https://ads.example/more.js", "*/*")
        assertNull(boxes.takeScript())
        boxes.clear()
        boxes.note("https://ads.example/tag.js", "*/*")
        assertTrue(boxes.takeScript() != null)
    }

    @Test
    fun eachBoxIsClosedOnceAndANewPageStartsClean() {
        val boxes = BlockedBoxes()
        boxes.note("https://ads.example/a", frame)
        boxes.takeScript()
        assertNull(boxes.takeScript())
        boxes.note("https://ads.example/b", frame)
        boxes.clear()
        assertNull(boxes.takeScript())
    }

    @Test
    fun anAddressCannotEndTheScript() {
        val boxes = BlockedBoxes()
        boxes.note("https://ads.example/\");alert(1);(\"", frame)
        assertEquals(false, boxes.takeScript()!!.contains("/\");alert"))
    }
}

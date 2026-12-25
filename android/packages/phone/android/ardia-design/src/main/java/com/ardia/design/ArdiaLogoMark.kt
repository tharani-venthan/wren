package com.ardia.design

import androidx.compose.foundation.Canvas
import androidx.compose.foundation.layout.aspectRatio
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.CornerRadius
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Rect
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.StrokeJoin
import androidx.compose.ui.graphics.drawscope.DrawScope
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.graphics.drawscope.scale
import androidx.compose.ui.graphics.drawscope.translate
import androidx.compose.ui.graphics.vector.PathParser
import androidx.compose.ui.semantics.clearAndSetSemantics

/** Wren's bird on its orange tile, in the units of wren.svg. The lines between the shapes take the tile's own colour. */
object LogoGeometry {
    val canvas = Rect(140.1f, 143.1f, 1125.9f, 1128.9f)
    const val CORNER = 258.0f

    class LogoShape(val path: Path, val isFilled: Boolean, val line: Float)

    val brush: Brush = Brush.verticalGradient(listOf(ardiaColor(0xF28A3C), ardiaColor(0xDD621F)), startY = canvas.top, endY = canvas.bottom)

    private fun shape(data: String, isFilled: Boolean = true, line: Float = 16f) = LogoShape(PathParser().parsePathString(data).toPath(), isFilled, line)

    val shapes: List<LogoShape> by lazy {
        listOf(
            shape("M 765 564 C 781 509 815 418 840 362 C 857 325 879 321 904 344 L 950 390 Q 978 418 959 453 L 865 634Z"),
            shape("M 400 590 C 411 557 463 517 511 488 C 572 451 610 445 657 468 C 705 492 785 543 816 568 C 857 601 861 628 854 713 C 850 817 847 840 793 873 Q 759 894 698 924 C 634 955 575 950 516 918 C 426 869 375 825 375 740 C 375 687 386 633 400 590Z"),
            shape("M 307 609 Q 340 596 395 588 C 421 584 443 660 409 650 Q 352 634 307 609Z"),
            shape("M 467 627 C 484 587 540 587 563 629", isFilled = false, line = 17f),
            shape("M 613 705 L 833 618 C 870 602 888 644 867 682 L 802 795 C 780 832 761 845 725 843 C 685 841 625 807 594 779 C 566 754 575 720 613 705Z"),
        )
    }
}

@Composable
fun ArdiaLogoMark(modifier: Modifier = Modifier) {
    Canvas(modifier.aspectRatio(1f).clearAndSetSemantics {}) { drawLogo() }
}

internal fun DrawScope.drawLogo() {
    val canvas = LogoGeometry.canvas
    val factor = size.minDimension / canvas.width
    translate((size.width - canvas.width * factor) / 2 - canvas.left * factor, (size.height - canvas.height * factor) / 2 - canvas.top * factor) {
        scale(factor, factor, pivot = Offset.Zero) {
            drawRoundRect(LogoGeometry.brush, canvas.topLeft, canvas.size, CornerRadius(LogoGeometry.CORNER))
            for (shape in LogoGeometry.shapes) {
                if (shape.isFilled) drawPath(shape.path, Color.White)
                drawPath(shape.path, LogoGeometry.brush, style = Stroke(width = shape.line, cap = StrokeCap.Round, join = StrokeJoin.Round))
            }
        }
    }
}

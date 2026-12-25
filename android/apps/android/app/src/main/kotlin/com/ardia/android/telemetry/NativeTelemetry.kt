package com.ardia.android.telemetry

/**
 * Wren collects no usage statistics. The app still calls these at the places where the original counted something;
 * every call does nothing, nothing is stored and there is no address to send to.
 */
object NativeTelemetry {
    fun count(field: Counted) = Unit

    fun countPublic(field: Counted?, isPrivate: Boolean) = Unit

    fun window(): Long? = null

    fun countIn(field: Counted, opened: Long?) = Unit
}

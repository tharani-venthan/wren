package com.ardia.android.support

import com.ardia.android.BuildConfig

/** Pretend servers on the computer next to a test phone. The app that people install never looks for them. */
internal object TestServers {
    /** Set with `adb shell setprop debug.wren.<name> http://10.0.2.2:9700`. */
    fun address(name: String): String? {
        if (!BuildConfig.DEBUG) return null
        return runCatching {
            Runtime.getRuntime().exec(arrayOf("getprop", "debug.wren.$name")).inputStream.bufferedReader().readText().trim().ifEmpty { null }
        }.getOrNull()
    }
}

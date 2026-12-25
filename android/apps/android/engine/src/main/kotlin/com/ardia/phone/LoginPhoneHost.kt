package com.ardia.phone

import android.content.Context
import com.ardia.sync.SyncController
import com.ardia.sync.TabProfile

object SyncOffer {
    @Volatile
    var isOffered: Boolean = false
}

/** Wren counts nothing, so no counting window is ever open. */
object UsageConsent {
    fun window(context: Context): Long? = null
}

object PhoneSync {
    fun source(context: Context): TabProfiles = TabProfiles
}

object TabProfiles {
    fun profileOf(tabId: String): TabProfile? = SyncController.active?.tabProfile(tabId)
}

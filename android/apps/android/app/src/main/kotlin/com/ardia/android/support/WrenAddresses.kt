package com.ardia.android.support

/** The places on the web that belong to Wren itself. The Mac and Windows app keeps the same ones in wren_addresses.h. */
internal object WrenAddresses {
    const val UPDATES = "https://raw.githubusercontent.com/tharani-venthan/wren/updates/android/latest.json"

    /** An update is only ever fetched from here. */
    const val DOWNLOADS = "https://github.com/tharani-venthan/wren/releases/download/"

    // Crash reports and feedback go to Wren's Sentry project. The key can only send. While these are empty nothing is sent.
    const val SENTRY_HOST = ""
    const val SENTRY_PROJECT = ""
    const val SENTRY_KEY = ""

    // Wren's name at Dropbox, for syncing. It is no secret. While it is empty, syncing is not offered.
    const val DROPBOX_APP_KEY = "xpqbe75wmgze8aj"

    val hasSentry: Boolean get() = SENTRY_HOST.isNotEmpty() && SENTRY_PROJECT.isNotEmpty() && SENTRY_KEY.isNotEmpty()
    val envelope: String get() = "https://$SENTRY_HOST/api/$SENTRY_PROJECT/envelope/?sentry_key=$SENTRY_KEY"
}

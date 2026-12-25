package com.ardia.android.system

import android.content.Context
import android.content.res.Configuration
import com.ardia.android.core.CoreStore
import com.ardia.mobile.SettingKey
import com.ardia.mobile.SettingValue
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.flow.collectLatest
import kotlinx.coroutines.flow.distinctUntilChanged
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.launch

object SystemEntryPoints {
    private var lastNight: Int? = null

    fun watch(context: Context, store: CoreStore, scope: CoroutineScope) {
        val app = context.applicationContext
        lastNight = app.resources.configuration.uiMode and Configuration.UI_MODE_NIGHT_MASK
        val exporter = SystemSnapshotExporter(app, SystemStore.shared(app))
        scope.launch {
            store.settingValues
                .map { (it[SettingKey.COLOR] as? SettingValue.Text)?.v1 }
                .distinctUntilChanged()
                .collectLatest { color -> exporter.export(SystemSnapshot(isSyncEnabled = false, color = color)) }
        }
    }

    fun configurationChanged(context: Context, uiMode: Int, scope: CoroutineScope) {
        val night = uiMode and Configuration.UI_MODE_NIGHT_MASK
        if (lastNight == night) return
        lastNight = night
        val app = context.applicationContext
        scope.launch {
            ArdiaWidgets.refreshSearch(app)
            ArdiaWidgets.refreshMacTabs(app)
        }
    }
}

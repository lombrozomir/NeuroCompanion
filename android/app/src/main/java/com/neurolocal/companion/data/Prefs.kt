package com.neurolocal.companion.data

import android.content.Context

class Prefs(context: Context) {
    private val sp = context.getSharedPreferences("neurolocal_companion", Context.MODE_PRIVATE)

    var host: String
        get() = sp.getString(KEY_HOST, "") ?: ""
        set(value) = sp.edit().putString(KEY_HOST, value.trim()).apply()

    var token: String
        get() = sp.getString(KEY_TOKEN, "") ?: ""
        set(value) = sp.edit().putString(KEY_TOKEN, value.trim()).apply()

    val isConfigured: Boolean
        get() = host.isNotBlank() && token.isNotBlank()

    fun baseUrl(): String {
        var h = host.trim().trimEnd('/')
        if (!h.startsWith("http://") && !h.startsWith("https://")) {
            h = "http://$h"
        }
        return h
    }

    companion object {
        private const val KEY_HOST = "host"
        private const val KEY_TOKEN = "token"
    }
}

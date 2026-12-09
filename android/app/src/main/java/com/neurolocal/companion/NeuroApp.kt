package com.neurolocal.companion

import android.app.Application
import com.neurolocal.companion.data.ApiClient
import com.neurolocal.companion.data.Prefs

class NeuroApp : Application() {
    lateinit var prefs: Prefs
        private set
    lateinit var api: ApiClient
        private set

    override fun onCreate() {
        super.onCreate()
        prefs = Prefs(this)
        api = ApiClient(prefs)
    }
}

fun Application.neuro(): NeuroApp = this as NeuroApp

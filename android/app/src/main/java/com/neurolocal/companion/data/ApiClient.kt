package com.neurolocal.companion.data

import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import kotlinx.serialization.encodeToString
import kotlinx.serialization.json.Json
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.RequestBody.Companion.toRequestBody
import java.util.concurrent.TimeUnit

class ApiClient(
    private val prefs: Prefs,
) {
    private val json = Json {
        ignoreUnknownKeys = true
        isLenient = true
        explicitNulls = false
    }

    private val http = OkHttpClient.Builder()
        .connectTimeout(8, TimeUnit.SECONDS)
        .readTimeout(45, TimeUnit.SECONDS)
        .writeTimeout(20, TimeUnit.SECONDS)
        .build()

    private val mediaJson = "application/json; charset=utf-8".toMediaType()

    data class ApiError(val status: Int, val message: String) : Exception(message)

    private fun authRequest(path: String): Request.Builder {
        val url = prefs.baseUrl().trimEnd('/') + path
        return Request.Builder()
            .url(url)
            .header("Authorization", "Bearer ${prefs.token}")
            .header("Accept", "application/json")
    }

    private suspend inline fun <reified T> get(path: String): T = withContext(Dispatchers.IO) {
        val resp = http.newCall(authRequest(path).get().build()).execute()
        val body = resp.body?.string().orEmpty()
        if (!resp.isSuccessful) {
            val err = runCatching { json.decodeFromString<OkResponse>(body) }.getOrNull()
            throw ApiError(resp.code, err?.error ?: "HTTP ${resp.code}")
        }
        json.decodeFromString(body)
    }

    private suspend inline fun <reified T> post(path: String, payload: String): T =
        withContext(Dispatchers.IO) {
            val req = authRequest(path)
                .post(payload.toRequestBody(mediaJson))
                .build()
            val resp = http.newCall(req).execute()
            val body = resp.body?.string().orEmpty()
            if (!resp.isSuccessful) {
                val err = runCatching { json.decodeFromString<OkResponse>(body) }.getOrNull()
                throw ApiError(resp.code, err?.error ?: "HTTP ${resp.code}")
            }
            json.decodeFromString(body)
        }

    suspend fun ping(): PingResponse = get("/api/companion/ping")

    suspend fun overview(): OverviewResponse = get("/api/companion/overview")

    suspend fun sessions(limit: Int = 50): SessionsResponse =
        get("/api/companion/sessions?limit=$limit")

    suspend fun sessionDetail(id: String): SessionDetailResponse =
        get("/api/companion/sessions/${java.net.URLEncoder.encode(id, Charsets.UTF_8.name())}")

    suspend fun steer(sessionId: String, text: String): OkResponse {
        val payload = json.encodeToString(SteerRequest(sessionId = sessionId, text = text))
        return post("/api/companion/steer", payload)
    }

    suspend fun interrupt(sessionId: String): OkResponse {
        val payload = json.encodeToString(SessionIdRequest(sessionId = sessionId))
        return post("/api/companion/interrupt", payload)
    }

    suspend fun startModel(id: String): OkResponse {
        val payload = json.encodeToString(ModelIdRequest(id = id))
        return post("/api/companion/models/start", payload)
    }

    suspend fun stopModel(id: String? = null): OkResponse {
        val payload = if (id == null) "{}" else json.encodeToString(ModelIdRequest(id = id))
        return post("/api/companion/models/stop", payload)
    }
}

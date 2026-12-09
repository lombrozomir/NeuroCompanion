package com.neurolocal.companion.data

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable
import kotlinx.serialization.json.JsonElement

@Serializable
data class PingResponse(
    val ok: Boolean = false,
    val service: String? = null,
    val version: Int? = null,
    val error: String? = null,
)

@Serializable
data class SystemStats(
    @SerialName("ram_total_gb") val ramTotalGb: Double? = null,
    @SerialName("ram_free_gb") val ramFreeGb: Double? = null,
    @SerialName("vram_used_mib") val vramUsedMib: Int? = null,
    @SerialName("vram_total_mib") val vramTotalMib: Int? = null,
)

@Serializable
data class ActiveModel(
    val id: String? = null,
    val title: String? = null,
    @SerialName("model_name") val modelName: String? = null,
    val context: String? = null,
    val badge: String? = null,
)

@Serializable
data class ModelCard(
    val id: String,
    val title: String? = null,
    val subtitle: String? = null,
    val badge: String? = null,
    val running: Boolean = false,
    val context: String? = null,
    val note: String? = null,
)

@Serializable
data class OpenCodeStatus(
    val online: Boolean = false,
    val url: String? = null,
    val error: String? = null,
    val info: JsonElement? = null,
)

@Serializable
data class OverviewResponse(
    val ok: Boolean = false,
    val system: SystemStats = SystemStats(),
    @SerialName("active_id") val activeId: String? = null,
    @SerialName("active_model") val activeModel: ActiveModel? = null,
    val models: List<ModelCard> = emptyList(),
    val opencode: OpenCodeStatus = OpenCodeStatus(),
    val error: String? = null,
)

@Serializable
data class TokenUsage(
    val input: Long = 0,
    val output: Long = 0,
    val reasoning: Long = 0,
    val cache: Long = 0,
    val total: Long = 0,
)

@Serializable
data class SessionSummary(
    val id: String,
    val title: String? = null,
    val projectID: String? = null,
    val agent: String? = null,
    val model: String? = null,
    val outcome: String? = null,
    val cost: Double? = null,
    val tokens: TokenUsage = TokenUsage(),
    val updated: Long? = null,
    val created: Long? = null,
)

@Serializable
data class SessionsResponse(
    val ok: Boolean = false,
    val sessions: List<SessionSummary> = emptyList(),
    val count: Int = 0,
    val error: String? = null,
)

@Serializable
data class MessageSummary(
    val id: String? = null,
    val role: String? = null,
    val text: String? = null,
    val tokens: TokenUsage = TokenUsage(),
)

@Serializable
data class SessionDetailResponse(
    val ok: Boolean = false,
    val session: SessionSummary? = null,
    val messages: List<MessageSummary> = emptyList(),
    val context: JsonElement? = null,
    val error: String? = null,
)

@Serializable
data class OkResponse(
    val ok: Boolean = false,
    val error: String? = null,
    val result: JsonElement? = null,
    val killed: List<Int>? = null,
)

@Serializable
data class SteerRequest(
    @SerialName("session_id") val sessionId: String,
    val text: String,
    val delivery: String = "steer",
)

@Serializable
data class SessionIdRequest(
    @SerialName("session_id") val sessionId: String,
)

@Serializable
data class ModelIdRequest(
    val id: String,
)

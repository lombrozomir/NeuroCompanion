package com.neurolocal.companion.ui

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Refresh
import androidx.compose.material.icons.filled.Settings
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.material3.TopAppBar
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier.Modifier
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import com.neurolocal.companion.data.ApiClient
import com.neurolocal.companion.data.OverviewResponse
import kotlinx.coroutines.delay
import kotlinx.coroutines.isActive
import kotlinx.coroutines.launch

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun DashboardScreen(
    api: ApiClient,
    onOpenSettings: () -> Unit,
) {
    var overview by remember { mutableStateOf<OverviewResponse?>(null) }
    var error by remember { mutableStateOf<String?>(null) }
    val scope = rememberCoroutineScope()

    fun refresh() {
        scope.launch {
            try {
                overview = api.overview()
                error = null
            } catch (e: Exception) {
                error = e.message
            }
        }
    }

    LaunchedEffect(Unit) {
        while (isActive) {
            try {
                overview = api.overview()
                error = null
            } catch (e: Exception) {
                error = e.message
            }
            delay(4_000)
        }
    }

    Scaffold(
        topBar = {
            TopAppBar(
                title = { Text("Dashboard") },
                actions = {
                    IconButton(onClick = { refresh() }) {
                        Icon(Icons.Default.Refresh, contentDescription = "Refresh")
                    }
                    IconButton(onClick = onOpenSettings) {
                        Icon(Icons.Default.Settings, contentDescription = "Settings")
                    }
                },
            )
        },
    ) { pad ->
        Column(
            modifier = Modifier
                .fillMaxSize()
                .padding(pad)
                .verticalScroll(rememberScrollState())
                .padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp),
        ) {
            if (error != null) {
                Text(error!!, color = MaterialTheme.colorScheme.error)
            }
            val o = overview
            if (o == null) {
                Text("Loading…")
            } else {
                StatCard("Strata", o.activeModel?.title ?: "offline") {
                    Text("id: ${o.activeId ?: "—"}")
                    Text("model: ${o.activeModel?.modelName ?: "—"}")
                    Text("context: ${o.activeModel?.context ?: "—"}")
                }
                StatCard(
                    "OpenCode",
                    if (o.opencode.online) "online" else "offline",
                ) {
                    Text(o.opencode.url ?: "—")
                    if (o.opencode.error != null) {
                        Text("err: ${o.opencode.error}", color = MaterialTheme.colorScheme.error)
                    }
                }
                Row(horizontalArrangement = Arrangement.spacedBy(12.dp), modifier = Modifier.fillMaxWidth()) {
                    StatCard(
                        "RAM",
                        formatRam(o.system.ramFreeGb, o.system.ramTotalGb),
                        Modifier.weight(1f),
                    )
                    StatCard(
                        "VRAM",
                        formatVram(o.system.vramUsedMib, o.system.vramTotalMib),
                        Modifier.weight(1f),
                    )
                }
            }
        }
    }
}

@Composable
private fun StatCard(
    label: String,
    value: String,
    modifier: Modifier = Modifier,
    content: (@Composable () -> Unit)? = null,
) {
    Card(
        modifier = modifier.fillMaxWidth(),
        colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surface),
        elevation = CardDefaults.cardElevation(defaultElevation = 1.dp),
    ) {
        Column(Modifier = Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
            Text(label, style = MaterialTheme.typography.labelLarge, color = MaterialTheme.colorScheme.onSurfaceVariant)
            Text(value, style = MaterialTheme.typography.titleLarge, fontWeight = FontWeight.SemiBold)
            content?.invoke()
        }
    }
}

private fun formatRam(free: Double?, total: Double?): String {
    if (free == null || total == null) return "—"
    return "${"%.1f".format(free)} / ${"%.1f".format(total)} GB"
}

private fun formatVram(used: Int?, total: Int?): String {
    if (used == null || total == null) return "—"
    return "$used / $total MiB"
}

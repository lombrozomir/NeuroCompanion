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
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material3.Button
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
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
import androidx.compose.ui.Modifier.modifier
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import com.neurolocal.companion.data.ApiClient
import com.neurolocal.companion.data.SessionDetailResponse
import kotlinx.coroutines.launch
import java.text.NumberFormat
import java.util.Locale

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun SessionDetailScreen(
    sessionId: String,
    api: ApiClient,
    onBack: () -> Unit,
) {
    var detail by remember { mutableStateOf<SessionDetailResponse?>(null) }
    var prompt by remember { mutableStateOf("продолжи") }
    var status by remember { mutableStateOf<String?>(null) }
    var busy by remember { mutableStateOf(false) }
    val scope = rememberCoroutineScope()
    val nf = remember { NumberFormat.getIntegerInstance(Locale.US) }

    fun reload() {
        scope.launch {
            try {
                detail = api.sessionDetail(sessionId)
                status = null
            } catch (e: Exception) {
                status = e.message
            }
        }
    }

    LaunchedEffect(sessionId) { reload() }

    Scaffold(
        topBar = {
            TopAppBar(
                title = { Text(detail?.session?.title ?: "Session") },
                navigationIcon = {
                    IconButton(onClick = onBack) {
                        Icon(Icons.AutoMirrored.Filled.ArrowBack, contentDescription = "Back")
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
            val s = detail?.session
            if (s != null) {
                Text(
                    "tokens in ${nf.format(s.tokens.input)} · out ${nf.format(s.tokens.output)} · reason ${nf.format(s.tokens.reasoning)} · total ${nf.format(s.tokens.total)}",
                    style = MaterialTheme.typography.bodyMedium,
                    fontWeight = FontWeight.Medium,
                )
                if (s.model != null) Text("model: ${s.model}")
                if (s.outcome != null) Text("outcome: ${s.outcome}")
            }
            if (status != null) {
                Text(status!!, color = MaterialTheme.colorScheme.error)
            }
            OutlinedTextField(
                value = prompt,
                onValueChange = { prompt = it },
                modifier = Modifier.fillMaxWidth(),
                label = { Text("Steer") },
                minLines = 2,
            )
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                Button(
                    enabled = !busy && prompt.isNotBlank(),
                    onClick = {
                        busy = true
                        scope.launch {
                            try {
                                val res = api.steer(sessionId, prompt.trim())
                                status = if (res.ok) "steered" else res.error
                                reload()
                            } catch (e: Exception) {
                                status = e.message
                            } finally {
                                busy = false
                            }
                        }
                    },
                ) { Text("Send") }
                OutlinedButton(
                    enabled = !busy,
                    onClick = {
                        busy = true
                        scope.launch {
                            try {
                                val res = api.interrupt(sessionId)
                                status = if (res.ok) "interrupted" else res.error
                            } catch (e: Exception) {
                                status = e.message
                            } finally {
                                busy = false
                            }
                        }
                    },
                ) { Text("Interrupt") }
                OutlinedButton(onClick = { reload() }, enabled = !busy) { Text("Reload") }
            }
            Text("Recent messages", style = MaterialTheme.typography.titleMedium)
            val messages = detail?.messages.orEmpty().asReversed()
            if (messages.isEmpty()) {
                Text("No messages yet / OpenCode unreachable")
            } else {
                messages.forEach { m ->
                    Column(Modifier = Modifier.padding(vertical = 6.dp)) {
                        Text(
                            (m.role ?: "?").uppercase(),
                            style = MaterialTheme.typography.labelMedium,
                            color = MaterialTheme.colorScheme.primary,
                        )
                        Text(
                            m.text?.ifBlank { "—" } ?: "—",
                            style = MaterialTheme.typography.bodySmall,
                            fontFamily = FontFamily.Monospace,
                        )
                    }
                }
            }
        }
    }
}

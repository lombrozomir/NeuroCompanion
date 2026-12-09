package com.neurolocal.companion.ui.theme

import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.Color

private val Ink = Color(0xFF0A1B3A)
private val Signal = Color(0xFF1B4DFF)
private val Mist = Color(0xFFE8F1FF)
private val Fog = Color(0xFF9BB0D0)
private val Warn = Color(0xFFC45C26)

private val LightColors = lightColorScheme(
    primary = Signal,
    onPrimary = Color.White,
    secondary = Ink,
    onSecondary = Mist,
    background = Mist,
    onBackground = Ink,
    surface = Color.White,
    onSurface = Ink,
    surfaceVariant = Color(0xFFD7E4F8),
    onSurfaceVariant = Color(0xFF334866),
    error = Warn,
)

private val DarkColors = darkColorScheme(
    primary = Color(0xFF7EA0FF),
    onPrimary = Ink,
    secondary = Mist,
    onSecondary = Ink,
    background = Color(0xFF071222),
    onBackground = Mist,
    surface = Color(0xFF0F1F38),
    onSurface = Mist,
    surfaceVariant = Color(0xFF1A2E4D),
    onSurfaceVariant = Fog,
    error = Color(0xFFFF8A5B),
)

@Composable
fun NeuroTheme(content: @Composable () -> Unit) {
    val dark = isSystemInDarkTheme()
    MaterialTheme(
        colorScheme = if (dark) DarkColors else LightColors,
        content = content,
    )
}

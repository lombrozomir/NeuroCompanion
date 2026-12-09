package com.neurolocal.companion

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.compose.foundation.layout.padding
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Dashboard
import androidx.compose.material.icons.filled.Memory
import androidx.compose.material.icons.filled.Forum
import androidx.compose.material3.Icon
import androidx.compose.material3.NavigationBar
import androidx.compose.material3.NavigationBarItem
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier.modifier
import androidx.navigation.NavType
import androidx.navigation.compose.NavHost
import androidx.navigation.compose.composable
import androidx.navigation.compose.currentBackStackEntryAsState
import androidx.navigation.compose.rememberNavController
import androidx.navigation.navArgument
import com.neurolocal.companion.ui.ConnectScreen
import com.neurolocal.companion.ui.DashboardScreen
import com.neurolocal.companion.ui.ModelsScreen
import com.neurolocal.companion.ui.SessionDetailScreen
import com.neurolocal.companion.ui.SessionsScreen
import com.neurolocal.companion.ui.theme.NeuroTheme
import java.net.URLDecoder
import java.net.URLEncoder
import java.nio.charset.StandardCharsets

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()
        val app = application.neuro()
        setContent {
            NeuroTheme {
                NeuroRoot(app)
            }
        }
    }
}

private object Routes {
    const val Connect = "connect"
    const val Dashboard = "dashboard"
    const val Sessions = "sessions"
    const val Models = "models"
    const val SessionDetail = "session/{id}"
    fun session(id: String): String =
        "session/${URLEncoder.encode(id, StandardCharsets.UTF_8)}"
}

@Composable
private fun NeuroRoot(app: NeuroApp) {
    val nav = rememberNavController()
    var connected by rememberSaveable { mutableStateOf(app.prefs.isConfigured) }
    val backStack by nav.currentBackStackEntryAsState()
    val route = backStack?.destination?.route
    val showBar = connected && route in setOf(Routes.Dashboard, Routes.Sessions, Routes.Models)

    Scaffold(
        bottomBar = {
            if (showBar) {
                NavigationBar {
                    NavigationBarItem(
                        selected = route == Routes.Dashboard,
                        onClick = {
                            nav.navigate(Routes.Dashboard) {
                                popUpTo(Routes.Dashboard) { inclusive = true }
                                launchSingleTop = true
                            }
                        },
                        icon = { Icon(Icons.Default.Dashboard, contentDescription = null) },
                        label = { Text("Dash") },
                    )
                    NavigationBarItem(
                        selected = route == Routes.Sessions || route?.startsWith("session/") == true,
                        onClick = {
                            nav.navigate(Routes.Sessions) {
                                launchSingleTop = true
                            }
                        },
                        icon = { Icon(Icons.Default.Forum, contentDescription = null) },
                        label = { Text("Sessions") },
                    )
                    NavigationBarItem(
                        selected = route == Routes.Models,
                        onClick = {
                            nav.navigate(Routes.Models) {
                                launchSingleTop = true
                            }
                        },
                        icon = { Icon(Icons.Default.Memory, contentDescription = null) },
                        label = { Text("Models") },
                    )
                }
            }
        },
    ) { pad ->
        NavHost(
            navController = nav,
            startDestination = if (connected) Routes.Dashboard else Routes.Connect,
            modifier = Modifier.padding(pad),
        ) {
            composable(Routes.Connect) {
                ConnectScreen(
                    prefs = app.prefs,
                    api = app.api,
                    onConnected = {
                        connected = true
                        nav.navigate(Routes.Dashboard) {
                            popUpTo(Routes.Connect) { inclusive = true }
                        }
                    },
                )
            }
            composable(Routes.Dashboard) {
                DashboardScreen(
                    api = app.api,
                    onOpenSettings = {
                        connected = false
                        nav.navigate(Routes.Connect) {
                            popUpTo(0) { inclusive = true }
                        }
                    },
                )
            }
            composable(Routes.Sessions) {
                SessionsScreen(
                    api = app.api,
                    onOpenSession = { id -> nav.navigate(Routes.session(id)) },
                )
            }
            composable(Routes.Models) {
                ModelsScreen(api = app.api)
            }
            composable(
                route = Routes.SessionDetail,
                arguments = listOf(navArgument("id") { type = NavType.StringType }),
            ) { entry ->
                val raw = entry.arguments?.getString("id").orEmpty()
                val id = URLDecoder.decode(raw, StandardCharsets.UTF_8)
                SessionDetailScreen(
                    sessionId = id,
                    api = app.api,
                    onBack = { nav.popBackStack() },
                )
            }
        }
    }
}

package com.unshoo.pixelmusic.presentation.screens

import android.content.ClipData
import android.content.ClipboardManager
import android.content.Context
import android.content.Intent
import android.util.Log
import android.widget.Toast
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.WindowInsets
import androidx.compose.foundation.layout.asPaddingValues
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.navigationBars
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.statusBars
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.foundation.text.selection.SelectionContainer
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.rounded.ContentCopy
import androidx.compose.material.icons.rounded.DeleteSweep
import androidx.compose.material.icons.rounded.Share
import androidx.compose.material3.FilterChip
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.derivedStateOf
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.navigation.NavController
import com.unshoo.pixelmusic.R
import com.unshoo.pixelmusic.presentation.components.CollapsibleCommonTopBar
import com.unshoo.pixelmusic.presentation.components.MiniPlayerHeight
import com.unshoo.pixelmusic.utils.logging.AppLogStore
import com.unshoo.pixelmusic.utils.logging.LogEntry

private const val MAX_SHARE_CHARS = 200_000

@Composable
fun LogsScreen(navController: NavController) {
    val context = LocalContext.current
    val allEntries by AppLogStore.entries.collectAsState()

    var minPriority by remember { mutableIntStateOf(Log.INFO) }
    var query by remember { mutableStateOf("") }
    var playbackOnly by remember { mutableStateOf(false) }

    val filtered by remember(allEntries, minPriority, query, playbackOnly) {
        derivedStateOf {
            allEntries.filter { e ->
                e.priority >= minPriority &&
                    (!playbackOnly || e.isPlaybackRelated()) &&
                    (query.isBlank() ||
                        e.message.contains(query, ignoreCase = true) ||
                        e.tag.contains(query, ignoreCase = true))
            }
        }
    }

    val listState = rememberLazyListState()
    // Follow new entries only while the user is already at (or near) the bottom.
    LaunchedEffect(filtered.size) {
        if (filtered.isNotEmpty()) {
            val last = listState.layoutInfo.visibleItemsInfo.lastOrNull()?.index ?: -1
            if (last >= filtered.size - 3 || last == -1) listState.scrollToItem(filtered.size - 1)
        }
    }

    val topBarHeight = 64.dp + WindowInsets.statusBars.asPaddingValues().calculateTopPadding()

    Column(modifier = Modifier.fillMaxSize()) {
        CollapsibleCommonTopBar(
            title = stringResource(R.string.logs_title),
            collapseFraction = 1f,
            headerHeight = topBarHeight,
            onBackClick = { navController.popBackStack() }
        )

        Row(
            modifier = Modifier.fillMaxWidth().padding(horizontal = 8.dp),
            verticalAlignment = Alignment.CenterVertically
        ) {
            OutlinedTextField(
                value = query,
                onValueChange = { query = it },
                singleLine = true,
                placeholder = { Text(stringResource(R.string.logs_search_hint)) },
                modifier = Modifier.weight(1f).padding(end = 4.dp)
            )
            IconButton(onClick = { copyLogs(context, filtered) }) {
                Icon(Icons.Rounded.ContentCopy, contentDescription = stringResource(R.string.logs_copy))
            }
            IconButton(onClick = { shareLogs(context, filtered) }) {
                Icon(Icons.Rounded.Share, contentDescription = stringResource(R.string.logs_share))
            }
            IconButton(onClick = { AppLogStore.clear() }) {
                Icon(Icons.Rounded.DeleteSweep, contentDescription = stringResource(R.string.logs_clear))
            }
        }

        Row(
            modifier = Modifier.fillMaxWidth().padding(horizontal = 16.dp),
            horizontalArrangement = Arrangement.spacedBy(8.dp)
        ) {
            listOf("All" to Log.DEBUG, "Info" to Log.INFO, "Warn" to Log.WARN, "Error" to Log.ERROR).forEach { (label, p) ->
                FilterChip(
                    selected = minPriority == p,
                    onClick = { minPriority = p },
                    label = { Text(label) }
                )
            }
            FilterChip(
                selected = playbackOnly,
                onClick = { playbackOnly = !playbackOnly },
                label = { Text(stringResource(R.string.logs_filter_playback)) }
            )
        }

        Text(
            text = stringResource(R.string.logs_count, filtered.size, allEntries.size),
            style = MaterialTheme.typography.labelSmall,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
            modifier = Modifier.padding(horizontal = 20.dp, vertical = 6.dp)
        )

        if (filtered.isEmpty()) {
            Text(
                text = stringResource(R.string.logs_empty),
                style = MaterialTheme.typography.bodyMedium,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
                modifier = Modifier.padding(24.dp)
            )
        }

        SelectionContainer(modifier = Modifier.weight(1f)) {
            LazyColumn(
                state = listState,
                contentPadding = PaddingValues(
                    start = 12.dp,
                    end = 12.dp,
                    bottom = MiniPlayerHeight + WindowInsets.navigationBars.asPaddingValues().calculateBottomPadding() + 16.dp
                ),
                modifier = Modifier.fillMaxSize()
            ) {
                items(filtered, key = { it.id }) { entry -> LogRow(entry) }
            }
        }
    }
}

@Composable
private fun LogRow(entry: LogEntry) {
    val color = when (entry.priority) {
        Log.ERROR, Log.ASSERT -> MaterialTheme.colorScheme.error
        Log.WARN -> Color(0xFFE0A100)
        Log.INFO -> MaterialTheme.colorScheme.onSurface
        else -> MaterialTheme.colorScheme.onSurfaceVariant
    }
    Text(
        text = entry.format(),
        color = color,
        fontFamily = FontFamily.Monospace,
        fontSize = 11.sp,
        lineHeight = 14.sp,
        modifier = Modifier
            .fillMaxWidth()
            .background(
                if (entry.fromPreviousSession) MaterialTheme.colorScheme.surfaceContainerLow else Color.Transparent
            )
            .padding(vertical = 3.dp, horizontal = 4.dp)
    )
}

private val playbackKeywords = listOf(
    "player", "playback", "media", "exo", "stream", "navidrome", "telegram", "youtube", "uri", "http", "codec", "decoder", "audio"
)

private fun LogEntry.isPlaybackRelated(): Boolean {
    if (priority >= Log.ERROR) return true
    val haystack = "$tag $message".lowercase()
    return playbackKeywords.any { haystack.contains(it) }
}

private fun copyLogs(context: Context, entries: List<LogEntry>) {
    val text = AppLogStore.exportText(entries).takeLast(MAX_SHARE_CHARS)
    val cm = context.getSystemService(Context.CLIPBOARD_SERVICE) as ClipboardManager
    cm.setPrimaryClip(ClipData.newPlainText("PixelMusic logs", text))
    Toast.makeText(context, R.string.logs_copied, Toast.LENGTH_SHORT).show()
}

private fun shareLogs(context: Context, entries: List<LogEntry>) {
    val text = AppLogStore.exportText(entries).takeLast(MAX_SHARE_CHARS)
    val intent = Intent(Intent.ACTION_SEND).apply {
        type = "text/plain"
        putExtra(Intent.EXTRA_SUBJECT, "PixelMusic logs")
        putExtra(Intent.EXTRA_TEXT, text)
    }
    context.startActivity(Intent.createChooser(intent, null).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK))
}

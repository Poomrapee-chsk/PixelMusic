package com.unshoo.pixelmusic.utils.logging

import android.content.Context
import android.util.Log
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import timber.log.Timber
import java.io.File
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale
import java.util.concurrent.Executors

data class LogEntry(
    val id: Long,
    val timestamp: Long,
    val priority: Int,
    val tag: String,
    val message: String,
    /** True when the entry was restored from the previous app session. */
    val fromPreviousSession: Boolean = false
) {
    val levelLabel: String
        get() = when (priority) {
            Log.VERBOSE -> "V"
            Log.DEBUG -> "D"
            Log.INFO -> "I"
            Log.WARN -> "W"
            Log.ERROR -> "E"
            else -> "A"
        }

    fun format(): String =
        "${TIME_FORMAT.get()!!.format(Date(timestamp))} $levelLabel/$tag: $message"

    private companion object {
        val TIME_FORMAT = object : ThreadLocal<SimpleDateFormat>() {
            override fun initialValue() = SimpleDateFormat("MM-dd HH:mm:ss.SSS", Locale.US)
        }
    }
}

/**
 * In-memory ring buffer of recent log lines, mirrored to a small rotating file so logs survive
 * process death (useful when playback problems end with the app being killed).
 */
object AppLogStore {

    private const val MAX_ENTRIES = 3000
    private const val MAX_MESSAGE_CHARS = 8000
    private const val MAX_FILE_BYTES = 768 * 1024L
    private const val FILE_NAME = "app_log.txt"
    private const val OLD_FILE_NAME = "app_log.old.txt"

    private val lock = Any()
    private val buffer = ArrayDeque<LogEntry>()
    private var nextId = 0L
    private val _entries = MutableStateFlow<List<LogEntry>>(emptyList())
    val entries: StateFlow<List<LogEntry>> = _entries

    private var logFile: File? = null
    private var oldLogFile: File? = null
    private val writer = Executors.newSingleThreadExecutor { r -> Thread(r, "AppLogWriter").apply { isDaemon = true } }

    fun init(context: Context) {
        synchronized(lock) {
            if (logFile != null) return
            val dir = File(context.applicationContext.filesDir, "logs").apply { mkdirs() }
            logFile = File(dir, FILE_NAME)
            oldLogFile = File(dir, OLD_FILE_NAME)
        }
        // Restore the previous session's tail so a crash/kill can be inspected afterwards.
        writer.execute {
            val restored = runCatching { readPersisted() }.getOrDefault(emptyList())
            synchronized(lock) {
                val live = buffer.toList()
                buffer.clear()
                restored.forEach { buffer.addLast(it.copy(id = nextId++)) }
                live.forEach { buffer.addLast(it.copy(id = nextId++)) }
                trim()
                publish()
            }
        }
    }

    fun append(priority: Int, tag: String?, message: String, t: Throwable?) {
        val text = buildString {
            append(message.take(MAX_MESSAGE_CHARS))
            if (t != null) {
                append('\n')
                append(Log.getStackTraceString(t).take(MAX_MESSAGE_CHARS))
            }
        }.trimEnd()
        val entry: LogEntry
        synchronized(lock) {
            entry = LogEntry(nextId++, System.currentTimeMillis(), priority, tag ?: "App", text)
            buffer.addLast(entry)
            trim()
            publish()
        }
        persist(entry)
    }

    fun clear() {
        synchronized(lock) {
            buffer.clear()
            publish()
        }
        writer.execute {
            runCatching { logFile?.delete() }
            runCatching { oldLogFile?.delete() }
        }
    }

    fun exportText(entries: List<LogEntry> = _entries.value): String =
        entries.joinToString("\n") { it.format() }

    private fun trim() {
        while (buffer.size > MAX_ENTRIES) buffer.removeFirst()
    }

    private fun publish() {
        _entries.value = buffer.toList()
    }

    private fun persist(entry: LogEntry) {
        val file = logFile ?: return
        writer.execute {
            runCatching {
                if (file.length() > MAX_FILE_BYTES) {
                    oldLogFile?.let { old ->
                        old.delete()
                        file.renameTo(old)
                    }
                }
                val line = "${entry.timestamp}\t${entry.priority}\t${escape(entry.tag)}\t${escape(entry.message)}\n"
                file.appendText(line)
            }
        }
    }

    private fun readPersisted(): List<LogEntry> {
        val result = ArrayList<LogEntry>()
        for (file in listOfNotNull(oldLogFile, logFile)) {
            if (!file.exists()) continue
            file.forEachLine { line ->
                val parts = line.split('\t', limit = 4)
                if (parts.size == 4) {
                    val ts = parts[0].toLongOrNull()
                    val prio = parts[1].toIntOrNull()
                    if (ts != null && prio != null) {
                        result.add(LogEntry(0, ts, prio, unescape(parts[2]), unescape(parts[3]), fromPreviousSession = true))
                    }
                }
            }
        }
        return result.takeLast(MAX_ENTRIES)
    }

    private fun escape(s: String) = s.replace("\\", "\\\\").replace("\n", "\\n").replace("\t", "\\t").replace("\r", "")

    private fun unescape(s: String): String {
        val sb = StringBuilder(s.length)
        var i = 0
        while (i < s.length) {
            val c = s[i]
            if (c == '\\' && i + 1 < s.length) {
                when (s[i + 1]) {
                    'n' -> sb.append('\n')
                    't' -> sb.append('\t')
                    '\\' -> sb.append('\\')
                    else -> sb.append(s[i + 1])
                }
                i += 2
            } else {
                sb.append(c)
                i++
            }
        }
        return sb.toString()
    }
}

/** Timber tree that feeds [AppLogStore]. */
class AppLogTree(private val minPriority: Int) : Timber.Tree() {
    override fun isLoggable(tag: String?, priority: Int) = priority >= minPriority

    override fun log(priority: Int, tag: String?, message: String, t: Throwable?) {
        AppLogStore.append(priority, tag, message, t)
    }
}

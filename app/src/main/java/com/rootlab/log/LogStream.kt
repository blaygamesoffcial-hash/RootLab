package com.rootlab.log

import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import java.io.File
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale

class LogStream {
    private val _lines = MutableStateFlow<List<String>>(emptyList())
    val lines: StateFlow<List<String>> = _lines
    private val buffer = StringBuilder()

    @Synchronized
    fun write(line: String) {
        val ts = SimpleDateFormat("HH:mm:ss", Locale.US).format(Date())
        val formatted = "[$ts] $line"
        _lines.value = _lines.value + formatted
        buffer.append(formatted).append('\n')
    }

    @Synchronized
    fun clear() { _lines.value = emptyList(); buffer.clear() }

    @Synchronized
    fun export(): String = buffer.toString()

    fun saveToFile(path: String) {
        try {
            val f = File(path)
            f.parentFile?.mkdirs()
            f.writeText(export())
        } catch (t: Throwable) { }
    }
}

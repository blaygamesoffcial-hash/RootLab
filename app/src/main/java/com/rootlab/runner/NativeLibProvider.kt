package com.rootlab.runner

import android.content.Context
import java.io.File

class NativeLibProvider(private val context: Context) {
    private val libDir: File by lazy { File(context.applicationInfo.nativeLibraryDir) }

    fun listAvailable(): List<String> {
        val files = libDir.listFiles() ?: return emptyList()
        return files
            .filter { it.name.startsWith("lib") && it.name.endsWith(".so") }
            .map { it.name.removePrefix("lib").removeSuffix(".so") }
    }

    fun hasBinary(id: String): Boolean {
        val f = File(libDir, "lib$id.so")
        return f.exists() && f.canExecute()
    }

    fun resolve(id: String): File? {
        val f = File(libDir, "lib$id.so")
        if (!f.exists()) return null
        if (!f.canExecute()) {
            try {
                Runtime.getRuntime().exec(arrayOf("chmod", "0755", f.absolutePath)).waitFor()
            } catch (t: Throwable) { return null }
        }
        return if (f.canExecute()) f else null
    }

    fun findReadable(name: String): File? {
        val f = File(libDir, "lib$name.so")
        return if (f.exists() && f.canRead()) f else null
    }

}

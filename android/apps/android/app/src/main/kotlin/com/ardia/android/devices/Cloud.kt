package com.ardia.android.devices

internal enum class CloudResult { Done, Offline, SignedOut, NotFound, Exists, Full, Busy, Failed }

internal class CloudProblem(val result: CloudResult) : Exception(result.name)

internal class CloudFile(val path: String, val revision: String, val changed: Long)

/** The shared folder. Every call throws [CloudProblem] when it doesn't work out. */
internal interface Cloud {
    suspend fun list(): List<CloudFile>
    suspend fun download(path: String): ByteArray
    /** Without [replace], a file that exists already is a problem ([CloudResult.Exists]). */
    suspend fun upload(path: String, body: ByteArray, replace: Boolean)
    suspend fun delete(path: String)
    suspend fun signOut()
}

package com.ardia.android.devices

import com.ardia.android.chatgpt.ChatGPTLoopback
import com.ardia.chatgpt.LoopbackRequest
import java.io.ByteArrayOutputStream
import java.io.IOException
import java.net.InetAddress
import java.net.InetSocketAddress
import java.net.ServerSocket
import java.net.Socket
import java.net.URLDecoder
import kotlinx.coroutines.CompletableDeferred

/** Waits on this phone for Dropbox's page to send the person back. Only the phone itself can reach it. */
internal class SignInReturn private constructor(private val socket: ServerSocket, private val state: String) {
    /** The code from Dropbox, or null when the person said no. */
    val code = CompletableDeferred<String?>()

    private fun listen() {
        while (!socket.isClosed) {
            val client = runCatching { socket.accept() }.getOrNull() ?: return
            runCatching { client.use(::answer) }
        }
    }

    private fun answer(client: Socket) {
        client.soTimeout = CLIENT_DEADLINE_MS
        val answer = read(head(client) ?: return, state)
        val reply = if (answer == null) LoopbackRequest.Reply.NotFound else LoopbackRequest.Reply.Finish(LoopbackRequest.Outcome.Incomplete)
        client.getOutputStream().apply {
            write(ChatGPTLoopback.response(reply, RETURN_URL))
            flush()
        }
        client.shutdownOutput()
        if (answer != null) code.complete(answer.code)
    }

    private fun head(client: Socket): String? {
        val input = client.getInputStream()
        val head = ByteArrayOutputStream()
        val chunk = ByteArray(4096)
        while (head.size() < LARGEST_HEAD) {
            val count = input.read(chunk)
            if (count <= 0) return null
            head.write(chunk, 0, count)
            if ("\r\n\r\n" in head.toString(Charsets.UTF_8.name())) return head.toString(Charsets.UTF_8.name())
        }
        return null
    }

    fun stop() {
        runCatching { socket.close() }
    }

    internal class Answer(val code: String?)

    companion object {
        const val RETURN_URL = "wren-sync://signed-in"
        private const val CLIENT_DEADLINE_MS = 5_000
        private const val LARGEST_HEAD = 16 * 1024

        @Throws(IOException::class)
        fun start(state: String): SignInReturn {
            val socket = ServerSocket()
            socket.reuseAddress = true
            socket.bind(InetSocketAddress(InetAddress.getByName("127.0.0.1"), Dropbox.RETURN_PORT), 8)
            return SignInReturn(socket, state).also { waiting -> Thread({ waiting.listen() }, "wren-sync-sign-in").apply { isDaemon = true }.start() }
        }

        /** What Dropbox answered, or null when the request isn't Dropbox's answer to this sign-in. */
        fun read(head: String, state: String): Answer? {
            val line = head.lineSequence().first().split(' ')
            if (line.size != 3 || line[0] != "GET") return null
            val path = line[1].substringBefore('?')
            if (path != Dropbox.RETURN_PATH) return null
            val query = line[1].substringAfter('?', "").split('&').associate { part ->
                part.substringBefore('=') to runCatching { URLDecoder.decode(part.substringAfter('=', ""), "UTF-8") }.getOrDefault("")
            }
            if (query["state"] != state) return null
            return Answer(query["code"]?.takeIf { it.isNotEmpty() })
        }
    }
}

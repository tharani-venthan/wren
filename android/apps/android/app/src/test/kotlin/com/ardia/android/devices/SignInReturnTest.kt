package com.ardia.android.devices

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Test

class SignInReturnTest {
    @Test
    fun onlyTheAnswerToThisSignInCounts() {
        assertEquals("a b", SignInReturn.read("GET /wren?code=a%20b&state=s1 HTTP/1.1\r\nHost: localhost\r\n\r\n", "s1")?.code)
        val refused = SignInReturn.read("GET /wren?error=access_denied&state=s1 HTTP/1.1\r\n\r\n", "s1")
        assertNotNull(refused)
        assertNull(refused?.code)
        assertNull(SignInReturn.read("GET /wren?code=x&state=other HTTP/1.1\r\n\r\n", "s1"))
        assertNull(SignInReturn.read("GET /favicon.ico HTTP/1.1\r\n\r\n", "s1"))
        assertNull(SignInReturn.read("POST /wren?code=x&state=s1 HTTP/1.1\r\n\r\n", "s1"))
        assertNull(SignInReturn.read("", "s1"))
    }

    @Test
    fun dropboxAnswersAreUnderstood() {
        assertEquals(CloudResult.Done, Dropbox.resultOf(200, ""))
        assertEquals(CloudResult.SignedOut, Dropbox.resultOf(401, "expired_access_token"))
        assertEquals(CloudResult.SignedOut, Dropbox.resultOf(400, """{"error":"invalid_grant"}"""))
        assertEquals(CloudResult.NotFound, Dropbox.resultOf(409, """{"error_summary":"path/not_found/.."}"""))
        assertEquals(CloudResult.Exists, Dropbox.resultOf(409, """{"error_summary":"path/conflict/file/.."}"""))
        assertEquals(CloudResult.Full, Dropbox.resultOf(409, """{"error_summary":"path/insufficient_space/.."}"""))
        assertEquals(CloudResult.Busy, Dropbox.resultOf(429, ""))
        assertEquals(CloudResult.Failed, Dropbox.resultOf(400, "bad"))
    }
}

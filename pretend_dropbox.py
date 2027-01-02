"""A pretend Dropbox for tests: the few calls Wren makes, answered from memory."""
import base64, hashlib, json, threading, time, urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


class PretendDropbox:
    def __init__(self, port=0):
        self.files, self.asked, self.codes, self.tokens = {}, [], {}, set()
        self.trouble = []  # (part of the address, how many to let through first, how to answer)
        self.revision, self.lock, box = 0, threading.Lock(), self

        class Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, *a): pass

            def reply(self, status, body=b"", kind="application/json", **headers):
                if not isinstance(body, bytes): body = json.dumps(body).encode()
                self.send_response(status); self.send_header("Content-Type", kind); self.send_header("Content-Length", str(len(body)))
                for k, v in headers.items(): self.send_header(k, v)
                self.end_headers(); self.wfile.write(body)

            def do_GET(self):
                url = urllib.parse.urlparse(self.path); q = dict(urllib.parse.parse_qsl(url.query))
                if url.path != "/oauth2/authorize": return self.reply(404)
                box.asked.append("authorize")
                ok = q.get("code_challenge_method") == "S256" and q.get("response_type") == "code" and q.get("token_access_type") == "offline"
                if not ok or q.get("redirect_uri") != "http://localhost:47613/wren": return self.reply(400, b"bad sign-in")
                # Asked for everything ticked, the real one shuts out personal accounts when that holds a team permission.
                if sorted(q.get("scope", "").split()) != ["files.content.read", "files.content.write", "files.metadata.read"]: return self.reply(400, b"Please sign in with a work account.")
                code = f"code{len(box.codes) + 1}"; box.codes[code] = q["code_challenge"]
                self.reply(302, b"", Location=q["redirect_uri"] + "?" + urllib.parse.urlencode({"code": code, "state": q["state"]}))

            def do_POST(self):
                body = self.rfile.read(int(self.headers.get("Content-Length") or 0)); path = self.path
                # A line that was still open doesn't get an answer either.
                if box.is_down: self.close_connection = True; return
                with box.lock:
                    box.asked.append(path)
                    for t in list(box.trouble):
                        if t[0] in path:
                            if t[1] > 0: t[1] -= 1; continue
                            box.trouble.remove(t); return self.reply(t[2], {"error_summary": "too_many_requests/"})
                    self.answer(path, body)

            def answer(self, path, body):
                if path == "/oauth2/token":
                    q = dict(urllib.parse.parse_qsl(body.decode()))
                    if q.get("client_id") != "test": return self.reply(400, {"error": "invalid_client_id"})
                    if q["grant_type"] == "authorization_code":
                        want = box.codes.pop(q["code"], None)
                        got = base64.urlsafe_b64encode(hashlib.sha256(q["code_verifier"].encode()).digest()).decode().rstrip("=")
                        if want != got: return self.reply(400, {"error": "invalid_grant"})
                        token = f"refresh{len(box.tokens) + 1}-{time.time()}"; box.tokens.add(token)
                        return self.reply(200, {"refresh_token": token, "access_token": "a:" + token, "expires_in": 14400})
                    if q["refresh_token"] not in box.tokens: return self.reply(400, {"error": "invalid_grant"})
                    return self.reply(200, {"access_token": "a:" + q["refresh_token"], "expires_in": 14400})
                token = (self.headers.get("Authorization") or "").removeprefix("Bearer a:")
                if token not in box.tokens: return self.reply(401, {"error_summary": "invalid_access_token/"})
                if path == "/2/auth/token/revoke":
                    box.tokens.discard(token); return self.reply(200, b"null")
                if path.startswith("/2/files/list_folder"):
                    q = json.loads(body); at = int(q.get("cursor") or 0); names = sorted(box.files)
                    if "cursor" not in q and (q.get("path") != "" or not q.get("recursive")): return self.reply(400, b"bad list")
                    entries = [{".tag": "folder", "path_lower": "/v1", "name": "v1", "id": "id:1"}] if at == 0 else []
                    # Three at a time, so that asking for more is tested too.
                    entries += [{".tag": "file", "path_lower": n, "rev": str(box.files[n][1]), "server_modified": box.files[n][2]} for n in names[at:at + 3]]
                    return self.reply(200, {"entries": entries, "cursor": str(at + 3), "has_more": at + 3 < len(names)})
                if path == "/2/files/delete_v2":
                    name = json.loads(body)["path"].lower()
                    if name not in box.files: return self.reply(409, {"error_summary": "path_lookup/not_found/"})
                    del box.files[name]; return self.reply(200, {"metadata": {}})
                arg = json.loads(self.headers["Dropbox-API-Arg"]); name = arg["path"].lower()
                if path == "/2/files/download":
                    if name not in box.files: return self.reply(409, {"error_summary": "path/not_found/"})
                    return self.reply(200, box.files[name][0], "application/octet-stream")
                if path == "/2/files/upload":
                    if arg["mode"] == "add" and name in box.files: return self.reply(409, {"error_summary": "path/conflict/file/"})
                    box.revision += 1
                    box.files[name] = (body, box.revision, time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()))
                    return self.reply(200, {"path_lower": name, "rev": str(box.revision)})
                self.reply(404)

        self.handler, self.port = Handler, port
        self.up()

    is_down = False

    def up(self):
        self.is_down = False
        ThreadingHTTPServer.allow_reuse_address = True
        self.server = ThreadingHTTPServer(("127.0.0.1", self.port), self.handler); self.port = self.server.server_address[1]
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def down(self):
        self.is_down = True; self.server.shutdown(); self.server.server_close()


def secret_of(words):
    """Independent of Wren's own code: 12 words of 11 bits, the last 4 a check."""
    known = open(__file__.replace("pretend_dropbox.py", "words.txt")).read().split()
    bits = "".join(f"{known.index(w):011b}" for w in words)
    secret = int(bits[:128], 2).to_bytes(16, "big")
    assert f"{hashlib.sha256(secret).digest()[0]:08b}"[:4] == bits[128:], "the words' own check doesn't match"
    return secret


def unlock(words, name, sealed):
    import gzip
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    from cryptography.hazmat.primitives.kdf.hkdf import HKDF
    key = HKDF(hashes.SHA256(), 32, b"wren-sync-1", b"files").derive(secret_of(words))
    assert sealed[:5] == b"WREN1"
    return gzip.decompress(AESGCM(key).decrypt(sealed[5:17], sealed[17:], name.encode())).decode()


def lock(words, name, text):
    """What another device would have put there."""
    import gzip, os
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    from cryptography.hazmat.primitives.kdf.hkdf import HKDF
    key, nonce = HKDF(hashes.SHA256(), 32, b"wren-sync-1", b"files").derive(secret_of(words)), os.urandom(12)
    return b"WREN1" + nonce + AESGCM(key).encrypt(nonce, gzip.compress(text.encode()), name.encode())

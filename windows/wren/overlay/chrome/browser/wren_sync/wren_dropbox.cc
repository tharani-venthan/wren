// Copyright 2026 The Wren Authors
// Use of this source code is governed by a BSD-style license that can be
// found in the LICENSE file.

#include "chrome/browser/wren_sync/wren_dropbox.h"

#include <optional>
#include <utility>

#include "base/base64url.h"
#include "base/command_line.h"
#include "base/functional/bind.h"
#include "base/json/json_reader.h"
#include "base/json/json_writer.h"
#include "base/strings/escape.h"
#include "base/strings/strcat.h"
#include "components/helium_services/wren_addresses.h"
#include "crypto/hash.h"
#include "crypto/random.h"
#include "net/base/load_flags.h"
#include "net/base/net_errors.h"
#include "net/base/url_util.h"
#include "net/http/http_request_headers.h"
#include "net/http/http_response_headers.h"
#include "net/traffic_annotation/network_traffic_annotation.h"
#include "services/network/public/cpp/resource_request.h"
#include "services/network/public/cpp/shared_url_loader_factory.h"
#include "services/network/public/cpp/simple_url_loader.h"
#include "services/network/public/mojom/url_response_head.mojom.h"

namespace wren_sync {

namespace {

constexpr net::NetworkTrafficAnnotationTag kTrafficAnnotation =
    net::DefineNetworkTrafficAnnotation("wren_dropbox_sync", R"(
      semantics {
        sender: "Wren sync"
        description:
          "Keeps bookmarks, pinned tabs, settings and the list of open tabs the "
          "same on a person's devices, through their own Dropbox. Everything "
          "but the sign-in is encrypted on the device first."
        trigger: "Something changed, or a few minutes passed, after the person "
          "connected Dropbox in settings."
        data: "Encrypted files."
        destination: OTHER
        destination_other: "Dropbox"
      }
      policy {
        cookies_allowed: NO
        setting: "Off until the person connects Dropbox in settings."
        policy_exception_justification: "Off by default."
      })");

// Tests use a pretend Dropbox on this computer.
constexpr char kTestServerSwitch[] = "wren-sync-test-server";
constexpr char kReturnAddress[] = "http://localhost:47613/wren";
constexpr size_t kMaxFileBytes = 32 * 1024 * 1024;

GURL TestServer() {
  const GURL server(
      base::CommandLine::ForCurrentProcess()->GetSwitchValueASCII(
          kTestServerSwitch));
  return server.is_valid() && net::IsLocalhost(server) ? server : GURL();
}

std::string AppKey() {
  return TestServer().is_valid() ? "test"
                                 : std::string(wren::kDropboxAppKey);
}

GURL Address(std::string_view host, std::string_view path) {
  const GURL test = TestServer();
  return test.is_valid() ? test.Resolve(path)
                         : GURL(base::StrCat({"https://", host, path}));
}

std::string RandomText() {
  uint8_t bytes[32];
  crypto::RandBytes(bytes);
  std::string text;
  base::Base64UrlEncode(bytes, base::Base64UrlEncodePolicy::OMIT_PADDING,
                        &text);
  return text;
}

std::string Form(
    std::initializer_list<std::pair<std::string_view, std::string_view>> pairs) {
  std::string body;
  for (const auto& [name, value] : pairs) {
    base::StrAppend(&body, {body.empty() ? "" : "&", name, "=",
                            base::EscapeUrlEncodedData(value, true)});
  }
  return body;
}

// Dropbox reads this header as text, so it must be plain ASCII. Wren's file
// names are.
std::string Header(base::DictValue value) {
  return base::WriteJson(value).value_or("{}");
}

Dropbox::Result ResultOf(int net_error, int status, const std::string& body) {
  if (status == 0) {
    return net_error == net::ERR_INSUFFICIENT_RESOURCES
               ? Dropbox::Result::kFailed
               : Dropbox::Result::kOffline;
  }
  if (status >= 200 && status < 300) {
    return Dropbox::Result::kDone;
  }
  if (status == 401 || (status == 400 &&
                        body.find("invalid_grant") != std::string::npos)) {
    return Dropbox::Result::kSignedOut;
  }
  if (status == 409) {
    if (body.find("not_found") != std::string::npos) {
      return Dropbox::Result::kNotFound;
    }
    if (body.find("insufficient_space") != std::string::npos) {
      return Dropbox::Result::kFull;
    }
    if (body.find("conflict") != std::string::npos) {
      return Dropbox::Result::kExists;
    }
    if (body.find("too_many_write_operations") != std::string::npos) {
      return Dropbox::Result::kBusy;
    }
  }
  if (status == 429 || status >= 500) {
    return Dropbox::Result::kBusy;
  }
  return Dropbox::Result::kFailed;
}

}  // namespace

Dropbox::SignIn::SignIn() = default;
Dropbox::SignIn::SignIn(const SignIn&) = default;
Dropbox::SignIn& Dropbox::SignIn::operator=(const SignIn&) = default;
Dropbox::SignIn::~SignIn() = default;

Dropbox::Dropbox(scoped_refptr<network::SharedURLLoaderFactory> loaders)
    : loaders_(std::move(loaders)) {}
Dropbox::~Dropbox() = default;

// static
bool Dropbox::IsAvailable() {
  return !AppKey().empty();
}

// static
bool Dropbox::IsReturnAddress(const GURL& url) {
  const GURL address(kReturnAddress);
  return url.SchemeIs("http") && url.GetHost() == address.GetHost() &&
         url.IntPort() == address.IntPort() &&
         url.GetPath() == address.GetPath();
}

// static
Dropbox::SignIn Dropbox::NewSignIn() {
  SignIn sign_in;
  sign_in.verifier = RandomText();
  sign_in.state = RandomText();
  std::string challenge;
  base::Base64UrlEncode(
      crypto::hash::Sha256(base::as_byte_span(sign_in.verifier)),
      base::Base64UrlEncodePolicy::OMIT_PADDING, &challenge);
  GURL page = Address("www.dropbox.com", "/oauth2/authorize");
  for (const auto& [name, value] :
       std::initializer_list<std::pair<std::string_view, std::string>>{
           {"client_id", AppKey()},
           {"response_type", "code"},
           {"redirect_uri", kReturnAddress},
           {"token_access_type", "offline"},
           // Only what Wren uses. Without this Dropbox asks for everything
           // ticked for the app, and a team permission shuts out people with a
           // personal account.
           {"scope",
            "files.metadata.read files.content.read files.content.write"},
           {"code_challenge", challenge},
           {"code_challenge_method", "S256"},
           {"state", sign_in.state}}) {
    page = net::AppendQueryParameter(page, name, value);
  }
  sign_in.page = page;
  return sign_in;
}

void Dropbox::FinishSignIn(const SignIn& sign_in,
                           const std::string& code,
                           TokenCallback callback) {
  auto request = std::make_unique<network::ResourceRequest>();
  request->url = Address("api.dropboxapi.com", "/oauth2/token");
  Send(std::move(request),
       Form({{"grant_type", "authorization_code"},
             {"code", code},
             {"client_id", AppKey()},
             {"redirect_uri", kReturnAddress},
             {"code_verifier", sign_in.verifier}}),
       "application/x-www-form-urlencoded",
       base::BindOnce(
           [](TokenCallback callback, Reply reply) {
             std::optional<base::DictValue> dict = base::JSONReader::ReadDict(
                 reply.body, base::JSON_PARSE_RFC);
             const std::string* token =
                 dict ? dict->FindString("refresh_token") : nullptr;
             if (reply.result == Result::kDone && !token) {
               reply.result = Result::kFailed;
             }
             std::move(callback).Run(reply.result,
                                     token ? *token : std::string());
           },
           std::move(callback)));
}

void Dropbox::SetToken(const std::string& token) {
  token_ = token;
  access_.clear();
}

void Dropbox::List(ListCallback callback) {
  ListMore({}, std::string(), std::move(callback));
}

void Dropbox::ListMore(std::vector<File> so_far,
                       std::string cursor,
                       ListCallback callback) {
  base::DictValue query;
  if (cursor.empty()) {
    query.Set("path", "");
    query.Set("recursive", true);
    query.Set("limit", 1000);
  } else {
    query.Set("cursor", cursor);
  }
  Ask(cursor.empty() ? "/2/files/list_folder"
                     : "/2/files/list_folder/continue",
      std::move(query),
      base::BindOnce(&Dropbox::OnListed, weak_factory_.GetWeakPtr(),
                     std::move(so_far), std::move(callback)));
}

void Dropbox::OnListed(std::vector<File> so_far,
                       ListCallback callback,
                       Reply reply) {
  std::optional<base::DictValue> dict =
      base::JSONReader::ReadDict(reply.body, base::JSON_PARSE_RFC);
  const base::ListValue* entries = dict ? dict->FindList("entries") : nullptr;
  if (reply.result == Result::kDone && !entries) {
    reply.result = Result::kFailed;
  }
  if (reply.result != Result::kDone) {
    std::move(callback).Run(reply.result, {});
    return;
  }
  for (const base::Value& entry : *entries) {
    const base::DictValue* file = entry.GetIfDict();
    const std::string* tag = file ? file->FindString(".tag") : nullptr;
    const std::string* path = file ? file->FindString("path_lower") : nullptr;
    const std::string* revision = file ? file->FindString("rev") : nullptr;
    if (!tag || *tag != "file" || !path || !revision) {
      continue;
    }
    File found;
    found.path = *path;
    found.revision = *revision;
    if (const std::string* changed = file->FindString("server_modified")) {
      std::ignore = base::Time::FromUTCString(changed->c_str(), &found.changed);
    }
    so_far.push_back(std::move(found));
  }
  const std::string* cursor = dict->FindString("cursor");
  if (dict->FindBool("has_more").value_or(false) && cursor &&
      so_far.size() < 5000) {
    ListMore(std::move(so_far), *cursor, std::move(callback));
    return;
  }
  std::move(callback).Run(Result::kDone, std::move(so_far));
}

void Dropbox::Download(const std::string& path, DownloadCallback callback) {
  WithAccess(base::BindOnce(
      [](base::WeakPtr<Dropbox> self, std::string path,
         DownloadCallback callback, Result result) {
        if (!self || result != Result::kDone) {
          std::move(callback).Run(result, std::string());
          return;
        }
        auto request = std::make_unique<network::ResourceRequest>();
        request->url =
            Address("content.dropboxapi.com", "/2/files/download");
        request->headers.SetHeader("Dropbox-API-Arg",
                                   Header(base::DictValue().Set("path", path)));
        self->Send(std::move(request), std::string(), "text/plain",
                   base::BindOnce(
                       [](DownloadCallback callback, Reply reply) {
                         std::move(callback).Run(reply.result,
                                                 std::move(reply.body));
                       },
                       std::move(callback)));
      },
      weak_factory_.GetWeakPtr(), path, std::move(callback)));
}

void Dropbox::Upload(const std::string& path,
                     std::string body,
                     bool replace,
                     DoneCallback callback) {
  WithAccess(base::BindOnce(
      [](base::WeakPtr<Dropbox> self, std::string path, std::string body,
         bool replace, DoneCallback callback, Result result) {
        if (!self || result != Result::kDone) {
          std::move(callback).Run(result);
          return;
        }
        auto request = std::make_unique<network::ResourceRequest>();
        request->url = Address("content.dropboxapi.com", "/2/files/upload");
        request->headers.SetHeader(
            "Dropbox-API-Arg",
            Header(base::DictValue()
                       .Set("path", path)
                       .Set("mode", replace ? "overwrite" : "add")
                       .Set("strict_conflict", !replace)
                       // No notifications on the person's phone.
                       .Set("mute", true)));
        self->Send(std::move(request), std::move(body),
                   "application/octet-stream",
                   base::BindOnce(
                       [](DoneCallback callback, Reply reply) {
                         std::move(callback).Run(reply.result);
                       },
                       std::move(callback)));
      },
      weak_factory_.GetWeakPtr(), path, std::move(body), replace,
      std::move(callback)));
}

void Dropbox::Delete(const std::string& path, DoneCallback callback) {
  Ask("/2/files/delete_v2", base::DictValue().Set("path", path),
      base::BindOnce(
          [](DoneCallback callback, Reply reply) {
            std::move(callback).Run(reply.result);
          },
          std::move(callback)));
}

void Dropbox::Revoke(DoneCallback callback) {
  Ask("/2/auth/token/revoke", base::DictValue(),
      base::BindOnce(
          [](DoneCallback callback, Reply reply) {
            std::move(callback).Run(reply.result);
          },
          std::move(callback)));
}

void Dropbox::Ask(const std::string& method,
                  base::DictValue query,
                  ReplyCallback done) {
  WithAccess(base::BindOnce(
      [](base::WeakPtr<Dropbox> self, std::string method,
         base::DictValue query, ReplyCallback done, Result result) {
        if (!self || result != Result::kDone) {
          std::move(done).Run(Reply{.result = result});
          return;
        }
        auto request = std::make_unique<network::ResourceRequest>();
        request->url = Address("api.dropboxapi.com", method);
        self->Send(std::move(request),
                   query.empty() ? "null" : Header(std::move(query)),
                   "application/json", std::move(done));
      },
      weak_factory_.GetWeakPtr(), method, std::move(query), std::move(done)));
}

void Dropbox::WithAccess(base::OnceCallback<void(Result)> then) {
  if (token_.empty()) {
    std::move(then).Run(Result::kSignedOut);
    return;
  }
  if (!access_.empty() && base::Time::Now() < access_ends_) {
    std::move(then).Run(Result::kDone);
    return;
  }
  access_.clear();
  waiting_for_access_.push_back(std::move(then));
  if (waiting_for_access_.size() > 1) {
    return;
  }
  auto request = std::make_unique<network::ResourceRequest>();
  request->url = Address("api.dropboxapi.com", "/oauth2/token");
  Send(std::move(request),
       Form({{"grant_type", "refresh_token"},
             {"refresh_token", token_},
             {"client_id", AppKey()}}),
       "application/x-www-form-urlencoded",
       base::BindOnce(&Dropbox::OnAccess, weak_factory_.GetWeakPtr()));
}

void Dropbox::OnAccess(Reply reply) {
  if (reply.result == Result::kDone) {
    std::optional<base::DictValue> dict =
        base::JSONReader::ReadDict(reply.body, base::JSON_PARSE_RFC);
    const std::string* access =
        dict ? dict->FindString("access_token") : nullptr;
    if (access) {
      access_ = *access;
      // A minute early, so it doesn't run out on the way.
      access_ends_ =
          base::Time::Now() +
          base::Seconds(dict->FindDouble("expires_in").value_or(0) - 60);
    } else {
      reply.result = Result::kFailed;
    }
  }
  std::vector<base::OnceCallback<void(Result)>> waiting =
      std::exchange(waiting_for_access_, {});
  base::WeakPtr<Dropbox> self = weak_factory_.GetWeakPtr();
  for (base::OnceCallback<void(Result)>& then : waiting) {
    std::move(then).Run(reply.result);
    if (!self) {
      return;
    }
  }
}

void Dropbox::Send(std::unique_ptr<network::ResourceRequest> request,
                   std::string body,
                   const char* type,
                   ReplyCallback done) {
  request->method = net::HttpRequestHeaders::kPostMethod;
  request->credentials_mode = network::mojom::CredentialsMode::kOmit;
  request->load_flags = net::LOAD_DISABLE_CACHE;
  if (!access_.empty()) {
    request->headers.SetHeader(net::HttpRequestHeaders::kAuthorization,
                               base::StrCat({"Bearer ", access_}));
  }
  auto loader =
      network::SimpleURLLoader::Create(std::move(request), kTrafficAnnotation);
  loader->SetAllowHttpErrorResults(true);
  loader->SetTimeoutDuration(base::Seconds(90));
  loader->AttachStringForUpload(std::move(body), type);
  running_.push_front(std::move(loader));
  auto it = running_.begin();
  (*it)->DownloadToString(
      loaders_.get(),
      base::BindOnce(&Dropbox::OnReply, weak_factory_.GetWeakPtr(), it,
                     std::move(done)),
      kMaxFileBytes);
}

void Dropbox::OnReply(
    std::list<std::unique_ptr<network::SimpleURLLoader>>::iterator it,
    ReplyCallback done,
    std::optional<std::string> body) {
  const std::unique_ptr<network::SimpleURLLoader> loader = std::move(*it);
  running_.erase(it);
  int status = 0;
  if (loader->ResponseInfo() && loader->ResponseInfo()->headers) {
    status = loader->ResponseInfo()->headers->response_code();
  }
  Reply reply;
  reply.body = std::move(body).value_or(std::string());
  reply.result = ResultOf(loader->NetError(), status, reply.body);
  if (reply.result == Result::kDone && loader->NetError() != net::OK) {
    // The answer started well but didn't arrive whole.
    reply.result = Result::kOffline;
  }
  if (status == 401) {
    // The short-lived token was refused, so the next try gets a new one.
    access_.clear();
  }
  std::move(done).Run(std::move(reply));
}

}  // namespace wren_sync

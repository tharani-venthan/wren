// Copyright 2026 The Wren Authors
// Use of this source code is governed by a BSD-style license that can be
// found in the LICENSE file.

#ifndef CHROME_BROWSER_WREN_SYNC_WREN_DROPBOX_H_
#define CHROME_BROWSER_WREN_SYNC_WREN_DROPBOX_H_

#include <list>
#include <memory>
#include <string>
#include <string_view>
#include <vector>

#include "base/functional/callback.h"
#include "base/memory/scoped_refptr.h"
#include "base/memory/weak_ptr.h"
#include "base/time/time.h"
#include "base/values.h"
#include "url/gurl.h"

namespace network {
class SharedURLLoaderFactory;
class SimpleURLLoader;
struct ResourceRequest;
}  // namespace network

namespace wren_sync {

// Reads and writes files in Wren's own folder of someone's Dropbox. Wren can't
// see anything outside that folder.
class Dropbox {
 public:
  enum class Result {
    kDone,
    kOffline,    // No answer.
    kSignedOut,  // Wren isn't allowed in any more.
    kFull,       // No room left.
    kBusy,       // Asked to slow down.
    kNotFound,
    kExists,  // Only for an upload that must not replace anything.
    kFailed,
  };

  struct File {
    std::string path;
    std::string revision;
    base::Time changed;
  };

  struct SignIn {
    SignIn();
    SignIn(const SignIn&);
    SignIn& operator=(const SignIn&);
    ~SignIn();

    GURL page;
    std::string verifier;
    std::string state;
  };

  explicit Dropbox(scoped_refptr<network::SharedURLLoaderFactory> loaders);
  Dropbox(const Dropbox&) = delete;
  Dropbox& operator=(const Dropbox&) = delete;
  ~Dropbox();

  // Whether this build of Wren is registered with Dropbox.
  static bool IsAvailable();

  // Dropbox sends the browser here after signing in. Nothing listens at this
  // address; Wren sees the tab go there and stops it.
  static bool IsReturnAddress(const GURL& url);

  static SignIn NewSignIn();
  using TokenCallback = base::OnceCallback<void(Result, std::string token)>;
  void FinishSignIn(const SignIn& sign_in,
                    const std::string& code,
                    TokenCallback callback);

  // The lasting token that FinishSignIn() gave.
  void SetToken(const std::string& token);

  using ListCallback = base::OnceCallback<void(Result, std::vector<File>)>;
  void List(ListCallback callback);
  using DownloadCallback = base::OnceCallback<void(Result, std::string body)>;
  void Download(const std::string& path, DownloadCallback callback);
  using DoneCallback = base::OnceCallback<void(Result)>;
  void Upload(const std::string& path,
              std::string body,
              bool replace,
              DoneCallback callback);
  void Delete(const std::string& path, DoneCallback callback);
  // Tells Dropbox to forget this device's sign-in.
  void Revoke(DoneCallback callback);

 private:
  struct Reply {
    Result result = Result::kFailed;
    std::string body;
  };
  using ReplyCallback = base::OnceCallback<void(Reply)>;

  void Ask(const std::string& method, base::DictValue query, ReplyCallback done);
  void WithAccess(base::OnceCallback<void(Result)> then);
  void OnAccess(Reply reply);
  void Send(std::unique_ptr<network::ResourceRequest> request,
            std::string body,
            const char* type,
            ReplyCallback done);
  void OnReply(std::list<std::unique_ptr<network::SimpleURLLoader>>::iterator it,
               ReplyCallback done,
               std::optional<std::string> body);
  void ListMore(std::vector<File> so_far,
                std::string cursor,
                ListCallback callback);
  void OnListed(std::vector<File> so_far, ListCallback callback, Reply reply);

  const scoped_refptr<network::SharedURLLoaderFactory> loaders_;
  std::string token_;
  // Good for a few hours.
  std::string access_;
  base::Time access_ends_;
  std::vector<base::OnceCallback<void(Result)>> waiting_for_access_;
  std::list<std::unique_ptr<network::SimpleURLLoader>> running_;
  base::WeakPtrFactory<Dropbox> weak_factory_{this};
};

}  // namespace wren_sync

#endif  // CHROME_BROWSER_WREN_SYNC_WREN_DROPBOX_H_

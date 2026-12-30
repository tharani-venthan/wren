// Copyright 2026 The Wren Authors
// Use of this source code is governed by a BSD-style license that can be
// found in the LICENSE file.

#ifndef CHROME_BROWSER_WREN_SYNC_WREN_SYNC_SERVICE_H_
#define CHROME_BROWSER_WREN_SYNC_WREN_SYNC_SERVICE_H_

#include <map>
#include <memory>
#include <optional>
#include <set>
#include <string>
#include <vector>

#include "base/callback_list.h"
#include "base/files/file_path.h"
#include "base/memory/raw_ptr.h"
#include "base/memory/scoped_refptr.h"
#include "base/memory/weak_ptr.h"
#include "base/scoped_observation.h"
#include "base/task/sequenced_task_runner.h"
#include "base/time/time.h"
#include "base/timer/timer.h"
#include "base/values.h"
#include "chrome/browser/wren_sync/wren_dropbox.h"
#include "chrome/browser/wren_sync/wren_sync_box.h"
#include "chrome/browser/wren_sync/wren_sync_core.h"
#include "components/bookmarks/browser/base_bookmark_model_observer.h"
#include "components/bookmarks/browser/bookmark_model.h"
#include "components/keyed_service/core/keyed_service.h"
#include "components/prefs/pref_change_registrar.h"

class GURL;
class Profile;

namespace content {
class WebContents;
}  // namespace content

namespace helium_pins {
class HeliumPinsService;
}  // namespace helium_pins

namespace os_crypt_async {
class Encryptor;
}  // namespace os_crypt_async

namespace user_prefs {
class PrefRegistrySyncable;
}  // namespace user_prefs

namespace wren_sync {

// Keeps this profile the same as the person's other devices, through encrypted
// files in their own Dropbox (see wren_sync_core.h for how). It does nothing
// until they connect Dropbox on the devices page.
class WrenSyncService : public KeyedService,
                        public bookmarks::BaseBookmarkModelObserver {
 public:
  enum class Stage {
    kOff,
    // Waiting for the person on Dropbox's own page, or for Dropbox.
    kConnecting,
    // Another device already syncs: its 12 words are needed.
    kNeedsWords,
    // This is the first device: the person should keep these 12 words.
    kNewWords,
    kOn,
    // It was on, but Dropbox doesn't let Wren in any more.
    kSignedOut,
  };

  WrenSyncService(Profile* profile,
                  bookmarks::BookmarkModel* bookmarks,
                  helium_pins::HeliumPinsService* pins);
  WrenSyncService(const WrenSyncService&) = delete;
  WrenSyncService& operator=(const WrenSyncService&) = delete;
  ~WrenSyncService() override;

  static void RegisterProfilePrefs(user_prefs::PrefRegistrySyncable* registry);

  // For the devices page.
  base::DictValue GetState() const;
  base::CallbackListSubscription OnChanged(base::RepeatingClosure callback);

  // Opens Dropbox's page in a tab. `opener` is shown again afterwards.
  void Connect(content::WebContents* opener);
  // The sign-in tab came back, or was closed (an empty address).
  void OnSignInReturned(const GURL& url);
  // Returns whether these are the words of the other devices.
  bool UseWords(const std::string& words);
  void WordsAreKept();
  // The words again, to add another device. Empty unless sync is on.
  std::vector<std::string> GetWords() const;

  void SyncNow();
  void RenameDevice(const std::string& id, const std::string& name);
  // Takes a device off the list. It stops syncing the next time it's online.
  void RemoveDevice(const std::string& id);
  // Stops syncing on this device. Everything stays where it is.
  void Disconnect();

  // KeyedService:
  void Shutdown() override;

  // bookmarks::BaseBookmarkModelObserver:
  void BookmarkModelChanged() override;
  void BookmarkModelLoaded(bool ids_reassigned) override;
  void BookmarkModelBeingDeleted() override;

 private:
  struct Pending;

  void SetStage(Stage stage, const std::string& problem = std::string());
  void Notify();
  void OnEncryptor(scoped_refptr<os_crypt_async::Encryptor> encryptor);
  void OnToken(Dropbox::Result result, std::string token);
  void OnFirstList(Dropbox::Result result, std::vector<Dropbox::File> files);
  void OnVault(Dropbox::Result result, std::string body);
  void OnVaultMade(Dropbox::Result result);
  void TurnOn();
  void SaveSecrets();
  void LoadMemory();
  void OnMemory(std::optional<base::DictValue> memory);
  void SaveMemory();
  void StartWatching();
  void StopWatching();

  void ScheduleSync(base::TimeDelta delay);
  void OnTick();
  void Run();
  void OnListed(Dropbox::Result result, std::vector<Dropbox::File> files);
  void DownloadNext();
  void OnDownloaded(Dropbox::File file,
                    Dropbox::Result result,
                    std::string body);
  void Apply();
  // Compares, merges and applies one kind of data.
  void ApplyKind(const std::string& kind, int64_t now);
  // Queues this device's copy of `kind` if it changed since the last upload.
  void QueueUpload(const std::string& kind, base::DictValue content);
  void UploadNext();
  void OnUploaded(std::string name,
                  std::string fingerprint,
                  Dropbox::Result result);
  void Finish(Dropbox::Result result);

  // Tells the other devices that this one stops, and signs out.
  void Leave();
  std::string NameOf(const std::string& kind) const;

  const raw_ptr<Profile> profile_;
  raw_ptr<bookmarks::BookmarkModel> bookmarks_;
  raw_ptr<helium_pins::HeliumPinsService> pins_;
  const base::FilePath memory_file_;
  const scoped_refptr<base::SequencedTaskRunner> disk_;
  Dropbox dropbox_;
  scoped_refptr<os_crypt_async::Encryptor> encryptor_;

  Stage stage_ = Stage::kOff;
  std::string problem_;
  std::string token_;
  std::optional<Secret> secret_;
  std::optional<Key> key_;
  std::string device_;
  // Connecting.
  std::optional<Dropbox::SignIn> sign_in_;
  std::string vault_;
  base::WeakPtr<content::WebContents> opener_;

  // What was last synced, by kind. Kept on disk.
  std::map<std::string, Items> state_;
  // Kinds that this device has joined. The first time is different.
  std::set<std::string> joined_;
  // Revisions of the others' files that were read, and fingerprints of the
  // files this device wrote, by name.
  std::map<std::string, std::string> read_;
  std::map<std::string, std::string> written_;
  // The others' open tabs, and when each device last synced, by device.
  std::map<std::string, base::ListValue> open_tabs_;
  std::map<std::string, base::Time> seen_;
  bool has_memory_ = false;

  // The sync that is running.
  bool running_ = false;
  bool again_ = false;
  std::unique_ptr<Pending> pending_;
  bool applying_ = false;
  base::Time last_sync_;
  base::Time last_try_;
  int busy_count_ = 0;

  PrefChangeRegistrar prefs_changed_;
  base::ScopedObservation<bookmarks::BookmarkModel,
                          bookmarks::BookmarkModelObserver>
      bookmarks_changed_{this};
  base::OneShotTimer soon_;
  base::RepeatingTimer tick_;
  base::RepeatingClosureList changed_;
  base::WeakPtrFactory<WrenSyncService> weak_factory_{this};
};

}  // namespace wren_sync

#endif  // CHROME_BROWSER_WREN_SYNC_WREN_SYNC_SERVICE_H_

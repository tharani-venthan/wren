// Copyright 2026 The Wren Authors
// Use of this source code is governed by a BSD-style license that can be
// found in the LICENSE file.

#include "chrome/browser/wren_sync/wren_sync_service.h"

#include <algorithm>
#include <array>
#include <utility>

#include "base/auto_reset.h"
#include "base/barrier_callback.h"
#include "base/base64.h"
#include "base/files/file_util.h"
#include "base/files/important_file_writer.h"
#include "base/functional/bind.h"
#include "base/json/json_reader.h"
#include "base/json/json_writer.h"
#include "base/strings/strcat.h"
#include "base/strings/string_number_conversions.h"
#include "base/strings/string_split.h"
#include "base/strings/string_util.h"
#include "base/system/sys_info.h"
#include "base/task/thread_pool.h"
#include "base/uuid.h"
#include "base/version_info/version_info.h"
#include "build/build_config.h"
#include "chrome/browser/browser_process.h"
#include "chrome/browser/profiles/profile.h"
#include "chrome/browser/ui/browser_window/public/browser_window_interface.h"
#include "chrome/browser/ui/navigator/browser_navigator.h"
#include "chrome/browser/ui/navigator/browser_navigator_params.h"
#include "chrome/browser/ui/scoped_tabbed_browser_displayer.h"
#include "chrome/browser/wren_sync/wren_sync_browser_data.h"
#include "chrome/common/pref_names.h"
#include "components/os_crypt/async/browser/os_crypt_async.h"
#include "components/os_crypt/async/common/encryptor.h"
#include "components/pref_registry/pref_registry_syncable.h"
#include "components/prefs/pref_service.h"
#include "content/public/browser/navigation_handle.h"
#include "content/public/browser/storage_partition.h"
#include "content/public/browser/web_contents.h"
#include "content/public/browser/web_contents_delegate.h"
#include "content/public/browser/web_contents_observer.h"
#include "content/public/browser/web_contents_user_data.h"
#include "crypto/hash.h"
#include "net/base/url_util.h"
#include "services/network/public/cpp/shared_url_loader_factory.h"
#include "ui/base/idle/idle.h"
#include "ui/base/page_transition_types.h"
#include "ui/base/window_open_disposition.h"
#include "ui/native_theme/native_theme.h"
#include "url/gurl.h"

namespace wren_sync {

namespace {

// The sign-in and the recovery phrase, locked by the system's keychain.
constexpr char kSecretsPref[] = "wren.sync.secrets";
constexpr char kDevicePref[] = "wren.sync.device";

// Kinds of data. Each device has one file for each.
constexpr char kBookmarks[] = "bookmarks";
constexpr char kPins[] = "pins";
constexpr char kSettings[] = "settings";
constexpr char kDevices[] = "devices";
constexpr char kTabs[] = "tabs";
constexpr const char* kMergedKinds[] = {kBookmarks, kPins, kSettings, kDevices};

// If the way files are written ever changes, the new ones get another folder.
constexpr char kFolder[] = "/v1/";
constexpr char kFileEnding[] = ".wren";
constexpr char kVaultPath[] = "/v1/vault.json";
constexpr char kVaultName[] = "vault";
constexpr char kVaultText[] = "wren";

constexpr base::TimeDelta kAfterStart = base::Seconds(8);
constexpr base::TimeDelta kAfterChange = base::Seconds(6);
constexpr base::TimeDelta kTick = base::Minutes(5);
constexpr base::TimeDelta kStillHere = base::Hours(6);

std::string PathOfName(const std::string& name) {
  return base::StrCat({kFolder, name, kFileEnding});
}

std::string DeviceType() {
#if BUILDFLAG(IS_MAC)
  return "mac";
#elif BUILDFLAG(IS_WIN)
  return "windows";
#else
  return "linux";
#endif
}

std::string DefaultDeviceName() {
#if BUILDFLAG(IS_MAC)
  const std::string model = base::SysInfo::HardwareModelName();
  return model.starts_with("MacBook") ? "MacBook" : "Mac";
#elif BUILDFLAG(IS_WIN)
  return "Windows PC";
#else
  return "Computer";
#endif
}

std::string Fingerprint(std::string_view text) {
  return base::HexEncode(crypto::hash::Sha256(base::as_byte_span(text)));
}

std::string ProblemOf(Dropbox::Result result) {
  switch (result) {
    case Dropbox::Result::kDone:
      return std::string();
    case Dropbox::Result::kOffline:
      return "offline";
    case Dropbox::Result::kSignedOut:
      return "signed_out";
    case Dropbox::Result::kFull:
      return "full";
    case Dropbox::Result::kBusy:
      return "busy";
    default:
      return "failed";
  }
}

int64_t NowMs() {
  return base::Time::Now().InMillisecondsSinceUnixEpoch();
}

// Watches the tab with Dropbox's page for the moment it is sent back to Wren.
class SignInTab : public content::WebContentsObserver,
                  public content::WebContentsUserData<SignInTab> {
 public:
  ~SignInTab() override = default;

  // content::WebContentsObserver:
  void DidStartNavigation(content::NavigationHandle* navigation) override {
    if (navigation->IsInPrimaryMainFrame()) {
      Look(navigation->GetURL());
    }
  }
  void DidRedirectNavigation(content::NavigationHandle* navigation) override {
    if (navigation->IsInPrimaryMainFrame()) {
      Look(navigation->GetURL());
    }
  }
  void WebContentsDestroyed() override {
    if (service_ && !returned_) {
      service_->OnSignInReturned(GURL());
    }
  }

 private:
  friend content::WebContentsUserData<SignInTab>;
  SignInTab(content::WebContents* contents,
            base::WeakPtr<WrenSyncService> service)
      : content::WebContentsObserver(contents),
        content::WebContentsUserData<SignInTab>(*contents),
        service_(std::move(service)) {}

  void Look(const GURL& url) {
    if (returned_ || !Dropbox::IsReturnAddress(url)) {
      return;
    }
    returned_ = true;
    // Not from inside the navigation.
    base::SequencedTaskRunner::GetCurrentDefault()->PostTask(
        FROM_HERE,
        base::BindOnce(
            [](base::WeakPtr<content::WebContents> tab,
               base::WeakPtr<WrenSyncService> service, GURL url) {
              if (service) {
                service->OnSignInReturned(url);
              }
              if (tab) {
                tab->Close();
              }
            },
            web_contents()->GetWeakPtr(), service_, url));
  }

  base::WeakPtr<WrenSyncService> service_;
  bool returned_ = false;
  WEB_CONTENTS_USER_DATA_KEY_DECL();
};
WEB_CONTENTS_USER_DATA_KEY_IMPL(SignInTab);

base::DictValue TextMap(const std::map<std::string, std::string>& map) {
  base::DictValue value;
  for (const auto& [name, text] : map) {
    value.Set(name, text);
  }
  return value;
}

std::map<std::string, std::string> TextMap(const base::DictValue* value) {
  std::map<std::string, std::string> map;
  if (value) {
    for (const auto [name, text] : *value) {
      if (text.is_string()) {
        map[name] = text.GetString();
      }
    }
  }
  return map;
}

}  // namespace

// What a running sync has read so far and still has to do.
struct WrenSyncService::Pending {
  std::vector<Dropbox::File> to_read;
  std::map<std::string, std::vector<Items>> incoming;
  // Counts as read only once it is applied, or it would be skipped the next
  // time when a later download fails.
  std::map<std::string, std::string> revisions;
  struct Upload {
    std::string name;
    std::string text;
  };
  std::vector<Upload> to_write;
  std::vector<std::string> to_delete;
  bool vault_is_gone = false;
};

WrenSyncService::WrenSyncService(Profile* profile,
                                 bookmarks::BookmarkModel* bookmarks,
                                 helium_pins::HeliumPinsService* pins)
    : profile_(profile),
      bookmarks_(bookmarks),
      pins_(pins),
      memory_file_(profile->GetPath().AppendASCII("Wren Sync.json")),
      disk_(base::ThreadPool::CreateSequencedTaskRunner(
          {base::MayBlock(), base::TaskPriority::BEST_EFFORT,
           base::TaskShutdownBehavior::BLOCK_SHUTDOWN})),
      dropbox_(profile->GetDefaultStoragePartition()
                   ->GetURLLoaderFactoryForBrowserProcess()) {
  if (Dropbox::IsAvailable() &&
      !profile_->GetPrefs()->GetString(kSecretsPref).empty()) {
    SetStage(Stage::kConnecting);
    g_browser_process->os_crypt_async()->GetInstance(base::BindOnce(
        &WrenSyncService::OnEncryptor, weak_factory_.GetWeakPtr()));
  }
}

WrenSyncService::~WrenSyncService() = default;

// static
void WrenSyncService::RegisterProfilePrefs(
    user_prefs::PrefRegistrySyncable* registry) {
  registry->RegisterStringPref(kSecretsPref, std::string());
  registry->RegisterStringPref(kDevicePref, std::string());
}

void WrenSyncService::Shutdown() {
  StopWatching();
  weak_factory_.InvalidateWeakPtrs();
  bookmarks_ = nullptr;
  pins_ = nullptr;
}

base::DictValue WrenSyncService::GetState() const {
  base::DictValue value;
  value.Set("available", Dropbox::IsAvailable());
  constexpr auto kStages = std::to_array<const char*>(
      {"off", "connecting", "needs_words", "new_words", "on", "signed_out"});
  value.Set("stage", kStages[static_cast<int>(stage_)]);
  value.Set("problem", problem_);
  value.Set("busy", running_);
  if (!last_sync_.is_null()) {
    value.Set("lastSync", last_sync_.InMillisecondsFSinceUnixEpoch());
  }
  if (stage_ == Stage::kNewWords && secret_) {
    base::ListValue words;
    for (const std::string& word : WordsOf(*secret_)) {
      words.Append(word);
    }
    value.Set("words", std::move(words));
  }
  base::ListValue devices;
  if (auto kind = state_.find(kDevices); kind != state_.end()) {
    for (const auto& [id, item] : kind->second) {
      if (item.deleted) {
        continue;
      }
      auto field = [&item](const char* name) {
        auto it = item.fields.find(name);
        return it == item.fields.end() ? std::string() : it->second;
      };
      base::DictValue device;
      device.Set("id", id);
      device.Set("name", field("name"));
      device.Set("type", field("type"));
      device.Set("isThis", id == device_);
      auto seen = seen_.find(id);
      const base::Time when = id == device_          ? last_sync_
                              : seen != seen_.end() ? seen->second
                                                    : base::Time();
      if (!when.is_null()) {
        device.Set("lastSync", when.InMillisecondsFSinceUnixEpoch());
      }
      auto tabs = open_tabs_.find(id);
      device.Set("windows", tabs == open_tabs_.end() ? base::ListValue()
                                                     : tabs->second.Clone());
      devices.Append(std::move(device));
    }
  }
  value.Set("devices", std::move(devices));
  return value;
}

base::CallbackListSubscription WrenSyncService::OnChanged(
    base::RepeatingClosure callback) {
  return changed_.Add(std::move(callback));
}

void WrenSyncService::SetStage(Stage stage, const std::string& problem) {
  stage_ = stage;
  problem_ = problem;
  Notify();
}

void WrenSyncService::Notify() {
  changed_.Notify();
}

void WrenSyncService::Connect(content::WebContents* opener) {
  if (!Dropbox::IsAvailable() || stage_ == Stage::kOn) {
    return;
  }
  sign_in_ = Dropbox::NewSignIn();
  opener_ = opener ? opener->GetWeakPtr() : nullptr;
  SetStage(Stage::kConnecting);

  chrome::ScopedTabbedBrowserDisplayer displayer(profile_);
  NavigateParams params(displayer.browser_window_interface(), sign_in_->page,
                        ui::PAGE_TRANSITION_LINK);
  params.disposition = WindowOpenDisposition::kNewForegroundTab;
  Navigate(&params);
  if (params.navigated_or_inserted_contents) {
    SignInTab::CreateForWebContents(params.navigated_or_inserted_contents,
                                    weak_factory_.GetWeakPtr());
  }
}

void WrenSyncService::OnSignInReturned(const GURL& url) {
  if (stage_ != Stage::kConnecting || !sign_in_) {
    return;
  }
  if (opener_ && opener_->GetDelegate()) {
    opener_->GetDelegate()->ActivateContents(opener_.get());
  }
  std::string code;
  std::string state;
  net::GetValueForKeyInQuery(url, "code", &code);
  net::GetValueForKeyInQuery(url, "state", &state);
  const Dropbox::SignIn sign_in = *std::exchange(sign_in_, std::nullopt);
  if (code.empty() || state != sign_in.state) {
    // Closed or refused.
    SetStage(token_.empty() ? Stage::kOff : Stage::kSignedOut);
    return;
  }
  dropbox_.FinishSignIn(sign_in, code,
                        base::BindOnce(&WrenSyncService::OnToken,
                                       weak_factory_.GetWeakPtr()));
}

void WrenSyncService::OnToken(Dropbox::Result result, std::string token) {
  if (stage_ != Stage::kConnecting) {
    return;
  }
  if (result != Dropbox::Result::kDone) {
    SetStage(token_.empty() ? Stage::kOff : Stage::kSignedOut,
             ProblemOf(result));
    return;
  }
  token_ = token;
  dropbox_.SetToken(token_);
  if (secret_ && has_memory_) {
    // Signed in again on a device that already had its words.
    TurnOn();
    return;
  }
  dropbox_.List(base::BindOnce(&WrenSyncService::OnFirstList,
                               weak_factory_.GetWeakPtr()));
}

void WrenSyncService::OnFirstList(Dropbox::Result result,
                                  std::vector<Dropbox::File> files) {
  if (stage_ != Stage::kConnecting) {
    return;
  }
  if (result != Dropbox::Result::kDone) {
    token_.clear();
    SetStage(Stage::kOff, ProblemOf(result));
    return;
  }
  if (std::ranges::contains(files, kVaultPath, &Dropbox::File::path)) {
    dropbox_.Download(kVaultPath,
                      base::BindOnce(&WrenSyncService::OnVault,
                                     weak_factory_.GetWeakPtr()));
    return;
  }
  secret_ = NewSecret();
  SetStage(Stage::kNewWords);
}

void WrenSyncService::OnVault(Dropbox::Result result, std::string body) {
  if (stage_ != Stage::kConnecting) {
    return;
  }
  std::optional<base::DictValue> vault =
      base::JSONReader::ReadDict(body, base::JSON_PARSE_RFC);
  const std::string* check = vault ? vault->FindString("check") : nullptr;
  if (result != Dropbox::Result::kDone || !check ||
      !base::Base64Decode(*check, &vault_)) {
    token_.clear();
    SetStage(Stage::kOff, result == Dropbox::Result::kDone
                              ? "failed"
                              : ProblemOf(result));
    return;
  }
  SetStage(Stage::kNeedsWords);
}

bool WrenSyncService::UseWords(const std::string& words) {
  if (stage_ != Stage::kNeedsWords) {
    return false;
  }
  const std::optional<Secret> secret = SecretOf(words);
  if (!secret ||
      Open(KeyFromSecret(*secret), kVaultName, vault_) != kVaultText) {
    return false;
  }
  secret_ = secret;
  TurnOn();
  return true;
}

void WrenSyncService::WordsAreKept() {
  if (stage_ != Stage::kNewWords || !secret_) {
    return;
  }
  SetStage(Stage::kConnecting);
  const std::string check = base::Base64Encode(
      Seal(KeyFromSecret(*secret_), kVaultName, kVaultText));
  dropbox_.Upload(
      kVaultPath,
      base::WriteJson(base::DictValue().Set("v", 1).Set("check", check))
          .value_or(std::string()),
      /*replace=*/false,
      base::BindOnce(&WrenSyncService::OnVaultMade,
                     weak_factory_.GetWeakPtr()));
}

void WrenSyncService::OnVaultMade(Dropbox::Result result) {
  if (stage_ != Stage::kConnecting) {
    return;
  }
  if (result == Dropbox::Result::kExists) {
    // Another device was first, at the same moment. Its words count.
    secret_.reset();
    dropbox_.Download(kVaultPath,
                      base::BindOnce(&WrenSyncService::OnVault,
                                     weak_factory_.GetWeakPtr()));
    return;
  }
  if (result != Dropbox::Result::kDone) {
    // The same words are shown again, to try once more.
    SetStage(Stage::kNewWords, ProblemOf(result));
    return;
  }
  TurnOn();
}

std::vector<std::string> WrenSyncService::GetWords() const {
  return secret_ && stage_ == Stage::kOn ? WordsOf(*secret_)
                                         : std::vector<std::string>();
}

void WrenSyncService::TurnOn() {
  key_ = KeyFromSecret(*secret_);
  if (!has_memory_) {
    // A device that joins again later is a new one.
    device_ = base::Uuid::GenerateRandomV4().AsLowercaseString();
    has_memory_ = true;
  }
  profile_->GetPrefs()->SetString(kDevicePref, device_);
  SaveSecrets();
  SetStage(Stage::kOn);
  StartWatching();
  Run();
}

void WrenSyncService::SaveSecrets() {
  if (!encryptor_) {
    g_browser_process->os_crypt_async()->GetInstance(base::BindOnce(
        [](base::WeakPtr<WrenSyncService> self,
           scoped_refptr<os_crypt_async::Encryptor> encryptor) {
          if (self && encryptor) {
            self->encryptor_ = std::move(encryptor);
            self->SaveSecrets();
          }
        },
        weak_factory_.GetWeakPtr()));
    return;
  }
  if (!secret_ || token_.empty()) {
    return;
  }
  const std::string plain =
      base::WriteJson(base::DictValue()
                          .Set("token", token_)
                          .Set("secret", base::Base64Encode(*secret_)))
          .value_or(std::string());
  std::string locked;
  if (encryptor_->EncryptString(plain, &locked)) {
    profile_->GetPrefs()->SetString(kSecretsPref, base::Base64Encode(locked));
  }
}

void WrenSyncService::OnEncryptor(
    scoped_refptr<os_crypt_async::Encryptor> encryptor) {
  encryptor_ = std::move(encryptor);
  std::string locked;
  std::string plain;
  std::optional<base::DictValue> secrets;
  if (encryptor_ &&
      base::Base64Decode(profile_->GetPrefs()->GetString(kSecretsPref),
                         &locked) &&
      encryptor_->DecryptString(locked, &plain)) {
    secrets = base::JSONReader::ReadDict(plain, base::JSON_PARSE_RFC);
  }
  const std::string* token = secrets ? secrets->FindString("token") : nullptr;
  const std::string* encoded =
      secrets ? secrets->FindString("secret") : nullptr;
  std::string secret;
  if (!token || !encoded || !base::Base64Decode(*encoded, &secret) ||
      secret.size() != Secret().size()) {
    // The keychain was reset, for example. Kept, in case it was only refused
    // this once.
    SetStage(Stage::kOff, "locked");
    return;
  }
  token_ = *token;
  secret_.emplace();
  std::ranges::copy(base::as_byte_span(secret), secret_->begin());
  key_ = KeyFromSecret(*secret_);
  device_ = profile_->GetPrefs()->GetString(kDevicePref);
  dropbox_.SetToken(token_);
  LoadMemory();
}

void WrenSyncService::LoadMemory() {
  disk_->PostTaskAndReplyWithResult(
      FROM_HERE,
      base::BindOnce(
          [](const base::FilePath& file) -> std::optional<base::DictValue> {
            std::string text;
            if (!base::ReadFileToString(file, &text)) {
              return std::nullopt;
            }
            return base::JSONReader::ReadDict(text, base::JSON_PARSE_RFC);
          },
          memory_file_),
      base::BindOnce(&WrenSyncService::OnMemory, weak_factory_.GetWeakPtr()));
}

void WrenSyncService::OnMemory(std::optional<base::DictValue> memory) {
  if (memory) {
    if (const base::DictValue* kinds = memory->FindDict("state")) {
      for (const auto [kind, items] : *kinds) {
        if (items.is_dict()) {
          state_[kind] = ItemsFromValue(items.GetDict());
          joined_.insert(kind);
        }
      }
    }
    read_ = TextMap(memory->FindDict("read"));
    written_ = TextMap(memory->FindDict("written"));
    if (const base::DictValue* tabs = memory->FindDict("tabs")) {
      for (const auto [device, windows] : *tabs) {
        if (windows.is_list()) {
          open_tabs_[device] = windows.GetList().Clone();
        }
      }
    }
    if (const base::DictValue* seen = memory->FindDict("seen")) {
      for (const auto [device, when] : *seen) {
        seen_[device] = base::Time::FromMillisecondsSinceUnixEpoch(
            when.GetIfDouble().value_or(0));
      }
    }
    last_sync_ = base::Time::FromMillisecondsSinceUnixEpoch(
        memory->FindDouble("last").value_or(0));
  }
  if (device_.empty()) {
    device_ = base::Uuid::GenerateRandomV4().AsLowercaseString();
    profile_->GetPrefs()->SetString(kDevicePref, device_);
  }
  has_memory_ = true;
  SetStage(Stage::kOn);
  StartWatching();
  ScheduleSync(kAfterStart);
}

void WrenSyncService::SaveMemory() {
  base::DictValue memory;
  base::DictValue kinds;
  for (const auto& [kind, items] : state_) {
    if (joined_.contains(kind)) {
      kinds.Set(kind, ValueFromItems(items));
    }
  }
  memory.Set("state", std::move(kinds));
  memory.Set("read", TextMap(read_));
  memory.Set("written", TextMap(written_));
  base::DictValue tabs;
  for (const auto& [device, windows] : open_tabs_) {
    tabs.Set(device, windows.Clone());
  }
  memory.Set("tabs", std::move(tabs));
  base::DictValue seen;
  for (const auto& [device, when] : seen_) {
    seen.Set(device, when.InMillisecondsFSinceUnixEpoch());
  }
  memory.Set("seen", std::move(seen));
  memory.Set("last", last_sync_.InMillisecondsFSinceUnixEpoch());
  disk_->PostTask(
      FROM_HERE,
      base::BindOnce(
          [](const base::FilePath& file, base::DictValue memory) {
            if (std::optional<std::string> text = base::WriteJson(memory)) {
              base::ImportantFileWriter::WriteFileAtomically(file, *text);
            }
          },
          memory_file_, std::move(memory)));
}

void WrenSyncService::StartWatching() {
  if (bookmarks_ && !bookmarks_changed_.IsObserving()) {
    bookmarks_changed_.Observe(bookmarks_);
  }
  if (!prefs_changed_.prefs()) {
    prefs_changed_.Init(profile_->GetPrefs());
    auto changed = base::BindRepeating(&WrenSyncService::BookmarkModelChanged,
                                       base::Unretained(this));
    for (const char* name : SyncedSettings()) {
      if (profile_->GetPrefs()->FindPreference(name)) {
        prefs_changed_.Add(name, changed);
      }
    }
    prefs_changed_.Add(prefs::kPinnedTabs, changed);
  }
  if (!tick_.IsRunning()) {
    tick_.Start(FROM_HERE, kTick,
                base::BindRepeating(&WrenSyncService::OnTick,
                                    base::Unretained(this)));
  }
}

void WrenSyncService::StopWatching() {
  bookmarks_changed_.Reset();
  if (prefs_changed_.prefs()) {
    prefs_changed_.Reset();
  }
  tick_.Stop();
  soon_.Stop();
}

void WrenSyncService::BookmarkModelChanged() {
  if (!applying_ && stage_ == Stage::kOn) {
    ScheduleSync(kAfterChange);
  }
}

void WrenSyncService::BookmarkModelLoaded(bool ids_reassigned) {
  if (stage_ == Stage::kOn) {
    ScheduleSync(kAfterStart);
  }
}

void WrenSyncService::BookmarkModelBeingDeleted() {
  bookmarks_changed_.Reset();
  bookmarks_ = nullptr;
}

void WrenSyncService::ScheduleSync(base::TimeDelta delay) {
  soon_.Start(FROM_HERE, delay,
              base::BindOnce(&WrenSyncService::Run, base::Unretained(this)));
}

void WrenSyncService::OnTick() {
  // Nothing runs while nobody uses the computer.
  if (ui::CalculateIdleState(static_cast<int>(kTick.InSeconds())) ==
      ui::IDLE_STATE_ACTIVE) {
    Run();
  }
}

void WrenSyncService::SyncNow() {
  if (stage_ == Stage::kOn) {
    busy_count_ = 0;
    Run();
  }
}

void WrenSyncService::Run() {
  if (stage_ != Stage::kOn || !bookmarks_ || !bookmarks_->loaded()) {
    return;
  }
  if (running_) {
    again_ = true;
    return;
  }
  // After "slow down", every try waits twice as long as the last.
  if (busy_count_ > 0 &&
      base::Time::Now() - last_try_ <
          base::Seconds(30 << std::min(busy_count_, 7))) {
    return;
  }
  soon_.Stop();
  running_ = true;
  again_ = false;
  last_try_ = base::Time::Now();
  pending_ = std::make_unique<Pending>();
  Notify();
  dropbox_.List(base::BindOnce(&WrenSyncService::OnListed,
                               weak_factory_.GetWeakPtr()));
}

std::string WrenSyncService::NameOf(const std::string& kind) const {
  return base::StrCat({kind, "/", device_});
}

void WrenSyncService::OnListed(Dropbox::Result result,
                               std::vector<Dropbox::File> files) {
  if (!pending_) {
    return;
  }
  if (result != Dropbox::Result::kDone) {
    Finish(result);
    return;
  }
  std::set<std::string> there;
  pending_->vault_is_gone = true;
  for (Dropbox::File& file : files) {
    if (file.path == kVaultPath) {
      pending_->vault_is_gone = false;
      continue;
    }
    std::string_view name = file.path;
    if (!name.starts_with(kFolder) || !name.ends_with(kFileEnding)) {
      continue;
    }
    name.remove_prefix(std::string_view(kFolder).size());
    name.remove_suffix(std::string_view(kFileEnding).size());
    const std::vector<std::string> parts = base::SplitString(
        name, "/", base::KEEP_WHITESPACE, base::SPLIT_WANT_ALL);
    if (parts.size() != 2) {
      continue;
    }
    there.insert(std::string(name));
    if (parts[0] == kDevices) {
      seen_[parts[1]] = file.changed;
    }
    if (parts[1] == device_) {
      continue;
    }
    if (parts[0] != kTabs &&
        !std::ranges::contains(kMergedKinds, parts[0],
                               [](const char* kind) { return kind; })) {
      continue;
    }
    auto read = read_.find(std::string(name));
    if (read == read_.end() || read->second != file.revision) {
      file.path = std::string(name);
      pending_->to_read.push_back(std::move(file));
    }
  }
  // What someone deleted in Dropbox is written again.
  std::erase_if(written_, [&there](const auto& entry) {
    return !there.contains(entry.first);
  });
  std::erase_if(read_, [&there](const auto& entry) {
    return !there.contains(entry.first);
  });
  std::erase_if(open_tabs_, [&there](const auto& entry) {
    return !there.contains(base::StrCat({kTabs, "/", entry.first}));
  });
  DownloadNext();
}

void WrenSyncService::DownloadNext() {
  if (pending_->to_read.empty()) {
    Apply();
    return;
  }
  Dropbox::File file = std::move(pending_->to_read.back());
  pending_->to_read.pop_back();
  const std::string path = PathOfName(file.path);
  dropbox_.Download(path, base::BindOnce(&WrenSyncService::OnDownloaded,
                                         weak_factory_.GetWeakPtr(),
                                         std::move(file)));
}

void WrenSyncService::OnDownloaded(Dropbox::File file,
                                   Dropbox::Result result,
                                   std::string body) {
  if (!pending_) {
    return;
  }
  if (result == Dropbox::Result::kNotFound) {
    DownloadNext();
    return;
  }
  if (result != Dropbox::Result::kDone) {
    // Nothing is applied from half of the files: a device that joins has to
    // know everything first.
    Finish(result);
    return;
  }
  const std::string& name = file.path;
  const size_t slash = name.find('/');
  const std::string kind = name.substr(0, slash);
  const std::string device = name.substr(slash + 1);
  const std::optional<std::string> text = Open(*key_, name, body);
  std::optional<base::DictValue> content =
      text ? base::JSONReader::ReadDict(*text, base::JSON_PARSE_RFC)
           : std::nullopt;
  // A file that can't be read isn't tried again until it changes.
  pending_->revisions[name] = file.revision;
  if (content) {
    if (kind == kTabs) {
      const base::ListValue* windows = content->FindList("windows");
      open_tabs_[device] = windows ? windows->Clone() : base::ListValue();
    } else if (const base::DictValue* items = content->FindDict("items")) {
      pending_->incoming[kind].push_back(ItemsFromValue(*items));
    }
  }
  DownloadNext();
}

void WrenSyncService::Apply() {
  if (!bookmarks_ || !pins_) {
    Finish(Dropbox::Result::kFailed);
    return;
  }
  const int64_t now = NowMs();
  {
    base::AutoReset<bool> applying(&applying_, true);
    for (const char* kind : kMergedKinds) {
      ApplyKind(kind, now);
    }
  }
  for (const auto& [name, revision] : pending_->revisions) {
    const std::string kind = name.substr(0, name.find('/'));
    // Pinned tabs that aren't shared here yet are read once they are.
    if (kind == kTabs || joined_.contains(kind)) {
      read_[name] = revision;
    }
  }

  const Items& devices = state_[kDevices];
  auto self = devices.find(device_);
  if (self != devices.end() && self->second.deleted) {
    // Taken off the list on another device.
    running_ = false;
    pending_.reset();
    Disconnect();
    SetStage(Stage::kOff, "removed");
    return;
  }
  for (const auto& [id, item] : devices) {
    if (item.deleted) {
      open_tabs_.erase(id);
      for (const char* kind :
           {kBookmarks, kPins, kSettings, kDevices, kTabs}) {
        const std::string name = base::StrCat({kind, "/", id});
        if (read_.contains(name)) {
          pending_->to_delete.push_back(name);
        }
      }
    }
  }

  if (pending_->vault_is_gone) {
    // The folder was emptied. This device still has everything.
    dropbox_.Upload(
        kVaultPath,
        base::WriteJson(
            base::DictValue().Set("v", 1).Set(
                "check",
                base::Base64Encode(Seal(*key_, kVaultName, kVaultText))))
            .value_or(std::string()),
        /*replace=*/false, base::DoNothing());
  }
  for (const char* kind : kMergedKinds) {
    if (joined_.contains(kind)) {
      QueueUpload(kind, base::DictValue().Set("items",
                                              ValueFromItems(state_[kind])));
    }
  }
  QueueUpload(kTabs, base::DictValue().Set("windows", ReadOpenTabs(*profile_)));
  UploadNext();
}

void WrenSyncService::ApplyKind(const std::string& kind, int64_t now) {
  Items& state = state_[kind];
  if (kind == kDevices) {
    for (const Items& incoming : pending_->incoming[kind]) {
      Merge(state, incoming);
    }
    joined_.insert(kind);
    ForgetOldDeletions(state, now);
    // Looked at before this device says anything about itself, which would undo
    // its removal.
    auto known = state.find(device_);
    if (known != state.end() && known->second.deleted) {
      return;
    }
    Item& self = state[device_];
    std::map<std::string, std::string> fields = self.fields;
    fields.try_emplace("name", DefaultDeviceName());
    fields["type"] = DeviceType();
    fields["version"] = std::string(version_info::GetHeliumVersionNumber());
    if (fields != self.fields) {
      self.time = std::max(now, self.time + 1);
      self.device = device_;
      self.fields = std::move(fields);
    }
    return;
  }

  const bool joins = !joined_.contains(kind);
  std::optional<LocalItems> local;
  if (kind == kBookmarks) {
    local = ReadBookmarks(*bookmarks_, state);
  } else if (kind == kPins) {
    local = ReadPins(*pins_, state);
  } else if (kind == kSettings) {
    local = ReadSettings(*profile_->GetPrefs(), state);
  }
  if (!local) {
    return;
  }

  if (!joins) {
    NoteLocalChanges(state, *local, now, device_);
  }
  for (const Items& incoming : pending_->incoming[kind]) {
    Merge(state, incoming);
  }
  if (joins) {
    if (kind == kBookmarks || kind == kPins) {
      local = MatchExisting(*local, state);
    }
    Join(state, *local, now, device_);
    joined_.insert(kind);
  }
  ForgetOldDeletions(state, now);

  if (kind == kBookmarks) {
    WriteBookmarks(*bookmarks_, state);
  } else if (kind == kPins) {
    WritePins(*pins_, state);
  } else if (kind == kSettings) {
    WriteSettings(*profile_->GetPrefs(), state,
                  ui::NativeTheme::GetInstanceForNativeUi()
                          ->preferred_color_scheme() ==
                      ui::NativeTheme::PreferredColorScheme::kDark);
  }
}

void WrenSyncService::QueueUpload(const std::string& kind,
                                  base::DictValue content) {
  content.Set("v", 1);
  std::string text = base::WriteJson(content).value_or(std::string());
  const std::string name = NameOf(kind);
  auto written = written_.find(name);
  bool same = written != written_.end() && written->second == Fingerprint(text);
  if (same && kind == kDevices) {
    // Written now and then anyway: its date is how the others know when this
    // device last synced.
    auto seen = seen_.find(device_);
    same = seen != seen_.end() &&
           base::Time::Now() - seen->second < kStillHere;
  }
  if (!same) {
    pending_->to_write.push_back({name, std::move(text)});
  }
}

void WrenSyncService::UploadNext() {
  if (!pending_->to_delete.empty()) {
    const std::string name = std::move(pending_->to_delete.back());
    pending_->to_delete.pop_back();
    read_.erase(name);
    dropbox_.Delete(
        PathOfName(name),
        base::BindOnce(
            [](base::WeakPtr<WrenSyncService> self, Dropbox::Result) {
              if (self && self->pending_) {
                self->UploadNext();
              }
            },
            weak_factory_.GetWeakPtr()));
    return;
  }
  if (pending_->to_write.empty()) {
    Finish(Dropbox::Result::kDone);
    return;
  }
  Pending::Upload upload = std::move(pending_->to_write.back());
  pending_->to_write.pop_back();
  dropbox_.Upload(PathOfName(upload.name),
                  Seal(*key_, upload.name, upload.text), /*replace=*/true,
                  base::BindOnce(&WrenSyncService::OnUploaded,
                                 weak_factory_.GetWeakPtr(), upload.name,
                                 Fingerprint(upload.text)));
}

void WrenSyncService::OnUploaded(std::string name,
                                 std::string fingerprint,
                                 Dropbox::Result result) {
  if (!pending_) {
    return;
  }
  if (result != Dropbox::Result::kDone) {
    Finish(result);
    return;
  }
  written_[name] = std::move(fingerprint);
  if (name == NameOf(kDevices)) {
    seen_[device_] = base::Time::Now();
  }
  UploadNext();
}

void WrenSyncService::Finish(Dropbox::Result result) {
  running_ = false;
  pending_.reset();
  busy_count_ = result == Dropbox::Result::kBusy ? busy_count_ + 1 : 0;
  if (result == Dropbox::Result::kDone) {
    last_sync_ = base::Time::Now();
  }
  // Changes that were noted aren't lost when the upload failed.
  SaveMemory();
  if (result == Dropbox::Result::kSignedOut) {
    StopWatching();
    SetStage(Stage::kSignedOut);
    return;
  }
  SetStage(Stage::kOn, ProblemOf(result));
  if (again_) {
    ScheduleSync(kAfterChange);
  }
}

void WrenSyncService::RenameDevice(const std::string& id,
                                   const std::string& name) {
  Items& devices = state_[kDevices];
  auto it = devices.find(id);
  const std::string trimmed(
      base::TrimWhitespaceASCII(name, base::TRIM_ALL).substr(0, 60));
  if (stage_ != Stage::kOn || it == devices.end() || it->second.deleted ||
      trimmed.empty()) {
    return;
  }
  Item& item = it->second;
  item.time = std::max(NowMs(), item.time + 1);
  item.device = device_;
  item.fields["name"] = trimmed;
  Notify();
  Run();
}

void WrenSyncService::RemoveDevice(const std::string& id) {
  Items& devices = state_[kDevices];
  auto it = devices.find(id);
  if (stage_ != Stage::kOn || it == devices.end() || id == device_) {
    return;
  }
  Item& item = it->second;
  item.time = std::max(NowMs(), item.time + 1);
  item.device = device_;
  item.deleted = true;
  item.fields.clear();
  Notify();
  Run();
}

void WrenSyncService::Leave() {
  // Its own connection, so that connecting again right away isn't disturbed.
  auto dropbox = std::make_unique<Dropbox>(
      profile_->GetDefaultStoragePartition()
          ->GetURLLoaderFactoryForBrowserProcess());
  dropbox->SetToken(token_);
  Dropbox* const connection = dropbox.get();
  const std::string own_line = NameOf(kDevices);
  std::vector<std::string> files;
  for (const auto& [name, fingerprint] : written_) {
    if (name != own_line) {
      files.push_back(name);
    }
  }
  // Last, Dropbox forgets the sign-in.
  auto done = base::BarrierCallback<Dropbox::Result>(
      files.size() + 1,
      base::BindOnce(
          [](std::unique_ptr<Dropbox> dropbox, std::vector<Dropbox::Result>) {
            Dropbox* const connection = dropbox.get();
            connection->Revoke(base::BindOnce(
                [](std::unique_ptr<Dropbox> dropbox, Dropbox::Result) {
                  base::SequencedTaskRunner::GetCurrentDefault()->DeleteSoon(
                      FROM_HERE, std::move(dropbox));
                },
                std::move(dropbox)));
          },
          std::move(dropbox)));
  // The others have all of this device's data already, so its files can go. The
  // list of devices stays, to say that this one left.
  Item& self = state_[kDevices][device_];
  self.time = std::max(NowMs(), self.time + 1);
  self.device = device_;
  self.deleted = true;
  self.fields.clear();
  const std::string text =
      base::WriteJson(
          base::DictValue()
              .Set("items", ValueFromItems(state_[kDevices]))
              .Set("v", 1))
          .value_or(std::string());
  connection->Upload(PathOfName(own_line), Seal(*key_, own_line, text),
                     /*replace=*/true, done);
  for (const std::string& name : files) {
    connection->Delete(PathOfName(name), done);
  }
}

void WrenSyncService::Disconnect() {
  if (stage_ == Stage::kOff && token_.empty()) {
    SetStage(Stage::kOff);
    return;
  }
  if (stage_ == Stage::kOn) {
    Leave();
  }
  StopWatching();
  weak_factory_.InvalidateWeakPtrs();
  pending_.reset();
  running_ = false;
  again_ = false;
  token_.clear();
  secret_.reset();
  key_.reset();
  sign_in_.reset();
  state_.clear();
  joined_.clear();
  read_.clear();
  written_.clear();
  open_tabs_.clear();
  seen_.clear();
  has_memory_ = false;
  last_sync_ = base::Time();
  profile_->GetPrefs()->ClearPref(kSecretsPref);
  profile_->GetPrefs()->ClearPref(kDevicePref);
  disk_->PostTask(FROM_HERE,
                  base::BindOnce(base::IgnoreResult(&base::DeleteFile),
                                 memory_file_));
  SetStage(Stage::kOff);
}

}  // namespace wren_sync

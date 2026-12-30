// Copyright 2026 The Wren Authors
// Use of this source code is governed by a BSD-style license that can be
// found in the LICENSE file.

#ifndef CHROME_BROWSER_UI_WEBUI_SETTINGS_WREN_DEVICES_HANDLER_H_
#define CHROME_BROWSER_UI_WEBUI_SETTINGS_WREN_DEVICES_HANDLER_H_

#include "base/callback_list.h"
#include "base/memory/raw_ptr.h"
#include "base/values.h"
#include "chrome/browser/ui/webui/settings/settings_page_ui_handler.h"

class Profile;

namespace wren_sync {
class WrenSyncService;
}  // namespace wren_sync

namespace settings {

// Wren: the "Sync & devices" page.
class WrenDevicesHandler : public SettingsPageUIHandler {
 public:
  explicit WrenDevicesHandler(Profile* profile);
  WrenDevicesHandler(const WrenDevicesHandler&) = delete;
  WrenDevicesHandler& operator=(const WrenDevicesHandler&) = delete;
  ~WrenDevicesHandler() override;

  // SettingsPageUIHandler:
  void RegisterMessages() override;
  void OnJavascriptAllowed() override;
  void OnJavascriptDisallowed() override;

 private:
  wren_sync::WrenSyncService* service() const;
  void SendState();

  void HandleGetState(const base::ListValue& args);
  void HandleConnect(const base::ListValue& args);
  void HandleCancel(const base::ListValue& args);
  void HandleUseWords(const base::ListValue& args);
  void HandleWordsKept(const base::ListValue& args);
  void HandleGetWords(const base::ListValue& args);
  void HandleSyncNow(const base::ListValue& args);
  void HandleRename(const base::ListValue& args);
  void HandleRemove(const base::ListValue& args);
  void HandleDisconnect(const base::ListValue& args);
  void HandleOpenTabs(const base::ListValue& args);

  const raw_ptr<Profile> profile_;
  base::CallbackListSubscription changed_;
};

}  // namespace settings

#endif  // CHROME_BROWSER_UI_WEBUI_SETTINGS_WREN_DEVICES_HANDLER_H_

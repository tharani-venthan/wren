// Copyright 2026 The Wren Authors
// Use of this source code is governed by a BSD-style license that can be
// found in the LICENSE file.

#include "chrome/browser/ui/webui/settings/wren_devices_handler.h"

#include <string>
#include <utility>
#include <vector>

#include "base/containers/span.h"
#include "base/functional/bind.h"
#include "base/strings/strcat.h"
#include "base/strings/string_util.h"
#include "chrome/browser/profiles/profile.h"
#include "chrome/browser/ui/browser_window/public/browser_window_interface.h"
#include "chrome/browser/ui/navigator/browser_navigator.h"
#include "chrome/browser/ui/navigator/browser_navigator_params.h"
#include "chrome/browser/ui/scoped_tabbed_browser_displayer.h"
#include "chrome/browser/wren_sync/wren_sync_service.h"
#include "chrome/browser/wren_sync/wren_sync_service_factory.h"
#include "components/qr_code_generator/qr_code_generator.h"
#include "content/public/browser/web_ui.h"
#include "ui/base/page_transition_types.h"
#include "ui/base/window_open_disposition.h"
#include "url/gurl.h"

namespace settings {

namespace {

constexpr size_t kMaxTabsToOpen = 60;

// The words as a picture for a phone's camera: a line of 0s and 1s per row.
base::ListValue CodeFor(const std::string& text) {
  base::ListValue rows;
  auto code = qr_code_generator::GenerateCode(base::as_byte_span(text));
  if (!code.has_value()) {
    return rows;
  }
  const size_t size = static_cast<size_t>(code->qr_size);
  for (size_t y = 0; y < size; ++y) {
    std::string row;
    for (size_t x = 0; x < size; ++x) {
      row.push_back(code->data[y * size + x] & 1 ? '1' : '0');
    }
    rows.Append(std::move(row));
  }
  return rows;
}

}  // namespace

WrenDevicesHandler::WrenDevicesHandler(Profile* profile) : profile_(profile) {}
WrenDevicesHandler::~WrenDevicesHandler() = default;

wren_sync::WrenSyncService* WrenDevicesHandler::service() const {
  return wren_sync::WrenSyncServiceFactory::GetForProfile(profile_);
}

void WrenDevicesHandler::RegisterMessages() {
  if (!service()) {
    return;
  }
  auto add = [this](const char* message,
                    void (WrenDevicesHandler::*handle)(
                        const base::ListValue&)) {
    web_ui()->RegisterMessageCallback(
        message, base::BindRepeating(handle, base::Unretained(this)));
  };
  add("wrenSyncGetState", &WrenDevicesHandler::HandleGetState);
  add("wrenSyncConnect", &WrenDevicesHandler::HandleConnect);
  add("wrenSyncCancel", &WrenDevicesHandler::HandleCancel);
  add("wrenSyncUseWords", &WrenDevicesHandler::HandleUseWords);
  add("wrenSyncWordsKept", &WrenDevicesHandler::HandleWordsKept);
  add("wrenSyncGetWords", &WrenDevicesHandler::HandleGetWords);
  add("wrenSyncNow", &WrenDevicesHandler::HandleSyncNow);
  add("wrenSyncRename", &WrenDevicesHandler::HandleRename);
  add("wrenSyncRemove", &WrenDevicesHandler::HandleRemove);
  add("wrenSyncDisconnect", &WrenDevicesHandler::HandleDisconnect);
  add("wrenSyncOpenTabs", &WrenDevicesHandler::HandleOpenTabs);
}

void WrenDevicesHandler::OnJavascriptAllowed() {
  changed_ = service()->OnChanged(base::BindRepeating(
      &WrenDevicesHandler::SendState, base::Unretained(this)));
}

void WrenDevicesHandler::OnJavascriptDisallowed() {
  changed_ = {};
}

void WrenDevicesHandler::SendState() {
  FireWebUIListener("wren-sync-changed", service()->GetState());
}

void WrenDevicesHandler::HandleGetState(const base::ListValue& args) {
  AllowJavascript();
  ResolveJavascriptCallback(args[0], service()->GetState());
}

void WrenDevicesHandler::HandleConnect(const base::ListValue& args) {
  service()->Connect(web_ui()->GetWebContents());
}

void WrenDevicesHandler::HandleCancel(const base::ListValue& args) {
  service()->Disconnect();
}

void WrenDevicesHandler::HandleUseWords(const base::ListValue& args) {
  AllowJavascript();
  ResolveJavascriptCallback(args[0],
                            service()->UseWords(args[1].GetString()));
}

void WrenDevicesHandler::HandleWordsKept(const base::ListValue& args) {
  service()->WordsAreKept();
}

void WrenDevicesHandler::HandleGetWords(const base::ListValue& args) {
  AllowJavascript();
  const std::vector<std::string> words = service()->GetWords();
  base::ListValue list;
  for (const std::string& word : words) {
    list.Append(word);
  }
  base::DictValue result;
  result.Set("words", std::move(list));
  result.Set("code", words.empty() ? base::ListValue()
                                   : CodeFor(base::StrCat(
                                         {"wren-sync:1:",
                                          base::JoinString(words, "-")})));
  ResolveJavascriptCallback(args[0], result);
}

void WrenDevicesHandler::HandleSyncNow(const base::ListValue& args) {
  service()->SyncNow();
}

void WrenDevicesHandler::HandleRename(const base::ListValue& args) {
  service()->RenameDevice(args[0].GetString(), args[1].GetString());
}

void WrenDevicesHandler::HandleRemove(const base::ListValue& args) {
  service()->RemoveDevice(args[0].GetString());
}

void WrenDevicesHandler::HandleDisconnect(const base::ListValue& args) {
  service()->Disconnect();
}

void WrenDevicesHandler::HandleOpenTabs(const base::ListValue& args) {
  chrome::ScopedTabbedBrowserDisplayer displayer(profile_);
  bool first = true;
  size_t opened = 0;
  for (const base::Value& address : args[0].GetList()) {
    const GURL url(address.is_string() ? address.GetString() : std::string());
    // Another device wrote these, so only ordinary pages are opened.
    if (!url.SchemeIsHTTPOrHTTPS() || ++opened > kMaxTabsToOpen) {
      continue;
    }
    NavigateParams params(displayer.browser_window_interface(), url,
                          ui::PAGE_TRANSITION_LINK);
    params.disposition = first ? WindowOpenDisposition::kNewForegroundTab
                               : WindowOpenDisposition::kNewBackgroundTab;
    first = false;
    Navigate(&params);
  }
}

}  // namespace settings

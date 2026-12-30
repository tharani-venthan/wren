// Copyright 2026 The Wren Authors
// Use of this source code is governed by a BSD-style license that can be
// found in the LICENSE file.

#ifndef CHROME_BROWSER_WREN_SYNC_WREN_SYNC_BROWSER_DATA_H_
#define CHROME_BROWSER_WREN_SYNC_WREN_SYNC_BROWSER_DATA_H_

#include <optional>
#include <string>
#include <vector>

#include "base/containers/span.h"
#include "base/values.h"
#include "chrome/browser/wren_sync/wren_sync_core.h"

class PrefService;
class Profile;

namespace bookmarks {
class BookmarkModel;
}  // namespace bookmarks

namespace helium_pins {
class HeliumPinsService;
}  // namespace helium_pins

// Turns the browser's own data into items to sync, and back. The Read
// functions take what was last synced, so unchanged things keep their places
// and things this browser can't hold are left alone instead of deleted.
namespace wren_sync {

LocalItems ReadBookmarks(const bookmarks::BookmarkModel& model,
                         const Items& state);
void WriteBookmarks(bookmarks::BookmarkModel& model, const Items& state);

// nullopt while pinned tabs aren't shared between windows.
std::optional<LocalItems> ReadPins(const helium_pins::HeliumPinsService& pins,
                                   const Items& state);
void WritePins(helium_pins::HeliumPinsService& pins, const Items& state);

// The settings that are the same on every computer: the theme, the layout and
// how tabs behave. A setting that was never changed isn't synced.
base::span<const char* const> SyncedSettings();
LocalItems ReadSettings(const PrefService& prefs, const Items& state);
void WriteSettings(PrefService& prefs, const Items& state, bool dark);

// This device's open windows: [{"space": "🏠 Work", "tabs": [{"t", "u"}]}].
// Never private windows.
base::ListValue ReadOpenTabs(Profile& profile);

}  // namespace wren_sync

#endif  // CHROME_BROWSER_WREN_SYNC_WREN_SYNC_BROWSER_DATA_H_

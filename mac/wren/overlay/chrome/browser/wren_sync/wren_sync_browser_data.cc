// Copyright 2026 The Wren Authors
// Use of this source code is governed by a BSD-style license that can be
// found in the LICENSE file.

#include "chrome/browser/wren_sync/wren_sync_browser_data.h"

#include <algorithm>
#include <map>
#include <set>
#include <utility>

#include "base/json/json_reader.h"
#include "base/json/json_writer.h"
#include "base/location.h"
#include "base/strings/utf_string_conversions.h"
#include "base/uuid.h"
#include "chrome/browser/profiles/profile.h"
#include "chrome/browser/ui/browser_window/public/browser_window_interface.h"
#include "chrome/browser/ui/browser_window/public/browser_window_interface_iterator.h"
#include "chrome/browser/ui/color/wren_theme.h"
#include "chrome/browser/ui/tabs/helium_pins_service.h"
#include "chrome/browser/ui/tabs/tab_strip_model.h"
#include "chrome/browser/ui/window_metadata/window_metadata_controller.h"
#include "chrome/common/pref_names.h"
#include "components/bookmarks/browser/bookmark_model.h"
#include "components/bookmarks/browser/bookmark_node.h"
#include "components/bookmarks/browser/scoped_group_bookmark_actions.h"
#include "components/bookmarks/common/bookmark_metrics.h"
#include "components/bookmarks/common/bookmark_pref_names.h"
#include "components/prefs/pref_service.h"
#include "content/public/browser/web_contents.h"
#include "url/gurl.h"

namespace wren_sync {

namespace {

using bookmarks::BookmarkModel;
using bookmarks::BookmarkNode;

constexpr char kParent[] = "parent";
constexpr char kTitle[] = "title";
constexpr char kUrl[] = "url";
constexpr char kValue[] = "v";
constexpr size_t kMaxTabs = 300;

const std::string& Field(const Item& item, const char* name) {
  static const std::string* const kEmpty = new std::string();
  auto it = item.fields.find(name);
  return it == item.fields.end() ? *kEmpty : it->second;
}

const Item* FindAlive(const Items& items, const std::string& id) {
  auto it = items.find(id);
  return it == items.end() || it->second.deleted ? nullptr : &it->second;
}

const BookmarkNode* RootNode(const BookmarkModel& model,
                             const std::string& id) {
  if (id == kBarFolder) {
    return model.bookmark_bar_node();
  }
  return id == kMobileFolder ? model.mobile_node() : model.other_node();
}

const BookmarkNode* NodeOf(const BookmarkModel& model, const std::string& id) {
  if (IsRootFolder(id)) {
    return RootNode(model, id);
  }
  const base::Uuid uuid = base::Uuid::ParseLowercase(id);
  return uuid.is_valid()
             ? model.GetNodeByUuid(
                   uuid, BookmarkModel::NodeTypeForUuidLookup::
                             kLocalOrSyncableNodes)
             : nullptr;
}

// Whether this browser can hold the bookmark.
bool IsUsableBookmark(const std::string& id, const Item& item) {
  return base::Uuid::ParseLowercase(id).is_valid() &&
         (!item.fields.contains(kUrl) || GURL(Field(item, kUrl)).is_valid());
}

void ReadFolder(const BookmarkNode& folder,
                const std::string& folder_id,
                const Items& state,
                LocalItems& found) {
  std::vector<KnownPlace> known;
  for (const auto& child : folder.children()) {
    const std::string id = child->uuid().AsLowercaseString();
    const Item* item = FindAlive(state, id);
    known.push_back({id, item && Field(*item, kParent) == folder_id
                             ? std::optional(item->order)
                             : std::nullopt});
  }
  const std::vector<double> places = PlacesFor(known);
  for (size_t i = 0; i < folder.children().size(); ++i) {
    const BookmarkNode& child = *folder.children()[i];
    const std::string id = child.uuid().AsLowercaseString();
    Item item;
    item.order = places[i];
    item.fields[kParent] = folder_id;
    item.fields[kTitle] = base::UTF16ToUTF8(child.GetTitle());
    if (child.is_url()) {
      item.fields[kUrl] = child.url().spec();
    }
    found[id] = std::move(item);
    if (child.is_folder()) {
      ReadFolder(child, id, state, found);
    }
  }
}

// The theme settings that its light or dark version decides. They differ
// between a computer in dark mode and one in light mode, so only the versions
// themselves are synced.
base::DictValue ThemeVersion(const std::string& versions, bool dark) {
  std::optional<base::DictValue> both =
      base::JSONReader::ReadDict(versions, base::JSON_PARSE_RFC);
  base::DictValue* version = both ? both->FindDict(dark ? "dark" : "light")
                                  : nullptr;
  return version ? std::move(*version) : base::DictValue();
}

bool IsSyncedSetting(std::string_view name) {
  return std::ranges::contains(SyncedSettings(), name,
                               [](const char* known) -> std::string_view {
                                 return known;
                               });
}

}  // namespace

LocalItems ReadBookmarks(const BookmarkModel& model, const Items& state) {
  LocalItems found;
  for (const char* root : {kBarFolder, kOtherFolder, kMobileFolder}) {
    ReadFolder(*RootNode(model, root), root, state, found);
  }
  for (const auto& [id, item] : state) {
    if (!item.deleted && !IsUsableBookmark(id, item)) {
      found[id] = item;
    }
  }
  return found;
}

void WriteBookmarks(BookmarkModel& model, const Items& state) {
  const auto kSource = bookmarks::metrics::BookmarkEditSource::kOther;
  bookmarks::ScopedGroupBookmarkActions group(&model);
  std::map<std::string, std::vector<const BookmarkNode*>> wanted;
  std::set<std::string> kept;
  for (const Placed& placed : TopDown(state)) {
    const Item& item = state.at(placed.id);
    const BookmarkNode* const parent = NodeOf(model, placed.parent);
    if (!parent || !parent->is_folder() ||
        !IsUsableBookmark(placed.id, item)) {
      continue;
    }
    const std::u16string title = base::UTF8ToUTF16(Field(item, kTitle));
    const bool is_url = item.fields.contains(kUrl);
    const GURL url(Field(item, kUrl));
    const BookmarkNode* node = NodeOf(model, placed.id);
    if (node && node->is_url() != is_url) {
      model.Remove(node, kSource, FROM_HERE);
      node = nullptr;
    }
    if (!node) {
      const base::Uuid uuid = base::Uuid::ParseLowercase(placed.id);
      node = is_url
                 ? model.AddURL(parent, parent->children().size(), title, url,
                                nullptr, std::nullopt, uuid)
                 : model.AddFolder(parent, parent->children().size(), title,
                                   nullptr, std::nullopt, uuid);
    } else {
      if (node->parent() != parent) {
        // Two folders can have swapped places, one inside the other. The inner
        // one waits outside until its own turn.
        if (parent->HasAncestor(node)) {
          model.Move(parent, model.other_node(),
                     model.other_node()->children().size());
        }
        model.Move(node, parent, parent->children().size());
      }
      if (node->GetTitle() != title) {
        model.SetTitle(node, title, kSource);
      }
      if (is_url && node->url() != url) {
        model.SetURL(node, url, kSource);
      }
    }
    kept.insert(placed.id);
    wanted[placed.parent].push_back(node);
  }

  // What isn't wanted any more. Children first, so a folder is empty by then.
  LocalItems here;
  for (const char* root : {kBarFolder, kOtherFolder, kMobileFolder}) {
    ReadFolder(*RootNode(model, root), root, {}, here);
  }
  for (const auto& [id, item] : here) {
    if (kept.contains(id)) {
      continue;
    }
    // Gone already if it was inside a folder that was removed.
    if (const BookmarkNode* node = NodeOf(model, id)) {
      model.Remove(node, kSource, FROM_HERE);
    }
  }

  for (const auto& [folder, nodes] : wanted) {
    const BookmarkNode* const parent = NodeOf(model, folder);
    for (size_t i = 0; i < nodes.size() && i < parent->children().size(); ++i) {
      if (parent->children()[i].get() != nodes[i]) {
        model.Move(nodes[i], parent, i);
      }
    }
  }
}

std::optional<LocalItems> ReadPins(const helium_pins::HeliumPinsService& pins,
                                   const Items& state) {
  const std::optional<std::vector<std::pair<std::string, GURL>>> list =
      pins.GetSharedPins();
  if (!list) {
    return std::nullopt;
  }
  std::vector<KnownPlace> known;
  for (const auto& [id, url] : *list) {
    const Item* item = FindAlive(state, id);
    known.push_back({id, item ? std::optional(item->order) : std::nullopt});
  }
  const std::vector<double> places = PlacesFor(known);
  LocalItems found;
  for (size_t i = 0; i < list->size(); ++i) {
    Item item;
    item.order = places[i];
    item.fields[kUrl] = (*list)[i].second.spec();
    found[(*list)[i].first] = std::move(item);
  }
  for (const auto& [id, item] : state) {
    if (!item.deleted && !GURL(Field(item, kUrl)).is_valid()) {
      found[id] = item;
    }
  }
  return found;
}

void WritePins(helium_pins::HeliumPinsService& pins, const Items& state) {
  std::vector<std::pair<std::string, GURL>> list;
  std::vector<std::pair<double, std::string>> order;
  for (const auto& [id, item] : state) {
    if (!item.deleted && GURL(Field(item, kUrl)).is_valid()) {
      order.emplace_back(item.order, id);
    }
  }
  std::ranges::sort(order);
  for (const auto& [place, id] : order) {
    list.emplace_back(id, GURL(Field(state.at(id), kUrl)));
  }
  pins.SetSharedPins(list);
}

base::span<const char* const> SyncedSettings() {
  static constexpr const char* kSettings[] = {
      wren_theme::kEnabled,
      wren_theme::kBackground,
      wren_theme::kForeground,
      wren_theme::kHighlight,
      wren_theme::kAccent,
      wren_theme::kColoringMode,
      wren_theme::kAccentFromPage,
      wren_theme::kAccentSaturationLimit,
      wren_theme::kContrast,
      wren_theme::kIncognitoEnabled,
      wren_theme::kIncognitoBackground,
      wren_theme::kIncognitoForeground,
      wren_theme::kIncognitoAccent,
      wren_theme::kCornerRadius,
      wren_theme::kGradient,
      wren_theme::kGradientAngle,
      wren_theme::kTexture,
      wren_theme::kVersions,
      "wren.tabs.stacks",
      "wren.sidebar.compact",
      "wren.link_preview",
      "wren.new_tab.quick_bar",
      prefs::kHeliumLayout,
      prefs::kHeliumRoundedFrame,
      prefs::kTabCyclingMRU,
      bookmarks::prefs::kShowBookmarkBar,
  };
  return kSettings;
}

LocalItems ReadSettings(const PrefService& prefs, const Items& state) {
  LocalItems found;
  const base::DictValue version =
      ThemeVersion(prefs.GetString(wren_theme::kVersions), /*dark=*/false);
  for (const char* name : SyncedSettings()) {
    const Item* known = FindAlive(state, name);
    // Asking for a setting that this profile doesn't have closes the browser.
    if (version.contains(name) || !prefs.FindPreference(name)) {
      if (known) {
        found[name] = *known;
      }
      continue;
    }
    const base::Value* value = prefs.GetUserPrefValue(name);
    if (!value) {
      continue;
    }
    Item item;
    item.fields[kValue] = base::WriteJson(*value).value_or("null");
    found[name] = std::move(item);
  }
  // Settings of a newer Wren.
  for (const auto& [name, item] : state) {
    if (!item.deleted && !IsSyncedSetting(name)) {
      found[name] = item;
    }
  }
  return found;
}

void WriteSettings(PrefService& prefs, const Items& state, bool dark) {
  const Item* versions = FindAlive(state, wren_theme::kVersions);
  std::optional<base::Value> both =
      versions ? base::JSONReader::Read(Field(*versions, kValue),
                                        base::JSON_PARSE_RFC)
               : std::nullopt;
  const std::string versions_text =
      both && both->is_string() ? both->GetString() : std::string();
  const base::DictValue version = ThemeVersion(versions_text, dark);
  const bool new_versions =
      prefs.GetString(wren_theme::kVersions) != versions_text;

  auto set = [&prefs](const char* name, const base::Value& value) {
    const PrefService::Preference* pref = prefs.FindPreference(name);
    if (pref && pref->IsUserModifiable() && pref->GetType() == value.type() &&
        *pref->GetValue() != value) {
      prefs.Set(name, value);
    }
  };
  for (const char* name : SyncedSettings()) {
    if (const base::Value* decided = version.Find(name)) {
      // Left alone unless the theme itself changed, so a colour that follows
      // light or dark isn't set again on every sync.
      if (new_versions) {
        set(name, *decided);
      }
      continue;
    }
    auto it = state.find(name);
    if (it == state.end() || !prefs.FindPreference(name)) {
      continue;
    }
    if (it->second.deleted) {
      if (prefs.GetUserPrefValue(name)) {
        prefs.ClearPref(name);
      }
      continue;
    }
    std::optional<base::Value> value = base::JSONReader::Read(
        Field(it->second, kValue), base::JSON_PARSE_RFC);
    if (value) {
      set(name, *value);
    }
  }
}

base::ListValue ReadOpenTabs(Profile& profile) {
  base::ListValue windows;
  size_t count = 0;
  for (BrowserWindowInterface* browser : GetAllBrowserWindowInterfaces()) {
    if (browser->GetProfile() != &profile ||
        browser->GetType() != BrowserWindowInterface::TYPE_NORMAL ||
        browser->IsDeleteScheduled()) {
      continue;
    }
    base::ListValue tabs;
    const TabStripModel* const strip = browser->GetTabStripModel();
    for (int i = 0; i < strip->count() && count < kMaxTabs; ++i) {
      content::WebContents* const contents = strip->GetWebContentsAt(i);
      const GURL& url = contents->GetVisibleURL();
      // Pinned tabs are synced on their own.
      if (!url.SchemeIsHTTPOrHTTPS() || strip->IsTabPinned(i)) {
        continue;
      }
      ++count;
      tabs.Append(base::DictValue()
                      .Set("t", base::UTF16ToUTF8(contents->GetTitle()))
                      .Set("u", url.spec()));
    }
    if (!tabs.empty()) {
      windows.Append(
          base::DictValue()
              .Set("space",
                   WindowMetadataController::From(browser)->user_title())
              .Set("tabs", std::move(tabs)));
    }
  }
  return windows;
}

}  // namespace wren_sync

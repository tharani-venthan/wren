// Copyright 2026 The Wren Authors
// Use of this source code is governed by a BSD-style license that can be
// found in the LICENSE file.

#ifndef CHROME_BROWSER_WREN_SYNC_WREN_SYNC_CORE_H_
#define CHROME_BROWSER_WREN_SYNC_WREN_SYNC_CORE_H_

#include <array>
#include <cstdint>
#include <map>
#include <optional>
#include <string>
#include <string_view>
#include <vector>

// The rules of Wren's sync, without anything about files, networks or the
// browser. Android has the same rules in SyncRules.kt; keep the two in step.
//
// Every device keeps a list of items for each kind of data (bookmarks, pinned
// tabs, settings...) and puts its own copy of that list in the shared folder.
// A device reads the others' lists and keeps, for every item, the version that
// was changed last. Nobody writes another device's file, so there is nothing
// to fight over, and any order of reading gives the same result.
namespace wren_sync {

struct Item {
  Item();
  Item(const Item&);
  Item& operator=(const Item&);
  ~Item();
  bool operator==(const Item&) const = default;

  // When it was last changed, in milliseconds since 1970, and on which device.
  int64_t time = 0;
  std::string device;
  // A deleted item is remembered for a while, so it isn't brought back by a
  // device that was off when it was deleted.
  bool deleted = false;
  // Its place among its siblings.
  double order = 0;
  std::map<std::string, std::string> fields;
};
using Items = std::map<std::string, Item>;

// What the browser holds right now. Only `order` and `fields` are used.
using LocalItems = std::map<std::string, Item>;

inline constexpr int64_t kKeepDeletedMs = int64_t{180} * 24 * 60 * 60 * 1000;

// Whether `a` was changed after `b`. Two changes at the same moment are
// settled by the device's id, so every device picks the same one.
bool IsNewer(const Item& a, const Item& b);

// Takes the newer version of every item. Returns whether anything changed.
bool Merge(Items& into, const Items& from);

// Compares what the browser holds with what was last synced, and records the
// differences as changes made on this device. Returns whether there were any.
// An item that only got another place counts as barely changed, so that a new
// order never undoes a new name or a removal from another device.
bool NoteLocalChanges(Items& state,
                      const LocalItems& local,
                      int64_t now,
                      const std::string& device);

// The first time a device joins there is nothing to compare with. What the
// others have wins, and what only this device has is added.
void Join(Items& state,
          const LocalItems& local,
          int64_t now,
          const std::string& device);

// Drops items that were deleted long ago.
void ForgetOldDeletions(Items& state, int64_t now);

// Gives siblings their places. `known` has their last known places in the
// order they are in now, or nullopt for new ones. Keeps as many as possible,
// so that moving one bookmark changes only that bookmark. Two that were added
// on different devices can have the same place; their ids settle the order, as
// in TopDown(), and both keep it.
struct KnownPlace {
  std::string id;
  std::optional<double> place;
};
std::vector<double> PlacesFor(const std::vector<KnownPlace>& known);

// Bookmarks. An item's "parent" is another item or one of these.
inline constexpr char kBarFolder[] = "bar";
inline constexpr char kOtherFolder[] = "other";
inline constexpr char kMobileFolder[] = "mobile";
bool IsRootFolder(const std::string& id);

struct Placed {
  std::string id;
  std::string parent;
};
// The bookmarks that exist, parents before children and siblings in order.
// One whose folder is gone, or that would be inside itself, goes to "other".
std::vector<Placed> TopDown(const Items& items);

// When a device joins with bookmarks that the others have too, they would all
// be there twice. This gives the ones with the same address, name and folder
// the id that the others use. Works for pinned tabs too, which have no folder.
LocalItems MatchExisting(const LocalItems& local, const Items& existing);

// The recovery phrase: 16 secret bytes as 12 words (BIP-39). `checksum` is the
// first byte of the SHA-256 of the secret.
std::vector<std::string> WordsFromSecret(const std::array<uint8_t, 16>& secret,
                                         uint8_t checksum);
struct SecretAndChecksum {
  std::array<uint8_t, 16> secret;
  // Only the top four bits are kept in the words.
  uint8_t checksum;
};
// Accepts any case, spacing, punctuation and numbering. nullopt if there
// aren't 12 known words. The first four letters of a word are enough.
std::optional<SecretAndChecksum> SecretFromWords(std::string_view text);

}  // namespace wren_sync

#endif  // CHROME_BROWSER_WREN_SYNC_WREN_SYNC_CORE_H_

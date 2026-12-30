// Copyright 2026 The Wren Authors
// Use of this source code is governed by a BSD-style license that can be
// found in the LICENSE file.

#include "chrome/browser/wren_sync/wren_sync_core.h"

#include <algorithm>
#include <functional>
#include <set>
#include <tuple>
#include <utility>

namespace wren_sync {

namespace {

constexpr auto kWords = std::to_array<std::string_view>({
#include "chrome/browser/wren_sync/wren_sync_words.inc"
});
static_assert(std::size(kWords) == 2048);

constexpr size_t kWordCount = 12;
constexpr size_t kBitsPerWord = 11;

const std::string& FieldOr(const Item& item,
                           const std::string& name,
                           const std::string& fallback) {
  auto it = item.fields.find(name);
  return it == item.fields.end() ? fallback : it->second;
}

const std::string& Field(const Item& item, const std::string& name) {
  static const std::string* const kEmpty = new std::string();
  return FieldOr(item, name, *kEmpty);
}

// The names of the folders above an item, its own name and its address, or an
// empty string when it is inside itself.
std::string PathOf(const Items& items, const std::string& id) {
  std::string path;
  std::set<std::string> seen;
  std::string at = id;
  while (true) {
    auto it = items.find(at);
    if (it == items.end() || it->second.deleted) {
      return at + path;
    }
    if (!seen.insert(at).second) {
      return std::string();
    }
    const Item& item = it->second;
    path = std::string(1, '\0') + Field(item, "title") + std::string(1, '\1') +
           Field(item, "url") + path;
    at = Field(item, "parent");
    if (at.empty()) {
      return path;
    }
  }
}

std::optional<size_t> IndexOfWord(std::string_view word) {
  const auto it = std::ranges::lower_bound(kWords, word);
  if (it == kWords.end()) {
    return std::nullopt;
  }
  if (*it == word || (word.size() >= 4 && it->starts_with(word))) {
    return static_cast<size_t>(it - kWords.begin());
  }
  return std::nullopt;
}

}  // namespace

Item::Item() = default;
Item::Item(const Item&) = default;
Item& Item::operator=(const Item&) = default;
Item::~Item() = default;

bool IsNewer(const Item& a, const Item& b) {
  return std::tie(a.time, a.device) > std::tie(b.time, b.device);
}

bool Merge(Items& into, const Items& from) {
  bool changed = false;
  for (const auto& [id, item] : from) {
    auto [it, added] = into.try_emplace(id, item);
    if (added) {
      changed = true;
    } else if (IsNewer(item, it->second)) {
      it->second = item;
      changed = true;
    }
  }
  return changed;
}

bool NoteLocalChanges(Items& state,
                      const LocalItems& local,
                      int64_t now,
                      const std::string& device) {
  bool changed = false;
  for (const auto& [id, held] : local) {
    auto [it, added] = state.try_emplace(id);
    Item& item = it->second;
    if (!added && !item.deleted && item.order == held.order &&
        item.fields == held.fields) {
      continue;
    }
    const bool only_moved =
        !added && !item.deleted && item.fields == held.fields;
    item.time = only_moved ? item.time + 1 : std::max(now, item.time + 1);
    item.device = device;
    item.deleted = false;
    item.order = held.order;
    item.fields = held.fields;
    changed = true;
  }
  for (auto& [id, item] : state) {
    if (item.deleted || local.contains(id)) {
      continue;
    }
    item.time = std::max(now, item.time + 1);
    item.device = device;
    item.deleted = true;
    item.order = 0;
    item.fields.clear();
    changed = true;
  }
  return changed;
}

void Join(Items& state,
          const LocalItems& local,
          int64_t now,
          const std::string& device) {
  for (const auto& [id, held] : local) {
    auto [it, added] = state.try_emplace(id, held);
    if (added) {
      it->second.time = now;
      it->second.device = device;
      it->second.deleted = false;
    }
  }
}

void ForgetOldDeletions(Items& state, int64_t now) {
  std::erase_if(state, [now](const auto& entry) {
    return entry.second.deleted && entry.second.time < now - kKeepDeletedMs;
  });
}

std::vector<double> PlacesFor(const std::vector<KnownPlace>& known) {
  const size_t count = known.size();
  // The longest run of places that already goes up is kept as it is.
  std::vector<size_t> tails;
  std::vector<size_t> before(count, count);
  for (size_t i = 0; i < count; ++i) {
    if (!known[i].place) {
      continue;
    }
    auto sorted_by = [&known](size_t index) {
      return std::pair(*known[index].place, std::string_view(known[index].id));
    };
    auto at =
        std::ranges::lower_bound(tails, sorted_by(i), std::less<>(), sorted_by);
    if (at != tails.begin()) {
      before[i] = *(at - 1);
    }
    if (at == tails.end()) {
      tails.push_back(i);
    } else {
      *at = i;
    }
  }
  std::vector<bool> kept(count, false);
  for (size_t i = tails.empty() ? count : tails.back(); i != count;
       i = before[i]) {
    kept[i] = true;
  }

  std::vector<double> places(count);
  bool too_close = false;
  size_t i = 0;
  while (i < count) {
    if (kept[i]) {
      places[i] = *known[i].place;
      ++i;
      continue;
    }
    size_t end = i;
    while (end < count && !kept[end]) {
      ++end;
    }
    const size_t gap = end - i;
    double first = 1;
    double step = 1;
    if (i > 0 && end < count) {
      step = (*known[end].place - places[i - 1]) / static_cast<double>(gap + 1);
      first = places[i - 1] + step;
      too_close = too_close || step < 1e-6;
    } else if (i > 0) {
      first = places[i - 1] + 1;
    } else if (end < count) {
      first = *known[end].place - static_cast<double>(gap);
    }
    for (size_t j = 0; j < gap; ++j) {
      places[i + j] = first + step * static_cast<double>(j);
    }
    i = end;
  }
  if (too_close) {
    for (size_t j = 0; j < count; ++j) {
      places[j] = static_cast<double>(j + 1);
    }
  }
  return places;
}

bool IsRootFolder(const std::string& id) {
  return id == kBarFolder || id == kOtherFolder || id == kMobileFolder;
}

std::vector<Placed> TopDown(const Items& items) {
  std::map<std::string, std::vector<const Items::value_type*>> children;
  for (const auto& entry : items) {
    if (entry.second.deleted) {
      continue;
    }
    std::string parent = Field(entry.second, "parent");
    auto folder = items.find(parent);
    const bool is_folder = folder != items.end() && !folder->second.deleted &&
                           !folder->second.fields.contains("url");
    if (!IsRootFolder(parent) && !is_folder) {
      parent = kOtherFolder;
    }
    children[parent].push_back(&entry);
  }
  for (auto& [parent, inside] : children) {
    std::ranges::sort(inside, [](const auto* a, const auto* b) {
      return std::tie(a->second.order, a->first) <
             std::tie(b->second.order, b->first);
    });
  }

  std::vector<Placed> placed;
  std::set<std::string> done;
  auto place = [&](const std::string& root) {
    std::vector<std::string> open = {root};
    while (!open.empty()) {
      const std::string folder = open.back();
      open.pop_back();
      auto it = children.find(folder);
      if (it == children.end()) {
        continue;
      }
      for (const auto* child : it->second) {
        if (done.insert(child->first).second) {
          placed.push_back({child->first, folder});
          open.push_back(child->first);
        }
      }
    }
  };
  place(kBarFolder);
  place(kOtherFolder);
  place(kMobileFolder);
  // Whatever is left is a folder inside itself. Two devices can make one by
  // each moving a folder into the other. The first by id is taken out.
  for (const auto& [id, item] : items) {
    if (!item.deleted && done.insert(id).second) {
      placed.push_back({id, kOtherFolder});
      place(id);
    }
  }
  return placed;
}

LocalItems MatchExisting(const LocalItems& local, const Items& existing) {
  std::map<std::string, std::string> by_path;
  for (const auto& [id, item] : existing) {
    if (item.deleted || local.contains(id)) {
      continue;
    }
    std::string path = PathOf(existing, id);
    if (!path.empty()) {
      by_path.try_emplace(std::move(path), id);
    }
  }
  std::map<std::string, std::string> renamed;
  for (const auto& [id, item] : local) {
    if (existing.contains(id)) {
      continue;
    }
    auto match = by_path.find(PathOf(local, id));
    if (match != by_path.end()) {
      renamed[id] = match->second;
      by_path.erase(match);
    }
  }
  LocalItems result;
  for (const auto& [id, item] : local) {
    auto own = renamed.find(id);
    Item& copy = result[own == renamed.end() ? id : own->second];
    copy = item;
    auto parent = copy.fields.find("parent");
    if (parent != copy.fields.end()) {
      auto folder = renamed.find(parent->second);
      if (folder != renamed.end()) {
        parent->second = folder->second;
      }
    }
  }
  return result;
}

std::vector<std::string> WordsFromSecret(const std::array<uint8_t, 16>& secret,
                                         uint8_t checksum) {
  std::array<uint8_t, 17> bytes;
  std::ranges::copy(secret, bytes.begin());
  bytes[16] = checksum;
  std::vector<std::string> words;
  for (size_t word = 0; word < kWordCount; ++word) {
    size_t index = 0;
    for (size_t bit = word * kBitsPerWord; bit < (word + 1) * kBitsPerWord;
         ++bit) {
      index = index * 2 + ((bytes[bit / 8] >> (7 - bit % 8)) & 1);
    }
    words.emplace_back(kWords[index]);
  }
  return words;
}

std::optional<SecretAndChecksum> SecretFromWords(std::string_view text) {
  std::vector<std::string> typed(1);
  for (char c : text) {
    if (c >= 'A' && c <= 'Z') {
      c = static_cast<char>(c - 'A' + 'a');
    }
    if (c >= 'a' && c <= 'z') {
      typed.back().push_back(c);
    } else if (!typed.back().empty()) {
      typed.emplace_back();
    }
  }
  if (typed.back().empty()) {
    typed.pop_back();
  }
  if (typed.size() != kWordCount) {
    return std::nullopt;
  }
  std::array<uint8_t, 17> bytes = {};
  for (size_t word = 0; word < kWordCount; ++word) {
    const std::optional<size_t> index = IndexOfWord(typed[word]);
    if (!index) {
      return std::nullopt;
    }
    for (size_t offset = 0; offset < kBitsPerWord; ++offset) {
      if ((*index >> (kBitsPerWord - 1 - offset)) & 1) {
        const size_t bit = word * kBitsPerWord + offset;
        bytes[bit / 8] |= static_cast<uint8_t>(1 << (7 - bit % 8));
      }
    }
  }
  SecretAndChecksum result;
  std::ranges::copy_n(bytes.begin(), 16, result.secret.begin());
  result.checksum = bytes[16];
  return result;
}

}  // namespace wren_sync

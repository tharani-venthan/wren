// Copyright 2026 The Wren Authors
// Use of this source code is governed by a BSD-style license that can be
// found in the LICENSE file.

#ifndef CHROME_BROWSER_WREN_SYNC_WREN_SYNC_BOX_H_
#define CHROME_BROWSER_WREN_SYNC_WREN_SYNC_BOX_H_

#include <array>
#include <cstdint>
#include <optional>
#include <string>
#include <string_view>
#include <vector>

#include "base/containers/span.h"
#include "base/values.h"
#include "chrome/browser/wren_sync/wren_sync_core.h"

// How synced data is locked and written down. Android does the same in
// SyncBox.kt; keep the two in step.
//
// A file is "WREN1", a random 12-byte nonce, and the gzipped text locked with
// AES-256-GCM. The file's own name is part of the lock, so files can't be
// swapped. The key comes from the recovery phrase and never leaves the device.
namespace wren_sync {

using Secret = std::array<uint8_t, 16>;
using Key = std::array<uint8_t, 32>;

Secret NewSecret();
Key KeyFromSecret(const Secret& secret);
std::vector<std::string> WordsOf(const Secret& secret);
// nullopt if the words don't belong together, for example after a typo.
std::optional<Secret> SecretOf(std::string_view words);

std::string Seal(const Key& key, std::string_view name, std::string_view text);
std::optional<std::string> Open(const Key& key,
                                std::string_view name,
                                std::string_view sealed);

base::DictValue ValueFromItems(const Items& items);
// Skips items that make no sense.
Items ItemsFromValue(const base::DictValue& value);

}  // namespace wren_sync

#endif  // CHROME_BROWSER_WREN_SYNC_WREN_SYNC_BOX_H_

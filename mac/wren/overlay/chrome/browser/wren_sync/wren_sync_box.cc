// Copyright 2026 The Wren Authors
// Use of this source code is governed by a BSD-style license that can be
// found in the LICENSE file.

#include "chrome/browser/wren_sync/wren_sync_box.h"

#include <cmath>
#include <utility>

#include "base/check.h"
#include "base/containers/to_vector.h"
#include "base/strings/string_number_conversions.h"
#include "base/strings/string_util.h"
#include "base/strings/string_view_util.h"
#include "crypto/aead.h"
#include "crypto/hash.h"
#include "crypto/kdf.h"
#include "crypto/random.h"
#include "third_party/zlib/google/compression_utils.h"

namespace wren_sync {

namespace {

constexpr std::string_view kMark = "WREN1";
constexpr size_t kNonceBytes = 12;
// Far more than anyone's bookmarks; keeps a broken file from filling memory.
constexpr uint32_t kMaxTextBytes = 64 * 1024 * 1024;

uint8_t ChecksumOf(const Secret& secret) {
  return crypto::hash::Sha256(secret)[0];
}

}  // namespace

Secret NewSecret() {
  Secret secret;
  crypto::RandBytes(secret);
  return secret;
}

Key KeyFromSecret(const Secret& secret) {
  return crypto::kdf::Hkdf<32>(
      crypto::hash::kSha256, secret,
      base::as_byte_span(std::string_view("wren-sync-1")),
      base::as_byte_span(std::string_view("files")));
}

std::vector<std::string> WordsOf(const Secret& secret) {
  return WordsFromSecret(secret, ChecksumOf(secret));
}

std::optional<Secret> SecretOf(std::string_view words) {
  std::optional<SecretAndChecksum> found = SecretFromWords(words);
  if (!found || (ChecksumOf(found->secret) >> 4) != (found->checksum >> 4)) {
    return std::nullopt;
  }
  return found->secret;
}

std::string Seal(const Key& key, std::string_view name, std::string_view text) {
  std::string packed;
  CHECK(compression::GzipCompress(base::as_byte_span(text), &packed));
  std::array<uint8_t, kNonceBytes> nonce;
  crypto::RandBytes(nonce);
  const std::vector<uint8_t> locked =
      crypto::aead::Seal(crypto::aead::AES_256_GCM, key,
                         base::as_byte_span(packed), nonce,
                         base::as_byte_span(name));
  std::string sealed(kMark);
  sealed.append(base::as_string_view(base::span(nonce)));
  sealed.append(base::as_string_view(base::span(locked)));
  return sealed;
}

std::optional<std::string> Open(const Key& key,
                                std::string_view name,
                                std::string_view sealed) {
  if (!sealed.starts_with(kMark) ||
      sealed.size() < kMark.size() + kNonceBytes) {
    return std::nullopt;
  }
  sealed.remove_prefix(kMark.size());
  const std::optional<std::vector<uint8_t>> packed = crypto::aead::Open(
      crypto::aead::AES_256_GCM, key,
      base::as_byte_span(sealed.substr(kNonceBytes)),
      base::as_byte_span(sealed.substr(0, kNonceBytes)),
      base::as_byte_span(name));
  if (!packed || compression::GetUncompressedSize(*packed) > kMaxTextBytes) {
    return std::nullopt;
  }
  std::string text;
  if (!compression::GzipUncompress(*packed, &text)) {
    return std::nullopt;
  }
  return text;
}

base::DictValue ValueFromItems(const Items& items) {
  base::DictValue value;
  for (const auto& [id, item] : items) {
    base::DictValue entry;
    entry.Set("t", static_cast<double>(item.time));
    entry.Set("d", item.device);
    if (item.deleted) {
      entry.Set("x", 1);
    } else {
      entry.Set("o", item.order);
      base::DictValue fields;
      for (const auto& [name, text] : item.fields) {
        fields.Set(name, text);
      }
      entry.Set("f", std::move(fields));
    }
    // Ids can hold dots, which Set() leaves alone.
    value.Set(id, std::move(entry));
  }
  return value;
}

Items ItemsFromValue(const base::DictValue& value) {
  Items items;
  for (const auto [id, entry] : value) {
    const base::DictValue* dict = entry.GetIfDict();
    if (!dict || id.empty()) {
      continue;
    }
    const std::optional<double> time = dict->FindDouble("t");
    const std::string* device = dict->FindString("d");
    if (!time || !device || !std::isfinite(*time) || *time < 0 ||
        *time > 9e15) {
      continue;
    }
    Item item;
    item.time = static_cast<int64_t>(*time);
    item.device = *device;
    item.deleted = dict->contains("x");
    if (!item.deleted) {
      item.order = dict->FindDouble("o").value_or(0);
      const base::DictValue* fields = dict->FindDict("f");
      if (!fields || !std::isfinite(item.order)) {
        continue;
      }
      for (const auto [name, text] : *fields) {
        if (text.is_string()) {
          item.fields[name] = text.GetString();
        }
      }
    }
    items[id] = item;
  }
  return items;
}

}  // namespace wren_sync

// Copyright 2026 The Wren Authors
// You can use, redistribute, and/or modify this source code under
// the terms of the GPL-3.0 license that can be found in the LICENSE file.

#ifndef COMPONENTS_HELIUM_SERVICES_WREN_ADDRESSES_H_
#define COMPONENTS_HELIUM_SERVICES_WREN_ADDRESSES_H_

#include <string>
#include <string_view>

// The places on the web that belong to Wren itself. Everything else Wren talks
// to is in helium_services_helpers.cc.
//
// Only constants and small helpers live here, because chrome_elf includes this
// file and must not pull in the rest of helium_services.
namespace wren {

// Holds the list of released versions (the "updates" branch of Wren's
// repository). Every download named in it is signed with Wren's own key.
inline constexpr std::string_view kUpdateBaseUrl =
    "https://raw.githubusercontent.com/tharani-venthan/wren/updates/";

// Crash reports and feedback go to Wren's Sentry project. The key only allows
// sending, so it is safe to ship. While these are empty nothing is sent.
inline constexpr std::string_view kSentryHost = "";
inline constexpr std::string_view kSentryProject = "";
inline constexpr std::string_view kSentryKey = "";

// Wren's registration with Dropbox, for keeping devices the same. It names the
// app and is not a secret. While it is empty the devices page isn't offered.
inline constexpr std::string_view kDropboxAppKey = "xpqbe75wmgze8aj";

inline constexpr bool HasSentry() {
  return !kSentryHost.empty() && !kSentryProject.empty() && !kSentryKey.empty();
}

// An address under the Sentry project, such as "minidump/" or "envelope/".
inline std::string SentryUrl(std::string_view endpoint) {
  if (!HasSentry()) {
    return std::string();
  }
  return std::string("https://")
      .append(kSentryHost)
      .append("/api/")
      .append(kSentryProject)
      .append("/")
      .append(endpoint)
      .append("?sentry_key=")
      .append(kSentryKey);
}

// How Sentry groups reports by version.
inline std::string SentryRelease(std::string_view version) {
  return std::string("wren@").append(version);
}

}  // namespace wren

#endif  // COMPONENTS_HELIUM_SERVICES_WREN_ADDRESSES_H_

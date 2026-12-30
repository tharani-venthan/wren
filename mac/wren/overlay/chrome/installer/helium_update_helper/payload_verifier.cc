// Copyright 2026 The Helium Authors
// You can use, redistribute, and/or modify this source code under
// the terms of the GPL-3.0 license that can be found in the LICENSE file.

#include <windows.h>

#include <string>

#include "base/base64.h"
#include "chrome/installer/helium_update_helper/helium_update_helper_internal.h"
#include "third_party/boringssl/src/include/openssl/curve25519.h"

namespace helium_updater {

namespace {

bool VerifyEdDSA(base::span<const uint8_t> payload,
                 const std::string& signature_b64) {
  std::string signature;
  std::string pubkey;
  if (!base::Base64Decode(signature_b64, &signature) ||
      !base::Base64Decode(HELIUM_EDDSA_PUBKEY, &pubkey)) {
    return false;
  }

  if (signature.size() != 64 || pubkey.size() != 32 || payload.empty()) {
    return false;
  }

  return ED25519_verify(payload.data(), payload.size(),
                        reinterpret_cast<const uint8_t*>(signature.data()),
                        reinterpret_cast<const uint8_t*>(pubkey.data())) == 1;
}

}  // namespace

bool IsAcceptablePayloadPath(const base::FilePath& path) {
  return !path.empty() && path.IsAbsolute() && !path.IsNetwork();
}

bool VerifyPayload(HANDLE file,
                   const base::FilePath& path,
                   base::span<const uint8_t> bytes,
                   const std::string& signature_b64) {
  // Wren has no Windows certificate, so its own signature is what counts. It is
  // always required: `bytes` is the whole file, which stays open and locked
  // against changes until the installer has run.
  return VerifyEdDSA(bytes, signature_b64);
}

}  // namespace helium_updater

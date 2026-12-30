// Copyright 2026 The Wren Authors
// Use of this source code is governed by a BSD-style license that can be
// found in the LICENSE file.

#ifndef CHROME_BROWSER_WREN_SYNC_WREN_SYNC_SERVICE_FACTORY_H_
#define CHROME_BROWSER_WREN_SYNC_WREN_SYNC_SERVICE_FACTORY_H_

#include <memory>

#include "base/no_destructor.h"
#include "chrome/browser/profiles/profile_keyed_service_factory.h"

class Profile;

namespace wren_sync {

class WrenSyncService;

// Only for regular profiles; private windows are never synced.
class WrenSyncServiceFactory : public ProfileKeyedServiceFactory {
 public:
  static WrenSyncService* GetForProfile(Profile* profile);
  static WrenSyncServiceFactory* GetInstance();

 private:
  friend base::NoDestructor<WrenSyncServiceFactory>;

  WrenSyncServiceFactory();
  ~WrenSyncServiceFactory() override;

  // BrowserContextKeyedServiceFactory:
  std::unique_ptr<KeyedService> BuildServiceInstanceForBrowserContext(
      content::BrowserContext* context) const override;
  void RegisterProfilePrefs(
      user_prefs::PrefRegistrySyncable* registry) override;
  bool ServiceIsCreatedWithBrowserContext() const override;
  bool ServiceIsNULLWhileTesting() const override;
};

}  // namespace wren_sync

#endif  // CHROME_BROWSER_WREN_SYNC_WREN_SYNC_SERVICE_FACTORY_H_

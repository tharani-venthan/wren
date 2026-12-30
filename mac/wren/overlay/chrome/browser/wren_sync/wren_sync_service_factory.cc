// Copyright 2026 The Wren Authors
// Use of this source code is governed by a BSD-style license that can be
// found in the LICENSE file.

#include "chrome/browser/wren_sync/wren_sync_service_factory.h"

#include "chrome/browser/bookmarks/bookmark_model_factory.h"
#include "chrome/browser/profiles/profile.h"
#include "chrome/browser/ui/tabs/helium_pins_service.h"
#include "chrome/browser/ui/tabs/pinned_tab_service_factory.h"
#include "chrome/browser/wren_sync/wren_sync_service.h"

namespace wren_sync {

// static
WrenSyncService* WrenSyncServiceFactory::GetForProfile(Profile* profile) {
  return static_cast<WrenSyncService*>(
      GetInstance()->GetServiceForBrowserContext(profile, /*create=*/true));
}

// static
WrenSyncServiceFactory* WrenSyncServiceFactory::GetInstance() {
  static base::NoDestructor<WrenSyncServiceFactory> instance;
  return instance.get();
}

WrenSyncServiceFactory::WrenSyncServiceFactory()
    : ProfileKeyedServiceFactory(
          "WrenSyncService",
          ProfileSelections::Builder()
              .WithRegular(ProfileSelection::kOriginalOnly)
              .WithGuest(ProfileSelection::kNone)
              .Build()) {
  DependsOn(BookmarkModelFactory::GetInstance());
  DependsOn(PinnedTabServiceFactory::GetInstance());
}

WrenSyncServiceFactory::~WrenSyncServiceFactory() = default;

std::unique_ptr<KeyedService>
WrenSyncServiceFactory::BuildServiceInstanceForBrowserContext(
    content::BrowserContext* context) const {
  Profile* const profile = Profile::FromBrowserContext(context);
  return std::make_unique<WrenSyncService>(
      profile, BookmarkModelFactory::GetForBrowserContext(profile),
      PinnedTabServiceFactory::GetForProfile(profile));
}

void WrenSyncServiceFactory::RegisterProfilePrefs(
    user_prefs::PrefRegistrySyncable* registry) {
  WrenSyncService::RegisterProfilePrefs(registry);
}

bool WrenSyncServiceFactory::ServiceIsCreatedWithBrowserContext() const {
  return true;
}

bool WrenSyncServiceFactory::ServiceIsNULLWhileTesting() const {
  return true;
}

}  // namespace wren_sync

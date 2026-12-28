// Copyright 2026 The Wren Authors
// Use of this source code is governed by a BSD-style license that can be
// found in the LICENSE file.

#include "chrome/browser/ui/views/frame/wren_window_theme.h"

#include "base/strings/string_number_conversions.h"
#include "base/functional/bind.h"
#include "chrome/browser/profiles/profile.h"
#include "chrome/browser/themes/theme_service.h"
#include "chrome/browser/themes/theme_service_factory.h"
#include "chrome/browser/ui/browser_window/public/browser_window_interface.h"
#include "chrome/browser/ui/tab_ui_helper.h"
#include "chrome/browser/ui/tabs/tab_change_type.h"
#include "chrome/browser/ui/tabs/tab_strip_model.h"
#include "chrome/common/pref_names.h"
#include "components/prefs/pref_service.h"
#include "components/tabs/public/tab_interface.h"
#include "content/public/browser/web_contents.h"
#include "third_party/skia/include/core/SkBitmap.h"
#include "ui/base/models/image_model.h"
#include "ui/gfx/color_analysis.h"
#include "ui/gfx/color_utils.h"
#include "ui/gfx/image/image.h"
#include "ui/views/layout/wren_corner_cap.h"

WrenWindowTheme::WrenWindowTheme(BrowserWindowInterface* browser,
                                 base::RepeatingClosure on_changed)
    : browser_(browser), on_changed_(std::move(on_changed)) {
  // Popups (Settings in its own window, and sites' pop-up windows) follow
  // the theme too; installed apps keep their own colours.
  if (browser_->GetType() != BrowserWindowInterface::TYPE_NORMAL &&
      browser_->GetType() != BrowserWindowInterface::TYPE_POPUP) {
    return;
  }
  pref_change_registrar_.Init(browser_->GetProfile()->GetPrefs());
  for (const char* pref : wren_theme::kAllPrefs) {
    pref_change_registrar_.Add(
        pref, base::BindRepeating(&WrenWindowTheme::Update,
                                  base::Unretained(this)));
  }
  for (const char* pref : {wren_theme::kVersions, prefs::kBrowserColorScheme}) {
    pref_change_registrar_.Add(
        pref, base::BindRepeating(&WrenWindowTheme::FollowColorScheme,
                                  base::Unretained(this)));
  }
  native_theme_observation_.Observe(ui::NativeTheme::GetInstanceForNativeUi());
  browser_->GetTabStripModel()->AddObserver(this);
  if (tabs::TabInterface* tab = browser_->GetTabStripModel()->GetActiveTab()) {
    Observe(tab->GetContents());
  }
  FollowColorScheme();
}

WrenWindowTheme::~WrenWindowTheme() = default;

void WrenWindowTheme::FollowColorScheme() {
  Profile* const profile = browser_->GetProfile();
  const ThemeService* const themes = ThemeServiceFactory::GetForProfile(profile);
  // Incognito windows have their own colours.
  if (themes && !profile->IsOffTheRecord()) {
    wren_theme::FollowColorScheme(*profile->GetPrefs(),
                                  themes->BrowserUsesDarkColors());
  }
  Update();
}

void WrenWindowTheme::OnNativeThemeUpdated(ui::NativeTheme* observed_theme) {
  FollowColorScheme();
}

std::optional<SkColor> WrenWindowTheme::PageAccent() {
  content::WebContents* contents = web_contents();
  if (!contents) {
    return std::nullopt;
  }
  if (std::optional<SkColor> color = contents->GetThemeColor()) {
    return SkColorSetA(*color, SK_AlphaOPAQUE);
  }
  tabs::TabInterface* tab = browser_->GetTabStripModel()->GetActiveTab();
  TabUIHelper* helper = tab ? TabUIHelper::From(tab) : nullptr;
  if (!helper) {
    return std::nullopt;
  }
  const ui::ImageModel favicon = helper->GetFavicon();
  if (!favicon.IsImage()) {
    return std::nullopt;  // The default globe: no colour of its own.
  }
  const SkBitmap* bitmap = favicon.GetImage().ToSkBitmap();
  if (!bitmap || bitmap->empty()) {
    return std::nullopt;
  }
  const SkColor color = color_utils::CalculateKMeanColorOfBitmap(*bitmap);
  // Near-greys make a poor accent; keep the chosen one instead.
  color_utils::HSL hsl;
  color_utils::SkColorToHSL(color, &hsl);
  if (hsl.s < 0.15) {
    return std::nullopt;
  }
  return color;
}

void WrenWindowTheme::Update() {
  if (wren_theme::IsChangingVersion()) {
    return;  // Once at the end is enough.
  }
  const PrefService& prefs = *browser_->GetProfile()->GetPrefs();
  const bool incognito = browser_->GetProfile()->IsIncognitoProfile();

  // Corner rounding applies to the whole browser UI, theme on or off.
  const int radius = prefs.GetInteger(wren_theme::kCornerRadius);
  const int cap = radius >= wren_theme::kCornerRadiusMax ? -1 : radius;
  if (cap != applied_corner_cap_) {
    applied_corner_cap_ = cap;
    views::SetWrenCornerRadiusCap(cap);
    on_changed_.Run();
  }

  std::optional<SkColor> page_accent;
  if (wren_theme::WantsPageAccent(prefs, incognito)) {
    page_accent = PageAccent();
  }
  std::optional<wren_theme::Spec> spec =
      wren_theme::SpecFromPrefs(prefs, incognito, page_accent);
  const std::string gradient =
      prefs.GetString(wren_theme::kGradient) + "|" +
      base::NumberToString(prefs.GetInteger(wren_theme::kGradientAngle)) +
      "|" + prefs.GetString(wren_theme::kTexture);
  if (spec == spec_ && gradient == applied_gradient_) {
    return;
  }
  applied_gradient_ = gradient;
  spec_ = spec;
  supplier_ = spec ? wren_theme::SupplierFor(*spec) : nullptr;
  is_dark_ = spec && color_utils::IsDark(spec->background);
  on_changed_.Run();
}

void WrenWindowTheme::OnTabStripModelChanged(
    TabStripModel* tab_strip_model,
    const TabStripModelChange& change,
    const TabStripSelectionChange& selection) {
  if (selection.active_tab_changed()) {
    Observe(selection.new_contents);
    Update();
  }
}

void WrenWindowTheme::OnTabChangedAt(tabs::TabInterface* tab,
                                     TabChangeType change_type) {
  // The favicon may have arrived.
  if (tab == browser_->GetTabStripModel()->GetActiveTab()) {
    Update();
  }
}

void WrenWindowTheme::DidChangeThemeColor() {
  Update();
}

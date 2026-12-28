// Copyright 2026 The Wren Authors
// Use of this source code is governed by a BSD-style license that can be
// found in the LICENSE file.

#ifndef CHROME_BROWSER_UI_VIEWS_FRAME_WREN_WINDOW_THEME_H_
#define CHROME_BROWSER_UI_VIEWS_FRAME_WREN_WINDOW_THEME_H_

#include <optional>
#include <string>

#include "base/functional/callback.h"
#include "base/memory/raw_ptr.h"
#include "base/memory/scoped_refptr.h"
#include "base/scoped_observation.h"
#include "chrome/browser/ui/color/wren_theme.h"
#include "chrome/browser/ui/tabs/tab_strip_model_observer.h"
#include "components/prefs/pref_change_registrar.h"
#include "content/public/browser/web_contents_observer.h"
#include "ui/color/color_provider_key.h"
#include "ui/native_theme/native_theme.h"
#include "ui/native_theme/native_theme_observer.h"

class BrowserWindowInterface;

// Works out the Wren theme for one browser window (see wren_theme.h) and
// tells the window to recolour when it changes: when theme settings change,
// and, if the accent comes from the page, when the active tab or its colour
// changes. The page colour is the page's theme-color, or else the main colour
// of its favicon. A theme with a light and a dark version changes over when
// Wren or the system does.
class WrenWindowTheme : public TabStripModelObserver,
                        public content::WebContentsObserver,
                        public ui::NativeThemeObserver {
 public:
  WrenWindowTheme(BrowserWindowInterface* browser,
                  base::RepeatingClosure on_changed);
  WrenWindowTheme(const WrenWindowTheme&) = delete;
  WrenWindowTheme& operator=(const WrenWindowTheme&) = delete;
  ~WrenWindowTheme() override;

  // The supplier to use for this window's colours, or null for the normal
  // look.
  scoped_refptr<ui::ColorProviderKey::ThemeInitializerSupplier> supplier()
      const {
    return supplier_;
  }
  bool is_dark() const { return is_dark_; }

 private:
  void Update();
  void FollowColorScheme();
  std::optional<SkColor> PageAccent();

  // TabStripModelObserver:
  void OnTabStripModelChanged(
      TabStripModel* tab_strip_model,
      const TabStripModelChange& change,
      const TabStripSelectionChange& selection) override;
  void OnTabChangedAt(tabs::TabInterface* tab,
                      TabChangeType change_type) override;

  // content::WebContentsObserver:
  void DidChangeThemeColor() override;

  // ui::NativeThemeObserver:
  void OnNativeThemeUpdated(ui::NativeTheme* observed_theme) override;

  raw_ptr<BrowserWindowInterface> browser_;
  base::RepeatingClosure on_changed_;
  PrefChangeRegistrar pref_change_registrar_;
  base::ScopedObservation<ui::NativeTheme, ui::NativeThemeObserver>
      native_theme_observation_{this};
  std::optional<wren_theme::Spec> spec_;
  scoped_refptr<ui::ColorProviderKey::ThemeInitializerSupplier> supplier_;
  bool is_dark_ = false;
  int applied_corner_cap_ = -1;
  // The gradient last painted: its stops, direction and texture.
  std::string applied_gradient_;
};

#endif  // CHROME_BROWSER_UI_VIEWS_FRAME_WREN_WINDOW_THEME_H_

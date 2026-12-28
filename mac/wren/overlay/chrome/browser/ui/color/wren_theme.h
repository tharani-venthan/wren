// Copyright 2026 The Wren Authors
// Use of this source code is governed by a BSD-style license that can be
// found in the LICENSE file.

#ifndef CHROME_BROWSER_UI_COLOR_WREN_THEME_H_
#define CHROME_BROWSER_UI_COLOR_WREN_THEME_H_

#include <optional>
#include <vector>

#include "base/memory/scoped_refptr.h"
#include "third_party/skia/include/core/SkColor.h"
#include "ui/color/color_provider_key.h"

class PrefService;

namespace user_prefs {
class PrefRegistrySyncable;
}

// Wren themes, in the style of Vivaldi's theme editor: a background,
// foreground, highlight and accent colour, where the accent goes (tab bar,
// address bar or both), and optionally an accent taken from the current page.
// Incognito windows can have their own colours.
namespace wren_theme {

// Profile prefs. Colours are "#rrggbb" strings.
inline constexpr char kEnabled[] = "wren.theme.enabled";
inline constexpr char kBackground[] = "wren.theme.background";
inline constexpr char kForeground[] = "wren.theme.foreground";
inline constexpr char kHighlight[] = "wren.theme.highlight";
inline constexpr char kAccent[] = "wren.theme.accent";
// 0 none, 1 accent on the tab bar, 2 on the address bar, 3 unified (both).
inline constexpr char kColoringMode[] = "wren.theme.coloring_mode";
inline constexpr char kAccentFromPage[] = "wren.theme.accent_from_page";
// 0-100: the most saturated an accent may be.
inline constexpr char kAccentSaturationLimit[] =
    "wren.theme.accent_saturation_limit";
// 0-10: how far apart the window's shades are.
inline constexpr char kContrast[] = "wren.theme.contrast";
inline constexpr char kIncognitoEnabled[] = "wren.theme.incognito.enabled";
inline constexpr char kIncognitoBackground[] =
    "wren.theme.incognito.background";
inline constexpr char kIncognitoForeground[] =
    "wren.theme.incognito.foreground";
inline constexpr char kIncognitoAccent[] = "wren.theme.incognito.accent";
// 0-12: how rounded corners are, as in Vivaldi; 12 is the normal look.
inline constexpr char kCornerRadius[] = "wren.theme.corner_radius";
inline constexpr int kCornerRadiusMax = 12;
// Arc-style gradient painted behind the sidebar and tab strip: up to three
// "#rrggbb" stops separated by commas, or empty for a flat colour.
inline constexpr char kGradient[] = "wren.theme.gradient";
// CSS-style angle in degrees: 0 runs bottom to top, 90 left to right.
inline constexpr char kGradientAngle[] = "wren.theme.gradient_angle";
// Texture over the gradient: "", "grain", "sand", "denim" or "tweed".
inline constexpr char kTexture[] = "wren.theme.texture";
// The theme's light and dark versions, for one that follows light or dark:
// {"light": {"wren.theme.background": "#faf6f0", ...}, "dark": {...}} as
// JSON, or empty for a theme that is the same in both. The settings above
// always hold the version in use.
inline constexpr char kVersions[] = "wren.theme.versions";

inline constexpr const char* kAllPrefs[] = {
    kEnabled,          kBackground,          kForeground,
    kHighlight,        kAccent,              kColoringMode,
    kAccentFromPage,   kAccentSaturationLimit, kContrast,
    kIncognitoEnabled, kIncognitoBackground, kIncognitoForeground,
    kIncognitoAccent,  kCornerRadius,         kGradient,
    kGradientAngle,    kTexture,
};

void RegisterProfilePrefs(user_prefs::PrefRegistrySyncable* registry);

struct Spec {
  SkColor background;
  SkColor foreground;
  SkColor highlight;
  SkColor accent;
  int coloring_mode;
  int contrast;
  bool operator==(const Spec&) const = default;
};

// The theme for a window, or nullopt to use the normal look. `page_accent` is
// the current page's colour, used when the theme takes its accent from the
// page.
std::optional<Spec> SpecFromPrefs(const PrefService& prefs,
                                  bool incognito,
                                  std::optional<SkColor> page_accent);

// Puts the theme's light or dark version in use. Does nothing when the theme
// has no versions, or when its colours were changed by hand since: those are
// kept as they are. Returns whether anything changed.
bool FollowColorScheme(PrefService& prefs, bool dark);

// True while FollowColorScheme() is part-way through the settings.
bool IsChangingVersion();

// Whether the theme for this window wants the page's colour.
bool WantsPageAccent(const PrefService& prefs, bool incognito);

// The gradient's one to three stops, or empty when there is none to paint.
// A gradient is saved with its average as the window colour, so it shows only
// while `frame` (the window's current colour) is still that average: choosing
// another colour, or a page tinting the window, sets it aside.
std::vector<SkColor> GradientStops(const PrefService& prefs,
                                   bool incognito,
                                   SkColor frame);

// The colour supplier for `spec`. Identical specs share one supplier, so
// windows with the same colours share their colour provider.
scoped_refptr<ui::ColorProviderKey::ThemeInitializerSupplier> SupplierFor(
    const Spec& spec);

}  // namespace wren_theme

#endif  // CHROME_BROWSER_UI_COLOR_WREN_THEME_H_

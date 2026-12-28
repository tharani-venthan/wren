// Copyright 2026 The Wren Authors
// Use of this source code is governed by a BSD-style license that can be
// found in the LICENSE file.

#ifndef CHROME_BROWSER_UI_VIEWS_LOCATION_BAR_WREN_QUICK_BAR_H_
#define CHROME_BROWSER_UI_VIEWS_LOCATION_BAR_WREN_QUICK_BAR_H_

class BrowserWindowInterface;

// Wren: the quick bar, a search box over the page you are on.
//
// With this setting on, "New tab" (the button, the menu and the shortcut)
// opens the bar and leaves the page in place. It looks through the same
// things as the address bar: the web, open tabs, bookmarks and history.
// Return opens the chosen line in a new tab, or goes to the tab that already
// has it. Esc, a click outside or the shortcut again puts the bar away.

// The setting that turns this on. Off, "New tab" opens the New Tab page.
inline constexpr char kWrenQuickBarPref[] = "wren.new_tab.quick_bar";

// Opens the quick bar, or closes it if it is open, and returns true. Returns
// false when a new tab should be opened as usual: the setting is off, or the
// window has no page to show the bar over.
bool MaybeShowWrenQuickBar(BrowserWindowInterface* browser);

#endif  // CHROME_BROWSER_UI_VIEWS_LOCATION_BAR_WREN_QUICK_BAR_H_

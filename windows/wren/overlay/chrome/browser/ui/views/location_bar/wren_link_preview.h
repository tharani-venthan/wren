// Copyright 2026 The Wren Authors
// Use of this source code is governed by a BSD-style license that can be
// found in the LICENSE file.

#ifndef CHROME_BROWSER_UI_VIEWS_LOCATION_BAR_WREN_LINK_PREVIEW_H_
#define CHROME_BROWSER_UI_VIEWS_LOCATION_BAR_WREN_LINK_PREVIEW_H_

class BrowserWindowInterface;

namespace content {
class WebContents;
struct OpenURLParams;
}  // namespace content

// Wren: a look at a link without leaving the page, as in Arc's Peek.
//
// Shift-click a link and its page opens in a panel over the tab. From there it
// can become a tab of its own, with what you did in it kept, or be closed with
// Esc or a click outside. The link's menu still offers a new window, which is
// what Shift-click did before.

// The setting that turns this on (on by default).
inline constexpr char kWrenLinkPreviewPref[] = "wren.link_preview";

// Shows the preview for the navigation in `params` and returns true, if it is
// a Shift-click on a web link in a page of a normal browser window. Anything
// else is left alone and returns false.
bool MaybeShowWrenLinkPreview(BrowserWindowInterface* browser,
                              content::WebContents* source,
                              const content::OpenURLParams& params);

#endif  // CHROME_BROWSER_UI_VIEWS_LOCATION_BAR_WREN_LINK_PREVIEW_H_

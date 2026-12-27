// Copyright 2026 The Wren Authors
// Use of this source code is governed by a BSD-style license that can be
// found in the LICENSE file.

#ifndef UI_COMPOSITOR_WREN_INTERFACE_ANIMATION_H_
#define UI_COMPOSITOR_WREN_INTERFACE_ANIMATION_H_

#include "base/functional/callback.h"
#include "ui/compositor/compositor_export.h"

namespace ui {

// Wren: a way for the browser to hear, on each step, that its own interface
// is animating (a sidebar sliding, a tab closing; never a web page). Energy
// Saver uses it to lift its frame-rate limit for the moment, since a browser
// that moves at thirty frames a second on a fast display looks broken.
//
// One listener at a time; an empty callback removes it. UI thread only.
COMPOSITOR_EXPORT void SetWrenInterfaceAnimatingCallback(
    base::RepeatingClosure callback);

// Called by ui::Compositor on each step of an animation it is running.
COMPOSITOR_EXPORT void NotifyWrenInterfaceAnimating();

}  // namespace ui

#endif  // UI_COMPOSITOR_WREN_INTERFACE_ANIMATION_H_

// Copyright 2026 The Wren Authors
// Use of this source code is governed by a BSD-style license that can be
// found in the LICENSE file.

#include "ui/compositor/wren_interface_animation.h"

#include <utility>

#include "base/no_destructor.h"

namespace ui {

namespace {

base::RepeatingClosure& Callback() {
  static base::NoDestructor<base::RepeatingClosure> callback;
  return *callback;
}

}  // namespace

void SetWrenInterfaceAnimatingCallback(base::RepeatingClosure callback) {
  Callback() = std::move(callback);
}

void NotifyWrenInterfaceAnimating() {
  if (Callback()) {
    Callback().Run();
  }
}

}  // namespace ui

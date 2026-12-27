// Copyright 2018 The Chromium Authors
// Use of this source code is governed by a BSD-style license that can be
// found in the LICENSE file.

#import "components/remote_cocoa/app_shim/browser_native_widget_window_mac.h"

#import <AppKit/AppKit.h>

#include "base/command_line.h"
#include "base/mac/mac_util.h"
#include "components/remote_cocoa/app_shim/native_widget_ns_window_bridge.h"
#include "components/remote_cocoa/common/native_widget_ns_window_host.mojom.h"

namespace {
// Workaround for https://crbug.com/1369643
const double kThinControllerHeight = 0.5;
}  // namespace
@interface NSWindow (PrivateBrowserNativeWidgetAPI)
+ (Class)frameViewClassForStyleMask:(NSUInteger)windowStyle;
@end

@interface NSThemeFrame (PrivateBrowserNativeWidgetAPI)
- (CGFloat)_titlebarHeight;
- (CGFloat)_minXTitlebarWidgetInset;
- (CGFloat)_getCachedWindowCornerRadius;
- (void)setStyleMask:(NSUInteger)styleMask;
- (void)setButtonRevealAmount:(double)amount;
@end

// The base class of traffic light buttons.
WEAK_IMPORT_ATTRIBUTE
@interface _NSThemeWidget : NSButton
- (void)setRevealAmount:(double)amount;
@end

@interface BrowserWindowFrame : NativeWidgetMacNSWindowTitledFrame
@end

@implementation BrowserWindowFrame {
  BOOL _inFullScreen;
  BOOL _alwaysShowTrafficLights;
}

// NSThemeFrame overrides.

- (void)layout {
  [super layout];
  if (base::CommandLine::ForCurrentProcess()->HasSwitch(
          "hide-window-buttons")) {
    [self maybeShowTrafficLights];
  }
}

// Note that while this has an effect on the location of the window control
// widgets, this is also an important part of the functioning of immersive
// fullscreen and must not be removed lest that break.
- (CGFloat)_titlebarHeight {
  auto* window = base::apple::ObjCCast<NativeWidgetMacNSWindow>(self.window);
  remote_cocoa::NativeWidgetNSWindowBridge* bridge = window.bridge;
  if (!bridge) {
    return [super _titlebarHeight];
  }

  // The titlebar will be the same size during non-fullscreen and immersive
  // fullscreen. During content fullscreen the toolbar is hidden and the
  // titlebar will be smaller default height.
  if (!_inFullScreen || bridge->ShouldUseCustomTitlebarHeightForFullscreen()) {
    bool overrideTitlebarHeight = false;
    float titlebarHeight = 0;
    bridge->host()->GetWindowFrameTitlebarHeight(&overrideTitlebarHeight,
                                                 &titlebarHeight);
    if (overrideTitlebarHeight) {
      return titlebarHeight;
    }
  }

  return [super _titlebarHeight];
}

- (CGFloat)_minXTitlebarWidgetInset {
  // Both macOS 15- and macOS 26+ use the same inset here, but
  // 1px is invisible on macOS 15- for some reason. Ideally it should be 11px here,
  // but since it appears visually to be 11, we just use 10 here for both styles.
  // Wren: plus the floating sidebar's own inset, if the buttons sit in it.
  CGFloat extra = 0;
  if (auto* window =
          base::apple::ObjCCast<BrowserNativeWidgetWindow>(self.window)) {
    extra = window.wrenWindowButtonsExtraInset;
  }
  return 10.0 + extra;
}

// Override -_getCachedWindowCornerRadius rather than -_cornerRadius because the
// latter does fullscreen checks before calling down to the former, and other
// methods (-_topCornerSize, -_bottomCornerSize) also depend on
// _getCachedWindowCornerRadius.
- (CGFloat)_getCachedWindowCornerRadius {
  if (@available(macOS 26, *)) {
    return 10.0 /* widget position from top and left */ +
           7.0 /* widget radius */;
  }
  // Don't mess with the window radius before macOS 26, as concentricity was not
  // a design element for those releases.
  return [super _getCachedWindowCornerRadius];
}

- (void)setStyleMask:(NSUInteger)styleMask {
  _inFullScreen = (styleMask & NSWindowStyleMaskFullScreen) != 0;
  [super setStyleMask:styleMask];
}

- (BOOL)_shouldCenterTrafficLights {
  return YES;
}

- (void)setButtonRevealAmount:(double)amount {
  // Don't override the reveal amount sent to `super`. `-[NSThemeFrame
  // setButtonRevealAmount:]` performs layout operations in addition to
  // adjusting the visibility of the traffic lights. The layout changes are
  // desired and should be left intact.
  [super setButtonRevealAmount:amount];
  if (amount == 1.0 && !base::CommandLine::ForCurrentProcess()->HasSwitch(
                           "hide-window-buttons")) {
    return;
  }

  [self maybeShowTrafficLights];
}

- (void)setAlwaysShowTrafficLights:(BOOL)alwaysShow {
  _alwaysShowTrafficLights = alwaysShow;
  [self maybeShowTrafficLights];
}

- (void)maybeShowTrafficLights {
  const bool hide_window_buttons =
      base::CommandLine::ForCurrentProcess()->HasSwitch("hide-window-buttons");
  if (!_alwaysShowTrafficLights && !hide_window_buttons) {
    return;
  }
  NSWindow* window = [self window];
  const NSWindowButton kButtons[] = {
      NSWindowCloseButton,
      NSWindowMiniaturizeButton,
      NSWindowZoomButton,
  };
  for (NSWindowButton type : kButtons) {
    NSButton* button = [window standardWindowButton:type];
    if (hide_window_buttons) {
      if (!button.hidden) {
        button.hidden = YES;
      }
      continue;
    }
    CHECK(button);
    CHECK([button isKindOfClass:[_NSThemeWidget class]]);
    [button setAlphaValue:1.0];
    // macOS 27 adds -[NSThemeWidget setRevealAmount:] to control the visibility
    // of the traffic lights.
    if ([button respondsToSelector:@selector(setRevealAmount:)]) {
      [(_NSThemeWidget*)button setRevealAmount:1.0];
    }
  }
}

@end

@implementation BrowserNativeWidgetWindow {
  BOOL _appKitFullscreenOverlaySuppressed;
  NSWindow* __weak _appKitFullscreenOverlayWindow;
  // AppKit state to restore when Helium stops hosting the controls.
  BOOL _savedToolbarWindowIgnoresMouseEvents;
  BOOL _savedToolbarFrameHidden;
}

@synthesize thinTitlebarViewController = _thinTitlebarViewController;
@synthesize wrenWindowButtonsExtraInset = _wrenWindowButtonsExtraInset;

// NSWindow (PrivateAPI) overrides.

+ (Class)frameViewClassForStyleMask:(NSUInteger)windowStyle {
  // - NSThemeFrame and its subclasses will be nil if it's missing at runtime.
  if ([BrowserWindowFrame class])
    return [BrowserWindowFrame class];
  return [super frameViewClassForStyleMask:windowStyle];
}

- (instancetype)initWithContentRect:(NSRect)contentRect
                          styleMask:(NSUInteger)windowStyle
                            backing:(NSBackingStoreType)bufferingType
                              defer:(BOOL)deferCreation {
  if ((self = [super initWithContentRect:contentRect
                               styleMask:windowStyle
                                 backing:bufferingType
                                   defer:deferCreation])) {
    [NSNotificationCenter.defaultCenter
        addObserver:self
           selector:@selector(windowDidBecomeKey:)
               name:NSWindowDidBecomeKeyNotification
             object:nil];
    _thinTitlebarViewController =
        [[NSTitlebarAccessoryViewController alloc] init];
    NSView* thinView = [[NSView alloc] init];
    thinView.wantsLayer = YES;
    thinView.layer.backgroundColor = NSColor.blackColor.CGColor;
    _thinTitlebarViewController.view = thinView;
    _thinTitlebarViewController.layoutAttribute = NSLayoutAttributeBottom;
    _thinTitlebarViewController.fullScreenMinHeight = kThinControllerHeight;
    _thinTitlebarViewController.hidden = YES;
    [self addTitlebarAccessoryViewController:_thinTitlebarViewController];
  }
  return self;
}

- (void)dealloc {
  [NSNotificationCenter.defaultCenter removeObserver:self];
}

- (void)windowDidBecomeKey:(NSNotification*)notify {
  // NSToolbarFullScreenWindow should never become the key window, otherwise
  // the browser window will appear inactive. Activate the browser window
  // when this happens.
  NSWindow* toolbarWindow = notify.object;
  if (toolbarWindow.parentWindow == self &&
      remote_cocoa::IsNSToolbarFullScreenWindow(toolbarWindow)) {
    [self makeKeyAndOrderFront:nil];
  }
}

// The base implementation returns YES if the window's frame view is a custom
// class, which causes undesirable changes in behavior. AppKit NSWindow
// subclasses are known to override it and return NO.
- (BOOL)_usesCustomDrawing {
  return NO;
}

// Handle "Move focus to the window toolbar" configured in System Preferences ->
// Keyboard -> Shortcuts -> Keyboard. Usually Ctrl+F5. The argument (|unknown|)
// tends to just be nil.
- (void)_handleFocusToolbarHotKey:(id)unknown {
  remote_cocoa::NativeWidgetNSWindowBridge* bridge = [self bridge];
  if (bridge)
    bridge->host()->OnFocusWindowToolbar();
}

- (void)setAlwaysShowTrafficLights:(BOOL)alwaysShow {
  [base::apple::ObjCCastStrict<BrowserWindowFrame>(self.contentView.superview)
      setAlwaysShowTrafficLights:alwaysShow];
}

- (void)setAppKitFullscreenOverlaySuppressed:(BOOL)suppressed {
  _appKitFullscreenOverlaySuppressed = suppressed;
  [self updateAppKitFullscreenOverlay];
}

- (void)updateAppKitFullscreenOverlay {
  NSWindow* toolbarWindow = nil;
  if (_appKitFullscreenOverlaySuppressed) {
    for (NSWindow* child in self.childWindows) {
      if (remote_cocoa::IsNSToolbarFullScreenWindow(child)) {
        toolbarWindow = child;
        break;
      }
    }
  }
  if (toolbarWindow != _appKitFullscreenOverlayWindow) {
    _appKitFullscreenOverlayWindow.ignoresMouseEvents =
        _savedToolbarWindowIgnoresMouseEvents;
    _appKitFullscreenOverlayWindow.contentView.superview.hidden =
        _savedToolbarFrameHidden;
    _appKitFullscreenOverlayWindow = toolbarWindow;
    _savedToolbarWindowIgnoresMouseEvents = toolbarWindow.ignoresMouseEvents;
    _savedToolbarFrameHidden = toolbarWindow.contentView.superview.hidden;
  }
  // AppKit animates the toolbar window's alpha when revealing the menu bar.
  // Hide its frame view instead, without changing its geometry.
  toolbarWindow.contentView.superview.hidden = YES;
  toolbarWindow.ignoresMouseEvents = YES;
}

- (void)addChildWindow:(NSWindow*)child ordered:(NSWindowOrderingMode)place {
  [super addChildWindow:child ordered:place];
  [self updateAppKitFullscreenOverlay];
}

- (void)removeChildWindow:(NSWindow*)child {
  if (child == _appKitFullscreenOverlayWindow) {
    child.ignoresMouseEvents = _savedToolbarWindowIgnoresMouseEvents;
    child.contentView.superview.hidden = _savedToolbarFrameHidden;
    _appKitFullscreenOverlayWindow = nil;
  }
  [super removeChildWindow:child];
}

@end

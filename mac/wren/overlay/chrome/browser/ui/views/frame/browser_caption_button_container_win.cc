// Copyright 2020 The Chromium Authors
// Use of this source code is governed by a BSD-style license that can be
// found in the LICENSE file.

#include "chrome/browser/ui/views/frame/browser_caption_button_container_win.h"

#include <windows.h>

#include <memory>

#include "base/win/windows_version.h"
#include "chrome/app/chrome_command_ids.h"
#include "chrome/browser/profiles/profile.h"
#include "chrome/browser/ui/browser_commands.h"
#include "chrome/browser/ui/browser_window/public/browser_window_interface.h"
#include "chrome/browser/ui/frame/window_frame_util.h"
#include "chrome/browser/ui/views/frame/browser_frame_view_win.h"
#include "chrome/browser/ui/views/frame/browser_view.h"
#include "chrome/browser/ui/views/frame/windows_caption_button.h"
#include "chrome/browser/upgrade_detector/upgrade_detector.h"
#include "chrome/browser/win/titlebar_config.h"
#include "chrome/common/pref_names.h"
#include "chrome/grit/branded_strings.h"
#include "chrome/grit/generated_resources.h"
#include "components/prefs/pref_service.h"
#include "components/strings/grit/components_strings.h"
#include "ui/base/l10n/l10n_util.h"
#include "ui/base/metadata/metadata_impl_macros.h"
#include "ui/base/mojom/menu_source_type.mojom.h"
#include "ui/menus/simple_menu_model.h"
#include "ui/strings/grit/ui_strings.h"
#include "ui/views/accessibility/view_accessibility.h"
#include "ui/views/controls/menu/menu_runner.h"
#include "ui/views/layout/flex_layout.h"
#include "ui/views/view_class_properties.h"

namespace {

std::unique_ptr<WindowsCaptionButton> CreateCaptionButton(
    views::Button::PressedCallback callback,
    BrowserFrameViewWin* frame_view,
    ViewID button_type,
    int accessible_name_resource_id) {
  return std::make_unique<WindowsCaptionButton>(
      std::move(callback), frame_view, button_type,
      l10n_util::GetStringUTF16(accessible_name_resource_id));
}

bool HitTestCaptionButton(WindowsCaptionButton* button,
                          const gfx::Point& point) {
  return button && button->GetVisible() &&
         button->GetCanProcessEventsWithinSubtree() &&
         button->GetMirroredBounds().Contains(point);
}

}  // anonymous namespace

BrowserCaptionButtonContainer::BrowserCaptionButtonContainer(
    BrowserFrameViewWin* frame_view)
    : frame_view_(frame_view),
      wren_menu_button_(AddChildView(std::make_unique<WindowsCaptionButton>(
          base::BindRepeating(&BrowserCaptionButtonContainer::ShowWrenMenu,
                              base::Unretained(this)),
          frame_view_,
          VIEW_ID_MINIMIZE_BUTTON,
          u"Menu"))),
      minimize_button_(AddChildView(CreateCaptionButton(
          base::BindRepeating(&BrowserWidget::Minimize,
                              base::Unretained(frame_view_->browser_widget())),
          frame_view_,
          VIEW_ID_MINIMIZE_BUTTON,
          IDS_APP_ACCNAME_MINIMIZE))),
      maximize_button_(AddChildView(CreateCaptionButton(
          base::BindRepeating(&BrowserWidget::Maximize,
                              base::Unretained(frame_view_->browser_widget())),
          frame_view_,
          VIEW_ID_MAXIMIZE_BUTTON,
          IDS_APP_ACCNAME_MAXIMIZE))),
      restore_button_(AddChildView(CreateCaptionButton(
          base::BindRepeating(&BrowserWidget::Restore,
                              base::Unretained(frame_view_->browser_widget())),
          frame_view_,
          VIEW_ID_RESTORE_BUTTON,
          IDS_APP_ACCNAME_RESTORE))),
      close_button_(AddChildView(CreateCaptionButton(
          base::BindRepeating(&BrowserWidget::CloseWithReason,
                              base::Unretained(frame_view_->browser_widget()),
                              views::Widget::ClosedReason::kCloseButtonClicked),
          frame_view_,
          VIEW_ID_CLOSE_BUTTON,
          IDS_APP_ACCNAME_CLOSE))) {
  // Layout is horizontal, with buttons placed at the trailing end of the view.
  // This allows the container to expand to become a faux titlebar/drag handle.
  auto* const layout = SetLayoutManager(std::make_unique<views::FlexLayout>());
  layout->SetOrientation(views::LayoutOrientation::kHorizontal)
      .SetMainAxisAlignment(views::LayoutAlignment::kEnd)
      .SetCrossAxisAlignment(views::LayoutAlignment::kStretch)
      .SetDefault(
          views::kFlexBehaviorKey,
          views::FlexSpecification(views::LayoutOrientation::kHorizontal,
                                   views::MinimumFlexSizeRule::kPreferred,
                                   views::MaximumFlexSizeRule::kPreferred,
                                   /* adjust_width_for_height */ false,
                                   views::MinimumFlexSizeRule::kScaleToZero));

  if (frame_view_->GetBrowserView()->AppUsesWindowControlsOverlay()) {
    UpdateButtonToolTipsForWindowControlsOverlay();
  }

  // Wren: the menu button stands in for the toolbar's three-dot button while
  // that one is hidden.
  wren_menu_button_->SetIsWrenMenuButton();
  wren_menu_button_->SetTooltipText(u"Menu");
  wren_toolbar_menu_shown_.Init(
      prefs::kShowMenuButton,
      frame_view_->GetBrowserView()->browser()->GetProfile()->GetPrefs(),
      base::BindRepeating(&BrowserCaptionButtonContainer::UpdateButtons,
                          base::Unretained(this)));
  wren_menu_button_->SetVisible(ShouldShowWrenMenuButton());
}

bool BrowserCaptionButtonContainer::ShouldShowWrenMenuButton() const {
  return !wren_toolbar_menu_shown_.GetValue() &&
         frame_view_->GetBrowserView()->browser()->GetType() ==
             BrowserWindowInterface::Type::TYPE_NORMAL;
}

void BrowserCaptionButtonContainer::ShowWrenMenu() {
  // The few things reached for most, as in Ardia. The rest is under More.
  wren_more_model_ = std::make_unique<ui::SimpleMenuModel>(this);
  wren_more_model_->AddItemWithStringId(IDC_SHOW_TRANSLATE, IDS_SHOW_TRANSLATE);
  wren_more_model_->AddItemWithStringId(IDC_CLEAR_BROWSING_DATA,
                                        IDS_CLEAR_BROWSING_DATA);
  wren_more_model_->AddSeparator(ui::NORMAL_SEPARATOR);
  wren_more_model_->AddItemWithStringId(IDC_DEV_TOOLS, IDS_DEV_TOOLS);
  wren_more_model_->AddItemWithStringId(IDC_TASK_MANAGER, IDS_TASK_MANAGER);
  wren_more_model_->AddSeparator(ui::NORMAL_SEPARATOR);
  wren_more_model_->AddItem(IDC_FEEDBACK, u"Send &feedback");
  wren_more_model_->AddItemWithStringId(IDC_ABOUT, IDS_ABOUT);

  wren_menu_model_ = std::make_unique<ui::SimpleMenuModel>(this);
  if (UpgradeDetector::GetInstance()->notify_upgrade()) {
    wren_menu_model_->AddItem(IDC_UPGRADE_DIALOG, u"&Relaunch to update");
    wren_menu_model_->AddSeparator(ui::NORMAL_SEPARATOR);
  }
  wren_menu_model_->AddItemWithStringId(IDC_NEW_TAB, IDS_NEW_TAB);
  wren_menu_model_->AddItemWithStringId(IDC_NEW_WINDOW, IDS_NEW_WINDOW);
  wren_menu_model_->AddItemWithStringId(IDC_NEW_INCOGNITO_WINDOW,
                                        IDS_NEW_INCOGNITO_WINDOW);
  wren_menu_model_->AddSeparator(ui::NORMAL_SEPARATOR);
  wren_menu_model_->AddItemWithStringId(IDC_SHOW_HISTORY, IDS_HISTORY_MENU);
  wren_menu_model_->AddItemWithStringId(IDC_SHOW_DOWNLOADS, IDS_SHOW_DOWNLOADS);
  wren_menu_model_->AddItem(IDC_SHOW_BOOKMARK_MANAGER, u"&Bookmarks");
  wren_menu_model_->AddItemWithStringId(IDC_MANAGE_EXTENSIONS,
                                        IDS_EXTENSIONS_SUBMENU);
  wren_menu_model_->AddSeparator(ui::NORMAL_SEPARATOR);
  wren_menu_model_->AddItemWithStringId(IDC_FIND, IDS_FIND);
  wren_menu_model_->AddItemWithStringId(IDC_PRINT, IDS_PRINT);
  wren_menu_model_->AddSeparator(ui::NORMAL_SEPARATOR);
  wren_menu_model_->AddItemWithStringId(IDC_SHOW_CUSTOMIZE_CHROME_SIDE_PANEL,
                                        IDS_SHOW_CUSTOMIZE_CHROME_SIDE_PANEL);
  wren_menu_model_->AddItemWithStringId(IDC_OPTIONS, IDS_SETTINGS);
  wren_menu_model_->AddSubMenuWithStringId(IDC_MORE_TOOLS_MENU,
                                           IDS_MORE_TOOLS_MENU,
                                           wren_more_model_.get());
  wren_menu_model_->AddSeparator(ui::NORMAL_SEPARATOR);
  wren_menu_model_->AddItemWithStringId(IDC_EXIT, IDS_EXIT);

  wren_menu_runner_ = std::make_unique<views::MenuRunner>(
      wren_menu_model_.get(), views::MenuRunner::HAS_MNEMONICS);
  wren_menu_runner_->RunMenuAt(GetWidget(), nullptr,
                               wren_menu_button_->GetBoundsInScreen(),
                               views::MenuAnchorPosition::kTopRight,
                               ui::mojom::MenuSourceType::kMouse);
}

bool BrowserCaptionButtonContainer::IsCommandIdEnabled(int command_id) const {
  return command_id == IDC_MORE_TOOLS_MENU ||
         chrome::IsCommandEnabled(frame_view_->GetBrowserView()->browser(),
                                  command_id);
}

void BrowserCaptionButtonContainer::ExecuteCommand(int command_id,
                                                   int event_flags) {
  chrome::ExecuteCommand(frame_view_->GetBrowserView()->browser(), command_id);
}

bool BrowserCaptionButtonContainer::GetAcceleratorForCommandId(
    int command_id,
    ui::Accelerator* accelerator) const {
  return frame_view_->GetBrowserView()->GetAccelerator(command_id,
                                                       accelerator);
}

BrowserCaptionButtonContainer::~BrowserCaptionButtonContainer() = default;

int BrowserCaptionButtonContainer::NonClientHitTest(
    const gfx::Point& point) const {
  DCHECK(HitTestPoint(point))
      << "should only be called with a point inside this view's bounds";

  // | WCO | Win11 | Caption Button    | Output                |
  // |-----+-------+-------------------+-----------------------|
  // | No  | -     | All               | Original mapped value |
  // | Yes | No    | All               | HTCLIENT              |
  // | Yes | Yes   | Minimize, Close   | HTCLIENT              |
  // | Yes | Yes   | Maximize, Restore | HTMAXBUTTON           |

  // For views without Window Controls Overlay (WCO) enabled, the original hit
  // test result is returned as-is.

  // BrowserView covers the frame view when Window Controls Overlay is enabled.
  // The native window that encompasses Web Contents gets the mouse events meant
  // for the caption buttons, so returning HTCLIENT allows these buttons to be
  // highlighted on hover. However, on Windows 11 the maximize and restore
  // buttons must return HTMAXBUTTON so that Windows can show the Snap Layouts
  // popup when the user hovers over the maximize/restore button.

  // Wren: the menu button is an ordinary button, not one of Windows' own.
  if (HitTestCaptionButton(wren_menu_button_, point)) {
    return HTCLIENT;
  }

  int hit_test_result = HTCAPTION;
  if (HitTestCaptionButton(minimize_button_, point)) {
    hit_test_result = HTMINBUTTON;
  } else if (HitTestCaptionButton(maximize_button_, point) ||
             HitTestCaptionButton(restore_button_, point)) {
    hit_test_result = HTMAXBUTTON;
  } else if (HitTestCaptionButton(close_button_, point)) {
    hit_test_result = HTCLOSE;
  }

  // Return the base component if no button was hit or WCO is disabled.
  if (hit_test_result == HTCAPTION ||
      !frame_view_->GetBrowserView()->IsWindowControlsOverlayEnabled()) {
    return hit_test_result;
  }

  const bool is_win11_maximize =
      (hit_test_result == HTMAXBUTTON) &&
      (base::win::GetVersion() >= base::win::Version::WIN11);

  return is_win11_maximize ? HTMAXBUTTON : HTCLIENT;
}

void BrowserCaptionButtonContainer::SetCaptionButtonsCanProcessEvents(
    bool can_process_events) {
  auto apply = [can_process_events](WindowsCaptionButton* view) {
    if (view) {
      view->SetCanProcessEventsWithinSubtree(can_process_events);
    }
  };
  apply(wren_menu_button_);
  apply(minimize_button_);
  apply(maximize_button_);
  apply(restore_button_);
  apply(close_button_);
}

void BrowserCaptionButtonContainer::OnWindowControlsOverlayEnabledChanged() {
  if (frame_view_->GetBrowserView()->IsWindowControlsOverlayEnabled()) {
    SetBackground(
        views::CreateSolidBackground(frame_view_->GetTitlebarColor()));

    // BrowserView paints to a layer, so this view must do the same to ensure
    // that it paints on top of the BrowserView.
    SetPaintToLayer();
  } else {
    SetBackground(nullptr);
    DestroyLayer();
  }
  UpdateButtonToolTipsForWindowControlsOverlay();
}

void BrowserCaptionButtonContainer::OnThemeChanged() {
  if (frame_view_->GetBrowserView()->IsWindowControlsOverlayEnabled()) {
    SetBackground(
        views::CreateSolidBackground(frame_view_->GetTitlebarColor()));
  }
  views::View::OnThemeChanged();
}

void BrowserCaptionButtonContainer::ResetWindowControls() {
  wren_menu_button_->SetState(views::Button::STATE_NORMAL);
  minimize_button_->SetState(views::Button::STATE_NORMAL);
  maximize_button_->SetState(views::Button::STATE_NORMAL);
  restore_button_->SetState(views::Button::STATE_NORMAL);
  close_button_->SetState(views::Button::STATE_NORMAL);
  InvalidateLayout();
}

void BrowserCaptionButtonContainer::AddedToWidget() {
  views::Widget* const widget = GetWidget();

  CHECK(!widget_observation_.IsObserving(), base::NotFatalUntil::M162);
  widget_observation_.Observe(widget);

  UpdateButtons();

  if (frame_view_->GetBrowserView()->IsWindowControlsOverlayEnabled()) {
    SetBackground(
        views::CreateSolidBackground(frame_view_->GetTitlebarColor()));
    // BrowserView paints to a layer, so this must do the same to ensure that it
    // paints on top of the BrowserView.
    SetPaintToLayer();
  }
}

void BrowserCaptionButtonContainer::RemovedFromWidget() {
  CHECK(widget_observation_.IsObserving(), base::NotFatalUntil::M162);
  widget_observation_.Reset();
}

void BrowserCaptionButtonContainer::OnWidgetBoundsChanged(
    views::Widget* widget,
    const gfx::Rect& new_bounds) {
  UpdateButtons();
}

void BrowserCaptionButtonContainer::UpdateButtons() {
  wren_menu_button_->SetVisible(ShouldShowWrenMenuButton());
  minimize_button_->SetVisible(frame_view_->GetBrowserView()->CanMinimize());

  const bool is_maximized = frame_view_->IsMaximized();
  const bool can_maximize = frame_view_->GetBrowserView()->CanMaximize();
  restore_button_->SetVisible(is_maximized && can_maximize);
  maximize_button_->SetVisible(!is_maximized && can_maximize);

  close_button_->SetVisible(true);

  // In touch mode, windows cannot be taken out of fullscreen or tiled mode, so
  // the maximize/restore button should be disabled, unless the window is not
  // maximized. TODO(crbug.com/40849150): Also check if the window is tiled.
  const bool is_touch = ui::TouchUiController::Get()->touch_ui();
  restore_button_->SetEnabled(!is_touch);
  maximize_button_->SetEnabled(!is_touch || !is_maximized);
}

void BrowserCaptionButtonContainer::
    UpdateButtonToolTipsForWindowControlsOverlay() {
  if (frame_view_->GetBrowserView()->IsWindowControlsOverlayEnabled()) {
    minimize_button_->SetTooltipText(
        minimize_button_->GetViewAccessibility().GetCachedName());
    close_button_->SetTooltipText(
        close_button_->GetViewAccessibility().GetCachedName());
    // Windows 11 displays the Snap Layouts popup when hovering over maximize/
    // restore buttons, making tooltips redundant and potentially interfering
    // with the Snap Layouts UI. On older Windows versions, tooltips provide
    // necessary accessibility information since Snap Layouts are not available.
    const bool is_win11_or_greater =
        base::win::GetVersion() >= base::win::Version::WIN11;
    maximize_button_->SetTooltipText(
        is_win11_or_greater
            ? u""
            : maximize_button_->GetViewAccessibility().GetCachedName());
    restore_button_->SetTooltipText(
        is_win11_or_greater
            ? u""
            : restore_button_->GetViewAccessibility().GetCachedName());
  } else {
    minimize_button_->SetTooltipText(u"");
    maximize_button_->SetTooltipText(u"");
    restore_button_->SetTooltipText(u"");
    close_button_->SetTooltipText(u"");
  }
}

BEGIN_METADATA(BrowserCaptionButtonContainer)
END_METADATA

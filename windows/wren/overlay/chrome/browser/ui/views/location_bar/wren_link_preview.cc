// Copyright 2026 The Wren Authors
// Use of this source code is governed by a BSD-style license that can be
// found in the LICENSE file.

#include "chrome/browser/ui/views/location_bar/wren_link_preview.h"

#include <algorithm>
#include <memory>
#include <string>
#include <utility>

#include "base/functional/bind.h"
#include "base/memory/raw_ptr.h"
#include "base/memory/weak_ptr.h"
#include "base/scoped_observation.h"
#include "base/strings/utf_string_conversions.h"
#include "base/task/sequenced_task_runner.h"
#include "chrome/browser/profiles/profile.h"
#include "chrome/browser/ui/browser_tabstrip.h"
#include "chrome/browser/ui/browser_window/public/browser_window_interface.h"
#include "chrome/browser/ui/navigator/browser_navigator.h"
#include "chrome/browser/ui/navigator/browser_navigator_params.h"
#include "chrome/browser/ui/views/frame/browser_view.h"
#include "components/input/native_web_keyboard_event.h"
#include "components/prefs/pref_service.h"
#include "components/vector_icons/vector_icons.h"
#include "content/public/browser/navigation_controller.h"
#include "content/public/browser/navigation_handle.h"
#include "content/public/browser/page_navigator.h"
#include "content/public/browser/web_contents.h"
#include "content/public/browser/web_contents_delegate.h"
#include "content/public/browser/web_contents_observer.h"
#include "third_party/blink/public/mojom/window_features/window_features.mojom.h"
#include "ui/base/accelerators/accelerator.h"
#include "ui/base/metadata/metadata_header_macros.h"
#include "ui/base/metadata/metadata_impl_macros.h"
#include "ui/base/mojom/dialog_button.mojom.h"
#include "ui/base/page_transition_types.h"
#include "ui/base/window_open_disposition.h"
#include "ui/events/keycodes/keyboard_codes.h"
#include "ui/gfx/geometry/insets.h"
#include "ui/gfx/geometry/size.h"
#include "ui/gfx/text_constants.h"
#include "ui/views/bubble/bubble_border.h"
#include "ui/views/bubble/bubble_dialog_delegate_view.h"
#include "ui/views/controls/button/image_button.h"
#include "ui/views/controls/button/image_button_factory.h"
#include "ui/views/controls/button/md_text_button.h"
#include "ui/views/controls/label.h"
#include "ui/views/controls/webview/unhandled_keyboard_event_handler.h"
#include "ui/views/controls/webview/webview.h"
#include "ui/views/layout/box_layout.h"
#include "ui/views/layout/box_layout_view.h"
#include "ui/views/style/typography.h"
#include "ui/views/view.h"
#include "ui/views/widget/widget.h"
#include "ui/views/widget/widget_observer.h"
#include "url/gurl.h"

namespace {

// Room around the page, so its square corners stay inside the panel's round
// ones, and the height of the row above it.
constexpr int kPagePadding = 6;
constexpr int kHeaderHeight = 36;
// The panel covers most of the page under it, but leaves the page's edge in
// view so it is plain that the page is still there.
constexpr float kWidthShare = 0.86f;
constexpr float kHeightShare = 0.9f;
constexpr int kMinWidth = 420;
constexpr int kMaxWidth = 1280;
constexpr int kMinHeight = 320;

// The open preview: the bubble's delegate and widget, owned here because a
// client-owned widget keeps neither. One preview at a time.
class OpenPreview : public views::WidgetObserver {
 public:
  OpenPreview(std::unique_ptr<views::BubbleDialogDelegate> delegate,
              std::unique_ptr<views::Widget> widget)
      : delegate_(std::move(delegate)), widget_(std::move(widget)) {
    observation_.Observe(widget_.get());
  }
  ~OpenPreview() override {
    observation_.Reset();
    widget_.reset();
    delegate_.reset();
  }
  views::Widget* widget() { return widget_.get(); }

  // views::WidgetObserver: the browser window closed under the preview.
  void OnWidgetDestroying(views::Widget* widget) override;

 private:
  std::unique_ptr<views::BubbleDialogDelegate> delegate_;
  std::unique_ptr<views::Widget> widget_;
  base::ScopedObservation<views::Widget, views::WidgetObserver> observation_{
      this};
};

OpenPreview* g_open_preview = nullptr;
// Counts previews opened, so a removal queued for one never hits a later one.
int g_open_preview_id = 0;

void DestroyOpenPreview() {
  delete std::exchange(g_open_preview, nullptr);
}

// Removes the open preview on the next turn of the message loop. Used when
// the close starts inside it (a button in it, Esc, a click outside), where
// deleting it straight away would pull it out from under the code running.
void DestroyOpenPreviewSoon() {
  base::SequencedTaskRunner::GetCurrentDefault()->PostTask(
      FROM_HERE, base::BindOnce(
                     [](int id) {
                       if (g_open_preview && g_open_preview_id == id) {
                         DestroyOpenPreview();
                       }
                     },
                     g_open_preview_id));
}

void OpenPreview::OnWidgetDestroying(views::Widget* widget) {
  observation_.Reset();
  DestroyOpenPreviewSoon();
}

// What the panel holds: a row with the page's title, "Open as tab" and a
// close button, and under it the page itself.
class LinkPreviewView : public views::View,
                        public content::WebContentsDelegate,
                        public content::WebContentsObserver {
  METADATA_HEADER(LinkPreviewView, views::View)

 public:
  LinkPreviewView(BrowserWindowInterface* browser,
                  const gfx::Size& size,
                  const content::OpenURLParams& params)
      : browser_(browser->GetWeakPtr()), size_(size) {
    auto* layout = SetLayoutManager(std::make_unique<views::BoxLayout>(
        views::BoxLayout::Orientation::kVertical, gfx::Insets(kPagePadding),
        kPagePadding));

    auto* header = AddChildView(std::make_unique<views::BoxLayoutView>());
    header->SetOrientation(views::BoxLayout::Orientation::kHorizontal);
    header->SetCrossAxisAlignment(views::BoxLayout::CrossAxisAlignment::kCenter);
    header->SetBetweenChildSpacing(8);
    header->SetInsideBorderInsets(gfx::Insets::TLBR(0, 8, 0, 0));
    header->SetPreferredSize(gfx::Size(0, kHeaderHeight));

    title_ = header->AddChildView(std::make_unique<views::Label>(
        base::UTF8ToUTF16(params.url.GetHost()), views::style::CONTEXT_LABEL,
        views::style::STYLE_SECONDARY));
    title_->SetHorizontalAlignment(gfx::ALIGN_LEFT);
    title_->SetElideBehavior(gfx::ELIDE_TAIL);
    header->SetFlexForView(title_, 1);

    auto* open = header->AddChildView(std::make_unique<views::MdTextButton>(
        base::BindRepeating(&LinkPreviewView::OpenAsTab,
                            base::Unretained(this)),
        u"Open as tab"));
    open->SetTooltipText(u"Keep this page as a tab of its own");

    auto* close = header->AddChildView(
        views::CreateVectorImageButtonWithNativeTheme(
            base::BindRepeating(&LinkPreviewView::Close,
                                base::Unretained(this)),
            vector_icons::kCloseIcon));
    close->SetTooltipText(u"Close (Esc)");
    close->GetViewAccessibility().SetName(u"Close preview");

    web_view_ = AddChildView(
        std::make_unique<views::WebView>(browser->GetProfile()));
    layout->SetFlexForView(web_view_, 1);

    contents_ = content::WebContents::Create(
        content::WebContents::CreateParams(browser->GetProfile()));
    contents_->SetDelegate(this);
    Observe(contents_.get());
    web_view_->SetWebContents(contents_.get());
    contents_->GetController().LoadURLWithParams(
        content::NavigationController::LoadURLParams(params));

    // Command-Return (Control-Return elsewhere) keeps the page as a tab.
    AddAccelerator(ui::Accelerator(ui::VKEY_RETURN, ui::EF_PLATFORM_ACCELERATOR));
  }

  LinkPreviewView(const LinkPreviewView&) = delete;
  LinkPreviewView& operator=(const LinkPreviewView&) = delete;

  ~LinkPreviewView() override {
    if (contents_) {
      web_view_->SetWebContents(nullptr);
      contents_->SetDelegate(nullptr);
    }
  }

  views::View* page() { return web_view_; }

  // views::View:
  gfx::Size CalculatePreferredSize(
      const views::SizeBounds& available_size) const override {
    return size_;
  }

  bool AcceleratorPressed(const ui::Accelerator& accelerator) override {
    if (accelerator.key_code() == ui::VKEY_RETURN) {
      OpenAsTab();
      return true;
    }
    return views::View::AcceleratorPressed(accelerator);
  }

  // content::WebContentsDelegate:
  content::WebContents* OpenURLFromTab(
      content::WebContents* source,
      const content::OpenURLParams& params,
      base::OnceCallback<void(content::NavigationHandle&)>
          navigation_handle_callback) override {
    // Links followed in the preview stay in it. Anything that asks for a tab
    // or window of its own goes to the browser.
    if (params.disposition == WindowOpenDisposition::kCurrentTab) {
      base::WeakPtr<content::NavigationHandle> handle =
          source->GetController().LoadURLWithParams(
              content::NavigationController::LoadURLParams(params));
      if (navigation_handle_callback && handle) {
        std::move(navigation_handle_callback).Run(*handle);
      }
      return source;
    }
    if (!browser_) {
      return nullptr;
    }
    return browser_->OpenURL(params, std::move(navigation_handle_callback));
  }

  content::WebContents* AddNewContents(
      content::WebContents* source,
      std::unique_ptr<content::WebContents> new_contents,
      const GURL& target_url,
      WindowOpenDisposition disposition,
      const blink::mojom::WindowFeatures& window_features,
      bool user_gesture,
      bool* was_blocked) override {
    // A page the preview opens (a link made for a new tab) becomes a tab.
    if (!browser_ || !user_gesture) {
      if (was_blocked) {
        *was_blocked = true;
      }
      return nullptr;
    }
    return chrome::AddWebContents(browser_.get(), nullptr,
                                  std::move(new_contents), target_url,
                                  disposition, window_features);
  }

  void CloseContents(content::WebContents* source) override { Close(); }

  bool HandleKeyboardEvent(content::WebContents* source,
                           const input::NativeWebKeyboardEvent& event) override {
    return unhandled_keyboard_event_handler_.HandleKeyboardEvent(
        event, GetFocusManager());
  }

  // content::WebContentsObserver:
  void TitleWasSet(content::NavigationEntry* entry) override {
    if (contents_ && !contents_->GetTitle().empty()) {
      title_->SetText(contents_->GetTitle());
    }
  }

 private:
  // Moves the page into the tab strip as it is, and closes the panel.
  void OpenAsTab() {
    if (!contents_ || !browser_) {
      return;
    }
    web_view_->SetWebContents(nullptr);
    contents_->SetDelegate(nullptr);
    Observe(nullptr);
    NavigateParams navigate(browser_.get(), std::move(contents_));
    navigate.disposition = WindowOpenDisposition::kNewForegroundTab;
    navigate.window_action = NavigateParams::WindowAction::kShowWindow;
    Navigate(&navigate);
    Close();
  }

  void Close() {
    if (views::Widget* widget = GetWidget()) {
      widget->CloseWithReason(views::Widget::ClosedReason::kCloseButtonClicked);
    }
  }

  base::WeakPtr<BrowserWindowInterface> browser_;
  const gfx::Size size_;
  std::unique_ptr<content::WebContents> contents_;
  raw_ptr<views::Label> title_ = nullptr;
  raw_ptr<views::WebView> web_view_ = nullptr;
  views::UnhandledKeyboardEventHandler unhandled_keyboard_event_handler_;
};

BEGIN_METADATA(LinkPreviewView)
END_METADATA

}  // namespace

bool MaybeShowWrenLinkPreview(BrowserWindowInterface* browser,
                              content::WebContents* source,
                              const content::OpenURLParams& params) {
  // Shift-click arrives as a request for a new window, made by the person,
  // for a link in a page. The link's own menu asks the same way but says so.
  if (params.disposition != WindowOpenDisposition::kNewWindow ||
      !params.user_gesture || params.started_from_context_menu || !source ||
      !params.url.SchemeIsHTTPOrHTTPS() ||
      !ui::PageTransitionCoreTypeIs(params.transition,
                                    ui::PAGE_TRANSITION_LINK)) {
    return false;
  }
  if (!browser ||
      browser->GetType() != BrowserWindowInterface::Type::TYPE_NORMAL ||
      !browser->GetProfile()->GetPrefs()->GetBoolean(kWrenLinkPreviewPref)) {
    return false;
  }
  BrowserView* browser_view = BrowserView::GetBrowserViewForBrowser(browser);
  views::View* anchor =
      browser_view ? browser_view->contents_container() : nullptr;
  if (!anchor || !anchor->GetWidget()) {
    return false;
  }

  // One at a time: a second Shift-click replaces the first.
  if (g_open_preview) {
    DestroyOpenPreview();
  }

  const gfx::Size area = anchor->size();
  const gfx::Size size(
      std::clamp(static_cast<int>(area.width() * kWidthShare),
                 std::min(kMinWidth, area.width()),
                 std::max(kMinWidth, kMaxWidth)),
      std::max(std::min(kMinHeight, area.height()),
               static_cast<int>(area.height() * kHeightShare)));

  auto delegate = std::make_unique<views::BubbleDialogDelegate>(
      anchor, views::BubbleBorder::FLOAT, views::BubbleBorder::DIALOG_SHADOW);
  delegate->SetShowTitle(false);
  delegate->SetShowCloseButton(false);
  delegate->SetButtons(static_cast<int>(ui::mojom::DialogButton::kNone));
  delegate->set_close_on_deactivate(true);
  delegate->set_margins(gfx::Insets());
  delegate->SetAccessibleTitle(u"Link preview");
  auto view = std::make_unique<LinkPreviewView>(browser, size, params);
  delegate->SetInitiallyFocusedView(view->page());
  delegate->SetContentsView(std::move(view));
  // Any close hides the panel at once and removes it just after.
  std::unique_ptr<views::Widget> widget =
      views::BubbleDialogDelegate::CreateBubble(
          delegate.get(), base::BindOnce([](views::Widget::ClosedReason) {
            if (g_open_preview) {
              g_open_preview->widget()->Hide();
              DestroyOpenPreviewSoon();
            }
          }));
  ++g_open_preview_id;
  g_open_preview = new OpenPreview(std::move(delegate), std::move(widget));
  g_open_preview->widget()->Show();
  return true;
}

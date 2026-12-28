// Copyright 2026 The Wren Authors
// Use of this source code is governed by a BSD-style license that can be
// found in the LICENSE file.

#include "chrome/browser/ui/views/location_bar/wren_quick_bar.h"

#include <algorithm>
#include <memory>
#include <optional>
#include <string>
#include <utility>
#include <vector>

#include "base/feature_list.h"
#include "base/functional/bind.h"
#include "base/memory/raw_ptr.h"
#include "base/memory/weak_ptr.h"
#include "base/scoped_observation.h"
#include "base/strings/string_util.h"
#include "base/strings/utf_string_conversions.h"
#include "base/task/sequenced_task_runner.h"
#include "base/time/time.h"
#include "chrome/browser/autocomplete/chrome_autocomplete_provider_client.h"
#include "chrome/browser/autocomplete/chrome_autocomplete_scheme_classifier.h"
#include "chrome/browser/bookmarks/bookmark_model_factory.h"
#include "chrome/browser/favicon/favicon_service_factory.h"
#include "chrome/browser/history/history_service_factory.h"
#include "chrome/browser/profiles/profile.h"
#include "chrome/browser/search/search.h"
#include "chrome/browser/search_engines/template_url_service_factory.h"
#include "chrome/browser/ui/browser_commands.h"
#include "chrome/browser/ui/browser_window/public/browser_window_interface.h"
#include "chrome/browser/ui/navigator/browser_navigator.h"
#include "chrome/browser/ui/navigator/browser_navigator_params.h"
#include "chrome/browser/ui/tabs/tab_strip_model.h"
#include "chrome/browser/ui/views/frame/browser_view.h"
#include "chrome/common/webui_url_constants.h"
#include "components/bookmarks/browser/bookmark_model.h"
#include "components/bookmarks/browser/bookmark_node.h"
#include "components/keyed_service/core/service_access_type.h"
#include "components/omnibox/browser/autocomplete_classifier.h"
#include "components/omnibox/browser/autocomplete_controller.h"
#include "components/omnibox/browser/autocomplete_controller_config.h"
#include "components/omnibox/browser/autocomplete_enums.h"
#include "components/omnibox/browser/autocomplete_input.h"
#include "components/omnibox/browser/autocomplete_match.h"
#include "components/omnibox/browser/autocomplete_match_type.h"
#include "components/omnibox/browser/autocomplete_result.h"
#include "components/omnibox/browser/favicon_cache.h"
#include "components/omnibox/common/omnibox_features.h"
#include "components/prefs/pref_service.h"
#include "components/search_engines/template_url.h"
#include "components/search_engines/template_url_service.h"
#include "components/vector_icons/vector_icons.h"
#include "content/public/browser/web_contents.h"
#include "third_party/metrics_proto/omnibox_event.pb.h"
#include "ui/accessibility/ax_enums.mojom.h"
#include "ui/base/accelerators/accelerator.h"
#include "ui/base/metadata/metadata_header_macros.h"
#include "ui/base/metadata/metadata_impl_macros.h"
#include "ui/base/models/image_model.h"
#include "ui/base/mojom/dialog_button.mojom.h"
#include "ui/base/page_transition_types.h"
#include "ui/base/window_open_disposition.h"
#include "ui/color/color_id.h"
#include "ui/display/screen.h"
#include "ui/events/event.h"
#include "ui/events/keycodes/keyboard_codes.h"
#include "ui/gfx/font_list.h"
#include "ui/gfx/geometry/insets.h"
#include "ui/gfx/geometry/point.h"
#include "ui/gfx/geometry/rect.h"
#include "ui/gfx/geometry/size.h"
#include "ui/gfx/image/image.h"
#include "ui/gfx/text_constants.h"
#include "ui/gfx/vector_icon_types.h"
#include "ui/views/accessibility/view_accessibility.h"
#include "ui/views/background.h"
#include "ui/views/bubble/bubble_border.h"
#include "ui/views/bubble/bubble_dialog_delegate_view.h"
#include "ui/views/controls/button/button.h"
#include "ui/views/controls/focus_ring.h"
#include "ui/views/controls/image_view.h"
#include "ui/views/controls/label.h"
#include "ui/views/controls/separator.h"
#include "ui/views/controls/textfield/textfield.h"
#include "ui/views/controls/textfield/textfield_controller.h"
#include "ui/views/layout/box_layout.h"
#include "ui/views/layout/box_layout_view.h"
#include "ui/views/layout/flex_layout.h"
#include "ui/views/layout/flex_layout_types.h"
#include "ui/views/layout/wren_corner_cap.h"
#include "ui/views/style/typography.h"
#include "ui/views/view.h"
#include "ui/views/view_class_properties.h"
#include "ui/views/widget/widget.h"
#include "ui/views/widget/widget_observer.h"
#include "url/gurl.h"
#include "url/url_constants.h"

namespace {

constexpr int kMaxWidth = 660;
constexpr int kMinWidth = 300;
constexpr int kSideRoom = 24;
constexpr int kFieldHeight = 52;
constexpr int kRowHeight = 40;
constexpr int kPadding = 8;
constexpr int kIconSize = 16;
constexpr int kMaxRows = 8;
constexpr int kMaxBookmarks = 6;
// How far down the page the bar hangs, so it is where the eyes already are.
constexpr float kDropShare = 0.16f;
// A press on "New tab" while the bar is open first closes it (the bar loses
// the keyboard), then arrives as a request to open it. Requests this soon
// after are that same press.
constexpr base::TimeDelta kSamePress = base::Milliseconds(350);

// One line of the bar.
struct Line {
  enum class Kind { kNewTabPage, kSite, kSearch };

  Kind kind = Kind::kSite;
  std::u16string title;
  std::u16string detail;
  GURL url;
  ui::PageTransition transition = ui::PAGE_TRANSITION_TYPED;
  // The page is open in a tab already: go there instead.
  bool open_already = false;
  bool added_https = false;
  bool typed_http = false;
  raw_ptr<const gfx::VectorIcon> icon = nullptr;
};

class LineView : public views::Button {
  METADATA_HEADER(LineView, views::Button)

 public:
  LineView(const Line& line,
           base::RepeatingClosure on_press,
           base::RepeatingClosure on_point)
      : views::Button(std::move(on_press)), on_point_(std::move(on_point)) {
    SetFocusBehavior(FocusBehavior::NEVER);
    SetRequestFocusOnPress(false);
    SetPreferredSize(gfx::Size(0, kRowHeight));
    auto* layout = SetLayoutManager(std::make_unique<views::FlexLayout>());
    layout->SetOrientation(views::LayoutOrientation::kHorizontal)
        .SetCrossAxisAlignment(views::LayoutAlignment::kCenter)
        .SetInteriorMargin(gfx::Insets::VH(0, 12));

    icon_name_ = line.icon;
    icon_ = AddChildView(std::make_unique<views::ImageView>());
    icon_->SetImageSize(gfx::Size(kIconSize, kIconSize));
    icon_->SetProperty(views::kMarginsKey, gfx::Insets::TLBR(0, 0, 0, 12));

    title_ = AddText(line.title, 1);
    if (!line.detail.empty()) {
      detail_ = AddText(line.detail, 2);
      detail_->SetProperty(views::kMarginsKey, gfx::Insets::TLBR(0, 10, 0, 0));
    }
    auto* space = AddChildView(std::make_unique<views::View>());
    space->SetProperty(views::kFlexBehaviorKey,
                       views::FlexSpecification(
                           views::MinimumFlexSizeRule::kScaleToZero,
                           views::MaximumFlexSizeRule::kUnbounded)
                           .WithOrder(3));
    if (line.open_already) {
      note_ = AddChildView(std::make_unique<views::Label>(
          u"Go to tab", views::style::CONTEXT_LABEL));
      note_->SetProperty(views::kMarginsKey, gfx::Insets::TLBR(0, 12, 0, 0));
    }
    // The line is one thing to point at, whatever part of it is under the
    // pointer.
    for (views::View* child : children()) {
      child->SetCanProcessEventsWithinSubtree(false);
    }

    std::u16string name = line.title;
    for (const std::u16string& more :
         {line.detail,
          line.open_already ? std::u16string(u"Go to tab") : u""}) {
      if (!more.empty()) {
        name += u", " + more;
      }
    }
    GetViewAccessibility().SetRole(ax::mojom::Role::kListBoxOption);
    GetViewAccessibility().SetName(name);
    Paint();
  }

  void SetChosen(bool chosen) {
    chosen_ = chosen;
    GetViewAccessibility().SetIsSelected(chosen);
    Paint();
  }

  void SetSiteIcon(const gfx::Image& image) {
    site_icon_ = image;
    Paint();
  }

  // views::Button:
  void OnMouseMoved(const ui::MouseEvent& event) override {
    views::Button::OnMouseMoved(event);
    on_point_.Run();
  }

 private:
  views::Label* AddText(const std::u16string& text, int order) {
    auto* label = AddChildView(
        std::make_unique<views::Label>(text, views::style::CONTEXT_LABEL));
    label->SetHorizontalAlignment(gfx::ALIGN_LEFT);
    label->SetElideBehavior(gfx::ELIDE_TAIL);
    label->SetProperty(views::kFlexBehaviorKey,
                       views::FlexSpecification(
                           views::MinimumFlexSizeRule::kScaleToZero,
                           views::MaximumFlexSizeRule::kPreferred)
                           .WithOrder(order));
    return label;
  }

  void Paint() {
    SetBackground(chosen_ ? views::CreateRoundedRectBackground(
                                ui::kColorSysTonalContainer,
                                views::WrenCapCornerRadius(10))
                          : nullptr);
    const ui::ColorId text = chosen_ ? ui::kColorSysOnTonalContainer
                                     : ui::kColorSysOnSurface;
    const ui::ColorId quiet = chosen_ ? ui::kColorSysOnTonalContainer
                                      : ui::kColorSysOnSurfaceSubtle;
    title_->SetEnabledColor(text);
    if (detail_) {
      detail_->SetEnabledColor(quiet);
    }
    if (note_) {
      note_->SetEnabledColor(quiet);
    }
    if (!site_icon_.IsEmpty()) {
      icon_->SetImage(ui::ImageModel::FromImage(site_icon_));
    } else if (icon_name_) {
      icon_->SetImage(
          ui::ImageModel::FromVectorIcon(*icon_name_, quiet, kIconSize));
    }
  }

  base::RepeatingClosure on_point_;
  bool chosen_ = false;
  raw_ptr<const gfx::VectorIcon> icon_name_ = nullptr;
  gfx::Image site_icon_;
  raw_ptr<views::ImageView> icon_ = nullptr;
  raw_ptr<views::Label> title_ = nullptr;
  raw_ptr<views::Label> detail_ = nullptr;
  raw_ptr<views::Label> note_ = nullptr;
};

BEGIN_METADATA(LineView)
END_METADATA

// Hangs the bar from a line near the top of the page, so it stays put and
// grows downwards as lines come and go.
class QuickBarDelegate : public views::BubbleDialogDelegate {
 public:
  explicit QuickBarDelegate(views::View* page)
      : views::BubbleDialogDelegate(page,
                                    views::BubbleBorder::TOP_CENTER,
                                    views::BubbleBorder::DIALOG_SHADOW) {}

  // views::BubbleDialogDelegate:
  gfx::Rect GetAnchorRect() const override {
    gfx::Rect page = views::BubbleDialogDelegate::GetAnchorRect();
    return gfx::Rect(page.x(),
                     page.y() + static_cast<int>(page.height() * kDropShare),
                     page.width(), 1);
  }
};

// What the bar holds: the field, and the lines under it.
class QuickBarView : public views::BoxLayoutView,
                     public views::TextfieldController,
                     public AutocompleteController::Observer {
  METADATA_HEADER(QuickBarView, views::BoxLayoutView)

 public:
  QuickBarView(BrowserWindowInterface* browser, int width, int max_rows)
      : browser_(browser->GetWeakPtr()),
        profile_(browser->GetProfile()),
        width_(width),
        max_rows_(max_rows),
        site_icons_(FaviconServiceFactory::GetForProfile(
                        profile_,
                        ServiceAccessType::EXPLICIT_ACCESS),
                    HistoryServiceFactory::GetForProfile(
                        profile_,
                        ServiceAccessType::EXPLICIT_ACCESS)),
        pointer_(display::Screen::Get()->GetCursorScreenPoint()) {
    SetOrientation(views::BoxLayout::Orientation::kVertical);

    auto* top = AddChildView(std::make_unique<views::BoxLayoutView>());
    top->SetOrientation(views::BoxLayout::Orientation::kHorizontal);
    top->SetCrossAxisAlignment(views::BoxLayout::CrossAxisAlignment::kCenter);
    top->SetInsideBorderInsets(gfx::Insets::VH(0, 18));
    top->SetBetweenChildSpacing(12);
    top->SetPreferredSize(gfx::Size(0, kFieldHeight));
    auto* glass = top->AddChildView(std::make_unique<views::ImageView>());
    glass->SetImage(ui::ImageModel::FromVectorIcon(
        vector_icons::kSearchIcon, ui::kColorSysOnSurfaceSubtle, 20));

    field_ = top->AddChildView(std::make_unique<views::Textfield>());
    field_->SetController(this);
    field_->SetBorder(nullptr);
    field_->SetBackgroundEnabled(false);
    field_->RemoveHoverEffect();
    views::FocusRing::Remove(field_);
    const gfx::FontList font = field_->GetFontList().DeriveWithSizeDelta(5);
    field_->SetFontList(font);
    field_->set_placeholder_font_list(font);
    field_->SetPlaceholderText(Hint());
    field_->GetViewAccessibility().SetName(u"Search or type an address");
    top->SetFlexForView(field_, 1);

    line_under_ = AddChildView(std::make_unique<views::Separator>());
    lines_view_ = AddChildView(std::make_unique<views::BoxLayoutView>());
    lines_view_->SetOrientation(views::BoxLayout::Orientation::kVertical);
    lines_view_->SetInsideBorderInsets(gfx::Insets(kPadding));
    lines_view_->GetViewAccessibility().SetRole(ax::mojom::Role::kListBox);
    lines_view_->GetViewAccessibility().SetName(u"Suggestions");

    // Without the tips the address bar shows about its own features.
    search_ = std::make_unique<AutocompleteController>(
        std::make_unique<ChromeAutocompleteProviderClient>(profile_),
        AutocompleteControllerConfig{
            .provider_types =
                AutocompleteClassifier::DefaultOmniboxProviders(),
            .unscoped_open_tab_suggestions = true,
            .show_iph_matches = false});
    search_->AddObserver(this);

    // The shortcut that opened the bar closes it.
    AddAccelerator(ui::Accelerator(ui::VKEY_T, ui::EF_PLATFORM_ACCELERATOR));
    ShowStart();
  }

  QuickBarView(const QuickBarView&) = delete;
  QuickBarView& operator=(const QuickBarView&) = delete;

  ~QuickBarView() override {
    search_->RemoveObserver(this);
    field_->SetController(nullptr);
  }

  views::View* field() { return field_; }
  bool IsFor(BrowserWindowInterface* browser) const {
    return browser_.get() == browser;
  }

  // views::View:
  gfx::Size CalculatePreferredSize(
      const views::SizeBounds& available_size) const override {
    return gfx::Size(width_, kFieldHeight + (lines_.empty()
                                 ? 0
                                 : 1 + 2 * kPadding +
                                       kRowHeight *
                                           static_cast<int>(lines_.size())));
  }

  bool AcceleratorPressed(const ui::Accelerator& accelerator) override {
    if (accelerator.key_code() == ui::VKEY_T) {
      Close();
      return true;
    }
    return views::BoxLayoutView::AcceleratorPressed(accelerator);
  }

  // views::TextfieldController:
  void ContentsChanged(views::Textfield* sender,
                       const std::u16string& new_contents) override {
    moved_ = false;
    std::u16string text;
    base::TrimWhitespace(new_contents, base::TRIM_LEADING, &text);
    if (text.empty()) {
      search_->Stop(AutocompleteStopReason::kClobbered);
      ShowStart();
      return;
    }
    AutocompleteInput input(
        text, text.length(), metrics::OmniboxEventProto::OTHER,
        ChromeAutocompleteSchemeClassifier(profile_),
        base::FeatureList::IsEnabled(omnibox::kDefaultTypedNavigationsToHttps));
    // "d cats" searches DuckDuckGo, as in the address bar.
    input.set_in_keyword_mode(StartsWithNickname(text));
    search_->Start(input);
  }

  bool HandleKeyEvent(views::Textfield* sender,
                      const ui::KeyEvent& event) override {
    // While a word is being composed (Japanese, Tamil...) the keys are its.
    if (event.type() != ui::EventType::kKeyPressed ||
        field_->HasCompositionText()) {
      return false;
    }
    switch (event.key_code()) {
      case ui::VKEY_DOWN:
        Move(1);
        return true;
      case ui::VKEY_UP:
        Move(-1);
        return true;
      case ui::VKEY_RETURN:
        if (chosen_ < lines_.size()) {
          Open(chosen_);
        }
        return true;
      default:
        return false;
    }
  }

  // AutocompleteController::Observer:
  void OnResultChanged(AutocompleteController* controller,
                       bool default_match_changed) override {
    // An answer that comes in after the field was emptied is of no use.
    if (field_->GetText().empty()) {
      return;
    }
    const AutocompleteInput& input = controller->input();
    std::vector<Line> lines;
    for (const AutocompleteMatch& match : controller->result()) {
      if (static_cast<int>(lines.size()) == max_rows_) {
        break;
      }
      if (!CanOpen(match)) {
        continue;
      }
      Line line;
      line.url = match.destination_url;
      line.transition = match.transition;
      line.icon = &match.GetVectorIcon(/*is_bookmark=*/false);
      if (AutocompleteMatch::IsSearchType(match.type)) {
        line.kind = Line::Kind::kSearch;
        line.title = match.contents;
        // Says where the first one goes; the others go there too.
        if (lines.empty() ||
            match.type == omnibox::AutocompleteMatchType::kSearchOtherEngine) {
          line.detail = match.description;
        }
      } else {
        line.title =
            match.description.empty() ? match.contents : match.description;
        line.detail = match.description.empty() ? u"" : match.contents;
        line.open_already =
            match.type == omnibox::AutocompleteMatchType::kOpenTab ||
            match.has_tab_match.value_or(false);
        const bool typed =
            match.type == omnibox::AutocompleteMatchType::kUrlWhatYouTyped;
        line.added_https = typed && input.added_default_scheme_to_typed_url();
        line.typed_http = typed && input.typed_url_had_http_scheme();
      }
      lines.push_back(std::move(line));
    }
    Show(std::move(lines));
  }

 private:
  static bool CanOpen(const AutocompleteMatch& match) {
    switch (match.type) {
      // These only make sense in the address bar.
      case omnibox::AutocompleteMatchType::kNullResultMessage:
      case omnibox::AutocompleteMatchType::kStarterPack:
      case omnibox::AutocompleteMatchType::kFeaturedEnterpriseSearch:
      case omnibox::AutocompleteMatchType::kPedal:
      case omnibox::AutocompleteMatchType::kTabGroup:
      case omnibox::AutocompleteMatchType::kHistoryEmbeddingsAnswer:
        return false;
      default:
        return match.destination_url.is_valid() &&
               !match.destination_url.SchemeIs(url::kJavaScriptScheme) &&
               (!AutocompleteMatch::IsSearchType(match.type) ||
                match.destination_url.SchemeIsHTTPOrHTTPS());
    }
  }

  std::u16string Hint() const {
    const TemplateURLService* engines =
        TemplateURLServiceFactory::GetForProfile(profile_);
    const TemplateURL* engine =
        engines ? engines->GetDefaultSearchProvider() : nullptr;
    return engine ? u"Search " + engine->short_name() + u" or type an address"
                  : u"Type an address";
  }

  bool StartsWithNickname(const std::u16string& text) const {
    const size_t space = text.find(u' ');
    const TemplateURLService* engines =
        TemplateURLServiceFactory::GetForProfile(profile_);
    if (space == std::u16string::npos || space + 1 >= text.length() ||
        !engines) {
      return false;
    }
    const TemplateURL* engine = engines->GetTemplateURLForKeyword(
        base::ToLowerASCII(text.substr(0, space)));
    // An extension's own nickname only works in the address bar.
    return engine && engine->type() != TemplateURL::OMNIBOX_API_EXTENSION &&
           engine->CanBeUsedForKeywordMatching();
  }

  // Before anything is typed: the New Tab page, and the first bookmarks.
  void ShowStart() {
    std::vector<Line> lines;
    Line page;
    page.kind = Line::Kind::kNewTabPage;
    page.title = u"New tab page";
    page.detail = u"All your bookmarks";
    page.icon = &vector_icons::kAddOldIcon;
    lines.push_back(std::move(page));

    bookmarks::BookmarkModel* model =
        BookmarkModelFactory::GetForBrowserContext(profile_);
    if (model && model->loaded()) {
      const size_t most = std::min(max_rows_, 1 + kMaxBookmarks);
      AddBookmarks(model->bookmark_bar_node(), most, lines);
      AddBookmarks(model->other_node(), most, lines);
    }
    Show(std::move(lines));
  }

  // The sites in `folder` first, then the ones in its folders, as the New Tab
  // page has them.
  static void AddBookmarks(const bookmarks::BookmarkNode* folder,
                           size_t most,
                           std::vector<Line>& lines) {
    if (!folder) {
      return;
    }
    for (const auto& node : folder->children()) {
      if (lines.size() >= most) {
        return;
      }
      if (!node->is_url() ||
          std::ranges::any_of(lines, [&](const Line& line) {
            return line.url == node->url();
          })) {
        continue;
      }
      Line line;
      line.title = node->GetTitle().empty()
                       ? base::UTF8ToUTF16(node->url().GetHost())
                       : node->GetTitle();
      line.detail = base::UTF8ToUTF16(node->url().GetHost());
      if (line.detail == line.title) {
        line.detail.clear();
      }
      line.url = node->url();
      line.transition = ui::PAGE_TRANSITION_AUTO_BOOKMARK;
      line.icon = &vector_icons::kGlobeIcon;
      lines.push_back(std::move(line));
    }
    for (const auto& node : folder->children()) {
      if (node->is_folder()) {
        AddBookmarks(node.get(), most, lines);
      }
    }
  }

  void Show(std::vector<Line> lines) {
    // A line picked with the arrows stays picked when more answers come in.
    size_t chosen = 0;
    if (moved_ && chosen_ < lines_.size()) {
      const GURL& url = lines_[chosen_].url;
      const auto same = std::ranges::find(lines, url, &Line::url);
      if (same != lines.end()) {
        chosen = same - lines.begin();
      }
    }

    field_->GetViewAccessibility().ClearActiveDescendant();
    line_views_.clear();
    lines_view_->RemoveAllChildViews();
    lines_ = std::move(lines);
    for (size_t i = 0; i < lines_.size(); ++i) {
      const Line& line = lines_[i];
      auto* view = lines_view_->AddChildView(std::make_unique<LineView>(
          line,
          base::BindRepeating(&QuickBarView::Open, base::Unretained(this), i),
          base::BindRepeating(&QuickBarView::PointAt, base::Unretained(this),
                              i)));
      line_views_.push_back(view);
      if (line.kind == Line::Kind::kSite) {
        const gfx::Image icon = site_icons_.GetFaviconForPageUrl(
            line.url, base::BindOnce(&QuickBarView::OnSiteIcon,
                                     weak_factory_.GetWeakPtr(), line.url));
        if (!icon.IsEmpty()) {
          view->SetSiteIcon(icon);
        }
      }
    }
    line_under_->SetVisible(!lines_.empty());
    lines_view_->SetVisible(!lines_.empty());
    Choose(chosen);
    PreferredSizeChanged();
    if (views::Widget* widget = GetWidget()) {
      if (auto* bubble =
              widget->widget_delegate()->AsBubbleDialogDelegate()) {
        bubble->SizeToContents();
      }
    }
  }

  void OnSiteIcon(const GURL& url, const gfx::Image& icon) {
    for (size_t i = 0; i < lines_.size(); ++i) {
      if (lines_[i].url == url && lines_[i].kind == Line::Kind::kSite) {
        line_views_[i]->SetSiteIcon(icon);
      }
    }
  }

  void Choose(size_t index) {
    chosen_ = index;
    for (size_t i = 0; i < line_views_.size(); ++i) {
      line_views_[i]->SetChosen(i == index);
    }
    if (index < line_views_.size()) {
      field_->GetViewAccessibility().SetActiveDescendant(*line_views_[index]);
    }
  }

  void Move(int by) {
    if (lines_.empty()) {
      return;
    }
    moved_ = true;
    const int count = static_cast<int>(lines_.size());
    Choose((static_cast<int>(chosen_) + by + count) % count);
  }

  // The pointer picks a line only once it really moves: the bar often opens,
  // or changes, right under it.
  void PointAt(size_t index) {
    const gfx::Point pointer =
        display::Screen::Get()->GetCursorScreenPoint();
    if (pointer == pointer_) {
      return;
    }
    pointer_ = pointer;
    if (index != chosen_) {
      moved_ = true;
      Choose(index);
    }
  }

  void Open(size_t index) {
    if (index >= lines_.size() || !browser_) {
      return;
    }
    // The bar goes first, so the keyboard is back in the window by the time
    // the new page asks for it.
    const Line line = lines_[index];
    const base::WeakPtr<BrowserWindowInterface> browser = browser_;
    Close();
    base::SequencedTaskRunner::GetCurrentDefault()->PostTask(
        FROM_HERE, base::BindOnce(&QuickBarView::Go, browser, line));
  }

  // chrome://newtab is what the tab shows; the page behind it has another
  // address (chrome://new-tab-page).
  static bool IsNewTabPage(const GURL& url) {
    return url == chrome::ChromeUINewTabURLAsGURL() || search::IsNTPURL(url);
  }

  static void Go(base::WeakPtr<BrowserWindowInterface> browser,
                 const Line& line) {
    if (!browser) {
      return;
    }
    if (line.kind == Line::Kind::kNewTabPage) {
      chrome::NewTab(browser.get(), NewTabTypes::kNewTabCommand);
      return;
    }
    NavigateParams params(browser.get(), line.url, line.transition);
    content::WebContents* here =
        browser->GetTabStripModel()->GetActiveWebContents();
    if (line.open_already) {
      params.disposition = WindowOpenDisposition::kSwitchToTab;
    } else if (here && IsNewTabPage(here->GetVisibleURL())) {
      // No need to leave an empty tab behind.
      params.disposition = WindowOpenDisposition::kCurrentTab;
    } else {
      params.disposition = WindowOpenDisposition::kNewForegroundTab;
    }
    params.window_action = NavigateParams::WindowAction::kShowWindow;
    params.is_using_https_as_default_scheme = line.added_https;
    params.url_typed_with_http_scheme = line.typed_http;
    Navigate(&params);
  }

  void Close() {
    if (views::Widget* widget = GetWidget()) {
      widget->CloseWithReason(
          views::Widget::ClosedReason::kAcceptButtonClicked);
    }
  }

  base::WeakPtr<BrowserWindowInterface> browser_;
  const raw_ptr<Profile> profile_;
  const int width_;
  const int max_rows_;
  FaviconCache site_icons_;
  std::unique_ptr<AutocompleteController> search_;
  std::vector<Line> lines_;
  std::vector<raw_ptr<LineView>> line_views_;
  size_t chosen_ = 0;
  // Whether the person moved off the first line since they last typed.
  bool moved_ = false;
  gfx::Point pointer_;
  raw_ptr<views::Textfield> field_ = nullptr;
  raw_ptr<views::Separator> line_under_ = nullptr;
  raw_ptr<views::BoxLayoutView> lines_view_ = nullptr;
  base::WeakPtrFactory<QuickBarView> weak_factory_{this};
};

BEGIN_METADATA(QuickBarView)
END_METADATA

// The open bar: the bubble's delegate and widget, owned here because a
// client-owned widget keeps neither. One bar at a time.
class OpenBar : public views::WidgetObserver {
 public:
  OpenBar(std::unique_ptr<QuickBarDelegate> delegate,
          std::unique_ptr<views::Widget> widget,
          BrowserWindowInterface* browser)
      : delegate_(std::move(delegate)),
        widget_(std::move(widget)),
        browser_(browser->GetWeakPtr()) {
    observation_.Observe(widget_.get());
  }
  ~OpenBar() override {
    observation_.Reset();
    widget_.reset();
    delegate_.reset();
  }

  views::Widget* widget() { return widget_.get(); }
  bool IsFor(BrowserWindowInterface* browser) const {
    return browser_.get() == browser;
  }

  // views::WidgetObserver: the browser window closed under the bar.
  void OnWidgetDestroying(views::Widget* widget) override;

 private:
  std::unique_ptr<QuickBarDelegate> delegate_;
  std::unique_ptr<views::Widget> widget_;
  base::WeakPtr<BrowserWindowInterface> browser_;
  base::ScopedObservation<views::Widget, views::WidgetObserver> observation_{
      this};
};

OpenBar* g_open_bar = nullptr;
// Counts bars opened, so a removal queued for one never hits a later one.
int g_open_bar_id = 0;
// When the bar last closed because something else was clicked.
base::TimeTicks g_clicked_away;

void DestroyOpenBar() {
  delete std::exchange(g_open_bar, nullptr);
}

// Removes the open bar on the next turn of the message loop: closing starts
// inside it, where deleting it would pull it out from under the code running.
void DestroyOpenBarSoon() {
  base::SequencedTaskRunner::GetCurrentDefault()->PostTask(
      FROM_HERE, base::BindOnce(
                     [](int id) {
                       if (g_open_bar && g_open_bar_id == id) {
                         DestroyOpenBar();
                       }
                     },
                     g_open_bar_id));
}

void OpenBar::OnWidgetDestroying(views::Widget* widget) {
  observation_.Reset();
  DestroyOpenBarSoon();
}

}  // namespace

bool MaybeShowWrenQuickBar(BrowserWindowInterface* browser) {
  if (!browser ||
      browser->GetType() != BrowserWindowInterface::Type::TYPE_NORMAL ||
      !browser->GetProfile()->GetPrefs()->GetBoolean(kWrenQuickBarPref) ||
      browser->GetTabStripModel()->empty()) {
    return false;
  }
  BrowserView* browser_view = BrowserView::GetBrowserViewForBrowser(browser);
  views::View* page =
      browser_view ? browser_view->contents_container() : nullptr;
  views::Widget* window = page ? page->GetWidget() : nullptr;
  if (!window || !window->IsVisible() || window->IsMinimized() ||
      page->size().IsEmpty()) {
    return false;
  }

  // Asked for again, it goes away.
  if (g_open_bar && g_open_bar->widget()->IsVisible() &&
      g_open_bar->IsFor(browser)) {
    g_open_bar->widget()->CloseWithReason(
        views::Widget::ClosedReason::kCancelButtonClicked);
    return true;
  }
  if (base::TimeTicks::Now() - g_clicked_away < kSamePress) {
    g_clicked_away = base::TimeTicks();
    return true;
  }
  if (g_open_bar) {
    DestroyOpenBar();
  }

  const gfx::Size area = page->size();
  const int width =
      std::clamp(area.width() - 2 * kSideRoom, kMinWidth, kMaxWidth);
  const int room = static_cast<int>(area.height() * (1 - kDropShare)) -
                   kFieldHeight - 2 * kPadding - kSideRoom;
  const int rows = std::clamp(room / kRowHeight, 3, kMaxRows);

  auto delegate = std::make_unique<QuickBarDelegate>(page);
  delegate->SetShowTitle(false);
  delegate->SetShowCloseButton(false);
  delegate->SetButtons(static_cast<int>(ui::mojom::DialogButton::kNone));
  delegate->set_close_on_deactivate(true);
  delegate->set_adjust_if_offscreen(false);
  delegate->set_margins(gfx::Insets());
  delegate->set_corner_radius(views::WrenCapCornerRadius(16));
  delegate->SetAccessibleTitle(u"Quick bar");
  auto view = std::make_unique<QuickBarView>(browser, width, rows);
  delegate->SetInitiallyFocusedView(view->field());
  delegate->SetContentsView(std::move(view));
  // Any close hides the bar at once and removes it just after.
  std::unique_ptr<views::Widget> widget =
      views::BubbleDialogDelegate::CreateBubble(
          delegate.get(),
          base::BindOnce([](views::Widget::ClosedReason reason) {
            if (reason == views::Widget::ClosedReason::kLostFocus) {
              g_clicked_away = base::TimeTicks::Now();
            }
            if (g_open_bar) {
              g_open_bar->widget()->Hide();
              DestroyOpenBarSoon();
            }
          }));
  ++g_open_bar_id;
  g_open_bar = new OpenBar(std::move(delegate), std::move(widget), browser);
  g_open_bar->widget()->Show();
  return true;
}

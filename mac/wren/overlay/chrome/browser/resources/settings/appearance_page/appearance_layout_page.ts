// Copyright 2026 The Helium Authors
// You can use, redistribute, and/or modify this source code under
// the terms of the GPL-3.0 license that can be found in the LICENSE file.

import '../controls/controlled_radio_button.js';
import '../controls/settings_radio_group.js';
import '../controls/settings_toggle_button.js';
import '../settings_page/settings_section.js';

import {PrefServiceObserverMixinLit} from '/shared/settings/prefs2/pref_service_observer_mixin_lit.js';
import {CrLitElement} from 'chrome://resources/lit/v3_0/lit.rollup.js';

import {loadTimeData} from '../i18n_setup.js';

import {getCss} from './appearance_layout_page.css.js';
import {getHtml} from './appearance_layout_page.html.js';
import {ANGLES, gradientValues, isDark, mix, savedStops, SWATCHES, swatchStops, swatchValues, TEXTURES, themeInUse, themeValues, windowColours, WREN_THEMES} from './wren_palette.js';
import type {ThemeValues, WrenTheme} from './wren_palette.js';

type PrefObject<T> = chrome.settingsPrivate.PrefObject<T>;

// This must be kept in sync with the HeliumLayoutType enum in
// chrome/browser/ui/helium/helium_layout_state_controller.h.
enum BrowserLayout {
  CLASSIC = 0,
  COMPACT = 1,
  VERTICAL = 2,
  DYNAMIC = 3,
}

interface BrowserLayoutOption {
  value: BrowserLayout;
  name: string;
  preview: string;
}

const SettingsAppearanceLayoutPageElementBase =
    PrefServiceObserverMixinLit(CrLitElement);

export class SettingsAppearanceLayoutPageElement extends
    SettingsAppearanceLayoutPageElementBase {
  static get is() {
    return 'settings-appearance-layout-page';
  }

  static override get styles() {
    return getCss();
  }

  override render() {
    return getHtml.bind(this)();
  }

  static override get properties() {
    return {
      browserLayoutPref_: {type: Object},
      browserLayoutOptions_: {type: Array},
      tabStripUnificationEnabled_: {type: Boolean},
      zenModePref_: {type: Object},
      zenModeSidebarPinnedPref_: {type: Object},
      themePrefs_: {type: Object},
      customColours_: {type: Array},
      editingCustom_: {type: Boolean},
    };
  }

  // Wren theme editor: the current value of each wren.theme.* pref.
  protected accessor themePrefs_: Record<string, string|number|boolean> = {};

  protected readonly themeColors_ = [
    {pref: 'wren.theme.background', label: 'Background'},
    {pref: 'wren.theme.foreground', label: 'Foreground'},
    {pref: 'wren.theme.highlight', label: 'Highlight'},
    {pref: 'wren.theme.accent', label: 'Accent'},
  ];

  protected readonly incognitoColors_ = [
    {pref: 'wren.theme.incognito.background', label: 'Background'},
    {pref: 'wren.theme.incognito.foreground', label: 'Foreground'},
    {pref: 'wren.theme.incognito.accent', label: 'Accent'},
  ];

  protected readonly themes_: WrenTheme[] = WREN_THEMES;

  private static readonly themePrefKeys_ = [
    'wren.theme.enabled', 'wren.theme.background', 'wren.theme.foreground',
    'wren.theme.highlight', 'wren.theme.accent', 'wren.theme.coloring_mode',
    'wren.theme.accent_from_page', 'wren.theme.accent_saturation_limit',
    'wren.theme.contrast', 'wren.theme.incognito.enabled',
    'wren.theme.incognito.background', 'wren.theme.incognito.foreground',
    'wren.theme.incognito.accent', 'wren.theme.corner_radius',
    'wren.theme.gradient', 'wren.theme.gradient_angle', 'wren.theme.texture',
    'wren.theme.versions', 'browser.theme.color_scheme2',
  ];

  // Light or dark, as in setup. The values are the browser's own
  // (ThemeService::BrowserColorScheme).
  protected readonly schemes_ = [
    {value: 0, name: 'Auto', title: 'Follows your computer'},
    {value: 1, name: 'Light', title: 'Always light'},
    {value: 2, name: 'Dark', title: 'Always dark'},
  ];

  protected scheme_(): number {
    return this.themeNumber_('browser.theme.color_scheme2');
  }

  protected onSchemeClick_(e: Event) {
    this.setThemePref_(
        'browser.theme.color_scheme2',
        Number((e.currentTarget as HTMLElement).dataset['scheme']));
  }

  private loadThemePrefs_() {
    chrome.settingsPrivate.getAllPrefs().then(prefs => {
      const values: Record<string, string|number|boolean> = {};
      for (const pref of prefs) {
        if (SettingsAppearanceLayoutPageElement.themePrefKeys_.includes(
                pref.key)) {
          values[pref.key] = pref.value;
        }
      }
      this.themePrefs_ = values;
    });
  }

  protected setThemePref_(key: string, value: string|number|boolean) {
    this.themePrefs_ = {...this.themePrefs_, [key]: value};
    chrome.settingsPrivate.setPref(key, value, '');
  }

  protected themeColor_(key: string): string {
    return String(this.themePrefs_[key] ?? '#000000');
  }

  protected themeNumber_(key: string): number {
    return Number(this.themePrefs_[key] ?? 0);
  }

  protected onThemeColorInput_(e: Event) {
    const input = e.target as HTMLInputElement;
    const value = input.value.trim();
    if (/^#[0-9a-fA-F]{6}$/.test(value)) {
      this.setFineTune_({[input.dataset['pref']!]: value.toLowerCase()});
    }
  }

  protected onThemeColorChange_(e: Event) {
    this.onThemeColorInput_(e);
  }

  protected onThemeRangeChange_(e: Event) {
    const input = e.target as HTMLInputElement;
    this.setThemePref_(input.dataset['pref']!, Number(input.value));
  }

  protected onThemeModeChange_(e: Event) {
    const input = e.target as HTMLInputElement;
    this.setFineTune_({'wren.theme.coloring_mode': Number(input.value)});
  }

  protected onThemeClick_(e: Event) {
    const name = (e.currentTarget as HTMLElement).dataset['theme'];
    const theme = this.themes_.find(t => t.name === name);
    if (theme) {
      this.editingCustom_ = false;
      this.setThemePrefs_(themeValues(theme, this.darkQuery_.matches));
    }
  }

  // A theme's two dots: its page and its accent, light or dark as Wren is now.
  protected themeDots_(theme: WrenTheme): string[] {
    const version = this.darkQuery_.matches ? theme.dark : theme.light;
    return [version.background, version.accent];
  }

  // Wren theme picker, the same as in setup.
  protected readonly swatches_ = SWATCHES;
  protected readonly textures_ = TEXTURES;
  protected readonly angles_ = ANGLES;
  protected accessor customColours_: string[] = ['#d87249', '#e3ac38'];
  protected accessor editingCustom_: boolean = false;
  private readonly darkQuery_: MediaQueryList =
      window.matchMedia('(prefers-color-scheme: dark)');

  private setThemePrefs_(values: ThemeValues) {
    for (const [key, value] of Object.entries(values)) {
      this.setThemePref_(key, value);
    }
  }

  // A colour set by hand replaces any gradient, and is for light and dark.
  private setFineTune_(values: ThemeValues) {
    const incognito = Object.keys(values).every(k => k.includes('incognito'));
    this.setThemePrefs_(incognito ? values : {
      ...values,
      'wren.theme.gradient': '',
      'wren.theme.enabled': true,
      'wren.theme.versions': '',
    });
  }

  protected stops_(): string[] {
    return savedStops(this.themePrefs_);
  }

  // What is picked: 'system', a swatch, 'custom', or '' for a flat colour.
  protected picked_(): string {
    if (this.themePrefs_['wren.theme.enabled'] !== true) {
      return 'system';
    }
    const stops = this.stops_().join(',');
    if (!stops) {
      return '';
    }
    if (this.editingCustom_) {
      return 'custom';
    }
    const swatch = SWATCHES.find(
        s => [true, false].some(
            dark => swatchStops(s.hex, dark).join(',') === stops));
    return swatch ? swatch.name : 'custom';
  }

  protected activeTheme_(): string {
    return this.themePrefs_['wren.theme.enabled'] !== true ||
            this.stops_().length ?
        '' :
        themeInUse(this.themePrefs_);
  }

  protected pickedLabel_(): string {
    const picked = this.picked_();
    switch (picked) {
      case 'system':
        return 'System colours';
      case 'custom':
        return 'Your own colours';
      case '':
        return this.activeTheme_() || 'Fine-tuned colours';
      default:
        return picked;
    }
  }

  protected customStops_(): string[] {
    const stops = this.stops_();
    return stops.length ? stops : this.customColours_;
  }

  protected onSwatchClick_(e: Event) {
    const name = (e.currentTarget as HTMLElement).dataset['swatch']!;
    this.editingCustom_ = name === 'custom';
    if (name === 'system') {
      this.setThemePrefs_({
        'wren.theme.enabled': false,
        'wren.theme.gradient': '',
        'wren.theme.versions': '',
      });
    } else if (name === 'custom') {
      this.setCustom_(this.customColours_);
    } else {
      const swatch = SWATCHES.find(s => s.name === name)!;
      this.setThemePrefs_(swatchValues(swatch.hex, this.darkQuery_.matches));
    }
  }

  private setCustom_(stops: string[]) {
    this.editingCustom_ = true;
    this.customColours_ = stops;
    this.setThemePrefs_(gradientValues(stops, stops[stops.length - 1]));
  }

  protected onStopInput_(e: Event) {
    const input = e.target as HTMLInputElement;
    const stops = [...this.customStops_()];
    stops[Number(input.dataset['index'])] = input.value.toLowerCase();
    this.setCustom_(stops);
  }

  protected onAddStopClick_() {
    const stops = this.customStops_();
    this.setCustom_([...stops, mix(stops[stops.length - 1], '#ffffff', 0.3)]);
  }

  protected onRemoveStopClick_() {
    this.setCustom_(this.customStops_().slice(0, -1));
  }

  protected onAngleClick_(e: Event) {
    this.setThemePref_(
        'wren.theme.gradient_angle',
        Number((e.currentTarget as HTMLElement).dataset['angle']));
  }

  protected onTextureClick_(e: Event) {
    this.setThemePref_(
        'wren.theme.texture',
        (e.currentTarget as HTMLElement).dataset['texture']!);
  }

  // The little window's colours.
  protected previewStyle_(): string {
    const stops = this.stops_();
    if (this.themePrefs_['wren.theme.enabled'] !== true) {
      return this.darkQuery_.matches ?
          '--frame:#1c1a18;--bar:#33302d;--ink:#ece7e2;--page:#24211f' :
          '--frame:#e7e3de;--bar:#ffffff;--ink:#26221e;--page:#ffffff';
    }
    const page = this.darkQuery_.matches ? '#24211f' : '#ffffff';
    if (stops.length) {
      const list = stops.length === 1 ? [stops[0], stops[0]] : stops;
      const dark = isDark(this.themeColor_('wren.theme.accent'));
      return `--frame:linear-gradient(${
          this.themeNumber_('wren.theme.gradient_angle')}deg, ${
          list.join(', ')});--bar:rgba(255, 255, 255, ${
          dark ? 0.14 : 0.5});--ink:${
          dark ? '#f6f1ec' : '#1f1a16'};--page:${page}`;
    }
    const bg = this.themeColor_('wren.theme.background');
    const fg = this.themeColor_('wren.theme.foreground');
    const accent = this.themeColor_('wren.theme.accent');
    const mode = this.themeNumber_('wren.theme.coloring_mode');
    const {frame, tab, bar} = windowColours(
        bg, fg, accent, mode, this.themeNumber_('wren.theme.contrast'));
    return `--frame:${frame};--bar:${bar};--tab:${tab};--ink:${
        isDark(frame) ? '#f4f1ee' : '#221d19'};--page:${page}`;
  }

  protected accessor browserLayoutPref_: PrefObject<number>|undefined =
      undefined;
  protected accessor zenModePref_: PrefObject<boolean>|undefined = undefined;
  protected accessor zenModeSidebarPinnedPref_: PrefObject<boolean>|undefined =
      undefined;

  // Wren has two layouts, as in Phi: Performance (vertical tabs, address bar
  // in the sidebar) and Comfortable (horizontal tabs).
  protected accessor browserLayoutOptions_: BrowserLayoutOption[] = [
    {
      value: BrowserLayout.VERTICAL,
      name: loadTimeData.getString('browserLayoutVertical'),
      preview: 'vertical',
    },
    {
      value: BrowserLayout.CLASSIC,
      name: loadTimeData.getString('browserLayoutClassic'),
      preview: 'classic',
    },
  ];

  protected accessor tabStripUnificationEnabled_: boolean =
      loadTimeData.getBoolean('tabStripUnificationEnabled');

  override connectedCallback() {
    super.connectedCallback();

    this.mirrorPrefs({
      'helium.browser.layout': 'browserLayoutPref_',
      'helium.browser.zen_mode': 'zenModePref_',
      'helium.browser.zen_mode_sidebar_pinned': 'zenModeSidebarPinnedPref_',
    });
    this.loadThemePrefs_();
    // The browser puts the theme's other version in use by itself; only the
    // dots and the preview here need drawing again.
    this.darkQuery_.addEventListener('change', () => this.requestUpdate());
    chrome.settingsPrivate.onPrefsChanged.addListener(prefs => {
      if (prefs.some(
              p => SettingsAppearanceLayoutPageElement.themePrefKeys_.includes(
                  p.key))) {
        this.loadThemePrefs_();
      }
    });
  }

  protected showVerticalSettings_(): boolean {
    return this.browserLayoutPref_?.value === BrowserLayout.VERTICAL;
  }

  protected showVerticalTabsExpandOnHoverSetting_(): boolean {
    return this.showVerticalSettings_();
  }

  // The unpinned zen mode sidebar is always expanded while it floats.
  protected isExpandOnHoverForcedByZenMode_(): boolean {
    return !!this.zenModePref_?.value &&
        !this.zenModeSidebarPinnedPref_?.value;
  }

  protected showCenteredLocationBarSetting_(): boolean {
    // Wren has no Compact layout, so the centred address bar always applies.
    return true;
  }
}

declare global {
  interface HTMLElementTagNameMap {
    'settings-appearance-layout-page': SettingsAppearanceLayoutPageElement;
  }
}

customElements.define(
    SettingsAppearanceLayoutPageElement.is,
    SettingsAppearanceLayoutPageElement);

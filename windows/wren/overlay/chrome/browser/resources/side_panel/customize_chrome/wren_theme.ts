// Copyright 2026 The Wren Authors
// Use of this source code is governed by a BSD-style license that can be
// found in the LICENSE file.

// Wren: the Customise panel's theme section. It shows Wren's own theme (the
// one in Settings > Appearance) in place of Chrome's colour picker.

import 'chrome://resources/cr_elements/cr_button/cr_button.js';
import 'chrome://resources/cr_elements/cr_toggle/cr_toggle.js';

import {assert} from 'chrome://resources/js/assert.js';
import {CrLitElement} from 'chrome://resources/lit/v3_0/lit.rollup.js';
import type {DictionaryValue, Value} from 'chrome://resources/mojo/mojo/public/mojom/base/values.mojom-webui.js';

import type {BrowserProxy} from './customize_chrome.mojom-webui.js';
import {browserProxyFactory} from './customize_chrome.mojom-webui.js';
import {getCss} from './wren_theme.css.js';
import {getHtml} from './wren_theme.html.js';

export type ThemeValue = string|number|boolean;
export type ThemeValues = Record<string, ThemeValue>;

// Every Wren theme, each with a light and a dark version. The same list is in
// setup (components/helium_onboarding/src/lib/themes.ts), in Settings
// (settings/appearance_page/wren_palette.ts) and in the Customise panel
// (side_panel/customize_chrome/wren_theme.ts); keep the three in step.
interface Version {
  background: string;
  foreground: string;
  highlight: string;
  accent: string;
  contrast: number;
}

export interface WrenTheme {
  name: string;
  coloringMode: number;
  fromPage: boolean;
  light: Version;
  dark: Version;
}

function version(
    background: string, foreground: string, highlight: string, accent: string,
    contrast: number): Version {
  return {background, foreground, highlight, accent, contrast};
}

export const WREN_THEMES: WrenTheme[] = [
  {
    name: 'Eurasian',
    coloringMode: 0,
    fromPage: false,
    light: version('#faf6f0', '#2e2418', '#9a5b2e', '#e9dfd2', 1),
    dark: version('#2a211a', '#f1e7da', '#e0a871', '#3b2e23', 4),
  },
  {
    name: 'Cactus',
    coloringMode: 1,
    fromPage: false,
    light: version('#f7f0e4', '#2a241c', '#b4532a', '#6b5640', 2),
    dark: version('#201f17', '#f3ecd9', '#df8e55', '#2c2a1e', 4),
  },
  {
    name: 'Dusk',
    coloringMode: 0,
    fromPage: false,
    light: version('#fbf1ea', '#3a2418', '#b5532a', '#efd3c2', 1),
    dark: version('#201a15', '#f3ebe2', '#d39a63', '#15110e', 4),
  },
  {
    name: 'Fairy',
    coloringMode: 2,
    fromPage: false,
    light: version('#f4f7ff', '#14264a', '#1d5fd6', '#1d5fd6', 2),
    dark: version('#151c2a', '#eaf1ff', '#7db8ff', '#1d5fd6', 4),
  },
  {
    name: 'Dark-Side',
    coloringMode: 2,
    fromPage: true,
    light: version('#f5f5f5', '#161616', '#006ed7', '#c91616', 2),
    dark: version('#242424', '#ffffff', '#006ed7', '#c91616', 4),
  },
];

// The settings that differ between a theme's light and dark version. They are
// saved together as 'wren.theme.versions', and the browser puts the right one
// in use (chrome/browser/ui/color/wren_theme.cc).
function versionValues(theme: WrenTheme, dark: boolean): ThemeValues {
  const v = dark ? theme.dark : theme.light;
  return {
    'wren.theme.background': v.background,
    'wren.theme.foreground': v.foreground,
    'wren.theme.highlight': v.highlight,
    'wren.theme.accent': v.accent,
    'wren.theme.contrast': v.contrast,
    'wren.theme.gradient': '',
  };
}

export function themeValues(theme: WrenTheme, dark: boolean): ThemeValues {
  return {
    ...versionValues(theme, dark),
    'wren.theme.coloring_mode': theme.coloringMode,
    'wren.theme.accent_from_page': theme.fromPage,
    'wren.theme.accent_saturation_limit': 100,
    'wren.theme.enabled': true,
    // Last, so the browser checks the finished theme.
    'wren.theme.versions': JSON.stringify({
      light: versionValues(theme, false),
      dark: versionValues(theme, true),
    }),
  };
}

// The Wren theme whose light or dark version these settings hold, if any.
export function themeInUse(prefs: ThemeValues): string {
  const theme = WREN_THEMES.find(
      t => [t.light, t.dark].some(
          v => prefs['wren.theme.background'] === v.background &&
              prefs['wren.theme.foreground'] === v.foreground &&
              prefs['wren.theme.highlight'] === v.highlight &&
              prefs['wren.theme.accent'] === v.accent));
  return theme ? theme.name : '';
}

export const WREN_THEME_COLORS = [
  {pref: 'wren.theme.background', label: 'Background'},
  {pref: 'wren.theme.foreground', label: 'Foreground'},
  {pref: 'wren.theme.highlight', label: 'Highlight'},
  {pref: 'wren.theme.accent', label: 'Accent'},
];

function fromMojo(value: Value): ThemeValue|undefined {
  if (value.boolValue !== undefined && value.boolValue !== null) {
    return value.boolValue;
  }
  if (value.intValue !== undefined && value.intValue !== null) {
    return value.intValue;
  }
  if (value.doubleValue !== undefined && value.doubleValue !== null) {
    return value.doubleValue;
  }
  if (value.stringValue !== undefined && value.stringValue !== null) {
    return value.stringValue;
  }
  return undefined;
}

function toMojo(value: ThemeValue): Value {
  if (typeof value === 'boolean') {
    return {boolValue: value} as Value;
  }
  if (typeof value === 'number') {
    return {intValue: Math.round(value)} as Value;
  }
  return {stringValue: value} as Value;
}

export class WrenThemeElement extends CrLitElement {
  static get is() {
    return 'customize-chrome-wren-theme';
  }

  static override get styles() {
    return getCss();
  }

  override render() {
    return getHtml.bind(this)();
  }

  static override get properties() {
    return {
      prefs_: {type: Object},
    };
  }

  protected accessor prefs_: Record<string, ThemeValue> = {};
  protected readonly themes_ = WREN_THEMES;
  protected readonly colors_ = WREN_THEME_COLORS;

  private apiProxy_: BrowserProxy = browserProxyFactory.getInstance();
  private listenerId_: number|null = null;
  private readonly darkQuery_: MediaQueryList =
      window.matchMedia('(prefers-color-scheme: dark)');

  override connectedCallback() {
    super.connectedCallback();
    this.darkQuery_.addEventListener('change', this.onDarkChange_);
    this.listenerId_ =
        this.apiProxy_.callbackRouter.wrenThemeChanged.addListener(
            (prefs: DictionaryValue) => this.setPrefs_(prefs));
    this.apiProxy_.handler.getWrenTheme().then(
        ({prefs}) => this.setPrefs_(prefs));
  }

  override disconnectedCallback() {
    super.disconnectedCallback();
    assert(this.listenerId_);
    this.apiProxy_.callbackRouter.removeListener(this.listenerId_);
    this.darkQuery_.removeEventListener('change', this.onDarkChange_);
  }

  private onDarkChange_ = () => {
    this.requestUpdate();
  };

  private setPrefs_(prefs: DictionaryValue) {
    const next: Record<string, ThemeValue> = {};
    for (const [key, value] of Object.entries(prefs.storage)) {
      const converted = fromMojo(value);
      if (converted !== undefined) {
        next[key] = converted;
      }
    }
    this.prefs_ = next;
  }

  private set_(key: string, value: ThemeValue) {
    // Shown straight away; the browser confirms with wrenThemeChanged.
    this.prefs_ = {...this.prefs_, [key]: value};
    this.apiProxy_.handler.setWrenThemePref(key, toMojo(value));
  }

  protected isEnabled_(): boolean {
    return this.prefs_['wren.theme.enabled'] === true;
  }

  protected color_(pref: string): string {
    const value = this.prefs_[pref];
    return typeof value === 'string' ? value : '#000000';
  }

  protected cornerRadius_(): number {
    const value = this.prefs_['wren.theme.corner_radius'];
    return typeof value === 'number' ? value : 0;
  }

  protected isActive_(theme: WrenTheme): boolean {
    return this.isEnabled_() && themeInUse(this.prefs_) === theme.name;
  }

  // Shown in its light or dark version, as Wren is now.
  protected shown_(theme: WrenTheme): Version {
    return this.darkQuery_.matches ? theme.dark : theme.light;
  }

  protected onEnabledChange_(e: CustomEvent<boolean>) {
    this.set_('wren.theme.enabled', e.detail);
  }

  protected onThemeClick_(e: Event) {
    const name = (e.currentTarget as HTMLElement).dataset['theme'];
    const theme = this.themes_.find(t => t.name === name);
    if (!theme) {
      return;
    }
    for (const [key, value] of Object.entries(
             themeValues(theme, this.darkQuery_.matches))) {
      this.set_(key, value);
    }
  }

  protected onColorChange_(e: Event) {
    const input = e.target as HTMLInputElement;
    const pref = input.dataset['pref'];
    if (pref) {
      this.set_(pref, input.value);
      // A colour set by hand is for light and dark.
      this.set_('wren.theme.versions', '');
    }
  }

  protected onCornerChange_(e: Event) {
    this.set_(
        'wren.theme.corner_radius',
        Number((e.target as HTMLInputElement).value));
  }

  protected onMoreClick_() {
    this.apiProxy_.handler.openWrenThemeSettings();
  }
}

declare global {
  interface HTMLElementTagNameMap {
    'customize-chrome-wren-theme': WrenThemeElement;
  }
}

customElements.define(WrenThemeElement.is, WrenThemeElement);

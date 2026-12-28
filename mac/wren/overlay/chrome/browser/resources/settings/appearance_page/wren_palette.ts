// Copyright 2026 The Wren Authors
// Use of this source code is governed by a BSD-style license that can be
// found in the LICENSE file.

// Wren: the theme picker's colours, the same as in setup
// (components/helium_onboarding/src/lib/themes.ts); keep the two in step.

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
    coloringMode: 1,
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

// Ardia's profile colours (crates/ardia-theme/src/tokens.rs, Apache-2.0).
export const SWATCHES = [
  {name: 'Plum', hex: '#c07a98'},
  {name: 'Blue', hex: '#4691c3'},
  {name: 'Purple', hex: '#7873af'},
  {name: 'Pink', hex: '#d37b8b'},
  {name: 'Red', hex: '#c1575c'},
  {name: 'Orange', hex: '#d87249'},
  {name: 'Yellow', hex: '#e3ac38'},
  {name: 'Green', hex: '#3eb489'},
  {name: 'Neutral', hex: '#8e8e93'},
];

export const TEXTURES = [
  {value: '', name: 'None'},
  {value: 'grain', name: 'Grain'},
  {value: 'sand', name: 'Sand'},
  {value: 'denim', name: 'Denim'},
  {value: 'tweed', name: 'Tweed'},
];

export const ANGLES = [0, 45, 90, 135, 180, 225, 270, 315];

type Rgb = [number, number, number];

function toRgb(hex: string): Rgb {
  const v = parseInt(hex.slice(1), 16);
  return [(v >> 16) & 255, (v >> 8) & 255, v & 255];
}

function toHex(rgb: number[]): string {
  return '#' +
      rgb.map(c => Math.round(c).toString(16).padStart(2, '0')).join('');
}

export function mix(hex: string, toward: string, amount: number): string {
  const to = toRgb(toward);
  return toHex(toRgb(hex).map((v, i) => v + (to[i] - v) * amount));
}

export function average(hexes: string[]): string {
  const sum = [0, 0, 0];
  for (const hex of hexes) {
    toRgb(hex).forEach((v, i) => sum[i] += v);
  }
  return toHex(sum.map(v => v / hexes.length));
}

export function isDark(hex: string): boolean {
  const [r, g, b] = toRgb(hex);
  return (0.2126 * r + 0.7152 * g + 0.0722 * b) / 255 < 0.5;
}

// The colours of a window wearing a theme, for the preview: the same sums as
// the browser's own (chrome/browser/ui/color/wren_theme.cc).
export function windowColours(
    background: string, foreground: string, accent: string, mode: number,
    contrast: number): {frame: string, tab: string, bar: string} {
  const k = contrast / 10;
  const dark = isDark(background);
  const raise = (hex: string, amount: number) =>
      mix(hex, isDark(hex) ? '#ffffff' : '#000000', amount);
  if (mode === 3) {
    const lifted = mix(accent, '#ffffff', isDark(accent) ? 0.14 : 0.5);
    return {frame: accent, tab: lifted, bar: lifted};
  }
  const frame = mode === 1 ? accent :
      dark                 ? mix(background, '#000000', 0.12 + 0.25 * k) :
                             mix(background, foreground, 0.07 + 0.1 * k);
  const tab = dark ? raise(frame, 0.1 + 0.08 * k) : background;
  const bar = mode === 2 ? raise(accent, 0.06 + 0.1 * k) :
      dark               ? raise(background, 0.06 + 0.1 * k) :
                           background;
  return {frame, tab, bar};
}

function luminance(hex: string): number {
  const [r, g, b] = toRgb(hex).map(v => {
    const c = v / 255;
    return c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
  }) as Rgb;
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

// `colour`, moved toward black or white until text in it reads on `page`.
export function readable(colour: string, page: string): string {
  const toward = isDark(page) ? '#ffffff' : '#000000';
  for (let amount = 0; amount < 1; amount += 0.05) {
    const candidate = mix(colour, toward, amount);
    const [hi, lo] = [luminance(candidate), luminance(page)].sort(
                         (a, b) => b - a) as [number, number];
    if ((hi + 0.05) / (lo + 0.05) >= 4.6) {
      return candidate;
    }
  }
  return toward;
}

// A swatch becomes a soft two-stop gradient made for light or dark.
export function swatchStops(hex: string, dark: boolean): string[] {
  return dark ? [mix(hex, '#000000', 0.5), mix(hex, '#000000', 0.72)] :
                [mix(hex, '#ffffff', 0.62), mix(hex, '#ffffff', 0.3)];
}

// The settings for a gradient. The window and toolbar take its average, which
// is also how the browser knows the gradient is still wanted.
function blendValues(stops: string[], accent: string): ThemeValues {
  const base = average(stops);
  const dark = isDark(base);
  // Pages and menus only get a hint of the colour; the window has it in full.
  const page =
      dark ? mix(base, '#161413', 0.62) : mix(base, '#ffffff', 0.86);
  return {
    'wren.theme.background': page,
    'wren.theme.foreground': dark ? '#f4f4f4' : '#1e1e1e',
    'wren.theme.highlight': readable(accent, page),
    'wren.theme.accent': base,
    'wren.theme.contrast': 2,
    'wren.theme.gradient': stops.join(','),
  };
}

const BLEND: ThemeValues = {
  'wren.theme.coloring_mode': 3,
  'wren.theme.accent_saturation_limit': 100,
  'wren.theme.enabled': true,
};

// Colours picked by hand stay as they are in light and dark.
export function gradientValues(stops: string[], accent: string): ThemeValues {
  return {
    ...blendValues(stops, accent),
    ...BLEND,
    'wren.theme.versions': '',
  };
}

// A swatch has a light and a dark version, like the Wren themes.
export function swatchValues(hex: string, dark: boolean): ThemeValues {
  const light = blendValues(swatchStops(hex, false), hex);
  const night = blendValues(swatchStops(hex, true), hex);
  return {
    ...(dark ? night : light),
    ...BLEND,
    'wren.theme.versions': JSON.stringify({light, dark: night}),
  };
}

// The saved gradient's stops, or none when another colour has replaced it.
export function savedStops(prefs: ThemeValues): string[] {
  const stops = String(prefs['wren.theme.gradient'] ?? '')
                    .split(',')
                    .map(s => s.trim())
                    .filter(s => /^#[0-9a-f]{6}$/i.test(s))
                    .slice(0, 3);
  if (!stops.length || prefs['wren.theme.enabled'] !== true) {
    return [];
  }
  const base = toRgb(average(stops));
  const accent = String(prefs['wren.theme.accent'] ?? '');
  if (!/^#[0-9a-f]{6}$/i.test(accent) ||
      toRgb(accent).some((v, i) => Math.abs(v - base[i]) > 3)) {
    return [];
  }
  return stops;
}

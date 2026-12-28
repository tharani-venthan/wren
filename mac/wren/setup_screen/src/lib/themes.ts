// Wren: every theme Wren offers. The same list is in Settings
// (settings/appearance_page/wren_palette.ts) and in the Customise panel
// (side_panel/customize_chrome/wren_theme.ts); keep the three in step.
//
// A Wren theme is named after a wren and has a light and a dark version, so
// it follows the light / dark / auto choice like everything else. "Make your
// own" starts from one of the plain colours below.

export type Mode = "light" | "dark";
export type PrefValue = string | number | boolean;

export type Variant = {
    // The little preview window: its frame, its address bar and active tab,
    // text on the frame, and text on the bar.
    frame: string;
    bar: string;
    ink: string;
    barInk: string;
    // What the page area looks like in the preview tile.
    page: string;
    // What the browser gets (wren.theme.*).
    background: string;
    foreground: string;
    highlight: string;
    accent: string;
    contrast: number;
};

export type Bird = {
    name: string;
    blurb: string;
    // How the browser uses the colours (wren.theme.coloring_mode).
    coloringMode: number;
    // Whether the bar may take a site's colour by default.
    fromPage: boolean;
    light: Variant;
    dark: Variant;
};

export const birds: Bird[] = [
    {
        name: "Eurasian", blurb: "Warm paper and bark",
        coloringMode: 0, fromPage: false,
        light: { frame: "#e9dfd2", bar: "#faf6f0", ink: "#2e2418",
                 barInk: "#2e2418", page: "#faf6f0",
                 background: "#faf6f0", foreground: "#2e2418",
                 highlight: "#9a5b2e", accent: "#e9dfd2", contrast: 1 },
        dark: { frame: "#3b2e23", bar: "#544335", ink: "#f1e7da",
                barInk: "#f1e7da", page: "#2a211a",
                background: "#2a211a", foreground: "#f1e7da",
                highlight: "#e0a871", accent: "#3b2e23", contrast: 4 },
    },
    {
        name: "Cactus", blurb: "Desert sand and clay",
        coloringMode: 1, fromPage: false,
        light: { frame: "#6b5640", bar: "#e3d4bc", ink: "#f7f0e4",
                 barInk: "#2a241c", page: "#f7f0e4",
                 background: "#f7f0e4", foreground: "#2a241c",
                 highlight: "#b4532a", accent: "#6b5640", contrast: 2 },
        dark: { frame: "#2c2a1e", bar: "#4d4833", ink: "#f3ecd9",
                barInk: "#f3ecd9", page: "#201f17",
                background: "#201f17", foreground: "#f3ecd9",
                highlight: "#df8e55", accent: "#2c2a1e", contrast: 4 },
    },
    {
        name: "Dusk", blurb: "The sky after sunset",
        coloringMode: 0, fromPage: false,
        light: { frame: "#efd3c2", bar: "#fbf1ea", ink: "#3a2418",
                 barInk: "#3a2418", page: "#fbf1ea",
                 background: "#fbf1ea", foreground: "#3a2418",
                 highlight: "#b5532a", accent: "#efd3c2", contrast: 1 },
        dark: { frame: "#15110e", bar: "#3a2e24", ink: "#f3ebe2",
                barInk: "#f3ebe2", page: "#201a15",
                background: "#201a15", foreground: "#f3ebe2",
                highlight: "#d39a63", accent: "#15110e", contrast: 4 },
    },
    {
        name: "Fairy", blurb: "Fairy-wren blue",
        coloringMode: 2, fromPage: false,
        light: { frame: "#dde7fa", bar: "#1d5fd6", ink: "#14264a",
                 barInk: "#ffffff", page: "#f4f7ff",
                 background: "#f4f7ff", foreground: "#14264a",
                 highlight: "#1d5fd6", accent: "#1d5fd6", contrast: 2 },
        dark: { frame: "#0d121c", bar: "#1d5fd6", ink: "#eaf1ff",
                barInk: "#ffffff", page: "#151c2a",
                background: "#151c2a", foreground: "#eaf1ff",
                highlight: "#7db8ff", accent: "#1d5fd6", contrast: 4 },
    },
    {
        name: "Dark-Side", blurb: "Charcoal with a red bar",
        coloringMode: 2, fromPage: true,
        light: { frame: "#e4e4e4", bar: "#c91616", ink: "#161616",
                 barInk: "#ffffff", page: "#f5f5f5",
                 background: "#f5f5f5", foreground: "#161616",
                 highlight: "#006ed7", accent: "#c91616", contrast: 2 },
        dark: { frame: "#161616", bar: "#c91616", ink: "#ffffff",
                barInk: "#ffffff", page: "#242424",
                background: "#242424", foreground: "#ffffff",
                highlight: "#006ed7", accent: "#c91616", contrast: 4 },
    },
];

export const defaultBird = "Eurasian";
export const findBird = (name: string) =>
    birds.find(bird => bird.name.toLowerCase() === name.toLowerCase());

// What the browser saves for a Wren theme in light or dark.
export const birdValues = (bird: Bird, mode: Mode): Record<string, PrefValue> => {
    const v = bird[mode];
    return {
        "wren.theme.background": v.background,
        "wren.theme.foreground": v.foreground,
        "wren.theme.highlight": v.highlight,
        "wren.theme.accent": v.accent,
        "wren.theme.coloring_mode": bird.coloringMode,
        "wren.theme.accent_from_page": bird.fromPage,
        "wren.theme.accent_saturation_limit": 100,
        "wren.theme.contrast": v.contrast,
        // A Wren theme is a flat colour: it replaces any blend.
        "wren.theme.gradient": "",
    };
};

// What differs between a theme's light and dark version. Both are saved
// together (wren.theme.versions), and the browser puts the right one in use
// when Wren or the computer goes dark (chrome/browser/ui/color/wren_theme.cc).
const versioned = [
    "wren.theme.background", "wren.theme.foreground", "wren.theme.highlight",
    "wren.theme.accent", "wren.theme.contrast", "wren.theme.gradient",
];
export const versions = (
    light: Record<string, PrefValue>, dark: Record<string, PrefValue>,
) => {
    const only = (values: Record<string, PrefValue>) =>
        Object.fromEntries(versioned.map(key => [key, values[key]]));
    return JSON.stringify({ light: only(light), dark: only(dark) });
};

// The plain colours "Make your own" starts from
// (Ardia's profile colours, crates/ardia-theme/src/tokens.rs, Apache-2.0).
export const colours = [
    { name: "Plum", hex: "#c07a98" },
    { name: "Blue", hex: "#4691c3" },
    { name: "Purple", hex: "#7873af" },
    { name: "Pink", hex: "#d37b8b" },
    { name: "Red", hex: "#c1575c" },
    { name: "Orange", hex: "#d87249" },
    { name: "Yellow", hex: "#e3ac38" },
    { name: "Green", hex: "#3eb489" },
    { name: "Neutral", hex: "#8e8e93" },
];
export const defaultColour = "Orange";

export const textures = [
    { value: "", name: "None" },
    { value: "grain", name: "Grain" },
    { value: "sand", name: "Sand" },
    { value: "denim", name: "Denim" },
    { value: "tweed", name: "Tweed" },
];

export const angles = [0, 45, 90, 135, 180, 225, 270, 315];

type Rgb = [number, number, number];
const toRgb = (hex: string): Rgb => {
    const v = parseInt(hex.slice(1), 16);
    return [(v >> 16) & 255, (v >> 8) & 255, v & 255];
};
const toHex = (rgb: Rgb) =>
    "#" + rgb.map(c => Math.round(c).toString(16).padStart(2, "0")).join("");
export const mix = (hex: string, toward: string, amount: number) => {
    const to = toRgb(toward);
    return toHex(toRgb(hex).map((v, i) => v + (to[i] - v) * amount) as Rgb);
};
export const average = (hexes: string[]) => {
    const sum = hexes.map(toRgb).reduce(
        (a, c) => a.map((v, i) => v + c[i]) as Rgb, [0, 0, 0] as Rgb);
    return toHex(sum.map(v => v / hexes.length) as Rgb);
};
export const lightness = (hex: string) => {
    const [r, g, b] = toRgb(hex);
    return (0.2126 * r + 0.7152 * g + 0.0722 * b) / 255;
};
const luminance = (hex: string) => {
    const [r, g, b] = toRgb(hex).map(v => {
        const c = v / 255;
        return c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
    });
    return 0.2126 * r + 0.7152 * g + 0.0722 * b;
};
// `colour`, moved toward black or white until text in it reads on `page`.
export const readableOn = (colour: string, page: string) => {
    const toward = lightness(page) < 0.5 ? "#ffffff" : "#000000";
    for (let amount = 0; amount < 1; amount += 0.05) {
        const candidate = mix(colour, toward, amount);
        const [hi, lo] = [luminance(candidate), luminance(page)]
            .sort((a, b) => b - a);
        if ((hi + 0.05) / (lo + 0.05) >= 4.6) {
            return candidate;
        }
    }
    return toward;
};

// A plain colour becomes a soft two-stop blend made for light or dark.
export const colourStops = (hex: string, mode: Mode): string[] =>
    mode === "dark"
        ? [mix(hex, "#000000", 0.5), mix(hex, "#000000", 0.72)]
        : [mix(hex, "#ffffff", 0.62), mix(hex, "#ffffff", 0.3)];

// What the browser saves for a blend of the user's own.
// The same sums are in Settings' wren_palette.ts; keep the two in step.
export const ownValues = (
    stops: string[], accent: string, angle: number, texture: string,
    fromPage: boolean,
): Record<string, PrefValue> => {
    const base = average(stops);
    const dark = lightness(base) < 0.5;
    // Pages and menus only get a hint of the colour; the window has it in full.
    const page = dark
        ? mix(base, "#161413", 0.62) : mix(base, "#ffffff", 0.86);
    return {
        "wren.theme.background": page,
        "wren.theme.foreground": dark ? "#f4f4f4" : "#1e1e1e",
        "wren.theme.highlight": readableOn(accent, page),
        // The window and toolbar take the blend's own average, and the
        // active tab a step from it.
        "wren.theme.accent": base,
        "wren.theme.coloring_mode": 3,
        "wren.theme.accent_from_page": fromPage,
        "wren.theme.accent_saturation_limit": 100,
        "wren.theme.contrast": 2,
        "wren.theme.gradient": stops.join(","),
        "wren.theme.gradient_angle": angle,
        "wren.theme.texture": texture,
    };
};

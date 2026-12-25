// Wren: how the browser will look, shared by the setup questions and the
// preview window beside them. Choices are saved to the browser as soon as
// they are made; everything can be changed later in Settings.
import { derived, get, readable, writable } from "svelte/store";
import { preferences, setPref, setWrenPref } from "./browser";

type Rgb = [number, number, number];
type PrefValue = string | number | boolean;

export type Theme =
    | { kind: "system" }
    | { kind: "preset"; name: string }
    | { kind: "custom" }
    | { kind: "look"; name: string };

// Ardia's profile colours (crates/ardia-theme/src/tokens.rs, Apache-2.0).
export const presets = [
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

export const textures = [
    { value: "", name: "None" },
    { value: "grain", name: "Grain" },
    { value: "sand", name: "Sand" },
    { value: "denim", name: "Denim" },
    { value: "tweed", name: "Tweed" },
];

const wrenLook = (
    background: string, foreground: string, highlight: string, accent: string,
    coloringMode: number, contrast: number, fromPage = false,
): Record<string, PrefValue> => ({
    "wren.theme.background": background,
    "wren.theme.foreground": foreground,
    "wren.theme.highlight": highlight,
    "wren.theme.accent": accent,
    "wren.theme.coloring_mode": coloringMode,
    "wren.theme.accent_from_page": fromPage,
    "wren.theme.contrast": contrast,
});

// `frame`, `bar` and `ink` draw the preview; `values` go to the browser.
export const looks = [
    { name: "Eurasian", frame: "#e9dfd2", bar: "#faf6f0", ink: "#2e2418",
      values: wrenLook("#faf6f0", "#2e2418", "#9a5b2e", "#e9dfd2", 0, 1) },
    { name: "Cactus", frame: "#6b5640", bar: "#e3d4bc", ink: "#f7f0e4",
      values: wrenLook("#f7f0e4", "#2a241c", "#b4532a", "#6b5640", 1, 2) },
    { name: "Dusk", frame: "#15110e", bar: "#3a2e24", ink: "#f3ebe2",
      values: wrenLook("#201a15", "#f3ebe2", "#d39a63", "#15110e", 0, 4) },
    { name: "Fairy", frame: "#0d121c", bar: "#1d5fd6", ink: "#eaf1ff",
      values: wrenLook("#151c2a", "#eaf1ff", "#7db8ff", "#1d5fd6", 2, 4) },
    { name: "Dark-Side", frame: "#161616", bar: "#c91616", ink: "#ffffff",
      values: wrenLook("#242424", "#ffffff", "#006ed7", "#c91616", 2, 4, true) },
];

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
const average = (hexes: string[]) => {
    const sum = hexes.map(toRgb).reduce(
        (a, c) => a.map((v, i) => v + c[i]) as Rgb, [0, 0, 0] as Rgb);
    return toHex(sum.map(v => v / hexes.length) as Rgb);
};
const lightness = (hex: string) => {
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
const readableOn = (colour: string, page: string) => {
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

export const theme = writable<Theme>({ kind: "system" });
export const customColours = writable(["#d87249", "#e3ac38"]);
export const angle = writable(135);
export const texture = writable("grain");
export const appearance = writable<"system" | "light" | "dark">("system");
export const siteTint = writable<boolean | null>(null);
// HeliumLayoutType: 0 Comfortable (top tabs), 2 Performance (sidebar).
export const layout = writable(2);

const systemDark = readable(false, set => {
    const query = window.matchMedia("(prefers-color-scheme: dark)");
    const update = () => set(query.matches);
    update();
    query.addEventListener("change", update);
    return () => query.removeEventListener("change", update);
});
export const isDark = derived([appearance, systemDark], ([$mode, $system]) =>
    $mode === "dark" || ($mode === "system" && $system));

export const stops = derived([theme, customColours, isDark],
    ([$theme, $custom, $dark]): string[] => {
        if ($theme.kind === "custom") {
            return $custom;
        }
        if ($theme.kind !== "preset") {
            return [];
        }
        // A preset becomes a soft two-stop gradient made for light or dark.
        const hex = presets.find(p => p.name === $theme.name)!.hex;
        return $dark
            ? [mix(hex, "#000000", 0.5), mix(hex, "#000000", 0.72)]
            : [mix(hex, "#ffffff", 0.62), mix(hex, "#ffffff", 0.3)];
    });

// The preview window's colours.
export const preview = derived([theme, stops, angle, texture, isDark],
    ([$theme, $stops, $angle, $texture, $dark]) => {
        if ($theme.kind === "look") {
            const look = looks.find(l => l.name === $theme.name)!;
            return { frame: look.frame, bar: look.bar, ink: look.ink,
                     texture: "" };
        }
        if ($stops.length) {
            const list = $stops.length === 1 ? [$stops[0], $stops[0]] : $stops;
            const dark = lightness(average($stops)) < 0.5;
            return {
                frame: `linear-gradient(${$angle}deg, ${list.join(", ")})`,
                bar: dark ? "rgba(255, 255, 255, 0.14)"
                          : "rgba(255, 255, 255, 0.5)",
                ink: dark ? "#f6f1ec" : "#1f1a16",
                texture: $texture,
            };
        }
        return $dark
            ? { frame: "#1c1a18", bar: "#2f2c29", ink: "#ece7e2", texture: "" }
            : { frame: "#e7e3de", bar: "#ffffff", ink: "#26221e", texture: "" };
    });

const wanted = (): Record<string, PrefValue> => {
    const $theme = get(theme);
    if ($theme.kind === "system") {
        return { "wren.theme.gradient": "", "wren.theme.enabled": false };
    }
    if ($theme.kind === "look") {
        // A Wren look is a flat colour: it replaces any gradient.
        const look = looks.find(l => l.name === $theme.name)!;
        return { "wren.theme.gradient": "", ...look.values,
                 "wren.theme.enabled": true };
    }
    const $stops = get(stops);
    const base = average($stops);
    const dark = lightness(base) < 0.5;
    const accent = $theme.kind === "custom"
        ? $stops[$stops.length - 1]
        : presets.find(p => p.name === $theme.name)!.hex;
    // Pages and menus only get a hint of the colour; the window has it in full.
    // The same sums are in Settings' wren_palette.ts; keep the two in step.
    const page = dark
        ? mix(base, "#161413", 0.62) : mix(base, "#ffffff", 0.86);
    return {
        "wren.theme.background": page,
        "wren.theme.foreground": dark ? "#f4f4f4" : "#1e1e1e",
        "wren.theme.highlight": readableOn(accent, page),
        // The window and toolbar take the gradient's own average, and the
        // active tab a step from it.
        "wren.theme.accent": base,
        "wren.theme.coloring_mode": 3,
        "wren.theme.accent_from_page": get(siteTint) ?? false,
        "wren.theme.contrast": 2,
        "wren.theme.gradient": $stops.join(","),
        "wren.theme.gradient_angle": get(angle),
        "wren.theme.texture": get(texture),
        "wren.theme.enabled": true,
    };
};

// Saves run one after another and only the latest choice matters, so
// dragging in the colour picker doesn't pile up half-applied themes.
let saving = false;
let again = false;
const save = async () => {
    if (saving) {
        again = true;
        return;
    }
    saving = true;
    do {
        again = false;
        for (const [key, value] of Object.entries(wanted())) {
            await setWrenPref(key, value).catch(console.error);
        }
    } while (again);
    saving = false;
};

export const pickTheme = (next: Theme) => {
    theme.set(next);
    save();
};
export const editCustom = (colours: string[]) => {
    customColours.set(colours);
    save();
};
export const pickAngle = (degrees: number) => {
    angle.set(degrees);
    save();
};
export const pickTexture = (value: string) => {
    texture.set(value);
    save();
};

// A preset is made for light or dark, so it is made again on a change.
let knownDark = get(isDark);
isDark.subscribe(dark => {
    if (dark !== knownDark) {
        knownDark = dark;
        if (get(theme).kind === "preset") {
            save();
        }
    }
});

// browser.theme.color_scheme2: 0 system, 1 light, 2 dark.
export const pickAppearance = (mode: "system" | "light" | "dark") => {
    appearance.set(mode);
    setWrenPref("browser.theme.color_scheme2",
        ["system", "light", "dark"].indexOf(mode)).catch(console.error);
};
export const pickSiteTint = (on: boolean) => {
    siteTint.set(on);
    setWrenPref("wren.theme.accent_from_page", on).catch(console.error);
};
export const pickLayout = (value: number) => {
    layout.set(value);
    setPref("browser.layout" as any, value as any).catch(console.error);
};
export const pickCorners = async (rounded: boolean) => {
    corners.set(rounded);
    await setPref("browser.rounded_frame" as any, rounded as any)
        .catch(console.error);
    await setWrenPref("wren.theme.corner_radius", rounded ? 12 : 0)
        .catch(console.error);
};
export const corners = writable(true);

// Start from what the browser already uses, and follow Shift-Command-S.
preferences.subscribe(prefs => {
    const saved = prefs as Record<string, unknown>;
    if (typeof saved["browser.layout"] === "number") {
        layout.set(saved["browser.layout"] === 0 ? 0 : 2);
    }
    if (typeof saved["browser.rounded_frame"] === "boolean") {
        corners.set(saved["browser.rounded_frame"]);
    }
});

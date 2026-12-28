// Wren: how the browser will look, shared by the setup questions and the
// preview window beside them. Choices are saved to the browser as soon as
// they are made; everything can be changed later in Settings.
// The themes themselves are listed once, in themes.ts.
import { derived, get, readable, writable } from "svelte/store";
import { preferences, setPref, setWrenPref } from "./browser";
import {
    average, birds, birdValues, colours, colourStops, defaultBird,
    defaultColour, findBird, lightness, ownValues, versions, windowColours,
    type Mode, type PrefValue,
} from "./themes";

export { mix, textures, angles, birds, colours } from "./themes";

// "look" is one of the Wren themes; "preset" and "custom" are the two ways
// to make your own (a plain colour, or colours picked by hand). "system" is
// no theme at all: setup doesn't offer it, Settings still can.
export type Theme =
    | { kind: "look"; name: string }
    | { kind: "preset"; name: string }
    | { kind: "custom" }
    | { kind: "system" };

export const theme = writable<Theme>({ kind: "look", name: defaultBird });
export const customColours = writable(["#d87249", "#e3ac38"]);
export const angle = writable(135);
export const texture = writable("grain");
export const appearance = writable<"system" | "light" | "dark">("system");
export const siteTint = writable<boolean | null>(null);
// HeliumLayoutType: 0 Comfortable (top tabs), 2 Performance (sidebar).
export const layout = writable(2);
export const corners = writable(true);

const systemDark = readable(false, set => {
    const query = window.matchMedia("(prefers-color-scheme: dark)");
    const update = () => set(query.matches);
    update();
    query.addEventListener("change", update);
    return () => query.removeEventListener("change", update);
});
export const isDark = derived([appearance, systemDark], ([$mode, $system]) =>
    $mode === "dark" || ($mode === "system" && $system));
export const mode = derived(isDark, ($dark): Mode => $dark ? "dark" : "light");

// The setup page itself follows the choice at once, as it will in Wren,
// where the browser flips the page's colour scheme with the setting.
isDark.subscribe(dark => {
    document.documentElement.dataset.scheme = dark ? "dark" : "light";
});

export const isOwn = derived(theme,
    $theme => $theme.kind === "preset" || $theme.kind === "custom");

export const stops = derived([theme, customColours, mode],
    ([$theme, $custom, $mode]): string[] => {
        if ($theme.kind === "custom") {
            return $custom;
        }
        if ($theme.kind !== "preset") {
            return [];
        }
        const hex = colours.find(c => c.name === $theme.name)!.hex;
        return colourStops(hex, $mode);
    });

// The preview window's colours.
export const preview = derived([theme, stops, angle, texture, mode],
    ([$theme, $stops, $angle, $texture, $mode]) => {
        if ($theme.kind === "look") {
            return { ...windowColours(findBird($theme.name) ?? birds[0], $mode),
                     texture: "" };
        }
        if ($stops.length) {
            const list = $stops.length === 1 ? [$stops[0], $stops[0]] : $stops;
            const dark = lightness(average($stops)) < 0.5;
            const ink = dark ? "#f6f1ec" : "#1f1a16";
            const bar = dark ? "rgba(255, 255, 255, 0.14)"
                : "rgba(255, 255, 255, 0.5)";
            return {
                frame: `linear-gradient(${$angle}deg, ${list.join(", ")})`,
                bar, tab: bar, ink, barInk: ink, tabInk: ink,
                texture: $texture,
            };
        }
        return $mode === "dark"
            ? { frame: "#1c1a18", bar: "#2f2c29", tab: "#2f2c29",
                ink: "#ece7e2", barInk: "#ece7e2", tabInk: "#ece7e2",
                texture: "" }
            : { frame: "#e7e3de", bar: "#ffffff", tab: "#ffffff",
                ink: "#26221e", barInk: "#26221e", tabInk: "#26221e",
                texture: "" };
    });

const wanted = (): Record<string, PrefValue> => {
    const $theme = get(theme);
    if ($theme.kind === "system") {
        return { "wren.theme.gradient": "", "wren.theme.enabled": false,
                 "wren.theme.versions": "" };
    }
    // The theme as it is in light or dark.
    const made = ($mode: Mode): Record<string, PrefValue> => {
        if ($theme.kind === "look") {
            const values = birdValues(
                findBird($theme.name) ?? birds[0], $mode);
            const tint = get(siteTint);
            return tint === null ? values
                : { ...values, "wren.theme.accent_from_page": tint };
        }
        const colour = $theme.kind === "preset"
            ? colours.find(c => c.name === $theme.name)!.hex : null;
        const $stops = colour ? colourStops(colour, $mode) : get(stops);
        return ownValues($stops, colour ?? $stops[$stops.length - 1],
            get(angle), get(texture), get(siteTint) ?? false);
    };
    return {
        ...made(get(mode)),
        "wren.theme.enabled": true,
        // Last, so the browser checks the finished theme. Colours picked by
        // hand stay as they are in light and dark.
        "wren.theme.versions": $theme.kind === "custom"
            ? "" : versions(made("light"), made("dark")),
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

// The theme the picker shows is given to the browser the first time the
// picker is seen, so the two agree even before anything is clicked. The
// browser's own settings have to be here first: they may hold a theme.
let applied = false;
let settingsHere = () => {};
const settings = new Promise<void>(resolve => (settingsHere = resolve));
export const applyThemeOnce = async () => {
    await settings;
    if (!applied) {
        applied = true;
        save();
    }
};

export const pickTheme = (next: Theme) => {
    applied = true;
    theme.set(next);
    save();
};
// "Make your own" goes back to the colours last made, or starts from one.
let lastOwn: Theme = { kind: "preset", name: defaultColour };
theme.subscribe($theme => {
    if ($theme.kind === "preset" || $theme.kind === "custom") {
        lastOwn = $theme;
    }
});
export const pickOwn = () => pickTheme(lastOwn);
export const editCustom = (list: string[]) => {
    customColours.set(list);
    pickTheme({ kind: "custom" });
};
export const pickAngle = (degrees: number) => {
    angle.set(degrees);
    save();
};
export const pickTexture = (value: string) => {
    texture.set(value);
    save();
};

// browser.theme.color_scheme2: 0 system, 1 light, 2 dark.
export const pickAppearance = (value: "system" | "light" | "dark") => {
    appearance.set(value);
    setWrenPref("browser.theme.color_scheme2",
        ["system", "light", "dark"].indexOf(value)).catch(console.error);
};
export const pickSiteTint = (on: boolean) => {
    siteTint.set(on);
    setWrenPref("wren.theme.accent_from_page", on).catch(console.error);
};
export const pickLayout = (value: number) => {
    layout.set(value);
    setPref("browser.layout" as any, value as any).catch(console.error);
};
// What a new tab opens: the new tab page, or a search bar over the page.
export const quickBar = writable(false);
export const pickQuickBar = (on: boolean) => {
    quickBar.set(on);
    setWrenPref("wren.new_tab.quick_bar", on).catch(console.error);
};
export const pickCorners = async (rounded: boolean) => {
    corners.set(rounded);
    await setPref("browser.rounded_frame" as any, rounded as any)
        .catch(console.error);
    await setWrenPref("wren.theme.corner_radius", rounded ? 12 : 0)
        .catch(console.error);
};

// When setup is opened again later, it starts from the theme in use.
let begun = false;
const beginFrom = (saved: Record<string, unknown>) => {
    begun = true;
    const scheme = saved["browser.theme.color_scheme2"];
    if (scheme === 1 || scheme === 2) {
        appearance.set(scheme === 1 ? "light" : "dark");
    }
    if (saved["wren.theme.enabled"] !== true) {
        // Someone who finished setup without a theme keeps it that way.
        if (saved["completed_onboarding"] === true) {
            applied = true;
            theme.set({ kind: "system" });
        }
        return;
    }
    applied = true;
    const blend = String(saved["wren.theme.gradient"] ?? "");
    const both: Mode[] = ["light", "dark"];
    const bird = birds.find(b => both.some($mode =>
        b[$mode].background === saved["wren.theme.background"] &&
        b[$mode].accent === saved["wren.theme.accent"]));
    if (!blend) {
        theme.set(bird ? { kind: "look", name: bird.name }
                       : { kind: "system" });
        return;
    }
    if (typeof saved["wren.theme.gradient_angle"] === "number") {
        angle.set(saved["wren.theme.gradient_angle"]);
    }
    if (typeof saved["wren.theme.texture"] === "string") {
        texture.set(saved["wren.theme.texture"]);
    }
    const colour = colours.find(c => both.some($mode =>
        colourStops(c.hex, $mode).join(",") === blend));
    if (colour) {
        theme.set({ kind: "preset", name: colour.name });
    } else {
        customColours.set(blend.split(","));
        theme.set({ kind: "custom" });
    }
};

// Start from what the browser already uses, and follow Shift-Command-S.
preferences.subscribe(prefs => {
    const saved = prefs as Record<string, unknown>;
    if (!begun && !applied && "wren.theme.enabled" in saved) {
        beginFrom(saved);
    }
    if (Object.keys(saved).length) {
        settingsHere();
    }
    if (typeof saved["browser.layout"] === "number") {
        layout.set(saved["browser.layout"] === 0 ? 0 : 2);
    }
    if (typeof saved["wren.new_tab.quick_bar"] === "boolean") {
        quickBar.set(saved["wren.new_tab.quick_bar"]);
    }
    if (typeof saved["browser.rounded_frame"] === "boolean") {
        corners.set(saved["browser.rounded_frame"]);
    }
});

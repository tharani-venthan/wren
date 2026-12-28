// Wren: links straight to a step with choices already made, for trying things
// and for pictures. Nothing here runs unless the address asks for it.
//   ?step=3&from=Vivaldi&theme=Dusk&mode=dark&layout=top
//   ?step=3&theme=own&colour=Blue&finetune=1
//   ?step=4&pins=gmail,slack     ?step=5&engine=Google&newtab=quick
//   ?step=2&more=connections
import { get } from "svelte/store";
import { apps, pickedApps } from "./apps";
import { searchEngines, setDefaultEngine } from "./browser";
import { pickSource, sources } from "./bring";
import {
    pickAngle, pickAppearance, pickLayout, pickOwn, pickQuickBar, pickTexture,
    pickTheme,
} from "./look";
import {
    flow, goToPage, moreOpen, type MoreSection,
} from "./onboarding-flow";
import { colours, findBird } from "./themes";

export const params = new URLSearchParams(location.search);
// Fine-tune starts open when the link asks for it.
export const startFineTune = params.has("finetune");
// Skip the launch animation and show its last frame.
export const settledIntro = params.has("settled");
// No movement at all, for pictures.
if (params.has("still")) {
    document.documentElement.dataset.still = "";
}

export const applyDeepLink = () => {
    const from = params.get("from");
    if (from) {
        const source = sources.find(s =>
            [s.label, s.name].some(n => n.toLowerCase() === from.toLowerCase()));
        if (source || from.toLowerCase() === "fresh") {
            pickSource(source ?? null);
        }
    }
    const layout = params.get("layout");
    if (layout === "top" || layout === "side") {
        pickLayout(layout === "top" ? 0 : 2);
    }
    const mode = params.get("mode");
    if (mode === "light" || mode === "dark" || mode === "auto") {
        pickAppearance(mode === "auto" ? "system" : mode);
    }
    const theme = params.get("theme");
    const colour = colours.find(c =>
        c.name.toLowerCase() === params.get("colour")?.toLowerCase());
    if (theme && findBird(theme)) {
        pickTheme({ kind: "look", name: findBird(theme)!.name });
    } else if (theme === "own" || colour) {
        if (colour) {
            pickTheme({ kind: "preset", name: colour.name });
        } else {
            pickOwn();
        }
    }
    if (params.get("texture") !== null) {
        pickTexture(params.get("texture")!);
    }
    if (params.get("angle")) {
        pickAngle(Number(params.get("angle")));
    }
    const pins = params.get("pins");
    if (pins) {
        const set = get(pickedApps);
        pins.split(",").forEach(id =>
            apps.some(app => app.id === id) && set.add(id));
    }
    const engine = params.get("engine");
    if (engine) {
        const found = get(searchEngines).find(e =>
            e.name.toLowerCase() === engine.toLowerCase());
        if (found) {
            setDefaultEngine(found.id);
        }
    }
    if (params.has("newtab")) {
        pickQuickBar(params.get("newtab") === "quick");
    }
    const more = params.get("more");
    if (more !== null) {
        moreOpen.set((["connections", "passwords", "look"].includes(more)
            ? more : "connections") as MoreSection);
    }
};

// The step is set before the first frame, so a link never shows the launch.
export const applyDeepLinkStep = () => {
    const step = params.get("step");
    if (step) {
        const named = flow.findIndex(p => p.toLowerCase() === step.toLowerCase());
        goToPage(named >= 0 ? named : Number(step) - 1 || 0);
    }
};

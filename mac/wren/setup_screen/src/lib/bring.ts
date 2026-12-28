// Wren: "Bring your things". The browser is picked and its things are brought
// over on the same screen. Nothing is read from another browser until the
// user presses "Bring them over"; that is also when macOS may ask.
import { SvelteSet } from "svelte/reactivity";
import { derived, get, writable } from "svelte/store";
import {
    importableProfiles, importDiscovery, importProfile,
    loadImportableProfiles,
} from "./browser";
import {
    comingFrom, previouslyImportedProfiles, selectedProfiles,
} from "./onboarding-flow";
import { pickLayout } from "./look";

// `name` matches the browser names the import list uses.
export type Source = { label: string; name: string; sidebar: boolean };
export const sources: Source[] = [
    { label: "Chrome", name: "Google Chrome", sidebar: false },
    { label: "Safari", name: "Safari", sidebar: false },
    { label: "Arc", name: "Arc", sidebar: true },
    { label: "Zen", name: "Zen", sidebar: true },
    { label: "Firefox", name: "Mozilla Firefox", sidebar: false },
    { label: "Edge", name: "Microsoft Edge", sidebar: false },
    { label: "Brave", name: "Brave", sidebar: false },
    { label: "Vivaldi", name: "Vivaldi", sidebar: false },
    { label: "Dia", name: "Dia", sidebar: false },
    { label: "Opera", name: "Opera", sidebar: false },
];
export const FRESH = "";

export const picked = derived(comingFrom,
    $from => sources.find(source => source.name === $from));

export const kinds = writable({ bookmarks: true, history: true, extensions: true });
export type Kind = "bookmarks" | "history" | "extensions";

// pick: nothing has been read yet.   looking: finding the browser's profiles.
// choose: it has more than one profile; the user ticks which.
// bringing: copying.   done / failed / missing: how it ended.
export type Phase =
    "pick" | "looking" | "choose" | "bringing" | "done" | "failed" | "missing";
export const phase = writable<Phase>("pick");

export const profilesOfPicked = derived([importableProfiles, comingFrom],
    ([$profiles, $from]) => $profiles.filter(p => p.name === $from));

export const pickSource = (source: Source | null) => {
    const busy = ["looking", "bringing"].includes(get(phase));
    if (busy) {
        return;
    }
    comingFrom.set(source ? source.name : FRESH);
    get(selectedProfiles).clear();
    phase.set("pick");
    if (source) {
        // The tabs start where that browser's users expect them.
        pickLayout(source.sidebar ? 2 : 0);
    }
};

export const toggleKind = (kind: Kind) =>
    kinds.update(k => ({ ...k, [kind]: !k[kind] }));

export const nothingToBring = derived([kinds, phase, selectedProfiles],
    ([$kinds, $phase, $selected]) =>
        !Object.values($kinds).some(Boolean)
        || ($phase === "choose" && $selected.size === 0));

// Returns true when everything asked for is in Wren.
export const bring = async (): Promise<boolean> => {
    if (get(importDiscovery).status !== "loaded") {
        phase.set("looking");
        await loadImportableProfiles();
        if (get(importDiscovery).status !== "loaded") {
            phase.set("failed");
            return false;
        }
    }
    const mine = get(profilesOfPicked);
    if (mine.length === 0) {
        phase.set("missing");
        return false;
    }
    const selected = get(selectedProfiles);
    const before = get(phase);
    if (mine.length > 1 && before !== "choose") {
        // More than one profile: tick them all and let the user choose.
        mine.forEach(profile => selected.add(profile.id));
        phase.set("choose");
        return false;
    }
    const chosen = mine.length === 1
        ? mine : mine.filter(profile => selected.has(profile.id));
    const $kinds = get(kinds);
    phase.set("bringing");
    const results = await Promise.allSettled(chosen.map(profile =>
        importProfile(profile.index, {
            bookmarks: $kinds.bookmarks && profile.favorites,
            history: $kinds.history && profile.history,
            extensions: $kinds.extensions && profile.extensions,
        })));
    if (results.some(result => result.status === "rejected")) {
        phase.set(mine.length > 1 ? "choose" : "pick");
        failed.set(true);
        return false;
    }
    previouslyImportedProfiles.set(new SvelteSet([
        ...get(previouslyImportedProfiles), ...chosen.map(p => p.id),
    ]));
    selected.clear();
    failed.set(false);
    phase.set("done");
    return true;
};
// The last try didn't work; the choices stay so it can be tried again.
export const failed = writable(false);
phase.subscribe($phase => {
    if ($phase === "looking" || $phase === "bringing") {
        failed.set(false);
    }
});

import { platform } from "./platform";
import { SvelteSet } from "svelte/reactivity";
import { derived, get, writable } from "svelte/store";

import {
    canBeDefaultBrowser,
    isDefaultBrowser,
    preferences,
} from "./browser";

export const flow = [
    "Welcome",
    "ComingFrom",
    "Layout",
    "Style",
    "Look",
    "HeliumServices",
    "SearchEngine",
    "Apps",
    "DataImport",
    "PasswordManager",
    "DefaultBrowser",
    "Finish"
] as const;

const index = writable(0);

export const currentPage = derived(
    index,
    $index => flow[$index]
);

// Wren: Quick setup is the default, as in Ardia; it asks for the browser, a
// theme colour, where to search, the apps to pin, what to bring over and the
// default browser.
export const quickSetup = writable(true);

// Wren: the browser picked on the "coming from" page, so the import page can
// tick its profiles. null until a browser (or "Starting fresh") is picked.
export const comingFrom = writable<string | null>(null);

const shouldSkip = (page: typeof flow[number]): boolean => {
    const quickPages = ["ComingFrom", "Style", "SearchEngine", "Apps",
        "DefaultBrowser", "Finish"];
    if (get(quickSetup) && !quickPages.includes(page)
        && !(page === "DataImport" && get(comingFrom))) {
        return true;
    }
    switch (page) {
        case 'DataImport':
            return platform.is.android;
        case 'PasswordManager':
            // skip if we aren't allowed to install extensions
            const pref = get(preferences);
            return platform.is.android
                || !pref['services.ext_proxy']
                || !pref['services.enabled'];
        case 'DefaultBrowser':
            // skip if we're already default (we can't undefault ourselves)
            return platform.is.android || !canBeDefaultBrowser || get(isDefaultBrowser);
        default:
            return false;
    }
}

// Going back never returns to the launch.
const FIRST_QUESTION = 1;

const getPageNumber = (current: number, direction = 1) => {
    let next = current + direction;

    while (
        next >= FIRST_QUESTION &&
        next < flow.length &&
        shouldSkip(flow[next])
    ) {
        next += direction;
    }

    return Math.max(FIRST_QUESTION, Math.min(next, flow.length - 1));
}

export const nextPage = () => {
    index.update((current) => getPageNumber(current));
}

export const previousPage = () => {
    index.update((current) => getPageNumber(current, -1));
}

// How far along the questions are, 0 to 1, for the progress line.
export const progress = derived(
    index,
    $index => Math.max(0, $index - FIRST_QUESTION)
        / (flow.length - 1 - FIRST_QUESTION)
);

export const userChoseHeliumAsDefault = writable(true);
export const selectedProfiles = writable(new SvelteSet<number>());
export const previouslyImportedProfiles = writable(new SvelteSet<number>());

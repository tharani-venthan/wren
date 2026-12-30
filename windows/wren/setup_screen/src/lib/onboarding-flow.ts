// Wren: setup is six steps. "Welcome" is the launch (components/Intro.svelte);
// the other five are questions. Everything that isn't needed to get going sits
// behind "More options" (components/MoreOptions.svelte).
import { SvelteSet } from "svelte/reactivity";
import { derived, writable } from "svelte/store";

export const flow = [
    "Welcome",
    "Bring",
    "Yours",
    "Sites",
    "Search",
    "Ready",
] as const;
export type Page = typeof flow[number];

const index = writable(0);

export const currentPage = derived(index, $index => flow[$index]);
// 1 to 6, for "Step 2 of 6".
export const stepNumber = derived(index, $index => $index + 1);
export const stepCount = flow.length;

const clamp = (value: number) => Math.max(0, Math.min(value, flow.length - 1));
export const nextPage = () => index.update(current => clamp(current + 1));
export const previousPage = () => index.update(current => clamp(current - 1));
export const goToPage = (page: Page | number) =>
    index.set(clamp(typeof page === "number" ? page : flow.indexOf(page)));

// The browser picked on "Bring your things": a name the import list uses,
// "" for "Starting fresh", null until something is picked.
export const comingFrom = writable<string | null>(null);

// "More options": which part is open, or null when it is closed.
export type MoreSection = "connections" | "passwords" | "look";
export const moreOpen = writable<MoreSection | null>(null);

// The last moment of setup: the preview grows into the real window.
export const launching = writable(false);

export const userChoseHeliumAsDefault = writable(true);
// "Use Wren on your other devices": opens that page when setup is done.
export const wantsDevices = writable(false);
export const selectedProfiles = writable(new SvelteSet<number>());
export const previouslyImportedProfiles = writable(new SvelteSet<number>());

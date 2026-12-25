import * as cr from "../cr";
import { readonly, writable } from "svelte/store";
import { nicknames, searchEngineConfig } from "../search-engine-config";

const browser = cr.SearchEnginesBrowserProxyImpl.getInstance();
const _searchEngines = writable<cr.SearchEngine[]>([]);

const engineOrder = Object.fromEntries(
    Object.keys(searchEngineConfig).map((key, i) => [key, i])
);

export const getKeyword = (engine: cr.SearchEngine) => {
    if (!engine.isPrepopulated) return `custom-${engine.id}`;

    const nickname = nicknames[engine.keyword.replace(/[^\x00-\x7F]/g, "")];
    if (nickname) return nickname;

    // Prepopulated keywords are expected to use a single-label public suffix.
    // A keyword such as "google.com.au" will be parsed incorrectly (as "com").
    const labels = engine.keyword.replace(/[^\x00-\x7F]/g, "").split(".");
    return labels[labels.length - 2] ?? labels[0];
}

// Follow the order from searchEnginesConfig and place custom engines last.
const engineIndex = (engine: cr.SearchEngine) =>
    engineOrder[getKeyword(engine)] ?? Infinity;

const sortEngines = (engines: cr.SearchEngine[]) => {
    return engines.sort((a, b) =>
        engineIndex(a) - engineIndex(b)
    );
};

export const setup = () => {
    browser.getSearchEnginesList().then(
        engines => _searchEngines.set(sortEngines(engines.defaults))
    );
}

// The address of an engine added here, until the browser lists it.
let adding: string | null = null;

cr.addWebUiListener(
    'search-engines-changed',
    (state: cr.SearchEnginesInfo) => {
        _searchEngines.set(sortEngines(state.defaults));
        const added = adding && [...state.actives, ...state.others]
            .find(engine => engine.keyword.includes(adding!));
        if (added) {
            adding = null;
            setDefaultEngine(added.id);
        }
    }
);

export const searchEngines = readonly(_searchEngines);

export const setDefaultEngine = (browserIndex: number) => {
    browser.setDefaultSearchEngine(
        browserIndex,
        cr.ChoiceMadeLocation.OTHER,
        null
    );
}

// Wren: adds a search engine or AI assistant of the user's own and starts
// using it. Returns what is wrong with the address, if anything.
export const addEngine = async (
    name: string, address: string
): Promise<string | null> => {
    const typed = address.trim();
    const url = /^https?:\/\//i.test(typed) ? typed : `https://${typed}`;
    let host: string;
    try {
        host = new URL(url.replace("%s", "q")).hostname.replace(/^www\./, "");
    } catch {
        return "That doesn't look like an address.";
    }
    if (!url.includes("%s")) {
        return "Put %s in the address where your question goes.";
    }

    browser.searchEngineEditStarted(null);
    if (!await browser.validateSearchEngineInput("queryUrl", url, false)) {
        browser.searchEngineEditCancelled();
        return "Wren can't search with that address.";
    }
    // Its nickname is the site's address, or that and a number.
    let keyword = host;
    for (let i = 2; i < 10 && !await browser.validateSearchEngineInput(
            "keyword", keyword, false); ++i) {
        keyword = `${host}-${i}`;
    }
    adding = keyword;
    browser.searchEngineEditCompleted(name.trim() || host, keyword, url, "");
    return null;
}

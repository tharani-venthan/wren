type SearchCategory = "private" | "small" | "mainstream" | "ai" | "custom";

export const searchEngineConfig: Record<string, SearchCategory> = {
    google: "mainstream",
    duckduckgo: "private",
    brave: "private",
    startpage: "private",
    kagi: "private",
    ecosia: "small",
    qwant: "small",
    bing: "mainstream",
    chatgpt: "ai",
    claude: "ai",
    perplexity: "ai",
};

// Wren: the engines go by short nicknames (patches/wren/search-nicknames.patch).
export const nicknames: Record<string, string> = {
    g: "google",
    d: "duckduckgo",
    br: "brave",
    s: "startpage",
    k: "kagi",
    e: "ecosia",
    q: "qwant",
    b: "bing",
    cg: "chatgpt",
    cl: "claude",
    p: "perplexity",
};

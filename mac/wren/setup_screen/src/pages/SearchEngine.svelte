<script lang="ts">
    // Wren: the search engines and AI assistants Wren knows, and the user's own.
    import { s } from "../lib/strings";
    import { addEngine, getKeyword, searchEngines } from "../lib/browser";
    import { currentPage } from "../lib/onboarding-flow";
    import { searchEngineIcons } from "../lib/nonfree-icons";
    import { searchEngineConfig } from "../lib/search-engine-config";

    import PageHeader from "../components/PageHeader.svelte";
    import SearchEngineItem from "../components/SearchEngineItem.svelte";

    const about: Record<string, string> = {
        ...s.searchEngines,
        chatgpt: "Everything you search for goes to OpenAI as a question. You may need to sign in.",
        claude: "Everything you search for goes to Anthropic as a question. You need a Claude account.",
        perplexity: "Answers with links to its sources. Everything you search for goes to Perplexity.",
    };

    const visible = $derived($currentPage === "SearchEngine");
    const category = (key: string) => searchEngineConfig[key] ?? "custom";
    const groups = $derived.by(() => {
        const all = $searchEngines.map(e => ({ ...e, key: getKeyword(e) }));
        return [
            { title: "Search engines", engines: all.filter(
                e => !["ai", "custom"].includes(category(e.key))) },
            { title: "AI assistants", engines: all.filter(
                e => category(e.key) === "ai") },
            { title: "Your own", engines: all.filter(
                e => category(e.key) === "custom") },
        ].filter(group => group.engines.length);
    });
    const chosen = $derived($searchEngines.find(e => e.default));
    const description = $derived(chosen && (about[getKeyword(chosen)]
        ?? `Everything you search for goes to ${chosen.name}.`));

    let open = $state(false);
    let name = $state("");
    let address = $state("");
    let problem = $state<string | null>(null);

    const add = async (event: SubmitEvent) => {
        event.preventDefault();
        problem = await addEngine(name, address);
        if (!problem) {
            open = false;
            name = address = "";
        }
    };
</script>

<div id="search-engines-page" class="onboarding-page" class:visible inert={!visible}>
    <div class="scrollable-page">
        <PageHeader
            title="Where should Wren search?"
            subtitle="Whatever you type in the address bar goes here. Pick a search engine or an AI assistant."
        />

        <div class="page-content">
            {#each groups as group}
                <div role="radiogroup" aria-label={group.title}>
                    <div class="section-title">{group.title}</div>
                    <div class="engines">
                        {#each group.engines as e (e.id)}
                            <SearchEngineItem
                                name={e.name}
                                iconPath={searchEngineIcons[e.key] ?? ""}
                                browserId={e.id}
                                isDefault={e.default}
                            />
                        {/each}
                    </div>
                </div>
            {/each}

            {#if description}<p class="about" aria-live="polite">{description}</p>{/if}

            {#if open}
                <form onsubmit={add}>
                    <input
                        aria-label="Name"
                        placeholder="Name, like My assistant"
                        bind:value={name}
                    />
                    <input
                        aria-label="Address"
                        placeholder="https://example.com/ask?q=%s"
                        spellcheck="false"
                        required
                        bind:value={address}
                    />
                    <p class="about" class:problem role={problem ? "alert" : undefined}>
                        {problem ?? "%s is where your question goes."}
                    </p>
                    <div class="pills">
                        <button class="pill" type="submit">Add and use it</button>
                        <button class="pill" type="button"
                            onclick={() => { open = false; problem = null; }}>Cancel</button>
                    </div>
                </form>
            {:else}
                <div class="pills">
                    <button class="pill" onclick={() => (open = true)}>Add your own…</button>
                </div>
            {/if}
        </div>
    </div>
</div>

<style>
    #search-engines-page .page-content { gap: 16px; }
    .engines {
        display: grid;
        grid-template-columns: repeat(2, minmax(0, 1fr));
        gap: 8px;
    }
    .about {
        margin: 0;
        font-size: 13px;
        line-height: 18px;
        text-align: left;
        color: var(--secondary);
    }
    .about.problem { color: var(--helium-blue); }
    form {
        display: flex;
        flex-direction: column;
        gap: 8px;
    }
    input {
        height: 40px;
        padding: 0 13px;
        border: 0;
        border-radius: 12px;
        font: inherit;
        font-size: 14px;
        color: var(--primary);
        background: var(--fill);
        box-shadow: inset 0 0 0 1px var(--edge);
    }
    input::placeholder { color: var(--tertiary); }
    input:focus {
        outline: none;
        box-shadow: inset 0 0 0 2px var(--helium-blue);
    }
</style>

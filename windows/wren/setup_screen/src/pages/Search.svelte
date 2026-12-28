<script lang="ts">
    // Wren: "Choose your search": what a new tab opens, and where what you
    // type goes: a search engine or an AI assistant.
    import PageHeader from "../components/PageHeader.svelte";
    import SearchEngineItem from "../components/SearchEngineItem.svelte";
    import { s } from "../lib/strings";
    import { addEngine, getKeyword, searchEngines } from "../lib/browser";
    import { searchEngineIcons } from "../lib/nonfree-icons";
    import { pickQuickBar, quickBar } from "../lib/look";
    import { currentPage } from "../lib/onboarding-flow";
    import { platform } from "../lib/platform";
    import { searchEngineConfig } from "../lib/search-engine-config";

    const visible = $derived($currentPage === "Search");

    const about: Record<string, string> = {
        ...s.searchEngines,
        chatgpt: "Everything you search for goes to OpenAI as a question. You may need to sign in.",
        claude: "Everything you search for goes to Anthropic as a question. You need a Claude account.",
        perplexity: "Answers with links to its sources. Everything you search for goes to Perplexity.",
    };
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

    const places = [
        { quick: false, name: "New tab page", desc: "With bookmarks" },
        { quick: true, name: "Quick bar", desc: "Over your page" },
    ];
    const key = platform.is.macos ? "Command-T" : "Ctrl-T";

    let open = $state(false);
    let name = $state("");
    let address = $state("");
    let problem = $state<string | null>(null);

    // The form opens under the list, often below the fold: bring it into view
    // with the cursor in it.
    const reveal = (form: HTMLFormElement) => {
        form.closest(".scrollable-page")
            ?.scrollTo({ top: 1e5, behavior: "smooth" });
        form.querySelector("input")?.focus({ preventScroll: true });
    };

    const add = async (event: SubmitEvent) => {
        event.preventDefault();
        problem = await addEngine(name, address);
        if (!problem) {
            open = false;
            name = address = "";
        }
    };
</script>

<div id="search-page" class="onboarding-page" class:visible inert={!visible}>
    <div class="scrollable-page">
        <PageHeader
            title="Choose your search"
            subtitle="Where you type, and where it takes you."
        />
        <div class="page-content">
            <div>
                <div class="section-title">A new tab opens <small>The + button or {key}</small></div>
                <div class="engines" role="radiogroup" aria-label="A new tab opens">
                    {#each places as item}
                        <button
                            class="choice place"
                            class:selected={$quickBar === item.quick}
                            role="radio"
                            aria-checked={$quickBar === item.quick}
                            onclick={() => pickQuickBar(item.quick)}
                        >
                            <span class="diagram" class:quick={item.quick}
                                aria-hidden="true"><i></i><i></i><i></i></span>
                            <span class="words">
                                <b>{item.name}</b>
                                <span>{item.desc}</span>
                            </span>
                        </button>
                    {/each}
                </div>
            </div>

            {#each groups as group, i}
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
                        {#if i === groups.length - 1 && !open}
                            <button class="choice add" onclick={() => (open = true)}>
                                <span aria-hidden="true">+</span>Add your own
                            </button>
                        {/if}
                    </div>
                </div>
            {/each}

            {#if description}<p class="hint" aria-live="polite">{description}</p>{/if}

            {#if open}
                <form onsubmit={add} use:reveal>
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
                    <p class="hint" class:problem role={problem ? "alert" : undefined}>
                        {problem ?? "%s is where your question goes."}
                    </p>
                    <div class="pills">
                        <button class="pill" type="submit">Add and use it</button>
                        <button class="pill" type="button"
                            onclick={() => { open = false; problem = null; }}>Cancel</button>
                    </div>
                </form>
            {/if}
        </div>
    </div>
</div>

<style>
    .engines {
        display: grid;
        grid-template-columns: repeat(2, minmax(0, 1fr));
        gap: 8px;
    }
    .place {
        gap: 11px;
        padding: 10px 12px;
        justify-content: flex-start;
        text-align: left;
    }
    .words {
        display: flex;
        flex-direction: column;
        gap: 1px;
        min-width: 0;
    }
    .words b { font-size: 14px; font-weight: 550; }
    .words span {
        font-size: 12.5px;
        line-height: 16px;
        color: var(--secondary);
    }
    /* A tiny page: a search box over three bookmarks, or a bar with the page
       still behind it. */
    .diagram {
        position: relative;
        flex: none;
        width: 34px;
        height: 26px;
        border-radius: 5px;
        box-shadow: inset 0 0 0 1.5px var(--tertiary);
    }
    .diagram i {
        position: absolute;
        top: 15px;
        left: 8px;
        width: 4px;
        height: 4px;
        border-radius: 1.5px;
        background: var(--tertiary);
    }
    .diagram i:nth-child(1) {
        top: 7px;
        width: 18px;
        height: 4px;
        border-radius: 2px;
        background: var(--helium-blue);
    }
    .diagram i:nth-child(2) { left: 11px; }
    .diagram i:nth-child(3) { left: 19px; }
    .diagram.quick i:nth-child(1) {
        top: 6px;
        left: 6px;
        width: 22px;
        height: 7px;
        border-radius: 3px;
    }
    .diagram.quick i:nth-child(n + 2) {
        left: 6px;
        width: 22px;
        height: 2px;
        top: 16px;
        opacity: 0.6;
    }
    .diagram.quick i:nth-child(3) { top: 20px; width: 14px; }

    .add {
        min-height: 44px;
        padding: 0 12px;
        gap: 11px;
        justify-content: flex-start;
        font-size: 14px;
        color: var(--secondary);
        background: none;
    }
    .add span {
        width: 24px;
        font-size: 20px;
        font-weight: 350;
        line-height: 24px;
        text-align: center;
    }
    .hint.problem { color: var(--helium-blue); }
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

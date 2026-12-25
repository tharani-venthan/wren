<script lang="ts">
    // Wren: "Which browser are you coming from?" Picking one sets the layout
    // that browser's users know (tabs in the sidebar for Arc and Zen, along
    // the top for the rest) and ticks its profiles on the import page.
    // Nothing is read from other browsers here: the list is fixed, so macOS
    // asks for no permission until the user starts an import.
    import PageHeader from "../components/PageHeader.svelte";
    import { browserIconMap } from "../components/BrowserProfileGroup.svelte";
    import { browserIcons } from "../lib/nonfree-icons";
    import { comingFrom, currentPage, quickSetup } from "../lib/onboarding-flow";
    import { pickLayout } from "../lib/look";
    import { parseLocalizedString } from "../lib/i18n";
    import { s } from "../lib/strings";
    import { Link } from "@imput/helium-prism";

    const termsParts = parseLocalizedString(s.welcome.terms);

    const visible = $derived($currentPage === "ComingFrom");

    // `name` matches the browser names the import page shows.
    type Source = { label: string; name: string; sidebar: boolean };
    const sources: Source[] = [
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
    const FRESH = "";

    const iconFor = (name: string) => {
        const key = browserIconMap[name as keyof typeof browserIconMap];
        return key ? browserIcons[key] : undefined;
    };

    const picked = $derived(
        sources.find(source => source.name === $comingFrom)
    );

    const pick = (source: Source | null) => {
        comingFrom.set(source ? source.name : FRESH);
        if (source) {
            pickLayout(source.sidebar ? 2 : 0);
        }
    };
</script>

<div id="coming-from-page" class="onboarding-page" class:visible inert={!visible}>
    <div class="scrollable-page">
        <PageHeader
            title="Which browser are you coming from?"
            subtitle="Wren sets itself up the way you're used to. Nothing is copied until you say so."
        />

        <div class="page-content">
            <div class="sources">
                {#each sources as source}
                    {@const icon = iconFor(source.name)}
                    <button
                        class="choice source"
                        class:selected={$comingFrom === source.name}
                        aria-pressed={$comingFrom === source.name}
                        onclick={() => pick(source)}
                    >
                        {#if icon}<img src={icon} alt="" />{/if}
                        {source.label}
                    </button>
                {/each}
            </div>
            <button
                class="choice fresh"
                class:selected={$comingFrom === FRESH}
                aria-pressed={$comingFrom === FRESH}
                onclick={() => pick(null)}
            >Starting fresh</button>

            <p class="note" aria-live="polite">
                {#if picked}
                    {picked.sidebar
                        ? "Tabs go in the sidebar"
                        : "Tabs go along the top"}, like {picked.label}. You'll
                    choose what to bring over next.
                {:else if $comingFrom === FRESH}
                    A clean start. You can import from another browser any time
                    in Settings.
                {/if}
            </p>

            <div class="modes" role="radiogroup" aria-label="Setup length">
                <button role="radio" aria-checked={$quickSetup}
                    onclick={() => quickSetup.set(true)}>
                    <b>Quick setup</b><span>A few questions</span>
                </button>
                <button role="radio" aria-checked={!$quickSetup}
                    onclick={() => quickSetup.set(false)}>
                    <b>Custom setup</b><span>Choose everything</span>
                </button>
            </div>

            <p class="terms">
                {#each termsParts as part}
                    {#if part.kind === "linkPrivacy"}
                        <Link href="https://helium.computer/privacy">{part.text}</Link>
                    {:else if part.kind === "linkTerms"}
                        <Link href="https://helium.computer/terms">{part.text}</Link>
                    {:else}
                        {part.text}
                    {/if}
                {/each}
                {#if $quickSetup}
                    Quick setup turns on Wren services.
                {/if}
            </p>
        </div>
    </div>
</div>

<style>
    .sources {
        display: grid;
        grid-template-columns: repeat(5, 1fr);
        gap: 8px;
    }

    .source {
        flex-direction: column;
        justify-content: center;
        gap: 7px;
        height: 78px;
        padding: 0;
        font-size: 12.5px;
    }

    .source img {
        width: 32px;
        height: 32px;
    }

    .fresh {
        justify-content: center;
        height: 40px;
        margin-top: -12px;
        font-size: 14px;
    }

    .note {
        min-height: 38px;
        margin-top: -10px;
        font-size: 13px;
        line-height: 19px;
    }

    .modes {
        display: grid;
        grid-template-columns: 1fr 1fr;
        gap: 4px;
        padding: 4px;
        border-radius: 14px;
        background: var(--fill);
    }
    .modes button {
        flex-direction: column;
        align-items: flex-start;
        gap: 1px;
        min-height: 0;
        padding: 9px 12px;
        border-radius: 10px;
        background: transparent;
        text-align: left;
    }
    .modes button[aria-checked="true"] {
        background: var(--raised);
        box-shadow: 0 1px 3px rgba(60, 28, 8, 0.16);
    }
    .modes b { font-size: 14px; font-weight: 550; }
    .modes span { font-size: 12px; color: var(--secondary); }

    /* Continuing is agreeing, so this stays in view in a short window. */
    .terms {
        position: sticky;
        bottom: 26px;
        padding-top: 6px;
        background: var(--column-bg);
        box-shadow: 0 -10px 10px var(--column-bg);
    }

    .terms,
    .terms :global(a) {
        font-size: 12px;
        line-height: 17px;
        color: var(--tertiary);
    }
</style>

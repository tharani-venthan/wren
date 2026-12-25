<script lang="ts">
    // Wren: "Light or dark?" and whether sites may tint the tab bar.
    import PageHeader from "../components/PageHeader.svelte";
    import { currentPage } from "../lib/onboarding-flow";
    import {
        appearance, pickAppearance, pickSiteTint, siteTint,
    } from "../lib/look";

    const visible = $derived($currentPage === "Look");
    const modes = [
        { value: "system", name: "Auto" },
        { value: "light", name: "Light" },
        { value: "dark", name: "Dark" },
    ] as const;
    const tints = [
        { value: true, name: "Take on the site's colour",
          desc: "The bar picks up each site's colour as you browse." },
        { value: false, name: "Keep my theme colour",
          desc: "The bar stays the colour you picked." },
    ];
</script>

<div id="look-page" class="onboarding-page" class:visible inert={!visible}>
    <div class="scrollable-page">
        <PageHeader
            title="Light or dark?"
            subtitle="Auto follows your computer: light by day, dark by night."
        />
        <div class="page-content">
            <div class="modes" role="radiogroup" aria-label="Appearance">
                {#each modes as mode}
                    <button
                        class="choice mode"
                        class:selected={$appearance === mode.value}
                        role="radio"
                        aria-checked={$appearance === mode.value}
                        onclick={() => pickAppearance(mode.value)}
                    >
                        <span class="sample {mode.value}"></span>
                        {mode.name}
                    </button>
                {/each}
            </div>
            <div>
                <div class="section-title">Let sites tint the tab bar?</div>
                <div class="options" role="radiogroup" aria-label="Site tint">
                    {#each tints as item}
                        <button
                            class="choice option"
                            class:selected={$siteTint === item.value}
                            role="radio"
                            aria-checked={$siteTint === item.value}
                            onclick={() => pickSiteTint(item.value)}
                        >
                            <span class="ring"></span>
                            <span class="words">
                                <b>{item.name}</b>
                                <span>{item.desc}</span>
                            </span>
                        </button>
                    {/each}
                </div>
            </div>
        </div>
    </div>
</div>

<style>
    .modes {
        display: grid;
        grid-template-columns: repeat(3, 1fr);
        gap: 8px;
    }
    .mode {
        flex-direction: column;
        gap: 8px;
        padding: 8px 8px 10px;
        font-size: 14px;
    }
    .sample {
        width: 100%;
        height: 56px;
        border-radius: 8px;
        box-shadow: inset 0 0 0 1px rgba(60, 30, 10, 0.14);
    }
    .sample.light { background: #faf5ef; }
    .sample.dark { background: #221c18; }
    .sample.system {
        background: linear-gradient(115deg, #faf5ef 50%, #221c18 50%);
    }
</style>

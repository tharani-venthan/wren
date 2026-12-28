<script lang="ts">
    // Wren: "Make it yours": where the tabs go, one theme, and light or
    // dark. The window beside it changes with every click.
    import PageHeader from "../components/PageHeader.svelte";
    import ThemePicker from "../components/ThemePicker.svelte";
    import { platform } from "../lib/platform";
    import { currentPage } from "../lib/onboarding-flow";
    import {
        appearance, applyThemeOnce, layout, pickAppearance, pickLayout,
    } from "../lib/look";

    const visible = $derived($currentPage === "Yours");
    // The picker's theme becomes the browser's as soon as the picker is seen.
    $effect(() => {
        if (visible) {
            applyThemeOnce();
        }
    });

    const layouts = [
        { value: 2, name: "In the sidebar", desc: "Roomier pages" },
        { value: 0, name: "Along the top", desc: "The classic row" },
    ];
    const modes = [
        { value: "system", name: "Auto" },
        { value: "light", name: "Light" },
        { value: "dark", name: "Dark" },
    ] as const;
    const keys = platform.is.macos ? "Shift-Command-S" : "Ctrl-Shift-S";
</script>

<div id="yours-page" class="onboarding-page" class:visible inert={!visible}>
    <div class="scrollable-page">
        <PageHeader
            title="Make it yours"
            subtitle="Watch the window change as you choose. You can change all of this later in Settings."
        />
        <div class="page-content">
            <div>
                <div class="section-title">Tabs <small>{keys} switches any time</small></div>
                <div class="pair" role="radiogroup" aria-label="Tabs">
                    {#each layouts as item}
                        <button
                            class="choice place"
                            class:selected={$layout === item.value}
                            role="radio"
                            aria-checked={$layout === item.value}
                            onclick={() => pickLayout(item.value)}
                        >
                            <span class="diagram" class:top={item.value === 0}
                                aria-hidden="true"><i></i><i></i></span>
                            <span class="words">
                                <b>{item.name}</b>
                                <span>{item.desc}</span>
                            </span>
                        </button>
                    {/each}
                </div>
            </div>

            <div>
                <div class="section-title">Theme</div>
                <ThemePicker />
            </div>

            <div>
                <div class="section-title">Light or dark <small>Auto follows your computer</small></div>
                <div class="modes" role="radiogroup" aria-label="Light or dark">
                    {#each modes as item}
                        <button
                            class="choice mode"
                            class:selected={$appearance === item.value}
                            role="radio"
                            aria-checked={$appearance === item.value}
                            onclick={() => pickAppearance(item.value)}
                        >
                            <span class="sample {item.value}" aria-hidden="true"></span>
                            {item.name}
                        </button>
                    {/each}
                </div>
            </div>
        </div>
    </div>
</div>

<style>
    .pair {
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

    /* A tiny window with the tabs drawn where they'll go. */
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
        border-radius: 1.5px;
        background: var(--tertiary);
    }
    .diagram i:first-child { left: 5px; top: 5px; width: 7px; height: 16px; }
    .diagram i:last-child {
        left: 15px; top: 5px; width: 14px; height: 16px;
        opacity: 0.35;
    }
    .diagram.top i:first-child { width: 24px; height: 4px; }
    .diagram.top i:last-child { left: 5px; top: 12px; width: 24px; height: 9px; }
    .selected .diagram { box-shadow: inset 0 0 0 1.5px var(--helium-blue); }
    .selected .diagram i { background: var(--helium-blue); }

    .modes {
        display: grid;
        grid-template-columns: repeat(3, minmax(0, 1fr));
        gap: 8px;
    }
    .mode {
        gap: 9px;
        padding: 8px 10px;
        justify-content: flex-start;
        font-size: 14px;
    }
    /* Each sample keeps its own colours and a clear edge, so Dark shows on
       a dark page and Light on a light one. */
    .sample {
        flex: none;
        width: 34px;
        height: 24px;
        border-radius: 6px;
        box-shadow:
            inset 0 0 0 1px var(--sample-edge),
            0 0 0 1px var(--sample-edge);
    }
    .sample.light {
        background: linear-gradient(#e9dfd2 0 8px, #fdf8f2 8px);
    }
    .sample.dark {
        background: linear-gradient(#5a493b 0 8px, #33281f 8px);
    }
    .sample.system {
        background:
            linear-gradient(90deg, #e9dfd2 50%, #5a493b 50%) top / 100% 8px no-repeat,
            linear-gradient(90deg, #fdf8f2 50%, #33281f 50%);
    }
</style>

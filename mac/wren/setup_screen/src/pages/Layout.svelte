<script lang="ts">
    // Wren: "Where do your tabs go?" The preview window rearranges itself.
    import PageHeader from "../components/PageHeader.svelte";
    import { platform } from "../lib/platform";
    import { currentPage } from "../lib/onboarding-flow";
    import { corners, layout, pickCorners, pickLayout } from "../lib/look";

    const visible = $derived($currentPage === "Layout");
    const layouts = [
        { value: 2, name: "In the sidebar",
          desc: "Tabs and the address bar down the side. The page gets the full height." },
        { value: 0, name: "Along the top",
          desc: "Tabs in a row with the address bar under them." },
    ];
</script>

<div id="layout-page" class="onboarding-page" class:visible inert={!visible}>
    <div class="scrollable-page">
        <PageHeader
            title="Where do your tabs go?"
            subtitle={`Switch any time with ${platform.is.macos ? "Shift-Command-S" : "Ctrl-Shift-S"}.`}
        />
        <div class="page-content">
            <div class="options" role="radiogroup" aria-label="Tabs">
                {#each layouts as item}
                    <button
                        class="choice option"
                        class:selected={$layout === item.value}
                        role="radio"
                        aria-checked={$layout === item.value}
                        onclick={() => pickLayout(item.value)}
                    >
                        <span class="ring"></span>
                        <span class="words">
                            <b>{item.name}</b>
                            <span>{item.desc}</span>
                        </span>
                    </button>
                {/each}
            </div>
            <div>
                <div class="section-title">Corners</div>
                <div class="pills">
                    <button class="pill" class:selected={$corners}
                        aria-pressed={$corners}
                        onclick={() => pickCorners(true)}>Rounded</button>
                    <button class="pill" class:selected={!$corners}
                        aria-pressed={!$corners}
                        onclick={() => pickCorners(false)}>Sharp</button>
                </div>
            </div>
        </div>
    </div>
</div>

<script lang="ts">
    // Wren: "Pick your apps." Each one becomes a pinned tile.
    import PageHeader from "../components/PageHeader.svelte";
    import { apps, pickedApps } from "../lib/apps";
    import { isDark } from "../lib/look";
    import { siteIcons } from "../lib/nonfree-icons";
    import { currentPage } from "../lib/onboarding-flow";

    const visible = $derived($currentPage === "Apps");
    const icon = (id: string) =>
        ($isDark && siteIcons[`${id}-dark`]) || siteIcons[id];

    const toggle = (id: string) => {
        if (!$pickedApps.delete(id)) {
            $pickedApps.add(id);
        }
    };
</script>

<div id="apps-page" class="onboarding-page" class:visible inert={!visible}>
    <div class="scrollable-page">
        <PageHeader
            title="What do you use every day?"
            subtitle="Wren pins them as tiles, always one click away. You can pin any other tab later by right-clicking it."
        />
        <div class="page-content">
            <div class="apps">
                {#each apps as app}
                    <button
                        class="choice app"
                        class:selected={$pickedApps.has(app.id)}
                        aria-pressed={$pickedApps.has(app.id)}
                        onclick={() => toggle(app.id)}
                    >
                        <img src={icon(app.id)} alt="" />
                        <span>{app.name}</span>
                    </button>
                {/each}
            </div>
        </div>
    </div>
</div>

<style>
    .apps {
        display: grid;
        grid-template-columns: repeat(3, minmax(0, 1fr));
        gap: 8px;
    }
    .app {
        height: 78px;
        padding: 0;
        flex-direction: column;
        justify-content: center;
        gap: 8px;
        font-size: 13px;
    }
    .app img {
        width: 24px;
        height: 24px;
        border-radius: 6px;
    }
</style>

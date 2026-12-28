<script lang="ts">
    // Wren: "Bring your favourites": the sites to pin at the top of the tabs.
    import PageHeader from "../components/PageHeader.svelte";
    import { apps, pickedApps } from "../lib/apps";
    import { isDark } from "../lib/look";
    import { siteIcons } from "../lib/nonfree-icons";
    import { currentPage } from "../lib/onboarding-flow";

    const visible = $derived($currentPage === "Sites");
    const icon = (id: string) =>
        ($isDark && siteIcons[`${id}-dark`]) || siteIcons[id];

    const toggle = (id: string) => {
        if (!$pickedApps.delete(id)) {
            $pickedApps.add(id);
        }
    };
</script>

<div id="sites-page" class="onboarding-page" class:visible inert={!visible}>
    <div class="scrollable-page">
        <PageHeader
            title="Bring your favourites"
            subtitle="Pick the sites you open every day. They stay pinned, one click away."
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
            <p class="hint" aria-live="polite">{$pickedApps.size
                ? `${$pickedApps.size} pinned`
                : "Pick any, or none. You can pin more later."}</p>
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
        height: 84px;
        padding: 0;
        flex-direction: column;
        justify-content: center;
        gap: 8px;
        font-size: 13px;
    }
    .app img {
        width: 28px;
        height: 28px;
        border-radius: 7px;
    }
</style>

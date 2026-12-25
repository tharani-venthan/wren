<script lang="ts">
    import { get } from "svelte/store";
    import { fade } from "svelte/transition";
    import { getBoolean, s } from "../lib/strings";
    import {
        comingFrom,
        currentPage,
        previouslyImportedProfiles,
        selectedProfiles,
    } from "../lib/onboarding-flow";
    import type { BrowserProfile } from "../lib/cr";
    import { importableProfiles, importDiscovery } from "../lib/browser";

    import PageHeader from "../components/PageHeader.svelte";
    import ImportNotice from "../components/ImportNotice.svelte";
    import ImportPrompt from "../components/ImportPrompt.svelte";
    import MacImportNotice from "../components/MacImportNotice.svelte";
    import BrowserProfileGroup from "../components/BrowserProfileGroup.svelte";

    import IconTransferIn from "../icons/tabler/IconTransferIn.svelte";

    const PROMPT_FADE_DURATION = 80;

    // The browser only sets this where users can grant access to protected
    // browsers (macOS 27+).
    const showMacNotice = getBoolean("showMacImportPermissionNotice");

    const visible = $derived($currentPage === "DataImport");
    const discovered = $derived($importDiscovery.status === "loaded");
    const animateDiscovery = get(importDiscovery).status !== "loaded";

    // Wren: tick the profiles of the browser picked on the "coming from"
    // page, once, when the profiles first load. The user can untick them.
    let preselected = false;
    $effect(() => {
        if (preselected || !discovered || !$comingFrom) {
            return;
        }
        preselected = true;
        for (const profile of $importableProfiles) {
            if (profile.name === $comingFrom &&
                !$previouslyImportedProfiles.has(profile.id)) {
                $selectedProfiles.add(profile.id);
            }
        }
    });

    const sorted = $derived.by(() => {
        const grouped = $importableProfiles.reduce(
            (acc, profile) => {
                (acc[profile.name] ??= []).push(profile);
                return acc;
            },
            {} as Record<string, BrowserProfile[]>
        );

        return Object.entries(grouped)
            // Wren: the browser picked at the start comes first.
            .sort(([a], [b]) =>
                Number(b === $comingFrom) - Number(a === $comingFrom)
                || a.localeCompare(b));
    });
</script>

<div id="data-import-page" class="onboarding-page" class:visible inert={!visible}>
    <div
        id="data-import-container"
        class="scrollable-page"
        style:--prompt-fade-duration={`${PROMPT_FADE_DURATION}ms`}
    >
        <PageHeader
            title={s.dataImport.title}
            subtitle={s.dataImport.subtitle}
            Icon={IconTransferIn}
        />
        <div class="import-content">
            {#if !discovered}
                <div
                    class="page-content prompt-content"
                    out:fade={{ duration: PROMPT_FADE_DURATION }}
                >
                    <ImportPrompt />
                </div>
            {:else}
                <div class={["page-content", { animate: animateDiscovery }]}>
                    {#if $importableProfiles.length === 0}
                        <ImportNotice role="status">
                            <p>{s.dataImport.noBrowsers}</p>
                        </ImportNotice>
                    {/if}
                    {#each sorted as [browser, profiles] (browser)}
                        <BrowserProfileGroup {browser} {profiles} />
                    {/each}
                    {#if showMacNotice}
                        <MacImportNotice />
                    {/if}
                </div>
            {/if}
        </div>
    </div>
</div>

<style>
    #data-import-container {
        --resize-duration: 450ms;
        --resize-easing: cubic-bezier(0.22, 1, 0.36, 1);
    }

    .import-content {
        display: grid;
    }

    .page-content {
        grid-area: 1 / 1;
    }

    .prompt-content {
        align-self: start;
    }

    .animate {
        animation: page-in 0.3s 0.05s backwards;
    }
</style>

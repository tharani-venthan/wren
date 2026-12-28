<script lang="ts">
    // Wren: "Bring your things." Picking a browser and bringing its things
    // over happen on the same screen. Nothing is read from another browser
    // until the button is pressed: the list here is fixed, so macOS asks for
    // nothing before that.
    import { Checkbox, Spinner } from "@imput/helium-prism";
    import { getBoolean } from "../lib/strings";
    import PageHeader from "../components/PageHeader.svelte";
    import MacImportNotice from "../components/MacImportNotice.svelte";
    import { browserIconMap } from "../components/BrowserProfileGroup.svelte";
    import { browserIcons } from "../lib/nonfree-icons";
    import {
        comingFrom, currentPage, moreOpen, selectedProfiles,
    } from "../lib/onboarding-flow";
    import {
        failed, FRESH, kinds, phase, picked, pickSource, profilesOfPicked,
        sources, toggleKind, type Kind,
    } from "../lib/bring";
    import { importDiscovery, preferences } from "../lib/browser";

    const visible = $derived($currentPage === "Bring");
    const showMacNotice = getBoolean("showMacImportPermissionNotice");

    const iconFor = (name: string) => {
        const key = browserIconMap[name as keyof typeof browserIconMap];
        return key ? browserIcons[key] : undefined;
    };

    const kindList: { id: Kind; name: string }[] = [
        { id: "bookmarks", name: "Bookmarks" },
        { id: "history", name: "History" },
        { id: "extensions", name: "Extensions" },
    ];
    const busy = $derived($phase === "looking" || $phase === "bringing");
    // Once the browser has been looked at, kinds it can't give are greyed.
    const can = (kind: Kind) =>
        $importDiscovery.status !== "loaded" || $profilesOfPicked.length === 0
        || $profilesOfPicked.some(profile =>
            kind === "bookmarks" ? profile.favorites : profile[kind]);
    const servicesOn = $derived($preferences["services.enabled"] !== false);

    const toggleProfile = (id: number) => {
        if (!$selectedProfiles.delete(id)) {
            $selectedProfiles.add(id);
        }
    };
    const has = (profile: { favorites: boolean; history: boolean;
                            extensions: boolean }) =>
        [profile.favorites && "bookmarks", profile.history && "history",
         profile.extensions && "extensions"].filter(Boolean).join(", ");
</script>

<div id="bring-page" class="onboarding-page" class:visible inert={!visible}>
    <div class="scrollable-page">
        <PageHeader
            title="Bring your things"
            subtitle="Which browser do you use now? Wren can bring over your bookmarks, history and extensions."
        />

        <div class="page-content">
            <div>
                <div class="sources">
                    {#each sources as source}
                        {@const icon = iconFor(source.name)}
                        <button
                            class="choice source"
                            class:selected={$comingFrom === source.name}
                            aria-pressed={$comingFrom === source.name}
                            disabled={busy}
                            onclick={() => pickSource(source)}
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
                    disabled={busy}
                    onclick={() => pickSource(null)}
                >I'm starting fresh</button>
            </div>

            <div class="bring" aria-live="polite">
                {#if $picked}
                    <div class="panel">
                        <div class="section-title">From {$picked.label}, bring</div>
                        <div class="pills">
                            {#each kindList as kind}
                                <button
                                    class="pill kind"
                                    class:selected={$kinds[kind.id] && can(kind.id)}
                                    role="checkbox"
                                    aria-checked={$kinds[kind.id] && can(kind.id)}
                                    disabled={busy || $phase === "done" || !can(kind.id)}
                                    title={can(kind.id) ? undefined
                                        : `${$picked.label} doesn't share this`}
                                    onclick={() => toggleKind(kind.id)}
                                >
                                    <span class="tick" aria-hidden="true"></span>
                                    {kind.name}
                                </button>
                            {/each}
                        </div>

                        {#if $phase === "choose" && $profilesOfPicked.length > 1}
                            <div class="profiles">
                                <div class="section-title">
                                    {$picked.label} has {$profilesOfPicked.length} profiles. Which ones?
                                </div>
                                {#each $profilesOfPicked as profile (profile.id)}
                                    <Checkbox
                                        class={["profile-option",
                                            { selected: $selectedProfiles.has(profile.id) }]}
                                        checked={$selectedProfiles.has(profile.id)}
                                        onchange={() => toggleProfile(profile.id)}
                                    >
                                        <div class="profile">
                                            <b>{profile.profileName || $picked.label}</b>
                                            <span>{has(profile)}</span>
                                        </div>
                                    </Checkbox>
                                {/each}
                            </div>
                        {/if}

                        <p class="hint status" class:good={$phase === "done"}
                            class:bad={$failed || $phase === "missing"}>
                            {#if $phase === "looking"}
                                <Spinner size={14} /> Looking for {$picked.label}…
                            {:else if $phase === "bringing"}
                                <Spinner size={14} /> Bringing your things over from {$picked.label}…
                            {:else if $phase === "done"}
                                <span class="mark" aria-hidden="true">✓</span>
                                Done. Your things from {$picked.label} are in Wren.
                            {:else if $phase === "missing"}
                                Wren couldn't find {$picked.label} on this computer. You can carry on, and bring things over later in Settings.
                            {:else if $failed}
                                That didn't work. Close {$picked.label} and try again, or carry on without it.
                            {:else}
                                Nothing is copied until you press “Bring them over”.
                                Tabs will go {$picked.sidebar ? "in the sidebar" : "along the top"}, like {$picked.label}; you can change that next.
                            {/if}
                        </p>
                        {#if showMacNotice && ($failed || $phase === "missing")}
                            <MacImportNotice />
                        {/if}
                    </div>
                {:else if $comingFrom === FRESH}
                    <p class="hint">
                        A clean start. You can bring things over from another browser any time in Settings.
                    </p>
                {/if}
            </div>

            <p class="hint services">
                {#if servicesOn}
                    Wren services are on, so extensions, ad-block lists and updates work.
                {:else}
                    Wren services are off.
                {/if}
                <button class="transparent quiet inline"
                    onclick={() => moreOpen.set("connections")}
                >Choose what Wren connects to</button>
            </p>
        </div>
    </div>
</div>

<style>
    .sources {
        display: grid;
        grid-template-columns: repeat(5, minmax(0, 1fr));
        gap: 8px;
    }
    .source {
        height: 76px;
        padding: 0;
        flex-direction: column;
        justify-content: center;
        gap: 7px;
        font-size: 13px;
    }
    .source img {
        width: 26px;
        height: 26px;
    }
    .fresh {
        width: 100%;
        height: 40px;
        margin-top: 8px;
        justify-content: center;
        font-size: 14px;
    }

    /* Room is kept for the panel's first lines, so the note under it
       doesn't jump when a browser is picked. */
    .bring { min-height: 96px; }

    .panel {
        display: flex;
        flex-direction: column;
        gap: 12px;
        animation: rise 0.25s ease-out;
    }
    .panel .section-title { margin-bottom: -3px; }
    @keyframes rise {
        from { opacity: 0; transform: translateY(6px); }
    }

    .kind { gap: 7px; padding-left: 10px; }
    .tick {
        width: 14px;
        height: 14px;
        border-radius: 50%;
        box-shadow: inset 0 0 0 1.5px var(--tertiary);
        transition: box-shadow 0.16s ease-out, background-color 0.16s ease-out;
    }
    .kind.selected .tick {
        box-shadow: none;
        background: var(--helium-blue) url("data:image/svg+xml,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 14 14'><path d='M3.6 7.3l2.3 2.3 4.5-4.9' fill='none' stroke='white' stroke-width='1.7' stroke-linecap='round' stroke-linejoin='round'/></svg>") center / contain;
    }
    .kind:disabled { opacity: 0.7; }

    .profiles {
        display: flex;
        flex-direction: column;
        gap: 6px;
    }
    .profiles .section-title { margin-bottom: 3px; }
    .profiles :global(label.checkbox.profile-option) {
        width: 100%;
        gap: 12px;
        padding: 9px 14px;
        border-radius: 12px;
        background-color: var(--fill);
        box-shadow: inset 0 0 0 1px var(--edge);
    }
    .profile {
        display: flex;
        flex-direction: column;
        text-align: left;
    }
    .profile b { font-size: 14px; font-weight: 550; color: var(--primary); }
    .profile span { font-size: 12.5px; color: var(--secondary); }

    .status {
        display: flex;
        flex-wrap: wrap;
        align-items: center;
        column-gap: 6px;
    }
    .status.good { color: var(--primary); }
    .status.bad { color: var(--helium-blue); }
    .mark {
        display: inline-flex;
        align-items: center;
        justify-content: center;
        width: 16px;
        height: 16px;
        border-radius: 50%;
        font-size: 11px;
        color: #fff;
        background: #3e9b62;
    }

    .services {
        padding-top: 14px;
        box-shadow: inset 0 1px 0 var(--edge);
    }
    .inline {
        min-height: 0;
        padding: 0;
        font-size: inherit;
    }

    @media (prefers-reduced-motion: reduce) {
        .panel { animation: none; }
    }
</style>

<script lang="ts">
    import { IconArrowLeft, Spinner } from "@imput/helium-prism";
    import { s } from "../lib/strings";
    import { SvelteSet } from "svelte/reactivity";
    import { pickedApps, pinPickedApps } from "../lib/apps";
    import {
        acceptLatestSchema,
        askToBeDefault,
        importableProfiles,
        importDiscovery,
        importProfile,
        openNewTab,
        setPref,
    } from "../lib/browser";
    import {
        nextPage,
        previousPage,
        currentPage,
        comingFrom,
        progress,
        quickSetup,
        userChoseHeliumAsDefault,
        selectedProfiles,
        previouslyImportedProfiles,
    } from "../lib/onboarding-flow";

    let working = $state(false);

    // "Next" is disabled while profiles are importing or refreshing. Importing
    // may show a browser-level error, such as a request to close the other
    // browser. Refreshing may (re)move the previously targeted profiles. The
    // user has to be aware of both.
    const nextDisabled = $derived(
        working || ($currentPage === "DataImport" && $importDiscovery.refreshing)
    );

    const doNext = async () => {
        switch ($currentPage) {
        case "ComingFrom":
            // Quick setup skips the services page, so continuing past the
            // notice under the question is the consent, as "Use defaults"
            // was in Helium.
            if ($quickSetup) {
                acceptLatestSchema();
                await setPref("services.user_consented", true);
                await setPref("completed_onboarding", true);
            }
            break;

        case "HeliumServices":
            // if the user pressed "next" on the HeliumServices page,
            // then we mark consent (having seen the page) as true
            await setPref("services.user_consented", true);
            acceptLatestSchema();
            break;

        case "DefaultBrowser":
            if ($userChoseHeliumAsDefault) {
                askToBeDefault();
            }
            break;

        case "DataImport":
            // FIXME: handle errors
            await Promise.allSettled(
                $importableProfiles
                    .filter(profile => $selectedProfiles.has(profile.id))
                    .map(profile => importProfile(profile.index, {
                        bookmarks: true,
                        history: true,
                        extensions: true
                    }))
            );

            $previouslyImportedProfiles = new SvelteSet([
                ...$previouslyImportedProfiles,
                ...$selectedProfiles,
            ]);
            $selectedProfiles.clear();
            break;
        }
    };

    const next = () => {
        working = true;
        doNext()
            .catch(() => {})
            .finally(() => {
                working = false;
                nextPage();
            });
    }

    const isFinish = $derived($currentPage === "Finish");
    const label = $derived.by(() => {
        switch ($currentPage) {
            case "ComingFrom": return $comingFrom === null ? "Skip" : "Continue";
            case "Apps": return $pickedApps.size ? "Continue" : "Skip";
            case "DataImport":
                return $selectedProfiles.size ? "Bring it over" : "Continue";
            case "Finish": return "Start browsing";
            default: return "Continue";
        }
    });

    const finish = async () => {
        await setPref("completed_onboarding", true);
        pinPickedApps();
        openNewTab();
    };
</script>

<div class="bar">
    <div class="progress" aria-hidden="true">
        <span style:transform={`scaleX(${$progress})`}></span>
    </div>
    <div class="buttons">
        <button
            class="circle back"
            aria-label={s.button.back}
            title={s.button.back}
            disabled={working || $currentPage === "ComingFrom"}
            onclick={previousPage}
        ><IconArrowLeft /></button>
        <button
            class="primary go"
            disabled={nextDisabled}
            onclick={isFinish ? finish : next}
        >
            {#if working}<Spinner size={18} />{/if}
            {label}
        </button>
    </div>
</div>

<style>
    .bar {
        flex: none;
        height: 84px;
        padding: 0 32px;
        display: flex;
        flex-direction: column;
        justify-content: center;
        gap: 14px;
    }

    .progress {
        height: 2px;
        border-radius: 1px;
        overflow: hidden;
        background: var(--edge);
    }
    .progress span {
        display: block;
        height: 100%;
        background: var(--helium-blue);
        transform-origin: left;
        transition: transform 0.4s cubic-bezier(0.22, 1, 0.36, 1);
    }

    .buttons {
        display: flex;
        gap: 8px;
    }

    .buttons button {
        height: 40px;
        border-radius: 20px;
    }

    .back {
        width: 40px;
        transition: opacity 0.2s, background-color 0.2s;
    }
    /* The slot stays, so Continue never moves under the pointer. */
    .back:disabled { opacity: 0.35; }

    .go {
        min-width: 116px;
        padding-inline: 22px;
        justify-content: center;
        font-weight: 550;
    }
</style>

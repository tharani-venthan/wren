<script lang="ts">
    // Wren: the bar under every step. The big button always says what
    // happens next; skipping is the quiet link beside it.
    import { IconArrowLeft, Spinner } from "@imput/helium-prism";
    import { s } from "../lib/strings";
    import { pickedApps, pinPickedApps } from "../lib/apps";
    import {
        acceptLatestSchema, askToBeDefault, canBeDefaultBrowser,
        isDefaultBrowser, openNewTab, preferences, setPref,
    } from "../lib/browser";
    import { bring, failed, nothingToBring, phase, picked } from "../lib/bring";
    import {
        currentPage, launching, nextPage, previousPage,
        userChoseHeliumAsDefault, wantsDevices,
    } from "../lib/onboarding-flow";

    const GROW = 1100;
    const DONE_PAUSE = 800;

    let working = $state(false);

    // Something is picked and not yet brought over.
    const toBring = $derived($currentPage === "Bring" && !!$picked
        && $phase !== "done" && $phase !== "missing");

    const label = $derived.by(() => {
        switch ($currentPage) {
            case "Bring":
                return !toBring ? "Continue"
                    : $failed ? "Try again" : "Bring them over";
            case "Ready": return "Start browsing";
            default: return "Continue";
        }
    });
    const quiet = $derived(toBring ? "Not now" : null);
    const disabled = $derived(working || $launching
        || (toBring && $nothingToBring));

    // Continuing past the first question is the consent to Wren services,
    // which that step says in words; "More options" has the switches.
    const consent = async () => {
        if (($preferences as Record<string, unknown>)["services.user_consented"]) {
            return;
        }
        acceptLatestSchema();
        await setPref("services.user_consented", true);
        await setPref("completed_onboarding", true);
    };

    const pause = (ms: number) => new Promise(r => window.setTimeout(r, ms));

    const finish = async () => {
        if (canBeDefaultBrowser && !$isDefaultBrowser
            && $userChoseHeliumAsDefault) {
            askToBeDefault();
        }
        launching.set(true);
        const reduced = window.matchMedia(
            "(prefers-reduced-motion: reduce)").matches;
        await pause(reduced ? 200 : GROW);
        await setPref("completed_onboarding", true);
        pinPickedApps();
        // Outside Wren there is no new tab to open; App.svelte says so.
        if (!import.meta.env.DEV) {
            if ($wantsDevices) {
                chrome.send("openDevices");
            }
            openNewTab();
        }
    };

    const go = async () => {
        if (working) {
            return;
        }
        working = true;
        try {
            if ($currentPage === "Ready") {
                await finish();
                return;
            }
            if (toBring) {
                if (!await bring()) {
                    return;
                }
                // A moment to see that it worked.
                await pause(DONE_PAUSE);
            }
            if ($currentPage === "Bring") {
                await consent();
            }
            nextPage();
        } finally {
            working = false;
        }
    };

    const skip = async () => {
        await consent();
        nextPage();
    };
</script>

<div class="bar">
    <button
        class="circle back"
        aria-label={s.button.back}
        title={s.button.back}
        disabled={working || $launching}
        onclick={previousPage}
    ><IconArrowLeft /></button>
    <button class="primary go" {disabled} onclick={go}>
        {#if working && !$launching}<Spinner size={18} />{/if}
        {label}
    </button>
    <span class="gap"></span>
    {#if quiet}
        <button class="transparent quiet" disabled={working} onclick={skip}>{quiet}</button>
    {/if}
</div>

<style>
    .bar {
        flex: none;
        height: 84px;
        padding: 0 26px 0 32px;
        display: flex;
        align-items: center;
        gap: 8px;
        box-shadow: inset 0 1px 0 var(--edge);
    }

    .bar :is(.back, .go) {
        height: 40px;
        border-radius: 20px;
    }

    .back {
        width: 40px;
        transition: opacity 0.2s, background-color 0.2s;
    }
    .back:disabled { opacity: 0.35; }

    .go {
        min-width: 124px;
        padding-inline: 22px;
        justify-content: center;
        font-weight: 550;
        transition: opacity 0.2s, background-color 0.2s;
    }

    .gap { flex: 1; }
</style>

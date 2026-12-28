<script lang="ts">
    // Wren: setup in six steps. A launch scene draws in to become a pane
    // with a live preview window; the questions sit in a column beside it,
    // one step at a time, and the preview grows into the real window at
    // the end.
    import { onMount } from "svelte";
    import { SvelteSet } from "svelte/reactivity";
    import * as pages from "./pages";
    import * as Browser from "./lib/browser";
    import {
        currentPage, flow, launching, moreOpen, nextPage, type Page,
    } from "./lib/onboarding-flow";
    import { applyDeepLink, applyDeepLinkStep, settledIntro } from "./lib/deeplink";

    import Intro from "./components/Intro.svelte";
    import MoreOptions from "./components/MoreOptions.svelte";
    import PageNavigation from "./components/PageNavigation.svelte";
    import Scene from "./components/Scene.svelte";
    import Stage from "./components/Stage.svelte";
    import TopBar from "./components/TopBar.svelte";

    const OUT_ANIMATION_DURATION = 180;
    const INTRO_OUT_DURATION = 700;

    Browser.setup();
    applyDeepLinkStep();

    const mountedPages = new SvelteSet<Page>([$currentPage]);
    let previousPage = $currentPage;
    const inIntro = $derived($currentPage === "Welcome");
    let introMounted = $state($currentPage === "Welcome");
    // The launch plays once; coming back to it shows its last frame.
    let introSeen = $state(settledIntro || $currentPage !== "Welcome");
    // The first step waits for the scene to draw in, only right after the launch.
    let afterIntro = $state(false);

    onMount(() => {
        // After the browser has answered with its settings.
        const timer = window.setTimeout(applyDeepLink, 0);
        return () => window.clearTimeout(timer);
    });

    const start = () => {
        if (inIntro) {
            nextPage();
        }
    };

    // Only when trying setup outside Wren: say that this is where it ends,
    // since no real window takes over.
    let ended = $state(false);
    $effect(() => {
        if (import.meta.env.DEV && $launching) {
            const timer = window.setTimeout(() => (ended = true), 1500);
            return () => window.clearTimeout(timer);
        }
    });

    $effect(() => {
        const page = $currentPage;
        if (page === previousPage) {
            return;
        }

        const leavingPage = previousPage;
        mountedPages.add(page);
        previousPage = page;

        if (leavingPage === "Welcome") {
            introSeen = true;
            afterIntro = true;
            window.setTimeout(() => {
                if ($currentPage !== "Welcome") {
                    introMounted = false;
                }
                afterIntro = false;
            }, INTRO_OUT_DURATION);
        } else if (page === "Welcome") {
            introMounted = true;
        }

        window.setTimeout(() => {
            if ($currentPage !== leavingPage) {
                mountedPages.delete(leavingPage);
            }
        }, OUT_ANIMATION_DURATION);
    });
</script>

<main class:after-intro={afterIntro} class:launching={$launching}>
    <Scene full={inIntro || $launching} />
    {#if introMounted}
        <Intro leaving={!inIntro} replay={!introSeen} onstart={start} />
    {/if}

    {#if !inIntro}
        <Stage />
        <div class="column" inert={$launching}>
            <TopBar />
            <div class="pages" inert={$moreOpen !== null}>
                {#each flow as page (page)}
                    {#if page !== "Welcome" && mountedPages.has(page)}
                        {@const Component = pages[page]}
                        <Component />
                    {/if}
                {/each}
            </div>
            <PageNavigation />
            {#if $moreOpen !== null}
                <MoreOptions />
            {/if}
        </div>
    {/if}
    {#if ended}
        <div class="ended">
            <span>That's the end of setup. In Wren, your first tab opens here.</span>
            <button class="pill" onclick={() => location.assign(location.pathname)}>
                Start over
            </button>
        </div>
    {/if}
</main>

<style>
    main {
        position: fixed;
        inset: 0;
        background: var(--column-bg);
        transition: background-color 0.3s ease-out;
    }

    .column {
        position: absolute;
        inset: 0 auto 0 0;
        width: var(--column);
        display: flex;
        flex-direction: column;
        z-index: 2;
        transition: opacity 0.3s ease-out;
    }

    .pages {
        position: relative;
        flex: 1;
        min-height: 0;
    }

    /* The first step and the preview wait for the scene to draw in. */
    .after-intro {
        --page-in-delay: 0.4s;
        --stage-delay: 0.5s;
    }
    .after-intro .column {
        animation: column-in 0.4s ease-out 0.3s backwards;
    }
    @keyframes column-in {
        from { opacity: 0; }
    }

    /* The end: the questions step back and the window takes over. */
    .launching .column {
        opacity: 0;
    }

    .ended {
        position: fixed;
        left: 50%;
        bottom: 28px;
        z-index: 6;
        translate: -50% 0;
        display: flex;
        align-items: center;
        gap: 12px;
        padding: 8px 8px 8px 18px;
        border-radius: 24px;
        font-size: 14px;
        color: var(--primary);
        background: var(--column-bg);
        box-shadow: 0 0 0 1px var(--edge), 0 12px 40px -10px rgba(40, 18, 6, 0.5);
        animation: column-in 0.4s ease-out backwards;
    }

    @media (max-width: 880px) {
        .column {
            width: 100%;
            max-width: 480px;
            left: 50%;
            translate: -50% 0;
        }
    }

    @media (prefers-reduced-motion: reduce) {
        .after-intro { --page-in-delay: 0s; --stage-delay: 0s; }
        .after-intro .column { animation: none; }
        main, .column { transition: none; }
    }
</style>

<script lang="ts">
    // Wren: the setup in Ardia's shape. A launch scene draws in to become a
    // pane with a live preview window; the questions sit in a column beside
    // it, one at a time.
    import { SvelteSet } from "svelte/reactivity";
    import * as pages from "./pages";
    import * as Browser from "./lib/browser";
    import { currentPage, flow, nextPage } from "./lib/onboarding-flow";

    import Intro from "./components/Intro.svelte";
    import PageNavigation from "./components/PageNavigation.svelte";
    import Scene from "./components/Scene.svelte";
    import Stage from "./components/Stage.svelte";

    const OUT_ANIMATION_DURATION = 200;
    const INTRO_OUT_DURATION = 700;

    type Page = typeof flow[number];

    Browser.setup();

    const mountedPages = new SvelteSet<Page>([$currentPage]);
    let previousPage = $currentPage;
    let introMounted = $state($currentPage === "Welcome");
    const inIntro = $derived($currentPage === "Welcome");

    const endIntro = () => {
        if (!inIntro) {
            return;
        }
        nextPage();
        window.setTimeout(() => (introMounted = false), INTRO_OUT_DURATION);
    };

    $effect(() => {
        const page = $currentPage;

        if (page === previousPage) {
            return;
        }

        const leavingPage = previousPage;
        mountedPages.add(page);
        previousPage = page;

        window.setTimeout(() => {
            if ($currentPage !== leavingPage) {
                mountedPages.delete(leavingPage);
            }
        }, OUT_ANIMATION_DURATION);
    });
</script>

<main class:after-intro={introMounted && !inIntro}>
    <Scene full={inIntro} />
    {#if introMounted}
        <Intro leaving={!inIntro} onfinish={endIntro} />
    {/if}

    {#if !inIntro}
        <Stage />
        <div class="column">
            <div class="pages">
                {#each flow as page (page)}
                    {#if page !== "Welcome" && mountedPages.has(page)}
                        {@const Component = pages[page]}
                        <Component />
                    {/if}
                {/each}
            </div>
            <PageNavigation />
        </div>
    {/if}
</main>

<style>
    main {
        position: fixed;
        inset: 0;
        background: var(--column-bg);
    }

    .column {
        position: absolute;
        inset: 0 auto 0 0;
        width: var(--column);
        display: flex;
        flex-direction: column;
        z-index: 2;
    }

    .pages {
        position: relative;
        flex: 1;
        min-height: 0;
    }

    /* The first page and the preview wait for the scene to draw in. */
    .after-intro {
        --page-in-delay: 0.45s;
        --stage-delay: 0.6s;
    }
    .after-intro .column {
        animation: column-in 0.5s ease-out 0.35s backwards;
    }
    @keyframes column-in {
        from { opacity: 0; }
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
    }
</style>

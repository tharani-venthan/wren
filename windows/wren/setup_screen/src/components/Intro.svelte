<script lang="ts">
    // Wren's launch. The order and timings follow Ardia's setup (icon, then
    // the name letter by letter, the tagline, a pause, and a soft exit);
    // the scene, name and icon are Wren's.
    import { onMount } from "svelte";
    import WrenIcon from "./WrenIcon.svelte";

    const { leaving, onfinish }: { leaving: boolean; onfinish: () => void } =
        $props();

    const NAME = "Wren";
    const LETTERS_AT = 1150;
    const LETTER_STEP = 55;
    const LETTER = 520;
    const TAGLINE_AT = LETTERS_AT + (NAME.length - 1) * LETTER_STEP + LETTER + 150;
    const EXIT_AT = TAGLINE_AT + 600 + 1100;

    let running = $state(false);

    onMount(() => {
        let timer = 0;
        const start = () => {
            if (document.visibilityState !== "visible" || running) {
                return;
            }
            running = true;
            const reduced = window.matchMedia(
                "(prefers-reduced-motion: reduce)").matches;
            timer = window.setTimeout(onfinish, reduced ? 1800 : EXIT_AT);
        };
        start();
        document.addEventListener("visibilitychange", start);
        return () => {
            window.clearTimeout(timer);
            document.removeEventListener("visibilitychange", start);
        };
    });
</script>

<svelte:window onkeydown={(event) => {
    if (event.key === "Escape" && !leaving) {
        onfinish();
    }
}} />

<div class="intro" class:running class:leaving inert={leaving}>
    <div class="lockup">
        <div class="icon"><WrenIcon size="96px" /></div>
        <h1 aria-label={NAME}>
            {#each NAME.split("") as letter, i}
                <span aria-hidden="true"
                    style:animation-delay={`${LETTERS_AT + i * LETTER_STEP}ms`}
                >{letter}</span>
            {/each}
        </h1>
        <p style:animation-delay={`${TAGLINE_AT}ms`}>
            A light, private home for the web
        </p>
    </div>
    <button class="skip" onclick={onfinish}>Skip</button>
</div>

<style>
    .intro {
        --ink: #3a2113;
        --soft-ink: #6b4429;

        position: fixed;
        inset: 0;
        z-index: 5;
        display: flex;
        align-items: center;
        justify-content: center;
        animation: appear 0.5s ease-out both;
    }

    @media (prefers-color-scheme: dark) {
        .intro {
            --ink: #fff3e6;
            --soft-ink: #e6c7ab;
        }
        .intro .skip { background: rgba(255, 226, 200, 0.16); }
        .intro .skip:hover { background: rgba(255, 226, 200, 0.26); }
    }

    .lockup {
        display: flex;
        flex-direction: column;
        align-items: center;
        gap: 16px;
        margin-top: -12vh;
        transition:
            transform 0.65s cubic-bezier(0.45, 0, 0.55, 1),
            opacity 0.3s ease-in 0.3s;
    }

    .leaving .lockup {
        transform: scale(1.08);
        opacity: 0;
    }

    .icon,
    h1 span,
    p {
        opacity: 0;
    }

    .running .icon {
        animation: icon-in 0.45s cubic-bezier(0.33, 1, 0.68, 1) 0.25s both;
    }

    h1 {
        display: flex;
        margin: 0;
        font-size: 64px;
        line-height: 1.1;
        font-weight: 400;
        letter-spacing: -0.03em;
        color: var(--ink);
    }

    .running h1 span {
        animation: letter-in 0.52s cubic-bezier(0.33, 1, 0.68, 1) both;
    }

    p {
        font-size: 17px;
        color: var(--soft-ink);
    }

    .running p {
        animation: tagline-in 0.6s cubic-bezier(0.33, 1, 0.68, 1) both;
    }

    .skip {
        position: absolute;
        right: 28px;
        bottom: 28px;
        color: #fff3e6;
        background: rgba(40, 20, 8, 0.32);
        backdrop-filter: blur(10px);
        transition: opacity 0.25s, background 0.15s;
    }
    .skip:hover {
        background: rgba(40, 20, 8, 0.46);
    }
    .leaving .skip {
        opacity: 0;
    }

    @keyframes appear {
        from { opacity: 0; }
    }
    @keyframes icon-in {
        from { opacity: 0; transform: scale(0.6); }
        40% { opacity: 1; }
        to { opacity: 1; transform: none; }
    }
    @keyframes letter-in {
        from { opacity: 0; transform: translateY(14px); }
        to { opacity: 1; transform: none; }
    }
    @keyframes tagline-in {
        from { opacity: 0; transform: translateY(6px); }
        to { opacity: 1; transform: none; }
    }

    @media (prefers-reduced-motion: reduce) {
        .icon,
        h1 span,
        p {
            opacity: 1;
            animation: none !important;
        }
        .lockup { transition: opacity 0.2s; }
        .leaving .lockup { transform: none; }
    }
</style>

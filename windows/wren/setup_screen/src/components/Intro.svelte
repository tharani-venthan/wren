<script lang="ts">
    // Wren's launch, the first of the five steps: the icon, the name letter
    // by letter, the tagline, and then one button. The scene, name and icon
    // are Wren's own.
    import { onMount, untrack } from "svelte";
    import { Link } from "@imput/helium-prism";
    import { parseLocalizedString } from "../lib/i18n";
    import { s } from "../lib/strings";
    import WrenIcon from "./WrenIcon.svelte";

    type Props = {
        leaving: boolean;
        // Play the launch; otherwise show its last frame.
        replay: boolean;
        onstart: () => void;
    };
    const { leaving, replay, onstart }: Props = $props();

    const NAME = "Wren";
    const LETTERS_AT = 1150;
    const LETTER_STEP = 55;
    const LETTER = 520;
    const TAGLINE_AT = LETTERS_AT + (NAME.length - 1) * LETTER_STEP + LETTER + 150;
    const READY_AT = TAGLINE_AT + 600 + 250;

    const termsParts = parseLocalizedString(s.welcome.terms);

    let running = $state(false);
    // The button is up and waiting.
    let ready = $state(untrack(() => !replay));
    // The launch was cut short (or isn't played): no letter-by-letter.
    let skipped = $state(untrack(() => !replay));

    const skip = () => {
        skipped = true;
        ready = true;
    };

    onMount(() => {
        if (!replay) {
            return;
        }
        let timer = 0;
        const start = () => {
            if (document.visibilityState !== "visible" || running) {
                return;
            }
            running = true;
            const reduced = window.matchMedia(
                "(prefers-reduced-motion: reduce)").matches;
            timer = window.setTimeout(() => (ready = true),
                reduced ? 300 : READY_AT);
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
    if (leaving) {
        return;
    }
    if (event.key === "Escape" && !ready) {
        skip();
    } else if (event.key === "Enter" && ready) {
        onstart();
    }
}} />

<div class="intro" class:running class:skipped class:ready class:leaving
    inert={leaving}>
    <div class="lockup">
        <div class="icon"><WrenIcon size="96px" /></div>
        <h1 aria-label={NAME}>
            {#each NAME.split("") as letter, i}
                <span aria-hidden="true"
                    style:animation-delay={`${LETTERS_AT + i * LETTER_STEP}ms`}
                >{letter}</span>
            {/each}
        </h1>
        <p class="tagline" style:animation-delay={`${TAGLINE_AT}ms`}>
            A light, private home for the web
        </p>
        <div class="begin" inert={!ready}>
            <button class="primary start" onclick={onstart}>Get started</button>
            <p class="terms">
                {#each termsParts as part}
                    {#if part.kind === "linkPrivacy"}
                        <Link href="https://helium.computer/privacy">{part.text}</Link>
                    {:else if part.kind === "linkTerms"}
                        <Link href="https://helium.computer/terms">{part.text}</Link>
                    {:else}
                        {part.text}
                    {/if}
                {/each}
            </p>
        </div>
    </div>
    {#if !ready}
        <button class="skip" onclick={skip}>Skip</button>
    {/if}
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

    :global(:root[data-scheme="dark"]) .intro {
        --ink: #fff3e6;
        --soft-ink: #e6c7ab;
    }
    :global(:root[data-scheme="dark"]) .intro .skip {
        background: rgba(255, 226, 200, 0.16);
    }
    :global(:root[data-scheme="dark"]) .intro .skip:hover {
        background: rgba(255, 226, 200, 0.26);
    }

    .lockup {
        display: flex;
        flex-direction: column;
        align-items: center;
        gap: 16px;
        margin-top: -4vh;
        transition:
            transform 0.6s cubic-bezier(0.45, 0, 0.55, 1),
            opacity 0.3s ease-in 0.2s;
    }

    .leaving .lockup {
        transform: scale(1.06);
        opacity: 0;
    }

    .icon,
    h1 span,
    .tagline {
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

    .tagline {
        font-size: 17px;
        color: var(--soft-ink);
    }

    .running .tagline {
        animation: tagline-in 0.6s cubic-bezier(0.33, 1, 0.68, 1) both;
    }

    /* Cut short, or seen before: everything is simply there. */
    .skipped .icon,
    .skipped h1 span,
    .skipped .tagline {
        opacity: 1;
        animation: none;
    }

    /* The button's room is always kept, so the name doesn't move when it
       comes in. */
    .begin {
        display: flex;
        flex-direction: column;
        align-items: center;
        gap: 16px;
        margin-top: 22px;
        opacity: 0;
        transform: translateY(8px);
        transition: opacity 0.4s ease-out, transform 0.4s ease-out;
    }
    .ready .begin {
        opacity: 1;
        transform: none;
    }

    .start {
        height: 48px;
        min-width: 180px;
        padding-inline: 30px;
        border-radius: 24px;
        justify-content: center;
        font-size: 16px;
        font-weight: 550;
        box-shadow: 0 10px 30px -10px rgba(120, 50, 10, 0.55);
    }

    .terms {
        max-width: 420px;
        text-wrap: balance;
        margin: 0;
        font-size: 12.5px;
        line-height: 18px;
        text-align: center;
        color: var(--soft-ink);
    }
    .terms :global(a) {
        color: inherit;
        font-size: inherit;
        line-height: inherit;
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
        .tagline {
            opacity: 1;
            animation: none !important;
        }
        .lockup { transition: opacity 0.2s; }
        .leaving .lockup { transform: none; }
        .begin { transition: opacity 0.2s; transform: none; }
    }
</style>

<script lang="ts">
    // Wren: one theme picker. The Wren themes come first, each made for light
    // and for dark; "Make your own" holds the plain colours, and behind
    // "Fine-tune" its colours, direction and texture. The list is
    // lib/themes.ts, the same as in Settings and the Customise panel.
    import { untrack } from "svelte";
    import {
        angle, angles, birds, colours, customColours, editCustom, isOwn, mix,
        mode, pickAngle, pickOwn, pickTexture, pickTheme, stops, texture,
        textures, theme,
    } from "../lib/look";
    import { startFineTune } from "../lib/deeplink";
    import { windowColours } from "../lib/themes";

    let fineTune = $state(untrack(() => startFineTune));

    const isBird = (name: string) =>
        $theme.kind === "look" && $theme.name === name;
    const isColour = (name: string) =>
        $theme.kind === "preset" && $theme.name === name;
    const caption = $derived.by(() => {
        const version = $mode === "dark" ? "dark" : "light";
        switch ($theme.kind) {
            case "look": {
                const bird = birds.find(b => b.name === $theme.name);
                return `${$theme.name}, ${version}. ${bird?.blurb ?? ""}.`;
            }
            case "preset": return `Your own: ${$theme.name}, ${version}.`;
            case "custom": return "Your own colours.";
            default: return "The colours you have now.";
        }
    });
    // What the colour wells show: the colours in use right now.
    const wells = $derived($theme.kind === "custom" ? $customColours : $stops);
    const ownSample = $derived($isOwn && $stops.length
        ? `linear-gradient(${$angle}deg, ${
            ($stops.length === 1 ? [$stops[0], $stops[0]] : $stops).join(", ")})`
        : null);
</script>

<div class="picker">
    <div class="themes" role="radiogroup" aria-label="Theme">
        {#each birds as bird}
            {@const v = { ...bird[$mode], ...windowColours(bird, $mode) }}
            <button
                class="choice theme"
                class:selected={isBird(bird.name)}
                role="radio"
                aria-checked={isBird(bird.name)}
                onclick={() => pickTheme({ kind: "look", name: bird.name })}
            >
                <span class="sample" style:background={v.frame}>
                    <i class="bar" style:background={v.bar}></i>
                    <i class="dot" style:background={v.highlight}></i>
                    <i class="page" style:background={v.background}></i>
                </span>
                {bird.name}
            </button>
        {/each}
        <button
            class="choice theme"
            class:selected={$isOwn}
            role="radio"
            aria-checked={$isOwn}
            onclick={pickOwn}
        >
            <span class="sample own" style:background={ownSample}>
                <i class="bar"></i>
                <i class="page"></i>
            </span>
            Make your own
        </button>
    </div>
    <div class="caption" aria-live="polite">{caption}</div>

    {#if $isOwn}
        <div class="own-tools">
            <div class="swatches" role="radiogroup" aria-label="Colour">
                {#each colours as colour}
                    <button
                        class="swatch"
                        role="radio"
                        aria-checked={isColour(colour.name)}
                        style:background={colour.hex}
                        title={colour.name}
                        aria-label={colour.name}
                        onclick={() => pickTheme({ kind: "preset", name: colour.name })}
                    ></button>
                {/each}
                <button
                    class="pill tune"
                    class:selected={fineTune}
                    aria-expanded={fineTune}
                    onclick={() => (fineTune = !fineTune)}
                >Fine-tune</button>
            </div>

            {#if fineTune}
                <div class="fine">
                    <div class="row">
                        <span class="label">Colours</span>
                        {#each wells as colour, i}
                            <input
                                type="color"
                                value={colour}
                                aria-label={`Colour ${i + 1}`}
                                oninput={(event) => editCustom(wells.map((old, at) =>
                                    at === i ? event.currentTarget.value : old))}
                            />
                        {/each}
                        {#if wells.length < 3}
                            <button class="pill" onclick={() => editCustom([
                                ...wells, mix(wells[wells.length - 1], "#ffffff", 0.3),
                            ])}>Add</button>
                        {/if}
                        {#if wells.length > 1}
                            <button class="pill"
                                onclick={() => editCustom(wells.slice(0, -1))}
                            >Remove</button>
                        {/if}
                    </div>
                    <div class="row">
                        <span class="label">Direction</span>
                        <div class="dials">
                            {#each angles as degrees}
                                <button
                                    class="pill dial"
                                    class:selected={$angle === degrees}
                                    aria-pressed={$angle === degrees}
                                    aria-label={`${degrees} degrees`}
                                    onclick={() => pickAngle(degrees)}
                                ><span style:transform={`rotate(${degrees}deg)`}>↑</span></button>
                            {/each}
                        </div>
                    </div>
                    <div class="row">
                        <span class="label">Texture</span>
                        {#each textures as item}
                            <button
                                class="pill"
                                class:selected={$texture === item.value}
                                aria-pressed={$texture === item.value}
                                onclick={() => pickTexture(item.value)}
                            >{item.name}</button>
                        {/each}
                    </div>
                </div>
            {/if}
        </div>
    {/if}
</div>

<style>
    .picker {
        display: flex;
        flex-direction: column;
        gap: 9px;
    }

    .themes {
        display: grid;
        grid-template-columns: repeat(3, minmax(0, 1fr));
        gap: 8px;
    }
    .theme {
        flex-direction: column;
        gap: 6px;
        padding: 6px 6px 8px;
        font-size: 13px;
    }

    /* A tiny window: the frame, its bar and the page. */
    .sample {
        position: relative;
        width: 100%;
        height: 46px;
        overflow: hidden;
        border-radius: 8px;
        box-shadow: inset 0 0 0 1px var(--sample-edge);
        transition: background-color 0.3s ease-out;
    }
    .sample .bar {
        position: absolute;
        left: 7px;
        top: 7px;
        width: 34%;
        height: 8px;
        border-radius: 4px;
        transition: background-color 0.3s ease-out;
    }
    /* The theme's highlight colour: links, and what is selected. */
    .sample .dot {
        position: absolute;
        right: 8px;
        top: 7px;
        width: 8px;
        height: 8px;
        border-radius: 50%;
        transition: background-color 0.3s ease-out;
    }
    .sample .page {
        position: absolute;
        left: 7px;
        right: 0;
        top: 21px;
        bottom: 0;
        border-top-left-radius: 6px;
        box-shadow: 0 0 0 0.5px rgba(0, 0, 0, 0.12);
        transition: background-color 0.3s ease-out;
    }
    .sample.own {
        background: conic-gradient(from 210deg, #c1575c, #e3ac38, #3eb489,
            #4691c3, #7873af, #c1575c);
    }
    .sample.own .bar { background: rgba(255, 255, 255, 0.55); }
    .sample.own .page { background: rgba(255, 255, 255, 0.82); }
    :global(:root[data-scheme="dark"]) .sample.own .bar {
        background: rgba(255, 255, 255, 0.22);
    }
    :global(:root[data-scheme="dark"]) .sample.own .page {
        background: rgba(20, 16, 13, 0.72);
    }

    .caption {
        font-size: 13px;
        color: var(--secondary);
    }

    .own-tools {
        display: flex;
        flex-direction: column;
        gap: 12px;
        padding: 12px;
        border-radius: 13px;
        background: var(--fill);
        box-shadow: inset 0 0 0 1px var(--edge);
        animation: rise 0.25s ease-out;
    }
    @keyframes rise {
        from { opacity: 0; transform: translateY(6px); }
    }

    .swatches {
        display: flex;
        align-items: center;
        gap: 6px;
    }

    /* Helium's buttons are at least 38px tall, which made these oval. */
    .swatch {
        flex: none;
        width: 22px;
        height: 22px;
        min-height: 0;
        padding: 0;
        border-radius: 50%;
        box-shadow: inset 0 0 0 1px var(--sample-edge);
        transform: scale(0.92);
        transition: transform 0.16s ease-out, box-shadow 0.16s;
    }
    .swatch:hover { transform: scale(1); }
    .swatch[aria-checked="true"] {
        transform: scale(1.04);
        box-shadow:
            0 0 0 2.5px var(--fill),
            0 0 0 4.5px var(--primary);
    }
    .tune {
        flex: none;
        margin-left: auto;
        white-space: nowrap;
        background-color: var(--column-bg);
    }

    .fine {
        display: flex;
        flex-direction: column;
        gap: 12px;
        animation: rise 0.25s ease-out;
    }
    .fine .pill { background-color: var(--column-bg); }
    .fine .pill.selected { background-color: var(--picked); }

    .row {
        display: flex;
        flex-wrap: wrap;
        align-items: center;
        gap: 6px;
    }

    .label {
        width: 100%;
        font-size: 13px;
        color: var(--secondary);
    }

    .dials { display: flex; gap: 6px; }
    .dial {
        width: 32px;
        padding: 0;
        justify-content: center;
    }

    input[type="color"] {
        width: 34px;
        height: 32px;
        padding: 0;
        border: none;
        background: none;
        cursor: pointer;
    }
    input[type="color"]::-webkit-color-swatch-wrapper { padding: 0; }
    input[type="color"]::-webkit-color-swatch {
        border: 1px solid var(--sample-edge);
        border-radius: 9px;
    }

    @media (prefers-reduced-motion: reduce) {
        .own-tools, .fine { animation: none; }
    }
</style>

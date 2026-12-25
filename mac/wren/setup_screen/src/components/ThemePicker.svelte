<script lang="ts">
    // Wren: a theme picker after Ardia's: its preset colours, and a custom
    // editor with up to three colours, a direction and a texture. The
    // window beside it shows the result, and the browser changes with it.
    import {
        angle, customColours, editCustom, isDark, mix, pickAngle, pickTexture,
        pickTheme, presets, texture, textures, theme,
    } from "../lib/look";

    const angles = [0, 45, 90, 135, 180, 225, 270, 315];
    const isPreset = (name: string) =>
        $theme.kind === "preset" && $theme.name === name;
    const caption = $derived.by(() => {
        switch ($theme.kind) {
            case "system": return "System colours";
            case "custom": return "Your own colours";
            case "look": return $theme.name === "Dark-Side"
                ? $theme.name : `${$theme.name} Wren`;
            case "preset": return `${$theme.name}, ${$isDark ? "dark" : "light"}`;
        }
    });
</script>

<div class="picker">
    <div class="swatches" role="radiogroup" aria-label="Theme colour">
        <button
            class="swatch system"
            role="radio"
            aria-checked={$theme.kind === "system"}
            title="System colours"
            aria-label="System colours"
            onclick={() => pickTheme({ kind: "system" })}
        ></button>
        {#each presets as preset}
            <button
                class="swatch"
                role="radio"
                aria-checked={isPreset(preset.name)}
                style:background={preset.hex}
                title={preset.name}
                aria-label={preset.name}
                onclick={() => pickTheme({ kind: "preset", name: preset.name })}
            ></button>
        {/each}
        <button
            class="swatch custom"
            role="radio"
            aria-checked={$theme.kind === "custom"}
            title="Your own colours"
            aria-label="Your own colours"
            onclick={() => pickTheme({ kind: "custom" })}
        ></button>
    </div>
    <div class="caption" aria-live="polite">{caption}</div>

    {#if $theme.kind === "custom"}
        <div class="row">
            <span class="label">Colours</span>
            {#each $customColours as colour, i}
                <input
                    type="color"
                    value={colour}
                    aria-label={`Colour ${i + 1}`}
                    oninput={(event) => editCustom($customColours.map((old, at) =>
                        at === i ? event.currentTarget.value : old))}
                />
            {/each}
            {#if $customColours.length < 3}
                <button class="pill" onclick={() => editCustom([
                    ...$customColours,
                    mix($customColours[$customColours.length - 1], "#ffffff", 0.3),
                ])}>Add</button>
            {/if}
            {#if $customColours.length > 1}
                <button class="pill"
                    onclick={() => editCustom($customColours.slice(0, -1))}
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
    {/if}

    {#if $theme.kind === "custom" || $theme.kind === "preset"}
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
    {/if}
</div>

<style>
    .picker {
        display: flex;
        flex-direction: column;
        gap: 12px;
    }

    .swatches {
        display: flex;
        justify-content: space-between;
        align-items: center;
    }

    /* Helium's buttons are at least 38px tall, which made these oval. */
    .swatch {
        flex: none;
        width: 26px;
        height: 26px;
        min-height: 0;
        padding: 0;
        border-radius: 50%;
        box-shadow: inset 0 0 0 1px rgba(60, 30, 10, 0.16);
        transform: scale(0.92);
        transition: transform 0.16s ease-out, box-shadow 0.16s;
    }
    .swatch:hover { transform: scale(1); }
    .swatch[aria-checked="true"] {
        transform: scale(1.06);
        box-shadow:
            0 0 0 2.5px var(--column-bg),
            0 0 0 4.5px var(--primary);
    }

    .swatch.system {
        background: linear-gradient(135deg, #f6f2ee 50%, #2a2623 50%);
    }
    .swatch.custom {
        background: conic-gradient(#c1575c, #e3ac38, #3eb489, #4691c3,
            #7873af, #c1575c);
    }

    .caption {
        font-size: 13px;
        color: var(--secondary);
    }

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
        border: 1px solid var(--edge);
        border-radius: 9px;
    }
</style>

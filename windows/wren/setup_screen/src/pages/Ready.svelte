<script lang="ts">
    // Wren: "You're ready." One last choice, a few keys worth knowing, and
    // then the preview grows into the real window.
    import { onMount } from "svelte";
    import PageHeader from "../components/PageHeader.svelte";
    import {
        canBeDefaultBrowser, isDefaultBrowser,
    } from "../lib/browser";
    import { pickedApps } from "../lib/apps";
    import { platform } from "../lib/platform";
    import { getBoolean } from "../lib/strings";
    import {
        currentPage, userChoseHeliumAsDefault, wantsDevices,
    } from "../lib/onboarding-flow";

    const visible = $derived($currentPage === "Ready");
    // Asked only where Wren can become the default and isn't already.
    // Whether it can isn't a store, so it is read again once the browser
    // has answered (this only matters when setup opens straight on this step).
    let answered = $state(0);
    onMount(() => {
        const timer = window.setTimeout(() => answered++, 0);
        return () => window.clearTimeout(timer);
    });
    const ask = $derived(
        answered >= 0 && visible && canBeDefaultBrowser && !$isDefaultBrowser);

    const canSync = getBoolean("syncAvailable");

    const mac = platform.is.macos;
    const shortcuts = [
        { keys: mac ? ["⇧", "⌘", "S"] : ["Ctrl", "Shift", "S"],
          what: "Move tabs to the side or the top" },
        { keys: mac ? ["⌘", "L"] : ["Ctrl", "L"],
          what: "Jump to the address bar" },
        { keys: mac ? ["⇧", "⌘", "T"] : ["Ctrl", "Shift", "T"],
          what: "Bring back a closed tab" },
    ];
    const choices = [
        { value: true, name: "Make Wren my default browser",
          desc: "Links from other apps open in Wren." },
        { value: false, name: "Not now",
          desc: "Just try Wren. You can change this in Settings." },
    ];
</script>

<div id="ready-page" class="onboarding-page" class:visible inert={!visible}>
    <div class="scrollable-page">
        <PageHeader
            title="You're ready"
            subtitle={$pickedApps.size
                ? "Wren is set up your way, with your sites pinned and waiting."
                : "Wren is set up your way. Welcome home."}
        />
        <div class="page-content">
            {#if ask}
                <div>
                    <div class="section-title">One last thing</div>
                    <div class="options" role="radiogroup" aria-label="Default browser">
                        {#each choices as item}
                            <button
                                class="choice option"
                                class:selected={$userChoseHeliumAsDefault === item.value}
                                role="radio"
                                aria-checked={$userChoseHeliumAsDefault === item.value}
                                onclick={() => ($userChoseHeliumAsDefault = item.value)}
                            >
                                <span class="ring"></span>
                                <span class="words">
                                    <b>{item.name}</b>
                                    <span>{item.desc}</span>
                                </span>
                            </button>
                        {/each}
                    </div>
                </div>
            {/if}

            {#if canSync}
                <div>
                    <div class="section-title">More than one device?</div>
                    <button
                        class="choice option"
                        class:selected={$wantsDevices}
                        role="checkbox"
                        aria-checked={$wantsDevices}
                        onclick={() => ($wantsDevices = !$wantsDevices)}
                    >
                        <span class="tick" aria-hidden="true"></span>
                        <span class="words">
                            <b>Use Wren on my other devices too</b>
                            <span>Bookmarks and pinned tabs, the same everywhere, through your own Dropbox. It opens right after this.</span>
                        </span>
                    </button>
                </div>
            {/if}

            <div>
                <div class="section-title">Three keys worth knowing</div>
                <ul>
                    {#each shortcuts as shortcut}
                        <li>
                            <span>{shortcut.what}</span>
                            <span class="keys">
                                {#each shortcut.keys as key}<kbd>{key}</kbd>{/each}
                            </span>
                        </li>
                    {/each}
                </ul>
            </div>

            <p class="hint">
                Everything you chose is in Settings whenever you change your mind.
            </p>
        </div>
    </div>
</div>

<style>
    .tick {
        flex: none;
        display: grid;
        place-items: center;
        width: 18px;
        height: 18px;
        border-radius: 6px;
        box-shadow: inset 0 0 0 1.5px var(--tertiary);
    }
    .selected .tick {
        background: var(--helium-blue);
        box-shadow: none;
    }
    .selected .tick::after {
        content: "";
        width: 8px;
        height: 4px;
        margin-top: -2px;
        border: solid #fff;
        border-width: 0 0 2px 2px;
        transform: rotate(-45deg);
    }
    ul {
        list-style: none;
        margin: 0;
        padding: 0;
        border-radius: 13px;
        background: var(--fill);
        box-shadow: inset 0 0 0 1px var(--edge);
    }
    li {
        display: flex;
        align-items: center;
        justify-content: space-between;
        gap: 12px;
        min-height: 42px;
        padding: 0 12px 0 14px;
        font-size: 14px;
        color: var(--primary);
    }
    li + li { box-shadow: inset 0 1px 0 var(--edge); }
    .keys { display: flex; gap: 4px; }
    kbd {
        min-width: 24px;
        height: 24px;
        padding: 0 6px;
        display: inline-flex;
        align-items: center;
        justify-content: center;
        border-radius: 6px;
        font: inherit;
        font-size: 12px;
        color: var(--secondary);
        background: var(--column-bg);
        box-shadow: inset 0 0 0 1px var(--edge), 0 1px 0 var(--edge);
    }
</style>

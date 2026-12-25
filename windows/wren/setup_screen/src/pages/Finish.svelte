<script lang="ts">
    import PageHeader from "../components/PageHeader.svelte";
    import WrenIcon from "../components/WrenIcon.svelte";
    import { currentPage } from "../lib/onboarding-flow";

    const visible = $derived($currentPage === "Finish");

    // Wren: the shortcuts worth knowing on day one, as in Ardia's ending.
    const mac = navigator.platform.toLowerCase().includes("mac");
    const shortcuts = [
        { keys: mac ? ["⇧", "⌘", "S"] : ["Ctrl", "Shift", "S"],
          what: "Switch between sidebar and top tabs" },
        { keys: mac ? ["⇧", "⌘", "K"] : ["Ctrl", "Shift", "K"],
          what: "Clear loose tabs" },
        { keys: mac ? ["⇧", "⌘", "T"] : ["Ctrl", "Shift", "T"],
          what: "Bring back closed tabs" },
        { keys: mac ? ["⌃", "1–9"] : ["Ctrl", "1–9"],
          what: "Jump to a workspace" },
        { keys: mac ? ["⌘", "L"] : ["Ctrl", "L"],
          what: "Go to the address bar" },
    ];
</script>

<div id="finish-page" class="onboarding-page" class:visible inert={!visible}>
    <div class="scrollable-page">
        <div class="icon"><WrenIcon size="64px" /></div>
        <PageHeader
            title="Welcome to Wren"
            subtitle="You're all set. A few shortcuts worth knowing:"
        />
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
</div>

<style>
    .icon { margin-bottom: 20px; }

    ul {
        list-style: none;
        margin: 22px 0 0;
        padding: 0;
        border-radius: 14px;
        background: var(--fill);
    }

    li {
        display: flex;
        align-items: center;
        justify-content: space-between;
        gap: 12px;
        min-height: 46px;
        padding: 0 14px;
        font-size: 14px;
        color: var(--primary);
    }
    li + li { border-top: 1px solid var(--edge); }

    .keys { display: inline-flex; gap: 4px; flex: none; }
    kbd {
        min-width: 25px;
        padding: 3px 7px;
        text-align: center;
        font: inherit;
        font-size: 12px;
        border-radius: 7px;
        background: var(--raised);
        box-shadow: 0 1px 2px rgba(60, 28, 8, 0.22);
    }
</style>

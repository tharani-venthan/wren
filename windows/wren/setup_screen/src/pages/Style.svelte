<script lang="ts">
    // Wren: "Pick a theme colour": Ardia's picker, or one of Wren's looks.
    import PageHeader from "../components/PageHeader.svelte";
    import ThemePicker from "../components/ThemePicker.svelte";
    import { currentPage } from "../lib/onboarding-flow";
    import { looks, pickTheme, theme } from "../lib/look";

    const visible = $derived($currentPage === "Style");
</script>

<div id="style-page" class="onboarding-page" class:visible inert={!visible}>
    <div class="scrollable-page">
        <PageHeader
            title="Pick a theme colour"
            subtitle="It colours the sidebar and tabs. Change it any time in Settings → Appearance."
        />
        <div class="page-content">
            <ThemePicker />
            <div>
                <div class="section-title">Or one of Wren's looks</div>
                <div class="looks">
                    {#each looks as look}
                        {@const on = $theme.kind === "look" && $theme.name === look.name}
                        <button
                            class="choice look"
                            class:selected={on}
                            aria-pressed={on}
                            onclick={() => pickTheme({ kind: "look", name: look.name })}
                        >
                            <span class="sample" style:background={look.frame}>
                                <i style:background={look.bar}></i>
                            </span>
                            {look.name}
                        </button>
                    {/each}
                </div>
            </div>
        </div>
    </div>
</div>

<style>
    .looks {
        display: grid;
        grid-template-columns: repeat(5, 1fr);
        gap: 8px;
    }
    .look {
        flex-direction: column;
        gap: 6px;
        padding: 6px 4px 8px;
        font-size: 12px;
    }
    .sample {
        position: relative;
        width: calc(100% - 4px);
        height: 38px;
        border-radius: 8px;
        box-shadow: inset 0 0 0 1px rgba(60, 30, 10, 0.12);
    }
    .sample i {
        position: absolute;
        left: 6px;
        right: 6px;
        top: 7px;
        height: 9px;
        border-radius: 5px;
    }
</style>

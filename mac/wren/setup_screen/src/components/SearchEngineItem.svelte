<script lang="ts">
    import { IconSearch } from "@imput/helium-prism";
    import { setDefaultEngine } from "../lib/browser";

    type Props = {
        name: string;
        iconPath: string;
        browserId: number;
        isDefault: boolean;
    };

    let { name, iconPath, browserId, isDefault }: Props = $props();
</script>

<button
    class="choice engine"
    class:selected={isDefault}
    role="radio"
    aria-checked={isDefault}
    onclick={() => setDefaultEngine(browserId)}
>
    <span class="icon" aria-hidden="true">
        {#if iconPath}<img src={iconPath} alt="" />{:else}<IconSearch />{/if}
    </span>
    <span class="name">{name}</span>
</button>

<style>
    .engine {
        width: 100%;
        min-height: 48px;
        padding: 0 12px;
        gap: 11px;
        justify-content: flex-start;
        font-size: 14px;
    }
    .icon {
        flex: none;
        display: flex;
        width: 24px;
        height: 24px;
    }
    .icon img, .icon :global(svg) {
        width: 24px;
        height: 24px;
        border-radius: 6px;
    }
    .name {
        overflow: hidden;
        text-overflow: ellipsis;
        white-space: nowrap;
    }
</style>

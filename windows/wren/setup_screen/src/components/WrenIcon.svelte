<script lang="ts">
    // Wren's app icon: the white bird on the orange tile.
    import WrenLogo from "./WrenLogo.svelte";
    const { size }: { size: string } = $props();
</script>

<span class="wren-icon" style:--size={size} aria-hidden="true">
    <WrenLogo height="calc(var(--size) * 0.78)" />
</span>

<style>
    .wren-icon {
        display: inline-flex;
        align-items: center;
        justify-content: center;
        width: var(--size);
        height: var(--size);
        border-radius: 23%;
        color: #fff;
        background: linear-gradient(160deg, #f39a4e, #dd6a22 60%, #c9541a);
        box-shadow:
            0 calc(var(--size) * 0.12) calc(var(--size) * 0.3)
                rgba(96, 40, 8, 0.28),
            inset 0 1px 0 rgba(255, 255, 255, 0.35);
    }
</style>

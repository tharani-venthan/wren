<script lang="ts">
    // Wren: a plain question at the top of the column. Helium's icon props
    // are accepted so its pages work unchanged, but no icon is drawn.
    import type { Component } from "svelte";

    type Props = {
        title: string;
        subtitle: string;
        noTopMargin?: boolean;
        verticalTitle?: boolean;
        iconHeight?: string;
        Icon?: Component;
    };

    const { title, subtitle }: Props = $props();
</script>

<div class="page-header">
    <h2>{title}</h2>
    <p>{subtitle}</p>
</div>

<style>
    .page-header {
        display: flex;
        flex-direction: column;
        gap: 8px;
    }

    h2 {
        font-size: 28px;
        line-height: 33px;
        font-weight: 450;
        letter-spacing: -0.6px;
        text-wrap: balance;
    }

    p {
        font-size: 15px;
        line-height: 21px;
        text-wrap: pretty;
    }
</style>

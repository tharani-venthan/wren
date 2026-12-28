<script lang="ts">
    // Wren: where you are in setup, and the way to everything that isn't
    // needed to get going.
    import {
        moreOpen, stepCount, stepNumber,
    } from "../lib/onboarding-flow";
</script>

<div class="topbar">
    <div class="steps" role="img"
        aria-label={`Step ${$stepNumber} of ${stepCount}`}>
        <div class="dots" aria-hidden="true">
            {#each { length: stepCount } as _, i}
                <i class:done={i + 1 < $stepNumber}
                    class:now={i + 1 === $stepNumber}></i>
            {/each}
        </div>
        <span aria-hidden="true">Step {$stepNumber} of {stepCount}</span>
    </div>
    <button class="transparent quiet more" onclick={() => moreOpen.set("connections")}>
        More options
    </button>
</div>

<style>
    .topbar {
        flex: none;
        height: 68px;
        padding: 0 26px 10px 32px;
        display: flex;
        align-items: flex-end;
        justify-content: space-between;
    }

    .steps {
        display: flex;
        align-items: center;
        gap: 12px;
        height: 32px;
        font-size: 13px;
        color: var(--secondary);
        font-variant-numeric: tabular-nums;
    }

    .dots {
        display: flex;
        gap: 4px;
    }
    .dots i {
        width: 16px;
        height: 4px;
        border-radius: 2px;
        background: var(--edge);
        transition: background-color 0.3s ease-out, width 0.3s ease-out;
    }
    .dots i.done {
        background: color-mix(in srgb, var(--helium-blue) 45%, transparent);
    }
    .dots i.now {
        width: 26px;
        background: var(--helium-blue);
    }

    @media (prefers-reduced-motion: reduce) {
        .dots i { transition: none; }
    }
</style>

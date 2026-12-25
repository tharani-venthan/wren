<script lang="ts">
    // Wren's own dawn (dusk in dark mode). It fills the window for the
    // launch, then draws in to become the pane behind the preview window.
    const { full }: { full: boolean } = $props();
</script>

<div class="scene" class:full aria-hidden="true">
    <svg viewBox="0 0 1600 1000" preserveAspectRatio="xMidYMid slice">
        <defs>
            <linearGradient id="sky" x1="0" y1="0" x2="0" y2="1">
                <stop offset="0" style="stop-color: var(--sky-1)" />
                <stop offset="0.45" style="stop-color: var(--sky-2)" />
                <stop offset="0.72" style="stop-color: var(--sky-3)" />
            </linearGradient>
            <radialGradient id="glow">
                <stop offset="0" style="stop-color: var(--glow)" stop-opacity="0.95" />
                <stop offset="0.35" style="stop-color: var(--glow)" stop-opacity="0.4" />
                <stop offset="1" style="stop-color: var(--glow)" stop-opacity="0" />
            </radialGradient>
            <linearGradient id="mist" x1="0" y1="0" x2="0" y2="1">
                <stop offset="0" style="stop-color: var(--sky-3)" stop-opacity="0" />
                <stop offset="0.5" style="stop-color: var(--sky-3)" stop-opacity="0.6" />
                <stop offset="1" style="stop-color: var(--sky-3)" stop-opacity="0" />
            </linearGradient>
        </defs>
        <rect width="1600" height="1000" fill="url(#sky)" />
        <g class="sun">
            <circle cx="1080" cy="600" r="560" fill="url(#glow)" />
            <circle cx="1080" cy="600" r="66" style="fill: var(--sun)" />
        </g>
        <g class="hill h1">
            <path style="fill: var(--hill-1)" d="M0 690 C180 610 330 640 520 672 C720 706 860 600 1060 622 C1260 644 1420 700 1600 640 V1100 H0 Z" />
        </g>
        <rect y="600" width="1600" height="230" fill="url(#mist)" />
        <g class="hill h2">
            <path style="fill: var(--hill-2)" d="M0 760 C220 700 380 780 600 762 C820 744 960 690 1180 736 C1360 774 1480 740 1600 716 V1100 H0 Z" />
        </g>
        <g class="hill h3">
            <path style="fill: var(--hill-3)" d="M0 846 C200 800 420 812 640 848 C880 888 1080 806 1300 822 C1430 832 1520 850 1600 838 V1100 H0 Z" />
        </g>
        <g class="hill h4">
            <path style="fill: var(--hill-4)" d="M0 916 C260 880 460 936 760 930 C1060 924 1260 890 1600 926 V1100 H0 Z" />
        </g>
    </svg>
    <div class="grain"></div>
</div>

<style>
    .scene {
        --sky-1: #f6dcc3;
        --sky-2: #fbe7d3;
        --sky-3: #ffdcb4;
        --glow: #ffc27d;
        --sun: #fff3df;
        --hill-1: #efb98a;
        --hill-2: #dd915b;
        --hill-3: #bb6a38;
        --hill-4: #8c4a26;

        position: fixed;
        inset: 0;
        z-index: 0;
        overflow: hidden;
        pointer-events: none;
        clip-path: inset(var(--pane-gap) var(--pane-gap) var(--pane-gap)
            var(--column) round 20px);
        /* Ardia's landing: the poster draws in to the setup window. */
        transition: clip-path 1.05s cubic-bezier(0.65, 0, 0.2, 1);
    }

    .scene.full {
        clip-path: inset(0 0 0 0 round 0);
    }

    @media (prefers-color-scheme: dark) {
        .scene {
            --sky-1: #2a1b15;
            --sky-2: #40271e;
            --sky-3: #6e3a22;
            --glow: #e8803c;
            --sun: #ffd3a1;
            --hill-1: #573020;
            --hill-2: #40241a;
            --hill-3: #2b1a14;
            --hill-4: #211611;
        }
    }

    svg {
        width: 100%;
        height: 100%;
        display: block;
    }

    .sun {
        animation: sunrise 3.6s cubic-bezier(0.2, 0.7, 0.2, 1) both;
    }

    .hill {
        animation: hill-in 2.4s cubic-bezier(0.16, 1, 0.3, 1) both;
    }
    .h2 { animation-delay: 0.06s; }
    .h3 { animation-delay: 0.12s; }
    .h4 { animation-delay: 0.18s; }

    @keyframes sunrise {
        from { transform: translateY(170px); opacity: 0.35; }
    }
    @keyframes hill-in {
        from { transform: translateY(60px); }
    }

    .grain {
        position: absolute;
        inset: 0;
        opacity: 0.22;
        mix-blend-mode: overlay;
        background-image: url("data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='180' height='180'><filter id='n'><feTurbulence type='fractalNoise' baseFrequency='0.8' numOctaves='2'/><feColorMatrix type='saturate' values='0'/></filter><rect width='100%' height='100%' filter='url(%23n)'/></svg>");
    }

    @media (max-width: 880px) {
        .scene {
            opacity: 0;
            transition: opacity 0.4s;
        }
        .scene.full {
            opacity: 1;
        }
    }

    @media (prefers-reduced-motion: reduce) {
        .scene { transition: none; }
        .sun, .hill { animation: none; }
    }
</style>

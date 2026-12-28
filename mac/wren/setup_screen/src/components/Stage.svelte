<script lang="ts">
    // Wren: the little Wren window beside the questions. It shows what is
    // chosen, not what is hovered, and moves between states instead of
    // jumping. At the end of setup it grows to fill the screen, as the real
    // window takes over.
    import {
        comingFrom, currentPage, launching, moreOpen,
    } from "../lib/onboarding-flow";
    import {
        corners, isDark, layout, preview, quickBar, siteTint,
    } from "../lib/look";
    import { getKeyword, searchEngines } from "../lib/browser";
    import { apps, pickedApps } from "../lib/apps";
    import { phase } from "../lib/bring";
    import { platform } from "../lib/platform";
    import { browserIcons, searchEngineIcons, siteIcons } from "../lib/nonfree-icons";
    import { browserIconMap } from "./BrowserProfileGroup.svelte";
    import WrenIcon from "./WrenIcon.svelte";
    import WrenLogo from "./WrenLogo.svelte";

    const tabs = [
        { name: "Garden notes", colour: "#5c9a6b" },
        { name: "Bird calls", colour: "#d87249" },
        { name: "Trip plans", colour: "#4691c3" },
        { name: "Recipes", colour: "#e3ac38" },
    ];

    // The picked apps are tiles above the tabs, up to four in a row.
    const tiles = $derived(apps.filter(app => $pickedApps.has(app.id)));
    const rows = $derived(Math.ceil(tiles.length / 4));
    const columns = $derived(Math.ceil(tiles.length / Math.max(rows, 1)));
    const tileIcon = (id: string) =>
        ($isDark && siteIcons[`${id}-dark`]) || siteIcons[id];

    const top = $derived($layout === 0);
    // "Let sites tint the tab bar" shows what that means while it is open.
    const tinted = $derived($moreOpen !== null && $siteTint === true);
    const frame = $derived(tinted
        ? ($isDark ? "#2c4a38" : "#a9cdb4") : $preview.frame);
    const ink = $derived(tinted
        ? ($isDark ? "#eef6f0" : "#17281d") : $preview.ink);
    const barInk = $derived(tinted ? ink : $preview.barInk);
    const bar = $derived(tinted
        ? ($isDark ? "rgba(255, 255, 255, 0.14)" : "rgba(255, 255, 255, 0.5)")
        : $preview.bar);
    const tab = $derived(tinted ? bar : $preview.tab);
    const tabInk = $derived(tinted ? ink : $preview.tabInk);

    const content = $derived.by(() => {
        switch ($currentPage) {
            case "Bring": return $comingFrom ? "import" : "site";
            // The quick bar opens over the page, so the page stays.
            case "Search": return $quickBar ? "site" : "search";
            case "Ready": return "ready";
            default: return "site";
        }
    });
    const engine = $derived($searchEngines.find(e => e.default));
    const engineIcon = $derived(
        engine && searchEngineIcons[getKeyword(engine).toLowerCase()]);
    const sourceIcon = $derived.by(() => {
        const key = $comingFrom &&
            browserIconMap[$comingFrom as keyof typeof browserIconMap];
        return key ? browserIcons[key] : undefined;
    });

    // How much bigger the window must get to cover the whole screen.
    let windowEl = $state<HTMLElement>();
    let grow = $state(1);
    $effect(() => {
        if ($launching && windowEl) {
            const box = windowEl.getBoundingClientRect();
            grow = 1.03 * Math.max(
                window.innerWidth / box.width, window.innerHeight / box.height);
        }
    });
</script>

<div class="stage" class:launching={$launching} aria-hidden="true">
    <div
        class="window"
        class:top
        class:windows={platform.is.windows}
        class:sharp={!$corners}
        class:dark={$isDark}
        bind:this={windowEl}
        style:--ink={ink}
        style:--bar={bar}
        style:--bar-ink={barInk}
        style:--tab={tab}
        style:--tab-ink={tabInk}
        style:--rows={rows}
        style:--pins={Math.min(tiles.length, 6)}
        style:--grow={grow}
    >
        {#key frame}
            <div class="frame" style:background={frame}></div>
        {/key}
        {#if $preview.texture && !tinted}
            <div class="texture {$preview.texture}"></div>
        {/if}

        <div class="lights">
            {#if platform.is.windows}
                <svg viewBox="0 0 64 12">
                    <path d="M1 6 H11 M27.5 1.5 H36.5 V10.5 H27.5 Z M53 1 L63 11 M63 1 L53 11" />
                </svg>
            {:else}
                <i></i><i></i><i></i>
            {/if}
        </div>
        <div class="nav"><i>‹</i><i>›</i></div>
        <div class="address"><b></b><span>Search or enter address</span></div>
        <div class="pins" style:--columns={columns}>
            {#each tiles as app (app.id)}
                <i><img alt="" src={tileIcon(app.id)} /></i>
            {/each}
        </div>
        {#each tabs as tab, i}
            <div class="tab" class:active={i === 1} style:--i={i}>
                <b style:background={tab.colour}></b><span>{tab.name}</span>
            </div>
        {/each}

        <div class="page">
            {#if $currentPage === "Search" && $quickBar}
                <div class="quick">
                    <div class="ask">
                        {#key engine?.id}
                            {#if engineIcon}<img src={engineIcon} alt="" />{/if}
                        {/key}
                        <span>{engine ? `Search ${engine.name}` : "Search"}</span>
                    </div>
                    {#each tabs.slice(0, 3) as tab, i}
                        <div class="found" class:first={i === 0}>
                            <b style:background={tab.colour}></b><i></i>
                        </div>
                    {/each}
                </div>
            {/if}
            {#key content}
                <div class="content {content}">
                    {#if content === "site"}
                        <div class="hero">
                            <svg viewBox="0 0 400 200" preserveAspectRatio="xMidYMax slice">
                                <rect width="400" height="200" fill="#d5e6da" />
                                <circle cx="292" cy="66" r="24" fill="#fbe8bd" />
                                <path fill="#a5c9b0" d="M0 118 C60 84 110 96 170 112 C240 130 290 84 400 104 V200 H0 Z" />
                                <path fill="#74a583" d="M0 148 C70 122 150 150 220 140 C290 130 330 118 400 134 V200 H0 Z" />
                                <path fill="#4c7f60" d="M0 176 C90 158 160 178 240 172 C310 166 350 160 400 168 V200 H0 Z" />
                            </svg>
                        </div>
                        <div class="line wide"></div>
                        <div class="line"></div>
                        <div class="cards"><i></i><i></i><i></i></div>
                    {:else if content === "search"}
                        <div class="engine">
                            {#key engine?.id}
                                {#if engineIcon}<img src={engineIcon} alt="" />{/if}
                            {/key}
                        </div>
                        <div class="searchbox">
                            {engine ? `Search with ${engine.name}` : "Search"}
                        </div>
                    {:else if content === "import"}
                        <div class="transfer" class:done={$phase === "done"}
                            class:busy={$phase === "bringing" || $phase === "looking"}>
                            {#key sourceIcon}
                                {#if sourceIcon}
                                    <img src={sourceIcon} alt="" />
                                {:else}
                                    <span class="any"></span>
                                {/if}
                            {/key}
                            <div class="trail"><i></i><i></i><i></i></div>
                            <WrenIcon size="13cqw" />
                        </div>
                        <div class="caption">
                            {$phase === "done" ? "All here"
                                : $phase === "bringing" ? "On their way…"
                                : $phase === "looking" ? "Looking…"
                                : "Ready when you are"}
                        </div>
                    {:else}
                        <div class="mark"><WrenLogo height="13cqw" /></div>
                        <div class="welcome">Welcome to Wren</div>
                        <div class="searchbox">Search or enter address</div>
                        <div class="tiles">
                            {#each tiles.slice(0, 6) as app (app.id)}
                                <i class="real"><img alt="" src={tileIcon(app.id)} /></i>
                            {:else}
                                <i></i><i></i><i></i><i></i>
                            {/each}
                        </div>
                    {/if}
                </div>
            {/key}
        </div>
    </div>
</div>

<style>
    .stage {
        position: fixed;
        inset: var(--pane-gap) var(--pane-gap) var(--pane-gap) var(--column);
        z-index: 1;
        display: flex;
        align-items: center;
        justify-content: center;
        padding: 40px;
        overflow: clip;
        border-radius: 20px;
        pointer-events: none;
        animation: stage-in 0.7s cubic-bezier(0.16, 1, 0.3, 1) both;
        animation-delay: var(--stage-delay, 0s);
        transition:
            inset 0.9s cubic-bezier(0.65, 0, 0.2, 1),
            border-radius 0.9s;
    }
    /* The end of setup: the pane opens to the whole screen and the window
       grows to fill it. */
    .stage.launching {
        inset: 0;
        border-radius: 0;
    }
    .launching .window {
        transform: scale(var(--grow));
        border-radius: 0;
        box-shadow: none;
    }

    @keyframes stage-in {
        from { opacity: 0; transform: translateY(24px) scale(0.97); }
    }

    .window {
        --move: 0.4s cubic-bezier(0.22, 1, 0.36, 1);
        --radius: 1.4cqw;

        container-type: size;
        position: relative;
        width: min(100%, 760px, calc((100vh - 112px) * 1.42));
        aspect-ratio: 1.42;
        overflow: hidden;
        border-radius: 14px;
        color: var(--ink);
        box-shadow:
            0 0 0 0.5px rgba(40, 18, 6, 0.35),
            0 30px 70px -18px rgba(60, 26, 8, 0.5);
        transition:
            border-radius var(--move),
            transform 0.9s cubic-bezier(0.65, 0, 0.2, 1),
            box-shadow 0.4s;
    }

    .frame,
    .texture {
        position: absolute;
        inset: 0;
    }
    .frame {
        animation: fade 0.3s ease-out;
    }
    @keyframes fade {
        from { opacity: 0; }
    }

    .texture {
        opacity: 0.35;
        mix-blend-mode: overlay;
        background-image: url("data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='120' height='120'><filter id='n'><feTurbulence type='fractalNoise' baseFrequency='0.9' numOctaves='2'/><feColorMatrix type='saturate' values='0'/></filter><rect width='100%' height='100%' filter='url(%23n)'/></svg>");
    }
    .texture.sand { opacity: 0.2; background-size: 300px; }
    .texture.denim { opacity: 0.35; background-size: 120px 12px; }
    .texture.tweed { opacity: 0.32; background-size: 60px 20px; }

    /* Everything below is placed for the sidebar layout first; `.top` moves
       the same pieces, so switching glides. */
    .lights, .nav, .address, .pins, .tab, .page {
        position: absolute;
        transition:
            left var(--move), top var(--move), width var(--move),
            height var(--move), background-color 0.3s, border-radius var(--move);
    }

    .lights {
        left: 2cqw;
        top: 2.1cqw;
        display: flex;
        gap: 0.8cqw;
    }
    .lights i {
        width: 1.5cqw;
        height: 1.5cqw;
        border-radius: 50%;
        background: #ff5f57;
    }
    .lights i:nth-child(2) { background: #febc2e; }
    .lights i:nth-child(3) { background: #28c840; }
    .lights svg {
        height: 1.3cqw;
        fill: none;
        stroke: currentColor;
        stroke-width: 1;
        opacity: 0.7;
    }

    .nav {
        left: 19cqw;
        top: 1.4cqw;
        display: flex;
        gap: 1.4cqw;
        font-size: 2.7cqw;
        line-height: 1;
        opacity: 0.6;
    }
    .nav i { font-style: normal; }

    .address {
        left: 1.4cqw;
        top: 5.6cqw;
        width: 22.6cqw;
        height: 4.2cqw;
        display: flex;
        align-items: center;
        gap: 0.9cqw;
        padding: 0 1.4cqw;
        border-radius: var(--radius);
        background-color: var(--bar);
        color: var(--bar-ink);
        font-size: 1.55cqw;
        white-space: nowrap;
        overflow: hidden;
    }
    .address b {
        flex: none;
        width: 1.2cqw;
        height: 1.2cqw;
        border: 0.2cqw solid currentColor;
        border-radius: 50%;
        opacity: 0.6;
    }
    .address span {
        opacity: 0.75;
        overflow: hidden;
        text-overflow: ellipsis;
    }

    .pins {
        left: 1.4cqw;
        top: 11.2cqw;
        width: 22.6cqw;
        display: grid;
        grid-template-columns: repeat(var(--columns), 1fr);
        gap: 0.8cqw;
    }
    .pins i {
        height: 4.4cqw;
        display: flex;
        align-items: center;
        justify-content: center;
        border-radius: var(--radius);
        background-color: var(--tab);
        animation: pop 0.3s cubic-bezier(0.22, 1, 0.36, 1);
    }
    .pins img { width: 2.1cqw; height: 2.1cqw; }

    .tab {
        left: 1.4cqw;
        top: calc(11.4cqw + var(--rows) * 5.2cqw + var(--i) * 4.8cqw);
        width: 22.6cqw;
        height: 4.3cqw;
        display: flex;
        align-items: center;
        gap: 1.1cqw;
        padding: 0 1.3cqw;
        border-radius: var(--radius);
        font-size: 1.65cqw;
        white-space: nowrap;
        overflow: hidden;
    }
    .tab.active {
        color: var(--tab-ink);
        background-color: var(--tab);
        box-shadow: 0 0.1cqw 0.3cqw rgba(0, 0, 0, 0.12);
    }
    .tab b {
        flex: none;
        width: 1.8cqw;
        height: 1.8cqw;
        border-radius: 28%;
    }

    .page {
        left: 25.4cqw;
        top: 1.2cqw;
        width: 73.4cqw;
        height: calc(100cqh - 2.4cqw);
        border-radius: 1.5cqw;
        overflow: hidden;
        background-color: #fffdfb;
        color: #3a3029;
    }
    .dark .page {
        background-color: #23201d;
        color: #e6ddd5;
    }

    .top .tab {
        left: calc(10cqw + var(--pins) * 4.8cqw + var(--i) * 17cqw);
        top: 1cqw;
        width: 16.4cqw;
    }
    .top .pins {
        left: 10cqw;
        top: 1cqw;
        width: auto;
        display: flex;
    }
    .top .pins i { width: 4cqw; height: 4.3cqw; }
    .top .pins i:nth-child(n + 7) { display: none; }
    .top .nav { left: 2cqw; top: 6.6cqw; }
    .top .address { left: 8.4cqw; top: 6cqw; width: 90.2cqw; }
    .top .page {
        left: 1.2cqw;
        top: 11.2cqw;
        width: 97.6cqw;
        height: calc(100cqh - 12.4cqw);
    }

    /* On Windows the window buttons are at the top right, above the page. */
    .windows .lights { left: auto; right: 1.8cqw; top: 1.6cqw; }
    .windows:not(.top) .page { top: 4.4cqw; height: calc(100cqh - 5.6cqw); }
    .windows.top .pins { left: 2cqw; }
    .windows.top .tab {
        left: calc(2cqw + var(--pins) * 4.8cqw + var(--i) * 17cqw);
    }

    .sharp { border-radius: 3px; }
    .sharp .tab, .sharp .pins i, .sharp .address, .sharp .page { border-radius: 0.2cqw; }

    .content {
        height: 100%;
        display: flex;
        flex-direction: column;
        padding: 4cqw;
        gap: 2cqw;
        animation: content-in 0.35s cubic-bezier(0.22, 1, 0.36, 1);
    }
    @keyframes content-in {
        from { opacity: 0; transform: translateY(1.2cqw); }
    }

    .hero {
        flex: 1 1 40%;
        min-height: 0;
        overflow: hidden;
        border-radius: 1.4cqw;
    }
    .hero svg { width: 100%; height: 100%; display: block; }
    .sharp .hero { border-radius: 0; }
    .line {
        width: 46%;
        height: 1.5cqw;
        border-radius: 1cqw;
        background: currentColor;
        opacity: 0.16;
    }
    .line.wide { width: 70%; height: 2.2cqw; opacity: 0.3; }
    .cards {
        flex: 0 0 24%;
        display: grid;
        grid-template-columns: repeat(3, 1fr);
        gap: 2cqw;
    }
    .cards i, .tiles i {
        border-radius: 1.2cqw;
        background: currentColor;
        opacity: 0.09;
    }

    /* The quick bar: the page dims a little and stays where it is. */
    .quick {
        position: absolute;
        z-index: 1;
        top: 15%;
        left: 50%;
        width: 66%;
        padding: 0 0.9cqw 0.9cqw;
        border-radius: 2cqw;
        background: #fffdfb;
        box-shadow:
            0 0 0 0.12cqw rgba(60, 40, 25, 0.12),
            0 2cqw 5cqw -1cqw rgba(40, 20, 8, 0.45);
        transform: translateX(-50%);
        animation: drop 0.3s cubic-bezier(0.22, 1, 0.36, 1);
    }
    .dark .quick {
        background: #2f2b27;
        box-shadow:
            0 0 0 0.12cqw rgba(255, 240, 225, 0.12),
            0 2cqw 5cqw -1cqw rgba(0, 0, 0, 0.8);
    }
    .sharp .quick, .sharp .found { border-radius: 0.3cqw; }
    @keyframes drop {
        from { opacity: 0; transform: translate(-50%, -1.2cqw); }
    }
    .ask {
        display: flex;
        align-items: center;
        gap: 1.4cqw;
        height: 6.4cqw;
        padding: 0 1.2cqw;
        font-size: 2.1cqw;
    }
    .ask img {
        width: 2.8cqw;
        height: 2.8cqw;
        border-radius: 22%;
        animation: pop 0.3s cubic-bezier(0.22, 1, 0.36, 1);
    }
    .ask span { opacity: 0.6; }
    .found {
        display: flex;
        align-items: center;
        gap: 1.5cqw;
        height: 4.6cqw;
        padding: 0 1.4cqw;
        border-radius: 1.3cqw;
    }
    .found.first { background: rgba(221, 106, 34, 0.16); }
    .found b {
        flex: none;
        width: 1.9cqw;
        height: 1.9cqw;
        border-radius: 28%;
    }
    .found i {
        width: 46%;
        height: 1.1cqw;
        border-radius: 1cqw;
        background: currentColor;
        opacity: 0.28;
    }
    .found:last-child i { width: 34%; }

    .search, .ready, .import {
        align-items: center;
        justify-content: center;
        gap: 3cqw;
    }
    .caption, .welcome {
        font-size: 2cqw;
        opacity: 0.6;
    }
    .welcome {
        margin-top: -1.4cqw;
        font-size: 3.4cqw;
        letter-spacing: -0.02em;
        opacity: 0.9;
    }
    .engine { height: 12cqw; }
    .engine img {
        height: 100%;
        border-radius: 22%;
        animation: pop 0.3s cubic-bezier(0.22, 1, 0.36, 1);
    }
    @keyframes pop {
        from { opacity: 0; transform: scale(0.85); }
    }
    .searchbox {
        width: 62%;
        padding: 1.6cqw 2.4cqw;
        border-radius: 3cqw;
        font-size: 1.9cqw;
        background: rgba(127, 110, 95, 0.14);
    }
    .sharp .searchbox { border-radius: 0.3cqw; }
    .mark { color: #dd6a22; }
    .tiles { display: flex; gap: 1.8cqw; }
    .tiles i { width: 7cqw; height: 7cqw; }
    .tiles i.real {
        display: flex;
        align-items: center;
        justify-content: center;
        opacity: 1;
        background: rgba(127, 110, 95, 0.12);
    }
    .tiles img { width: 3.2cqw; height: 3.2cqw; border-radius: 22%; }

    .transfer {
        display: flex;
        align-items: center;
        gap: 3cqw;
    }
    .transfer img, .any {
        width: 13cqw;
        height: 13cqw;
        animation: pop 0.3s cubic-bezier(0.22, 1, 0.36, 1);
    }
    .any {
        border-radius: 23%;
        background: rgba(127, 110, 95, 0.25);
    }
    .trail { display: flex; gap: 1.6cqw; }
    .trail i {
        width: 1.4cqw;
        height: 1.4cqw;
        border-radius: 50%;
        background: #dd6a22;
        opacity: 0.35;
    }
    /* The dots only travel while things are being brought over. */
    .busy .trail i { animation: trail 1.1s ease-in-out infinite; }
    .done .trail i { opacity: 1; background: #3e9b62; }
    .trail i:nth-child(2) { animation-delay: 0.18s; }
    .trail i:nth-child(3) { animation-delay: 0.36s; }
    @keyframes trail {
        0%, 100% { opacity: 0.2; transform: translateX(-0.6cqw); }
        50% { opacity: 1; transform: translateX(0.6cqw); }
    }

    @media (max-width: 880px) {
        .stage { display: none; }
    }

    @media (prefers-reduced-motion: reduce) {
        .stage, .frame, .content, .engine img, .pins i, .trail i,
        .transfer img, .any, .quick, .ask img { animation: none !important; }
        .stage, .window { transition: none; }
        .window { --move: 0s; }
    }
</style>

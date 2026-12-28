<script lang="ts">
    // Wren: everything that isn't needed to get going. It opens over the
    // questions from any step and closes back to the same place.
    //   - What Wren connects to (Wren services), in plain words, with a
    //     switch for all of it and one for each part.
    //   - A password manager to install.
    //   - Corners, and whether sites may tint the tab bar.
    import { onMount } from "svelte";
    import { CardLink } from "@imput/helium-prism";
    import PreferenceToggle from "./PreferenceToggle.svelte";
    import PasswordManagerOption from "./PasswordManagerOption.svelte";
    import { preferences as pr } from "../lib/browser";
    import { platform } from "../lib/platform";
    import { passwordManagers } from "../lib/password-managers";
    import {
        corners, pickCorners, pickSiteTint, siteTint,
    } from "../lib/look";
    import { moreOpen, type MoreSection } from "../lib/onboarding-flow";

    const servicesEnabled = $derived($pr["services.enabled"]);
    const consented = $derived($pr["services.user_consented"]);
    const canInstall = $derived($pr["services.enabled"] && $pr["services.ext_proxy"]);

    const services = ([
        {
            title: "Extension downloads and updates",
            desc: "Wren fetches extensions for you through its own server, to protect your privacy. Off: you can't download or update extensions.",
            prefName: "services.ext_proxy",
            available: !platform.is.android,
        },
        {
            title: "Search shortcuts (!bangs)",
            desc: "Downloads a list of shortcuts, like !w for Wikipedia or !gh for GitHub. Off: they won't work.",
            prefName: "services.bangs",
            available: true,
        },
        {
            title: "Fresh ad-block lists",
            desc: "Downloads up-to-date lists for uBlock Origin through Wren's server. Off: the built-in lists only change when Wren is updated, and extra lists you add are fetched directly.",
            prefName: "services.ublock_assets",
            available: !platform.is.android,
        },
        {
            title: platform.is.linux
                ? "Automatic updates for Wren's parts" : "Automatic updates",
            desc: platform.is.linux
                ? "Wren checks for updates to its parts and installs them. Wren itself is updated by your system's package manager."
                : "Wren checks for updates to itself and its parts and installs them. Best left on, for security fixes.",
            prefName: "services.browser_updates",
            available: !platform.is.android,
        },
        {
            title: "Spell-check dictionaries",
            desc: "Downloads a dictionary when spell check needs one. Off: spell check won't work.",
            prefName: "services.spellcheck_files",
            available: !platform.is.android && !platform.is.macos,
        },
    ] as const).filter(service => service.available);

    const sections: { id: MoreSection; name: string }[] = [
        { id: "connections", name: "Connections" },
        { id: "passwords", name: "Passwords" },
        { id: "look", name: "Look" },
    ];

    let scroller: HTMLElement;
    const show = (id: MoreSection, smooth = true) => {
        moreOpen.set(id);
        const target = scroller?.querySelector<HTMLElement>(`#more-${id}`);
        if (target) {
            scroller.scrollTo({
                top: target.offsetTop - 12,
                behavior: smooth && !window.matchMedia(
                    "(prefers-reduced-motion: reduce)").matches
                    ? "smooth" : "instant",
            });
        }
    };
    const close = () => moreOpen.set(null);

    onMount(() => {
        if ($moreOpen && $moreOpen !== "connections") {
            show($moreOpen, false);
        }
    });
</script>

<svelte:window onkeydown={(event) => event.key === "Escape" && close()} />

<div class="more" role="dialog" aria-label="More options">
    <div class="top">
        <span>Nothing here is required</span>
        <button class="transparent quiet" onclick={close}>Close</button>
    </div>
    <div class="head">
        <h2>More options</h2>
        <div class="pills" role="tablist" aria-label="Sections">
            {#each sections as section}
                <button
                    class="pill"
                    class:selected={$moreOpen === section.id}
                    role="tab"
                    aria-selected={$moreOpen === section.id}
                    onclick={() => show(section.id)}
                >{section.name}</button>
            {/each}
        </div>
    </div>

    <div class="scrollable-page" bind:this={scroller}>
        <div class="page-content">
            <section id="more-connections">
                <h3>What Wren connects to</h3>
                <p class="hint">
                    Wren has a small set of its own services. They are on unless you switch them off here.
                    {consented
                        ? "Changes apply right away."
                        : "Wren doesn't use any of them until you continue past “Bring your things”."}
                </p>
                <div class="toggles">
                    <PreferenceToggle
                        title="Let Wren connect to Wren services"
                        desc="They handle extension downloads, search shortcuts, ad-block list updates and browser updates. Off: none of those work, and Wren makes no web requests of its own."
                        prefName="services.enabled"
                    />
                    {#each services as service (service.prefName)}
                        <PreferenceToggle
                            title={service.title}
                            desc={service.desc}
                            prefName={service.prefName}
                            disabled={!servicesEnabled}
                        />
                    {/each}
                    {#if !platform.is.android}
                        <div inert={!servicesEnabled} class:inactive={!servicesEnabled}>
                            <CardLink
                                title="Use your own server"
                                desc="If you run your own copy of Wren services, you can point Wren at it in Settings."
                                href="chrome://settings/privacy/services"
                                disabled={!servicesEnabled}
                            />
                        </div>
                    {/if}
                </div>
            </section>

            <section id="more-passwords">
                <h3>A password manager</h3>
                <p class="hint">
                    Wren doesn't save passwords itself. You can install a password manager now, or later from the Web Store.
                </p>
                {#if canInstall}
                    <div class="managers">
                        {#each Object.entries(passwordManagers) as [id, info]}
                            {#if !info.platforms || info.platforms.includes(platform.name)}
                                <PasswordManagerOption {id} {info} />
                            {/if}
                        {/each}
                    </div>
                {:else}
                    <p class="hint note">
                        Installing one needs “Extension downloads and updates” switched on, under Connections.
                    </p>
                {/if}
            </section>

            <section id="more-look">
                <h3>Look</h3>
                <div>
                    <div class="section-title">Corners</div>
                    <div class="pills">
                        <button class="pill" class:selected={$corners}
                            aria-pressed={$corners}
                            onclick={() => pickCorners(true)}>Rounded</button>
                        <button class="pill" class:selected={!$corners}
                            aria-pressed={!$corners}
                            onclick={() => pickCorners(false)}>Sharp</button>
                    </div>
                </div>
                <div>
                    <div class="section-title">Let sites tint the tab bar?</div>
                    <div class="options" role="radiogroup" aria-label="Site tint">
                        <button class="choice option"
                            class:selected={$siteTint === true}
                            role="radio" aria-checked={$siteTint === true}
                            onclick={() => pickSiteTint(true)}>
                            <span class="ring"></span>
                            <span class="words">
                                <b>Take on the site's colour</b>
                                <span>The bar picks up each site's colour as you browse.</span>
                            </span>
                        </button>
                        <button class="choice option"
                            class:selected={$siteTint === false}
                            role="radio" aria-checked={$siteTint === false}
                            onclick={() => pickSiteTint(false)}>
                            <span class="ring"></span>
                            <span class="words">
                                <b>Keep my theme's colour</b>
                                <span>The bar stays the colour you picked.</span>
                            </span>
                        </button>
                    </div>
                </div>
            </section>
        </div>
    </div>

    <div class="bar">
        <button class="primary done" onclick={close}>Done</button>
    </div>
</div>

<style>
    .more {
        position: absolute;
        inset: 0;
        z-index: 3;
        display: flex;
        flex-direction: column;
        background: var(--column-bg);
        animation: more-in 0.28s cubic-bezier(0.22, 1, 0.36, 1);
    }
    @keyframes more-in {
        from { opacity: 0; transform: translateY(14px); }
    }

    /* The same heights as a step's top bar and title, so opening this
       doesn't move the eye. */
    .top {
        flex: none;
        height: 68px;
        padding: 0 26px 10px 32px;
        display: flex;
        align-items: flex-end;
        justify-content: space-between;
    }
    .top span {
        height: 32px;
        display: flex;
        align-items: center;
        font-size: 13px;
        color: var(--secondary);
    }
    .head {
        flex: none;
        padding: 14px 32px 12px;
        display: flex;
        flex-direction: column;
        gap: 14px;
        box-shadow: inset 0 -1px 0 var(--edge);
    }
    h2 {
        margin: 0;
        font-size: 28px;
        line-height: 33px;
        font-weight: 450;
        letter-spacing: -0.6px;
    }

    .scrollable-page {
        position: relative;
        flex: 1;
        min-height: 0;
        height: auto;
        padding-top: 6px;
        scroll-behavior: auto;
    }
    .page-content {
        margin-top: 12px;
        gap: 30px;
    }
    section {
        display: flex;
        flex-direction: column;
        gap: 12px;
    }
    h3 {
        margin: 0;
        font-size: 17px;
        font-weight: 550;
        color: var(--primary);
    }
    .toggles,
    .managers {
        display: flex;
        flex-direction: column;
        gap: 8px;
    }
    .inactive { opacity: 0.5; }
    .note {
        padding: 12px 14px;
        border-radius: 13px;
        background: var(--fill);
    }
    #more-look { padding-bottom: 40vh; }

    .bar {
        flex: none;
        height: 84px;
        padding: 0 32px;
        display: flex;
        align-items: center;
        box-shadow: inset 0 1px 0 var(--edge);
    }
    .done {
        height: 40px;
        min-width: 124px;
        padding-inline: 22px;
        border-radius: 20px;
        justify-content: center;
        font-weight: 550;
    }

    @media (prefers-reduced-motion: reduce) {
        .more { animation: none; }
    }
</style>

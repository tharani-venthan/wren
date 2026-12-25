// Wren: the sites setup offers to pin, as in Ardia. They become tiles at the
// top of the sidebar when setup is finished.
import { get, writable } from "svelte/store";
import { SvelteSet } from "svelte/reactivity";

export const apps = [
    { id: "gmail", name: "Gmail", url: "https://mail.google.com/" },
    { id: "calendar", name: "Calendar", url: "https://calendar.google.com/" },
    { id: "slack", name: "Slack", url: "https://app.slack.com/" },
    { id: "notion", name: "Notion", url: "https://www.notion.so/" },
    { id: "figma", name: "Figma", url: "https://www.figma.com/" },
    { id: "github", name: "GitHub", url: "https://github.com/" },
    { id: "linear", name: "Linear", url: "https://linear.app/" },
    { id: "docs", name: "Docs", url: "https://docs.google.com/" },
    { id: "drive", name: "Drive", url: "https://drive.google.com/" },
    { id: "outlook", name: "Outlook", url: "https://outlook.office.com/mail/" },
    { id: "youtube", name: "YouTube", url: "https://www.youtube.com/" },
    { id: "spotify", name: "Spotify", url: "https://open.spotify.com/" },
] as const;

export const pickedApps = writable(new SvelteSet<string>());

export const pinPickedApps = () => {
    const picked = get(pickedApps);
    const urls = apps.filter(app => picked.has(app.id)).map(app => app.url);
    if (urls.length) {
        chrome.send("pinApps", [urls]);
    }
};

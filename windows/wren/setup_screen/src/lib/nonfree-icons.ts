type FileMap = Record<string, string>;

const mapFromGlob = (files: FileMap): FileMap => {
    const map: FileMap = {};
    for (const [path, url] of Object.entries(files)) {
        const basename = path.split("/").pop()!.split(".")[0].toLowerCase();
        map[basename] = url;
    }
    return map;
}

export const searchEngineIcons = {
    ...mapFromGlob(
        import.meta.glob(
            "../../node_modules/nonfree-icons/search-engines/*.svg",
            { eager: true, query: '?url', import: 'default' }
        )
    ),
    // Wren: the AI assistants, from Ardia.
    ...mapFromGlob(
        import.meta.glob(
            "../assets/assistants/*.png",
            { eager: true, query: '?url', import: 'default' }
        )
    ),
};

// Wren: the sites that setup can pin, from Ardia.
export const siteIcons = mapFromGlob(
    import.meta.glob(
        "../assets/sites/*.png",
        { eager: true, query: '?url', import: 'default' }
    )
);

export const browserIcons = mapFromGlob(
    import.meta.glob(
        "../../node_modules/nonfree-icons/browsers/*.avif",
        { eager: true, query: '?url', import: 'default' }
    )
);

export const passwordManagerIcons = mapFromGlob(
    import.meta.glob(
        "../../node_modules/nonfree-icons/password-managers/*.avif",
        { eager: true, query: '?url', import: 'default' }
    )
);

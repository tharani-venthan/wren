// Signs a new version and writes the lists that Wren reads to find it.
//   node lists.mjs --dir <folder with the files> --url <where they can be downloaded>
//                  --key <file with the secret key> --out <folder for the lists>
//                  [--android-code <number>] [--notes <web address>] [--only mac,windows,android]
// The secret key is not in this repository. Wren only takes an update that was
// signed with it, wherever the file came from.
import { createHash, createPrivateKey, createPublicKey, sign, verify } from "node:crypto";
import { existsSync, mkdirSync, readFileSync, readdirSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { parseArgs } from "node:util";

// The public half, as built into the Mac and Windows apps (chrome/updater/*.gni).
const PUBLIC_KEY = "EZU3jEETCvRAexcLj+ZjFTL1AMpa/wKR/KRQLPdC3eU=";

const { values: args } = parseArgs({ options: {
    dir: { type: "string" }, url: { type: "string" }, key: { type: "string" },
    out: { type: "string" }, "android-code": { type: "string" },
    notes: { type: "string" }, only: { type: "string", default: "mac,windows,android" },
} });
const stop = message => { console.error(message); process.exit(1); };
for (const name of ["dir", "url", "out"]) if (!args[name]) stop(`--${name} is missing`);

const only = new Set(args.only.split(","));
const escape = text => text.replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);
const parts = version => version.split(".").map(Number);
const newer = (a, b) => {
    const [x, y] = [parts(a), parts(b)];
    for (let i = 0; i < Math.max(x.length, y.length); i++) {
        if ((x[i] ?? 0) !== (y[i] ?? 0)) return (x[i] ?? 0) > (y[i] ?? 0);
    }
    return false;
};
const find = pattern => {
    const found = readdirSync(args.dir).map(name => name.match(pattern)).filter(Boolean);
    if (found.length !== 1) stop(`expected one file like ${pattern} in ${args.dir}, found ${found.length}`);
    return { name: found[0][0], version: found[0][1], data: readFileSync(join(args.dir, found[0][0])) };
};

let privateKey;
const signature = data => {
    if (!privateKey) {
        if (!args.key) stop("--key is missing");
        const seed = Buffer.from(readFileSync(args.key, "utf8").trim(), "base64");
        if (seed.length !== 32) stop("the key file doesn't hold a key");
        privateKey = createPrivateKey({ format: "der", type: "pkcs8",
            key: Buffer.concat([Buffer.from("302e020100300506032b657004220420", "hex"), seed]) });
        const mine = createPublicKey(privateKey).export({ format: "der", type: "spki" }).subarray(-32);
        if (mine.toString("base64") !== PUBLIC_KEY) stop("this is not the key that Wren trusts");
    }
    const made = sign(null, data, privateKey);
    if (!verify(null, data, createPublicKey(privateKey), made)) stop("the signature doesn't check out");
    return made.toString("base64");
};

const address = name => new URL(encodeURIComponent(name), args.url.endsWith("/") ? args.url : args.url + "/").href;
const write = (path, text, version, before) => {
    const file = join(args.out, path);
    if (existsSync(file)) {
        const old = readFileSync(file, "utf8").match(before)?.[1];
        if (old && newer(old, version)) stop(`${path} already lists ${old}, which is newer than ${version}`);
    }
    mkdirSync(dirname(file), { recursive: true });
    writeFileSync(file, text);
    console.log(`${path}: ${version}`);
};

const feed = (file, extra, os) => `<?xml version="1.0" encoding="utf-8"?>
<rss version="2.0" xmlns:sparkle="http://www.andymatuschak.org/xml-namespaces/sparkle">
  <channel>
    <title>Wren</title>
    <item>
      <title>Wren ${file.version}</title>
      <pubDate>${new Date().toUTCString()}</pubDate>${args.notes ? `
      <link>${escape(args.notes)}</link>` : ""}
      <sparkle:version>${file.version}</sparkle:version>
      <sparkle:shortVersionString>${file.version}</sparkle:shortVersionString>${extra}
      <enclosure url="${escape(address(file.name))}" length="${file.data.length}" type="application/octet-stream"${os} sparkle:edSignature="${signature(file.data)}" />
    </item>
  </channel>
</rss>
`;
const listed = /<sparkle:version>([\d.]+)</;
if (only.has("mac")) {
    const file = find(/^Wren-([\d.]+)-mac-arm64\.dmg$/);
    write("mac/appcast-arm64.xml", feed(file, "\n      <sparkle:minimumSystemVersion>13.0</sparkle:minimumSystemVersion>", ""), file.version, listed);
}
if (only.has("windows")) {
    const file = find(/^Wren-([\d.]+)-windows-x64-update\.exe$/);
    write("win/appcast.xml", feed(file, "", ' sparkle:os="windows-x64"'), file.version, listed);
}
if (only.has("android")) {
    const file = find(/^Wren-([\d.]+)-android\.apk$/);
    const code = Number(args["android-code"]);
    if (!Number.isInteger(code) || code < 1) stop("--android-code is missing");
    write("android/latest.json", JSON.stringify({ version: file.version, code, url: address(file.name),
        sha256: createHash("sha256").update(file.data).digest("hex"), size: file.data.length }, null, 2) + "\n", String(code), /"code": (\d+)/);
}

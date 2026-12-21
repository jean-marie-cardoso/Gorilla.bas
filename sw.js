const SHELL_CACHE_NAME = "gorillas-shell-v35";
const RUNTIME_CACHE_NAME = "gorillas-pygbag-0.9.3-cp312";
const APP_SHELL = [
    "./",
    "./index.html",
    "./manifest.webmanifest",
    "./mobile-shell.css?v=35",
    "./mobile-shell.js?v=35",
    "./favicon.png",
    "./icon-192.png",
    "./apple-touch-icon.png",
    "./gorilla.version.web.tar.gz?v=qbasic-deluxe-35",
];

function isRuntimeAsset(url) {
    if (url.origin === "https://pygame-web.github.io") {
        return url.pathname.startsWith("/cdn/");
    }
    return (
        url.origin === "https://cdnjs.cloudflare.com"
        && url.pathname.includes("/BrowserFS/2.0.0/")
    );
}

function isVersionedAppAsset(url) {
    return (
        url.origin === self.location.origin
        && (
            url.searchParams.has("v")
            || url.pathname.endsWith("/gorilla.version.web.tar.gz")
        )
    );
}

self.addEventListener("install", (event) => {
    event.waitUntil(
        caches.open(SHELL_CACHE_NAME)
            .then((cache) => cache.addAll(APP_SHELL))
            .then(() => self.skipWaiting()),
    );
});

self.addEventListener("activate", (event) => {
    event.waitUntil(
        caches.keys()
            .then((keys) => Promise.all(
                keys
                    .filter((key) => (
                        (key.startsWith("gorillas-shell-") && key !== SHELL_CACHE_NAME)
                        || (key.startsWith("gorillas-pygbag-") && key !== RUNTIME_CACHE_NAME)
                    ))
                    .map((key) => caches.delete(key)),
            ))
            .then(() => self.clients.claim()),
    );
});

self.addEventListener("fetch", (event) => {
    if (event.request.method !== "GET") return;
    const url = new URL(event.request.url);

    if (isRuntimeAsset(url)) {
        event.respondWith(
            caches.open(RUNTIME_CACHE_NAME).then(async (cache) => {
                const cached = await cache.match(event.request);
                if (cached) return cached;
                const response = await fetch(event.request);
                if (response.ok || response.type === "opaque") {
                    await cache.put(event.request, response.clone());
                }
                return response;
            }),
        );
        return;
    }

    if (isVersionedAppAsset(url)) {
        event.respondWith(
            caches.open(SHELL_CACHE_NAME).then(async (cache) => {
                const cached = await cache.match(event.request);
                if (cached) return cached;
                const response = await fetch(event.request);
                if (response.ok) {
                    await cache.put(event.request, response.clone());
                }
                return response;
            }),
        );
        return;
    }

    if (url.origin !== self.location.origin) return;

    event.respondWith(
        fetch(event.request)
            .then((response) => {
                if (response.ok) {
                    const copy = response.clone();
                    caches.open(SHELL_CACHE_NAME).then((cache) => cache.put(event.request, copy));
                }
                return response;
            })
            .catch(() => caches.match(event.request)),
    );
});

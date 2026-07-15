async function loadHeader() {

    const placeholder =
        document.getElementById("site-header");

    if (!placeholder)
        return;

    const response =
        await fetch("/components/header.html");

    placeholder.outerHTML =
        await response.text();

    const script =
        document.createElement("script");

    script.type = "module";

    script.src =
        "/components/header.js";

    document.body.appendChild(script);

}

document.addEventListener(
    "DOMContentLoaded",
    loadHeader
);
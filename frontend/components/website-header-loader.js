import { initialiseHeader } from './website-header.js';

async function load() {
  const host = document.getElementById('website-header');
  if (!host) return;
  const template = await fetch(new URL('./website-header.html', import.meta.url)).then((response) => {
    if (!response.ok) throw new Error(`Unable to load website header: ${response.status}`);
    return response.text();
  });
  host.innerHTML = template;
  initialiseHeader(host);
}

load().catch((error) => console.error(error));

import { initialiseHeader } from './app-header.js';

async function load() {
  const host = document.getElementById('app-header');
  if (!host) return;
  const template = await fetch(new URL('./app-header.html', import.meta.url)).then((response) => {
    if (!response.ok) throw new Error(`Unable to load application header: ${response.status}`);
    return response.text();
  });
  host.innerHTML = template;
  initialiseHeader(host);
}

load().catch((error) => console.error(error));

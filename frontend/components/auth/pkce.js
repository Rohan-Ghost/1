const encoder = new TextEncoder();
function base64Url(bytes) { let binary = ''; bytes.forEach((byte) => { binary += String.fromCharCode(byte); }); return btoa(binary).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/g, ''); }
export function randomValue(bytes = 32) { const value = new Uint8Array(bytes); crypto.getRandomValues(value); return base64Url(value); }
export async function createPkce() { const verifier = randomValue(64); const digest = await crypto.subtle.digest('SHA-256', encoder.encode(verifier)); return { verifier, challenge: base64Url(new Uint8Array(digest)), state: randomValue(), nonce: randomValue() }; }

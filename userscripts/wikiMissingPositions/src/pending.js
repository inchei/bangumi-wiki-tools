const pendingByWindow = new Map();
let listening = false;

function onRequest(e) {
  if (!e.data || e.data.type !== 'bgm_mp_request') return;
  const data = pendingByWindow.get(e.source);
  if (!data) return;
  e.source.postMessage({ type: 'bgm_mp_data', data }, '*');
  pendingByWindow.delete(e.source);
}

export function openNewPerson(pending, personName) {
  if (!listening) {
    listening = true;
    window.addEventListener('message', onRequest);
  }
  const win = window.open(`/person/new?name=${encodeURIComponent(personName)}&bgm_mp=1`);
  if (win) pendingByWindow.set(win, JSON.stringify(pending));
}

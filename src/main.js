import './styles.css';
import { StadiumViewer } from './viewer/StadiumViewer.js';
import { SeatPicker } from './ui/SeatPicker.js';
import { loadIndex } from './stadium/loadStadium.js';

/**
 * Point d'entrée de la page de démonstration.
 * Lien profond : #stade=<id>&place=<Tribune>/<Bloc>/<Rang>/<Numéro>
 */
const app = document.getElementById('app');
const loading = document.getElementById('loading');
const viewer = new StadiumViewer(document.getElementById('viewport'), { crowd: false });
window.stadiumViewer = viewer; // pratique pour l'intégration / le débogage

function readHash() {
  const p = new URLSearchParams(location.hash.slice(1));
  return { stadium: p.get('stade'), seat: p.get('place') };
}

function writeHash(stadium, seat) {
  const p = new URLSearchParams();
  if (stadium) p.set('stade', stadium);
  if (seat) p.set('place', seat);
  history.replaceState(null, '', `#${p.toString().replace(/%2F/g, '/')}`);
}

async function open(entry, seat) {
  loading.hidden = false;
  loading.textContent = `Chargement de ${entry.name}…`;
  try {
    await viewer.load(entry);
    writeHash(entry.id, null);
    if (seat) viewer.selectSeat(seat);
  } catch (err) {
    console.error(err);
    loading.textContent = `Erreur : ${err.message}`;
    return;
  }
  loading.hidden = true;
}

const stadiums = await loadIndex();
const picker = new SeatPicker(app, viewer, stadiums);
picker.onStadium = (entry) => open(entry);
viewer.addEventListener('progress', (e) => { loading.textContent = `Chargement du modèle… ${Math.round(e.detail * 100)} %`; });
viewer.addEventListener('seat', (e) => writeHash(viewer.entry?.id, e.detail.key));

const h = readHash();
const first = stadiums.find((s) => s.id === h.stadium) ?? stadiums[0];
if (first) await open(first, h.seat);

window.addEventListener('keydown', (e) => {
  if (e.target.closest?.('select, input[type="range"], input[type="text"]')) return;
  if (e.key === 'Escape') viewer.overview();
  const nav = { ArrowLeft: 'left', ArrowRight: 'right', ArrowUp: 'front', ArrowDown: 'back' }[e.key];
  if (nav && viewer.selected && viewer.rig.mode === 'seat') {
    e.preventDefault();
    app.querySelector(`[data-nav="${nav}"]`)?.click();
  }
});

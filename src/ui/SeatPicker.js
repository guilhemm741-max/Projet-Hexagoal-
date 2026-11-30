/**
 * Panneau de sélection : stade → tribune → bloc → rang → place,
 * fiche de la place, navigation entre places et réglages de la vue.
 * Ne dépend que de l'API publique de StadiumViewer.
 */
const $ = (sel, root = document) => root.querySelector(sel);

function fillSelect(select, items, placeholder) {
  select.innerHTML = '';
  const ph = document.createElement('option');
  ph.value = '';
  ph.textContent = placeholder;
  select.appendChild(ph);
  for (const { value, label } of items) {
    const o = document.createElement('option');
    o.value = value;
    o.textContent = label;
    select.appendChild(o);
  }
  select.disabled = items.length === 0;
}

export class SeatPicker {
  constructor(root, viewer, stadiums) {
    this.root = root;
    this.viewer = viewer;
    this.stadiums = stadiums;
    this.el = {
      stadium: $('#sel-stadium', root),
      tribune: $('#sel-tribune', root),
      block: $('#sel-block', root),
      row: $('#sel-row', root),
      seat: $('#sel-seat', root),
      info: $('#seat-info', root),
      analysis: $('#seat-analysis', root),
      overview: $('#btn-overview', root),
      view: $('#btn-view', root),
      crowd: $('#chk-crowd', root),
      fov: $('#rng-fov', root),
      fovValue: $('#fov-value', root),
      nav: root.querySelectorAll('[data-nav]'),
      seatTools: $('#seat-tools', root),
      reset: $('#btn-reset-look', root),
      count: $('#stadium-count', root),
    };
    fillSelect(this.el.stadium, stadiums.map((s) => ({ value: s.id, label: s.name })), 'Choisir un stade');
    this._bind();
  }

  _bind() {
    const { el, viewer } = this;
    el.stadium.addEventListener('change', () => {
      const entry = this.stadiums.find((s) => s.id === el.stadium.value);
      if (entry) this.onStadium?.(entry);
    });
    el.tribune.addEventListener('change', () => {
      if (el.tribune.value) viewer.selectTribune(el.tribune.value);
      else viewer.clearSelection();
    });
    el.block.addEventListener('change', () => {
      if (el.block.value) viewer.selectBlock(el.tribune.value, el.block.value);
      else if (el.tribune.value) viewer.selectTribune(el.tribune.value);
    });
    el.row.addEventListener('change', () => this._fillSeats());
    el.seat.addEventListener('change', () => {
      if (el.seat.value) viewer.selectSeat(el.seat.value);
    });
    el.overview.addEventListener('click', () => viewer.overview());
    el.view.addEventListener('click', () => { if (viewer.selected) viewer.selectSeat(viewer.selected.key); });
    el.reset.addEventListener('click', () => viewer.rig.resetLook());
    el.crowd.addEventListener('change', () => viewer.setCrowd(el.crowd.checked));
    el.fov.addEventListener('input', () => viewer.setSeatFov(Number(el.fov.value)));
    viewer.rig.addEventListener('fov', (e) => {
      el.fov.value = Math.round(e.detail);
      el.fovValue.textContent = `${Math.round(e.detail)}°`;
    });
    el.nav.forEach((b) => b.addEventListener('click', () => {
      const s = viewer.selected;
      if (!s) return;
      const idx = viewer.index;
      const next = {
        left: () => idx.neighbour(s, -1),
        right: () => idx.neighbour(s, 1),
        front: () => idx.rowStep(s, -1),
        back: () => idx.rowStep(s, 1),
      }[b.dataset.nav]();
      if (next) viewer.selectSeat(next.key);
    }));

    viewer.addEventListener('loaded', (e) => this._onLoaded(e.detail.layout));
    viewer.addEventListener('tribune', (e) => this._syncTribune(e.detail.id));
    viewer.addEventListener('block', (e) => { this._syncTribune(e.detail.tribune.id); this._syncBlock(e.detail.block.id); });
    viewer.addEventListener('seat', (e) => this._onSeat(e.detail));
    viewer.addEventListener('analysis', (e) => this._onAnalysis(e.detail));
    viewer.addEventListener('mode', (e) => this.root.classList.toggle('in-seat', e.detail === 'seat'));
  }

  _onLoaded(layout) {
    const { el } = this;
    el.stadium.value = layout.id ?? this.viewer.entry?.id ?? '';
    el.count.textContent = `${layout.tribunes.length} tribunes · ${layout.seatCount.toLocaleString('fr-FR')} places`;
    fillSelect(el.tribune, layout.tribunes.map((t) => ({ value: t.id, label: t.name })), 'Tribune…');
    fillSelect(el.block, [], 'Bloc…');
    fillSelect(el.row, [], 'Rang…');
    fillSelect(el.seat, [], 'Place…');
    el.info.innerHTML = '<p class="muted">Cliquez sur une tribune puis sur un siège, ou utilisez les listes ci-dessus.</p>';
    el.analysis.innerHTML = '';
    el.seatTools.hidden = true;
  }

  _syncTribune(id) {
    const { el, viewer } = this;
    if (el.tribune.value !== id) el.tribune.value = id;
    const t = viewer.index.tribune(id);
    if (el.block.dataset.tribune !== id) {
      el.block.dataset.tribune = id;
      const multiTier = (t.tiers?.length ?? 0) > 1;
      fillSelect(el.block, t.blocks.map((b) => ({
        value: b.id,
        label: multiTier ? `${b.name} — ${t.tiers[b.tier]?.name ?? ''}` : b.name,
      })), 'Bloc…');
      fillSelect(el.row, [], 'Rang…');
      fillSelect(el.seat, [], 'Place…');
    }
  }

  _syncBlock(id) {
    const { el, viewer } = this;
    if (el.block.value !== id) el.block.value = id;
    const b = viewer.index.block(el.tribune.value, id);
    if (el.row.dataset.block !== `${el.tribune.value}/${id}`) {
      el.row.dataset.block = `${el.tribune.value}/${id}`;
      fillSelect(el.row, b.rows.map((r) => ({ value: r.label, label: `Rang ${r.label}` })), 'Rang…');
      fillSelect(el.seat, [], 'Place…');
    }
  }

  _fillSeats() {
    const { el, viewer } = this;
    const b = viewer.index.block(el.tribune.value, el.block.value);
    const row = b?.rows.find((r) => r.label === el.row.value);
    if (!row) { fillSelect(el.seat, [], 'Place…'); return; }
    fillSelect(el.seat, row.seats.map((s) => ({
      value: `${el.tribune.value}/${b.id}/${row.label}/${s.n}`,
      label: `Place ${s.n}`,
    })), 'Place…');
  }

  _onSeat(info) {
    const { el } = this;
    this._syncTribune(info.tribune.id);
    this._syncBlock(info.block);
    if (el.row.value !== info.row) { el.row.value = info.row; this._fillSeats(); }
    el.seat.value = info.key;
    el.seatTools.hidden = false;
    const fmt = (x, d = 1) => x.toLocaleString('fr-FR', { maximumFractionDigits: d, minimumFractionDigits: d });
    el.info.innerHTML = `
      <div class="seat-id">
        <span><small>Tribune</small>${escape(info.tribune.name)}</span>
        <span><small>Bloc</small>${escape(info.block)}</span>
        <span><small>Rang</small>${escape(info.row)}</span>
        <span><small>Place</small>${info.seat}</span>
      </div>
      ${info.tier ? `<p class="muted">${escape(info.tier)}</p>` : ''}
      <dl class="metrics">
        <div><dt>Distance au centre</dt><dd>${fmt(info.distanceToCenter)} m</dd></div>
        <div><dt>Distance au terrain</dt><dd>${fmt(info.distanceToPitch)} m</dd></div>
        <div><dt>Hauteur des yeux</dt><dd>${fmt(info.eyeHeight)} m</dd></div>
        <div><dt>Angle de vue</dt><dd>${fmt(info.viewAngle)}°</dd></div>
      </dl>`;
    el.analysis.innerHTML = '<p class="muted">Analyse de la visibilité…</p>';
    this._showPhoto(info.photo);
  }

  /** Vignette du rendu photoréaliste le plus proche + visionneuse plein écran. */
  _showPhoto(photo) {
    let box = this.root.querySelector('#photo-view');
    if (!box) {
      box = document.createElement('section');
      box.id = 'photo-view';
      this.el.analysis.after(box);
    }
    if (!photo) { box.innerHTML = ''; return; }
    const far = photo.distance > 8 ? ` (point de vue à ${photo.distance.toFixed(0)} m)` : '';
    box.innerHTML = `
      <button class="photo-thumb" title="Afficher en grand">
        <img src="${photo.thumbUrl}" alt="Vue photoréaliste depuis la place ${escape(photo.seat)}" loading="lazy" />
        <span>Vue photoréaliste${escape(far)}</span>
      </button>`;
    box.querySelector('button').addEventListener('click', () => this._openLightbox(photo));
  }

  _openLightbox(photo) {
    const views = this.viewer.photoViews;
    let i = Math.max(0, views.findIndex((v) => v.file === photo.file));
    const lb = document.createElement('div');
    lb.className = 'lightbox';
    lb.innerHTML = `<img alt="" /><div class="lb-bar">
        <button data-d="-1" aria-label="Vue précédente">‹</button>
        <span class="lb-caption"></span>
        <button data-d="1" aria-label="Vue suivante">›</button>
        <button class="lb-close" aria-label="Fermer">✕</button></div>`;
    const img = lb.querySelector('img');
    const cap = lb.querySelector('.lb-caption');
    const show = () => { img.src = views[i].url; cap.textContent = `Place ${views[i].seat} — ${i + 1}/${views.length}`; };
    lb.addEventListener('click', (e) => {
      const d = e.target.dataset?.d;
      if (d) { i = (i + Number(d) + views.length) % views.length; show(); }
      else if (e.target === lb || e.target.classList.contains('lb-close')) lb.remove();
    });
    const key = (e) => {
      if (!document.body.contains(lb)) { window.removeEventListener('keydown', key, true); return; }
      if (e.key === 'Escape') { lb.remove(); e.stopPropagation(); }
      if (e.key === 'ArrowRight') { i = (i + 1) % views.length; show(); e.stopPropagation(); }
      if (e.key === 'ArrowLeft') { i = (i - 1 + views.length) % views.length; show(); e.stopPropagation(); }
    };
    window.addEventListener('keydown', key, true);
    show();
    document.body.appendChild(lb);
  }

  _onAnalysis(a) {
    const pct = Math.round(a.visibleShare * 100);
    const obs = a.obstacles.filter((o) => o.share >= 0.01)
      .map((o) => `<li>${escape(o.label)} : ${Math.round(o.share * 100)} % du terrain masqué</li>`).join('');
    this.el.analysis.innerHTML = `
      <div class="visibility"><div class="bar"><span style="width:${pct}%"></span></div><strong>${pct} %</strong> du terrain visible</div>
      ${obs ? `<ul class="obstacles">${obs}</ul>` : '<p class="muted">Aucun obstacle significatif.</p>'}`;
  }
}

function escape(s) {
  return String(s).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
}

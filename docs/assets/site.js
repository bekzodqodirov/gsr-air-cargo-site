/* GSR Air Cargo: calculator, lead form, copy buttons. No dependencies.
   Bulk air cargo only (from C.min kg). Rates come from config.TIERS; while it is empty the calculator
   shows the chargeable weight and the manager quotes the price. */
{
const cfgEl = document.getElementById('cfg');
const C = cfgEl ? JSON.parse(cfgEl.textContent) : null;
const $ = id => document.getElementById(id);

if (C) {
  const T = C.t;
  const nf1 = new Intl.NumberFormat(C.loc, {maximumFractionDigits: 1});
  const nf2 = new Intl.NumberFormat(C.loc, {maximumFractionDigits: 2});
  const money = (v, nf) => {
    const s = (nf || nf1).format(Math.round(v * 100) / 100);
    return C.cur === 'pre' ? '$' + s : s + ' $';
  };
  const kgf = v => nf1.format(Math.round(v * 10) / 10) + ' ' + T.kg;
  const tgLink = text => 'https://t.me/' + C.tg + '?text=' + encodeURIComponent(text);
  const val = (id) => {
    const el = $(id);
    if (!el) return 0;
    const v = parseFloat(String(el.value).replace(/\s/g, '').replace(',', '.'));
    return isFinite(v) ? v : 0;
  };
  const radio = (name, def) => {
    const r = document.querySelector('input[name="' + name + '"]:checked');
    return r ? r.value : def;
  };
  const esc = s => String(s).replace(/[&<>"']/g, ch => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[ch]));
  /* wholesale rate for this chargeable weight, or null when the owner has not published rates (or the batch is under the minimum) */
  const rateFor = (cat, cw) => {
    if (!C.tiers || !C.tiers.length || cw < C.min) return null;
    let r = null;
    C.tiers.forEach(t => { if (cw >= t[0]) r = t[1][cat]; });
    return r;
  };

  /* calculator */
  const form = $('calc');
  if (form) {
    const defs = {kg: '350', n: '12', L: '60', W: '50', H: '40', val: '5000'};
    const calc = () => {
      const cat = radio('cat', 'o');
      const kg = Math.max(0, val('kg'));
      const n = Math.max(1, Math.round(val('n')) || 1);
      const L = Math.max(0, val('L')), W = Math.max(0, val('W')), H = Math.max(0, val('H'));
      const vol = L * W * H / C.vdiv * n;
      const cw = Math.max(kg, vol);
      const rate = rateFor(cat, cw);
      const ex = [];
      if ($('xph') && $('xph').checked) ex.push([T.photo, n * 1]);
      if ($('xrp') && $('xrp').checked) ex.push([T.repack, kg * 0.4]);
      if ($('xck') && $('xck').checked) ex.push([T.check, kg * 1]);
      const insOn = $('xin') && $('xin').checked;
      if ($('valbox')) $('valbox').hidden = !insOn;
      if (insOn) ex.push([T.ins, Math.max(0, val('val')) * 0.005]);
      const exSum = ex.reduce((s, e) => s + e[1], 0);
      const dims = nf1.format(L) + '×' + nf1.format(W) + '×' + nf1.format(H);
      const rows = [
        [T.actual, kgf(kg)],
        [T.vol + ' (' + dims + ' ÷ ' + nf1.format(C.vdiv) + ' × ' + n + ')', kgf(vol)],
        [T.charge, kgf(cw), 's']
      ];
      let head, big, eta, tot = 0;
      if (rate !== null) {
        const fr = cw * rate;
        tot = fr + exSum;
        rows.push([T.rate, money(rate, nf2) + ' / ' + T.kg], [T.freight, money(fr)]);
        ex.forEach(e => rows.push([e[0], money(e[1])]));
        head = T.estimate; big = money(tot); eta = T.eta.replace('{r}', money(tot / cw, nf2));
      } else {
        rows.push([T.rate, cw >= C.min ? T.ask : '—']);
        ex.forEach(e => rows.push([e[0], money(e[1])]));
        head = T.charge; big = kgf(cw); eta = cw >= C.min ? T.etaAsk : '';
      }
      $('br').innerHTML = rows.map(r => '<dt>' + esc(r[0]) + '</dt><dd' + (r[2] ? ' class="s"' : '') + '>' + esc(r[1]) + '</dd>').join('');
      if ($('resk')) $('resk').textContent = head;
      $('tot').textContent = big;
      $('eta').textContent = eta;
      if ($('mini')) $('mini').innerHTML = '<span>' + esc(head) + '</span><span>' + esc(big) + '</span>';
      const tips = [];
      if (cw < C.min) {
        tips.push(esc(T.tipMin).replace('{link}', '<a href="' + esc(C.small) + '" rel="noopener">gsrlogistics.uz</a>'));
      }
      if (vol > kg * 1.15 && vol >= 1) tips.push(esc(T.tipVol.replace('{x}', kgf(vol - kg))));
      const tip = $('tip');
      tip.innerHTML = tips.join(' ');
      tip.classList.toggle('on', tips.length > 0);
      const msg = T.hello + '\n' + (rate !== null ? T.msgCalcP : T.msgCalc)
        .replace('{kg}', nf1.format(kg)).replace('{n}', n).replace('{d}', dims)
        .replace('{cat}', T.cats[cat]).replace('{cw}', kgf(cw)).replace('{tot}', money(tot));
      $('go').href = tgLink(msg);
    };
    form.addEventListener('input', calc);
    form.addEventListener('change', calc);
    form.addEventListener('submit', e => e.preventDefault());
    const rs = $('rs');
    if (rs) rs.addEventListener('click', () => {
      Object.keys(defs).forEach(k => { if ($(k)) $(k).value = defs[k]; });
      ['xph', 'xrp', 'xck', 'xin'].forEach(k => { if ($(k)) $(k).checked = false; });
      const o = form.querySelector('input[name="cat"][value="o"]'); if (o) o.checked = true;
      calc();
    });
    calc();
  }

  /* lead form: builds a Telegram message for the bulk cargo manager; nothing is stored or sent by the site */
  const lead = $('lead');
  if (lead) {
    lead.addEventListener('submit', e => {
      e.preventDefault();
      const lines = [T.hello];
      [['nm', T.lName], ['co', T.lCo], ['ph', T.lPhone], ['cg', T.lCargo]].forEach(([id, label]) => {
        const el = $(id);
        if (el && el.value.trim()) lines.push(label + ': ' + el.value.trim());
      });
      const text = lines.join('\n');
      const url = tgLink(text);
      $('msg').textContent = text;
      $('lgo').href = url;
      $('lgo').querySelector('span').textContent = '@' + C.tg;
      $('sent').classList.add('on');
      try { window.open(url, '_blank', 'noopener'); } catch (err) { /* link below stays available */ }
    });
    const lcp = $('lcp');
    if (lcp) lcp.addEventListener('click', async () => {
      try { await navigator.clipboard.writeText($('msg').textContent); lcp.textContent = T.copied; }
      catch (err) { lcp.textContent = T.copyFail; }
    });
  }

  /* copy buttons */
  document.querySelectorAll('[data-copy]').forEach(b => b.addEventListener('click', async () => {
    const src = $(b.dataset.copy);
    const label = b.querySelector('span');
    try { await navigator.clipboard.writeText(src ? src.textContent.trim() : ''); if (label) label.textContent = T.copied; }
    catch (err) { if (label) label.textContent = T.copyFail; }
  }));
}
}

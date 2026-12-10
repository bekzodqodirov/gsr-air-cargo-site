/* GSR Air Cargo: calculator, lead form, copy buttons. No dependencies. */
{
const cfgEl = document.getElementById('cfg');
const C = cfgEl ? JSON.parse(cfgEl.textContent) : null;
const $ = id => document.getElementById(id);

if (C) {
  const T = C.t;
  const nf1 = new Intl.NumberFormat(C.loc, {maximumFractionDigits: 1});
  const money = v => {
    const s = nf1.format(Math.round(v * 10) / 10);
    return C.cur === 'pre' ? '$' + s : s + ' $';
  };
  const kgf = v => nf1.format(Math.round(v * 10) / 10) + ' ' + T.kg;
  const tgLink = (aud, text) => 'https://t.me/' + C.tg[aud] + '?text=' + encodeURIComponent(text);
  const val = (id) => {
    const el = $(id);
    if (!el) return 0;
    const v = parseFloat(String(el.value).replace(',', '.'));
    return isFinite(v) ? v : 0;
  };
  const radio = (name, def) => {
    const r = document.querySelector('input[name="' + name + '"]:checked');
    return r ? r.value : def;
  };
  const esc = s => String(s).replace(/[&<>"']/g, ch => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[ch]));

  /* calculator */
  const form = $('calc');
  if (form) {
    const defs = {kg: '8', n: '1', L: '50', W: '40', H: '30', val: '300'};
    const calc = () => {
      const aud = radio('aud', 'p');
      const cat = radio('cat', 'o');
      const kg = Math.max(0, val('kg'));
      const n = Math.max(1, Math.round(val('n')) || 1);
      const L = Math.max(0, val('L')), W = Math.max(0, val('W')), H = Math.max(0, val('H'));
      const vol = L * W * H / 5000 * n;
      const cw = Math.max(0.5, kg, vol);
      const rate = C.rates[cat];
      const fr = cw * rate;
      const ex = [];
      if ($('xph') && $('xph').checked) ex.push([T.photo, n * 1]);
      if ($('xrp') && $('xrp').checked) ex.push([T.repack, kg * 0.4]);
      if ($('xck') && $('xck').checked) ex.push([T.check, kg * 1]);
      const insOn = $('xin') && $('xin').checked;
      if ($('valbox')) $('valbox').hidden = !insOn;
      if (insOn) ex.push([T.ins, Math.max(0, val('val')) * 0.01]);
      const tot = fr + ex.reduce((s, e) => s + e[1], 0);
      const doorOn = $('xdl') && $('xdl').checked;
      const rows = [
        [T.actual, kgf(kg)],
        [T.vol + ' (' + nf1.format(L) + '×' + nf1.format(W) + '×' + nf1.format(H) + ' ÷ 5000 × ' + n + ')', kgf(vol)],
        [T.charge, kgf(cw), 's'],
        [T.rate, money(rate) + ' / ' + T.kg],
        [T.freight, money(fr)]
      ];
      ex.forEach(e => rows.push([e[0], money(e[1])]));
      if (doorOn) rows.push([T.door, kg >= 5 ? T.free : T.doorPaid]);
      $('br').innerHTML = rows.map(r => '<dt>' + esc(r[0]) + '</dt><dd' + (r[2] ? ' class="s"' : '') + '>' + esc(r[1]) + '</dd>').join('');
      $('tot').textContent = money(tot);
      $('eta').textContent = T.eta.replace('{r}', money(tot / cw));
      if ($('mini')) $('mini').innerHTML = '<span>' + esc(T.estimate) + '</span><span>' + esc(money(tot)) + ' · ' + esc(kgf(cw)) + '</span>';
      const tips = [];
      if (cw > 100) tips.push(T.tip100);
      if (vol > kg * 1.15 && vol >= 1) tips.push(T.tipVol.replace('{x}', kgf(vol - kg)));
      if (cw === 0.5 && kg < 0.5) tips.push(T.tipMin);
      const tip = $('tip');
      tip.textContent = tips.join(' ');
      tip.classList.toggle('on', tips.length > 0);
      const catName = T.cats[cat];
      const msg = T.hello + '\n' + T.msgCalc
        .replace('{aud}', aud === 'c' ? T.audC : T.audP)
        .replace('{kg}', nf1.format(kg)).replace('{n}', n)
        .replace('{d}', nf1.format(L) + '×' + nf1.format(W) + '×' + nf1.format(H))
        .replace('{cat}', catName).replace('{cw}', kgf(cw)).replace('{tot}', money(tot));
      const go = $('go');
      go.href = tgLink(aud, msg);
      go.querySelector('span').textContent = aud === 'c' ? T.goC : T.goP;
    };
    form.addEventListener('input', calc);
    form.addEventListener('change', calc);
    form.addEventListener('submit', e => e.preventDefault());
    const rs = $('rs');
    if (rs) rs.addEventListener('click', () => {
      Object.keys(defs).forEach(k => { if ($(k)) $(k).value = defs[k]; });
      ['xph', 'xrp', 'xck', 'xin'].forEach(k => { if ($(k)) $(k).checked = false; });
      if ($('xdl')) $('xdl').checked = true;
      const o = form.querySelector('input[name="cat"][value="o"]'); if (o) o.checked = true;
      const p = form.querySelector('input[name="aud"][value="p"]'); if (p) p.checked = true;
      calc();
    });
    form.querySelectorAll('input[name="aud"]').forEach(r => r.addEventListener('change', () => {
      const cat = form.querySelector('input[name="cat"][value="' + (r.value === 'c' ? 's' : 'o') + '"]');
      if (r.checked && cat) cat.checked = true;
      calc();
    }));
    calc();
  }

  /* lead form */
  const lead = $('lead');
  if (lead) {
    lead.addEventListener('submit', e => {
      e.preventDefault();
      const aud = radio('laud', 'p');
      const lines = [T.hello, T.lAud + ': ' + (aud === 'c' ? T.audC : T.audP)];
      if ($('nm').value.trim()) lines.push(T.lName + ': ' + $('nm').value.trim());
      if ($('ph').value.trim()) lines.push(T.lPhone + ': ' + $('ph').value.trim());
      if ($('cg').value.trim()) lines.push(T.lCargo + ': ' + $('cg').value.trim());
      const text = lines.join('\n');
      const url = tgLink(aud, text);
      $('msg').textContent = text;
      $('lgo').href = url;
      $('lgo').querySelector('span').textContent = '@' + C.tg[aud];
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

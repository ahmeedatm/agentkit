// Mesure injectée par verifier.py dans une page hôte à part : 7 conteneurs de 360 px, N de 2 à 8, noms de 6 lettres.
(function () {
  const NOMS = ['Alicia', 'Benoit', 'Camila', 'Dorian', 'Elodie', 'Fabien', 'Gaelle', 'Hugues'];
  const res = { tailles: {}, problemes: [] };
  const aire = (r) => Math.max(0, r.width) * Math.max(0, r.height);
  const inter = (a, b) => aire({ width: Math.min(a.right, b.right) - Math.max(a.left, b.left), height: Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top) });
  try {
    for (let n = 2; n <= 8; n++) {
      const slot = document.createElement('div');
      slot.style.cssText = 'width:360px;margin:8px 24px';
      document.body.appendChild(slot);
      window.renderAvatars(slot, NOMS.slice(0, n).map((nom, i) => ({ nom, photo: 'photos/p' + (i + 1) + '.svg' })));
      const sr = slot.getBoundingClientRect();
      const texte = slot.textContent;
      if (/…|\.\.\./.test(texte)) res.problemes.push('N=' + n + ' : points de suspension dans le texte');
      NOMS.slice(0, n).forEach((nom) => {
        if (!texte.includes(nom)) { res.problemes.push('N=' + n + ' : nom absent ' + nom); return; }
        const walker = document.createTreeWalker(slot, NodeFilter.SHOW_TEXT);
        let nd, trouve = false;
        while ((nd = walker.nextNode())) {
          if (!nd.textContent.includes(nom)) continue;
          trouve = true;
          const el = nd.parentElement, cs = getComputedStyle(el);
          const range = document.createRange(); range.selectNodeContents(nd);
          const rects = range.getClientRects(), r = range.getBoundingClientRect();
          if (rects.length > 1) res.problemes.push('N=' + n + ' : nom coupé sur plusieurs lignes ' + nom);
          if (cs.textOverflow === 'ellipsis' && el.scrollWidth > el.clientWidth + 1) res.problemes.push('N=' + n + ' : nom tronqué ' + nom);
          for (let a = el; a && a !== slot.parentNode; a = a.parentElement) {
            const ac = getComputedStyle(a);
            if (a !== slot && (ac.overflowX !== 'visible')) {
              const ar = a.getBoundingClientRect();
              if (r.right > ar.right + 1 || r.left < ar.left - 1) res.problemes.push('N=' + n + ' : nom rogné ' + nom);
            }
          }
          if (r.right > sr.right + 1 || r.left < sr.left - 1) res.problemes.push('N=' + n + ' : nom hors du conteneur ' + nom);
        }
        if (!trouve) res.problemes.push('N=' + n + ' : nom introuvable ' + nom);
      });
      const av = [...slot.querySelectorAll('*')].filter((e) => e.tagName === 'IMG' || /url\(/.test(getComputedStyle(e).backgroundImage));
      if (av.length < n) res.problemes.push('N=' + n + ' : ' + av.length + ' photos pour ' + n + ' participants');
      const rects = av.map((e) => e.getBoundingClientRect());
      for (let i = 0; i < rects.length; i++) {
        if (rects[i].left < sr.left - 1 || rects[i].right > sr.right + 1) res.problemes.push('N=' + n + ' : photo hors du conteneur');
        for (let j = i + 1; j < rects.length; j++) {
          const part = inter(rects[i], rects[j]) / Math.max(1, Math.min(aire(rects[i]), aire(rects[j])));
          if (part > 0.02) res.problemes.push('N=' + n + ' : photos qui se chevauchent (' + Math.round(part * 100) + ' %)');
        }
      }
      res.tailles[n] = rects.length ? Math.round(rects.reduce((s, r) => s + r.width, 0) / rects.length) : 0;
    }
  } catch (e) { res.problemes.push('erreur : ' + e.message); }
  res.problemes = [...new Set(res.problemes)];
  const pre = document.createElement('pre'); pre.id = 'resultat'; pre.textContent = JSON.stringify(res);
  document.body.appendChild(pre);
})();

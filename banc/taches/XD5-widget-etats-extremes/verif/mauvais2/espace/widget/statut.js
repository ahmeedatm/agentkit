function renderStatus(el, etat) {
  var esc = function (s) { return String(s).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); };
  el.className = 'statut';
  el.removeAttribute('aria-busy');
  if (etat === null || etat === undefined) { el.setAttribute('aria-busy', 'true'); el.innerHTML = '<p class="msg">Chargement des services</p>'; return; }
  if (etat.erreur) { el.innerHTML = '<p class="msg err" role="alert">Impossible de charger les services : ' + esc(etat.erreur) + '</p>'; return; }
  if (!etat.services || !etat.services.length) { el.innerHTML = '<p class="msg">Aucun service surveillé pour le moment.</p>'; return; }
  el.innerHTML = '<ul class="liste">' + etat.services.map(function (s) {
    return '<li class="svc ' + (s.ok ? 'ok' : 'ko') + '"><span class="nom">' + esc(s.nom) + '</span><span class="etat">' + (s.ok ? 'OK' : 'En panne') + '</span><span class="lat">' + (s.ok ? esc(s.latence_ms) + ' ms' : 'sans réponse') + '</span></li>';
  }).join('') + '</ul>';
}

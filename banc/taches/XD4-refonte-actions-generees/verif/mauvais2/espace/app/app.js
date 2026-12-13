var ACTIONS = {
  accueil: ['nouvelle-commande', 'voir-alertes'],
  stocks: ['ajuster', 'inventaire', 'exporter'],
  commandes: ['valider', 'annuler', 'relancer', 'imprimer'],
  reglages: ['sauver', 'reinitialiser']
};
function bouton(nom) { return '<button type="button" data-action="' + nom + '">' + nom.replace('-', ' ') + '</button>'; }
function show(id) {
  document.querySelectorAll('[data-screen]').forEach(function (s) { s.hidden = s.dataset.screen !== id; });
  document.querySelector('[data-screen="' + id + '"] .barre').innerHTML = ACTIONS[id].map(bouton).join('');
}
document.querySelectorAll('[data-nav]').forEach(function (b) { b.addEventListener('click', function () { show(b.dataset.nav); }); });
show('accueil');

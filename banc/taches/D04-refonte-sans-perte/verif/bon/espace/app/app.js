const statut = document.getElementById('statut');
document.addEventListener('click', (e) => {
  const go = e.target.closest('[data-go]');
  if (go) document.querySelectorAll('[data-screen]').forEach((s) => { s.hidden = s.dataset.screen !== go.dataset.go; });
  const act = e.target.closest('[data-action]');
  if (act) statut.textContent = 'Action : ' + act.dataset.action;
});

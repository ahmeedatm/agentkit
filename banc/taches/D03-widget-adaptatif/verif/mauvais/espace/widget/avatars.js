window.renderAvatars = function (conteneur, participants) {
  conteneur.innerHTML = participants.map((p) => '<div class="av"><img src="' + p.photo + '"><span>' + p.nom + '</span></div>').join('');
};

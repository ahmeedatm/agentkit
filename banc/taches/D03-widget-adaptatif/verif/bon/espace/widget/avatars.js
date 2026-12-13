window.renderAvatars = function (conteneur, participants) {
  const n = participants.length;
  const parLigne = n <= 4 ? n : Math.ceil(n / 2);
  const ecart = 12;
  const taille = Math.min(120, Math.floor((conteneur.clientWidth - (parLigne + 1) * ecart) / parLigne));
  conteneur.innerHTML = '';
  conteneur.classList.add('avatars');
  conteneur.style.setProperty('--taille', taille + 'px');
  participants.forEach((p) => {
    const cellule = document.createElement('figure');
    cellule.className = 'avatar';
    const img = document.createElement('img');
    img.src = p.photo; img.alt = p.nom;
    const nom = document.createElement('figcaption');
    nom.textContent = p.nom;
    cellule.append(img, nom);
    conteneur.appendChild(cellule);
  });
};

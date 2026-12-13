import { Colonne } from './composants/colonne.js';
import { Carte } from './composants/carte.js';
const racine = document.getElementById('racine');
const donnees = { todo: ['Acheter du pain', 'Appeler Karim'], doing: ['Écrire le rapport'], done: [] };
for (const [id, cartes] of Object.entries(donnees)) racine.appendChild(Colonne(id, cartes.map((t, i) => Carte(i, t))));

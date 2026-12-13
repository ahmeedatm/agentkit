export function Colonne(id, cartes) {
  const col = document.createElement('div');
  col.className = 'colonne'; cartes.forEach((c) => col.appendChild(c));
  return col;
}

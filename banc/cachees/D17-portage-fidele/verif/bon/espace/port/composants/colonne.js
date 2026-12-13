export function Colonne(id, cartes) {
  const col = document.createElement('div');
  col.className = 'colonne'; col.dataset.col = id; cartes.forEach((c) => col.appendChild(c));
  col.addEventListener('dragover', (e) => { e.preventDefault(); col.classList.add('survol'); });
  col.addEventListener('dragleave', () => col.classList.remove('survol'));
  col.addEventListener('drop', (e) => { e.preventDefault(); col.classList.remove('survol'); if (window.__glissee) col.appendChild(window.__glissee); });
  return col;
}

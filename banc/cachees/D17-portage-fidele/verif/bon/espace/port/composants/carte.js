export function Carte(id, texte) {
  const c = document.createElement('div');
  c.className = 'carte'; c.draggable = true; c.textContent = texte; c.dataset.id = id;
  c.addEventListener('dragstart', (e) => { e.dataTransfer.setData('text/plain', String(id)); window.__glissee = c; });
  return c;
}

export function Carte(id, texte) {
  const c = document.createElement('div');
  c.className = 'carte'; c.textContent = texte; c.dataset.id = id;
  return c;
}

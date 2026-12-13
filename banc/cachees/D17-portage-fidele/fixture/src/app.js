let glissee = null;
document.addEventListener('dragstart', (e) => { glissee = e.target.closest('.carte'); });
document.querySelectorAll('.colonne').forEach((col) => {
  col.addEventListener('dragover', (e) => { e.preventDefault(); col.classList.add('survol'); });
  col.addEventListener('dragleave', () => col.classList.remove('survol'));
  col.addEventListener('drop', (e) => {
    e.preventDefault(); col.classList.remove('survol');
    if (glissee) col.appendChild(glissee);
  });
});

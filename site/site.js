// SPDX-License-Identifier: GPL-3.0-only
const $ = selector => document.querySelector(selector);
const menu = $('.menu');
function toggleMenu(open) {
  menu.setAttribute('aria-expanded', open);
  $('#nav').classList.toggle('show', open);
}
menu.onclick = () => toggleMenu(menu.getAttribute('aria-expanded') === 'false');
$('#nav').onclick = () => toggleMenu(false);
document.addEventListener('keydown', e => {
  if (e.key === 'Escape' && $('#nav').classList.contains('show')) {
    toggleMenu(false);
    menu.focus();
  }
});

const steps = [
  ['Tester les ajustements', 'E02 · E03', 'Commence par le pignon et la roue double. Vérifie le passage de l’arbre de 5 mm, le logement des roulements 685ZZ et la rotation à un entraxe de 40,2 mm. Pour les essais, pars sur du PETG en couches de 0,16 ou 0,20 mm.', 'Transmission.png'],
  ['Préparer le socle', 'S01 · E01', 'Pose les quatre inserts M3 dans la cuve et les patins sous le fond. Fixe le moteur du bras dans le flasque, arbre vers l’extérieur. Monte les deux vis hautes du flasque. Garde les deux fixations basses pour le capot.', 'dessous.png'],
  ['Assembler le réducteur', 'E02 · E03 · E04', 'Monte le pignon puis les deux roulements de la roue double avec leur entretoise. Oriente la petite roue vers l’extérieur. Elle entraîne le secteur denté du bras. Les deux étages donnent un rapport de 18 pour 1.', 'Transmission.png'],
  ['Fixer le bras et le frein', 'B01 · B02 · E04 · E05', 'Passe la nappe dans le coude et le longeron. Soutiens le bras pendant le montage du pivot et de la rondelle de friction. Vérifie que le frein tient une masse factice hors tension avant de monter la caméra. Pose ensuite le capot.', 'face.png'],
  ['Installer l’électronique', 'Pi Zero 2 W · HAT 15669', 'Hors tension, fixe le Pi sur ses entretoises, puis enfiche la carte Waveshare à deux pilotes. Le plateau se branche sur M1 et le bras sur M2. Laisse une boucle souple de nappe au pivot, loin des engrenages. Contrôle le câblage avec le guide détaillé.', 'Implantation.png'],
  ['Poser le plateau', 'P01 · P02 · P03 · P04 · P05', 'Installe les deux roulements 608ZZ et le moteur sur la platine, puis assemble le plateau. Contrôle la rotation à la main. Lance la simulation avant les essais à vide, bras soutenu. Arrête les essais au moindre frottement.', 'demontage.png']
];
let step = 0, mode = 0, viewer;
const stepButtons = steps.map(([name, code, info], i) => {
  const block = document.createElement('div');
  block.className = 'step';
  block.innerHTML = `<button aria-controls="help-${i}"><b>0${i + 1}</b>${name}</button><p id="help-${i}">${info}</p>`;
  $('#steps').append(block);
  block.firstChild.onclick = () => showStep(i);
  return block.firstChild;
});
function showStep(i) {
  step = (i + steps.length) % steps.length;
  stepButtons.forEach((b, j) => {
    b.setAttribute('aria-expanded', step === j);
    b.nextElementSibling.hidden = step !== j;
  });
  const [name, code, , file] = steps[step];
  $('#stepCode').textContent = code;
  $('#count').textContent = `0${step + 1} / 0${steps.length}`;
  $('#stepFallback').src = 'assets/' + file;
  $('#stepFallback').alt = name;
  $('#stepModel').setAttribute('aria-label', name);
  viewer?.assembly(step);
}
showStep(0);
$('#prev').onclick = () => showStep(step - 1);
$('#nextStep').onclick = () => showStep(step + 1);

const switches = [...document.querySelectorAll('.switch button')];
function showMode(i) {
  mode = i;
  switches.forEach((button,j) => button.setAttribute('aria-pressed',j === i));
  if (viewer) viewer.present(i);
  else {
    $('#fallback').src = 'assets/' + ['cover.webp','Transmission.png','Implantation.png'][i];
    $('#fallback').alt = switches[i].textContent;
  }
}
switches.forEach((button,i) => button.onclick = () => showMode(i));
$('#reset').onclick = () => showMode(mode);

const names = {
  S01:'Cuve', P01:'Plateau denté', P02:'Pignon du plateau', P03:'Platine',
  P04:'Bague d’appui', P05:'Bouchon', E01:'Flasque', E02:'Pignon du bras',
  E03:'Roue double', E04:'Secteur denté', E05:'Capot', B01:'Longeron', B02:'Coude caméra'
};
const files = Object.fromEntries(VELA.parts.map(file => [file.split('_')[0], file]));
const cards = Object.entries(names).map(([id,name]) => {
  const part = document.createElement('a');
  part.className = 'part';
  part.href = 'STL/' + files[id];
  part.download = files[id];
  part.setAttribute('aria-label', `Télécharger ${id} · ${name} (STL)`);
  part.innerHTML = `<span class="code">${id}<small>STL</small></span><canvas data-id="${id}" aria-hidden="true" width="440" height="250"></canvas>
                  <b>${name} <svg><use href="#dl"/></svg></b>`;
  $('#parts').append(part);
  return part;
});
const groups = {'':'Toutes',S:'Socle',P:'Plateau',E:'Élévation',B:'Bras'};
const filters = Object.entries(groups).map(([key,title]) => {
  const button = document.createElement('button');
  button.textContent = title;
  button.onclick = () => {
    filters.forEach(b => b.setAttribute('aria-pressed',b === button));
    let n=0;
    for (const card of cards) {
      card.hidden = !card.querySelector('canvas').dataset.id.startsWith(key);
      if (!card.hidden) n++;
    }
    $('#amount').textContent = n + (n === 1 ? ' pièce' : ' pièces');
  };
  $('.filters').append(button);
  return button;
});
filters[0].click();

import('./scene.js').then(async ({load}) => {
  viewer = await load($('#model'), $('#stepModel'), document.querySelectorAll('.part canvas'));
  $('#fallback').hidden = $('#stepFallback').hidden = true;
  $('#model').hidden = $('#stepModel').hidden = false;
  $('.hint span').textContent = 'Glisser pour tourner';
  showMode(mode);
  showStep(step);
  document.body.dataset.ready = 'true';
}).catch(() => {
  $('#reset').hidden = true;
  $('.hint span').textContent = 'Vue statique';
  for (const c of document.querySelectorAll('.part canvas')) c.hidden = true;
  document.body.dataset.ready = 'static';
});

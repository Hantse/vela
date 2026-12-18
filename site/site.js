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
  ['Test the fit', 'E02 · E03', 'Print the pinion and compound gear first. Check the 5 mm shaft, the 685ZZ bearing seats and the 40.2 mm centre distance. Try PETG at a layer height of 0.16 or 0.20 mm.', 'Transmission.png'],
  ['Prepare the base', 'S01 · E01', 'Fit four M3 inserts into the housing and attach the feet. Bolt the arm motor to the flange with the shaft facing out. Install the two upper screws. Leave the lower pair for the cover.', 'dessous.png'],
  ['Build the gearbox', 'E02 · E03 · E04', 'Fit the pinion, both compound gear bearings and the spacer between them. The smaller gear faces outwards and drives the sector gear on the arm. Both stages together give an 18 to 1 reduction.', 'Transmission.png'],
  ['Fit the arm and brake', 'B01 · B02 · E04 · E05', 'Thread the camera ribbon through the elbow and arm. Support the arm while fitting the pivot and friction washer. With power off, check that the brake holds a dummy load before installing the camera and cover.', 'face.png'],
  ['Connect the electronics', 'Pi Zero 2 W · HAT 15669', 'Disconnect power. Mount the Pi on its spacers, then fit the Waveshare board. Connect the turntable to M1 and the arm to M2. Leave a slack loop in the ribbon at the pivot, clear of the gears. Check the wiring against the full guide.', 'Implantation.png'],
  ['Mount the turntable', 'P01 · P02 · P03 · P04 · P05', 'Fit the two 608ZZ bearings and motor to the deck. Assemble the turntable and check rotation by hand. Run a simulation before testing with the table empty and the arm supported. Stop at any sign of rubbing.', 'demontage.png']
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
  S01:'Housing', P01:'Geared turntable', P02:'Turntable pinion', P03:'Deck',
  P04:'Bearing collar', P05:'Service plug', E01:'Motor flange', E02:'Arm pinion',
  E03:'Compound gear', E04:'Sector gear', E05:'Gear cover', B01:'Arm beam', B02:'Camera elbow'
};
const files = Object.fromEntries(VELA.parts.map(file => [file.split('_')[0], file]));
const cards = Object.entries(names).map(([id,name]) => {
  const part = document.createElement('a');
  part.className = 'part';
  part.href = 'STL/' + files[id];
  part.download = files[id];
  part.setAttribute('aria-label', `Download ${id} · ${name} (STL)`);
  part.innerHTML = `<span class="code">${id}<small>STL</small></span><canvas data-id="${id}" aria-hidden="true" width="440" height="250"></canvas>
                  <b>${name} <svg><use href="#dl"/></svg></b>`;
  $('#parts').append(part);
  return part;
});
const groups = {'':'All',S:'Base',P:'Turntable',E:'Elevation',B:'Arm'};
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
    $('#amount').textContent = n + (n === 1 ? ' part' : ' parts');
  };
  $('.filters').append(button);
  return button;
});
filters[0].click();

// Keep the names, units and notes from Nomenclature.csv intact in the table.
function showComponents(rows) {
  const search = $('#component-search');
  const toggle = $('#component-toggle');
  const groups = new Map();
  const normalise = text => text.toLowerCase().replaceAll('×','x').replaceAll('ω','ohm').replace(/\s+/g,'');
  const count = n => n + (n === 1 ? ' item' : ' items');

  function updateToggle() {
    const expanded = [...groups.values()].every(g => g.details.hidden || g.details.open);
    toggle.textContent = expanded ? 'Collapse all' : 'Expand all';
  }

  for (const [name, qty, part, reference, notes] of rows) {
    if (!groups.has(name)) {
      const details = document.createElement('details');
      details.open = groups.size === 0;
      details.innerHTML = `<summary><span></span><small></small></summary>
        <table>
          <thead><tr><th scope="col">Qty</th><th scope="col">Component</th>
            <th scope="col">Dimensions or reference</th><th scope="col">Notes</th></tr></thead>
          <tbody></tbody>
        </table>`;
      details.querySelector('summary span').textContent = name;
      details.querySelector('table').setAttribute('aria-label', name + ' components');
      details.addEventListener('toggle', updateToggle);
      $('#component-list').append(details);
      groups.set(name, {details, body:details.querySelector('tbody'), items:[]});
    }
    const group = groups.get(name);
    const row = group.body.insertRow();
    for (const value of [qty, part, reference, notes]) row.insertCell().textContent = value;
    group.items.push({row, text:normalise([name,part,reference,notes].join('|'))});
  }

  let filtering = false;
  function filter() {
    const terms = search.value.trim().split(/\s+/).filter(Boolean).map(normalise);
    let total = 0;
    for (const group of groups.values()) {
      const {details,items} = group;
      let shown = 0;
      for (const {row,text} of items) {
        row.hidden = !terms.every(term => text.includes(term));
        if (!row.hidden) shown++;
      }
      if (terms.length && !filtering) group.wasOpen = details.open;
      if (terms.length) details.open = shown > 0;
      else if (filtering) details.open = group.wasOpen;
      details.hidden = !shown;
      details.querySelector('small').textContent = count(shown);
      total += shown;
    }
    filtering = terms.length > 0;
    $('#component-count').textContent = filtering ? `${total} of ${count(rows.length)}` : count(total);
    toggle.hidden = !total;
    $('#component-empty').hidden = total > 0;
    updateToggle();
  }
  search.addEventListener('input', filter);
  toggle.onclick = () => {
    const visible = [...groups.values()].filter(g => !g.details.hidden);
    const open = visible.some(g => !g.details.open);
    for (const {details} of visible) details.open = open;
    updateToggle();
  };
  $('#component-empty button').onclick = () => {
    search.value = '';
    filter();
    search.focus();
  };
  filter();
}
showComponents(VELA.hardware);

import('./scene.js').then(async ({load}) => {
  viewer = await load($('#model'), $('#stepModel'), document.querySelectorAll('.part canvas'));
  $('#fallback').hidden = $('#stepFallback').hidden = true;
  $('#model').hidden = $('#stepModel').hidden = false;
  $('.hint span').textContent = 'Drag to rotate';
  showMode(mode);
  showStep(step);
  document.body.dataset.ready = 'true';
}).catch(() => {
  $('#reset').hidden = true;
  $('.hint span').textContent = 'Static view';
  for (const c of document.querySelectorAll('.part canvas')) c.hidden = true;
  document.body.dataset.ready = 'static';
});

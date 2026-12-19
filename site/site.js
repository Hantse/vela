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
  ['Test the fit', 'E02 · E03 · RE02', 'Print the pinion, compound gear and one M5 bushing first. Check the 40.2 mm gear centre distance. The bushing should push snugly into E03 by hand and turn freely on the smooth 5 mm screw shank. Keep threads clear of the bore.', 'Transmission.png'],
  ['Prepare the base', 'S01 · E01 · RS14 ×4', 'Attach four TPU feet under S01 with double-sided adhesive. The new 2.6 mm pilot holes take M3 screws directly. Keep the inserts in older housings. Fit the arm motor to E01 with the shaft facing out. Leave the lower two screws for the cover.', 'dessous.png'],
  ['Build the gearbox', 'E02 · E03 · RE02–RE05', 'Fit the pinion. Seat two RE02 bushings in E03 with the 8 mm RE04 spacer between them. Face the small gear outwards. Put the 2 mm RE05 shim between E03 and E01. Set the M5 locknut for 0.1–0.2 mm of axial play. Check both gear stages by hand.', 'Transmission.png'],
  ['Fit the arm and brake', 'B01 · B02 · E04 · RE06 · RE07', 'Test the 300 mm CSI ribbon path from the 15-pin camera through B02 and B01 to the 22-pin Pi socket. Restrain the arm independently. Fit the firm TPU brake washer and M4 guide sleeve. With power off, test for slip and creep with a dummy load matching the camera and enclosed electronics.', 'face.png'],
  ['Connect the electronics', 'B03 · B04 · RS10 ×4', 'Disconnect power. Mount B03 outside B01. Fit the Pi on four spacers, connect the camera ribbon and install the HAT. Only the two motor leads (M1 turntable, M2 arm) and DC pair from the rear jack flex at the pivot. Check slack through 0–45° and fit the vented B04 cover.', 'Implantation.png'],
  ['Mount the turntable', 'P01–P05 · R02 ×2', 'Fit two R02 bushings and the motor to P03. Keep both bushings on the smooth M8 shank. Leave 0.1–0.2 mm of axial play at the locknut. Fasten the deck with four M3 × 10 screws. Turn the empty platter by hand and check for rubbing or wobble before powering up.', 'demontage.png']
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
  S01:'Housing', RS14:'TPU foot',
  P01:'Geared turntable', P02:'Turntable pinion', P03:'Deck',
  P04:'Thrust collar', P05:'Service plug', R02:'M8 bushing',
  E01:'Motor flange', E02:'Arm pinion', E03:'Compound gear', E04:'Sector gear', E05:'Gear cover',
  RE02:'M5 bushing', RE04:'Gear spacer · 8 mm', RE05:'Shim · 2 mm',
  RE06:'TPU brake washer', RE07:'M4 stop sleeve',
  B01:'Arm beam', B02:'Camera elbow', B03:'Pi mounting plate', B04:'Vented Pi cover', RS10:'Pi spacer · 6 mm'
};
const files = Object.fromEntries(VELA.parts.map(file => [file.split('_')[0], file]));
const cards = Object.entries(names).map(([id,name]) => {
  const part = document.createElement('a');
  const qty = Number(files[id].match(/_x(\d+)\.stl$/i)?.[1] || 1);
  part.dataset.group = ({R02:'P',RS10:'B',RS14:'S'})[id] || id.replace(/^R/,'')[0];
  part.dataset.quantity = qty;
  part.className = 'part';
  part.href = 'STL/' + files[id];
  part.download = files[id];
  part.setAttribute('aria-label', `Download ${id} · ${name} (STL). Print ${qty} ${qty === 1 ? 'copy' : 'copies'}.`);
  part.innerHTML = `<span class="code">${id}<small class="${qty > 1 ? 'copies' : ''}">STL · ×${qty}</small></span><canvas data-id="${id}" aria-hidden="true" width="440" height="250"></canvas>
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
    let n=0, pieces=0;
    for (const card of cards) {
      card.hidden = !!key && card.dataset.group !== key;
      if (!card.hidden) {
        n++;
        pieces += Number(card.dataset.quantity);
      }
    }
    $('#amount').textContent = `${n} files · ${pieces} pieces`;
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

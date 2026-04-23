/* ============================================================
   NutriMind — Shared UI helpers (hamburger, fridge, grocery)
   ============================================================ */

/* ── Hamburger / mobile nav ───────────────────────────── */
document.addEventListener('DOMContentLoaded', function () {
  var btn   = document.getElementById('mobileMenuBtn');
  var menu  = document.getElementById('sharedMobileNav');
  var icon  = document.getElementById('menuIcon');
  if (!btn || !menu) return;

  btn.addEventListener('click', function () {
    var open = menu.style.display === 'flex';
    menu.style.display = open ? 'none' : 'flex';
    if (icon) icon.textContent = open ? 'menu' : 'close';
  });

  // close on outside click
  document.addEventListener('click', function (e) {
    if (!btn.contains(e.target) && !menu.contains(e.target)) {
      menu.style.display = 'none';
      if (icon) icon.textContent = 'menu';
    }
  });
});

/* ── Fridge First ────────────────────────────────────── */
var _fridgeItems = [];

function addFridgeItem() {
  var input = document.getElementById('fridgeInput');
  if (!input) return;
  var raw = input.value.trim();
  if (!raw) return;

  // support comma-separated
  raw.split(',').forEach(function (item) {
    var t = item.trim();
    if (t && !_fridgeItems.includes(t)) {
      _fridgeItems.push(t);
    }
  });
  input.value = '';
  _renderFridgeChips();
  _syncFridgeHidden();
}

function _removeFridgeItem(item) {
  _fridgeItems = _fridgeItems.filter(function (i) { return i !== item; });
  _renderFridgeChips();
  _syncFridgeHidden();
}

function _renderFridgeChips() {
  var container = document.getElementById('fridgeChips');
  if (!container) return;
  container.innerHTML = '';
  _fridgeItems.forEach(function (item) {
    var chip = document.createElement('span');
    chip.className = 'fridge-chip';
    chip.innerHTML =
      '<span class="material-symbols-outlined" style="font-size:14px;color:#006a2b;">kitchen</span>' +
      '<span>' + _escHtml(item) + '</span>' +
      '<button onclick="_removeFridgeItem(\'' + _escAttr(item) + '\')" title="Remove">' +
        '<span class="material-symbols-outlined" style="font-size:14px;">close</span>' +
      '</button>';
    container.appendChild(chip);
  });
}

function _syncFridgeHidden() {
  var hidden = document.getElementById('fridgeItems');
  if (hidden) hidden.value = _fridgeItems.join(', ');
}

// Enter key on fridge input
document.addEventListener('DOMContentLoaded', function () {
  var inp = document.getElementById('fridgeInput');
  if (inp) inp.addEventListener('keydown', function (e) { if (e.key === 'Enter') { e.preventDefault(); addFridgeItem(); } });
});

/* ── Grocery List ────────────────────────────────────── */
function buildGroceryList(plan) {
  // plan = parsed AI meal plan object  { meals: [ { name, ingredients: [...] } ] }
  // We also accept a flat ingredients string if structured differently.
  var section = document.getElementById('groceryListSection');
  var listEl  = document.getElementById('groceryListItems');
  if (!section || !listEl) return;

  var ingredientSet = {};

  // Try to extract ingredients from various AI plan shapes
  if (plan && Array.isArray(plan.meals)) {
    plan.meals.forEach(function (meal) {
      var ingrSrc = meal.ingredients || meal.items || [];
      if (typeof ingrSrc === 'string') {
        ingrSrc.split(',').forEach(function (i) { var t = i.trim(); if (t) ingredientSet[t.toLowerCase()] = t; });
      } else if (Array.isArray(ingrSrc)) {
        ingrSrc.forEach(function (i) {
          var name = (typeof i === 'string') ? i : (i.name || i.ingredient || '');
          if (name) ingredientSet[name.toLowerCase()] = name;
        });
      }
    });
  }

  // Remove fridge items (user already has those)
  _fridgeItems.forEach(function (fi) { delete ingredientSet[fi.toLowerCase()]; });

  var items = Object.values(ingredientSet);

  if (items.length === 0) return; // nothing to shop

  listEl.innerHTML = '';
  items.forEach(function (item) {
    var div = document.createElement('div');
    div.className = 'grocery-item';
    div.innerHTML =
      '<input type="checkbox" onchange="toggleGroceryItem(this)"/>' +
      '<span>' + _escHtml(item) + '</span>';
    listEl.appendChild(div);
  });

  section.style.display = 'block';
  // Store for download
  window._groceryList = items;
}

function toggleGroceryItem(checkbox) {
  var row = checkbox.closest('.grocery-item');
  if (row) row.classList.toggle('checked', checkbox.checked);
}

function downloadGroceryList() {
  var items = window._groceryList || [];
  if (!items.length) return;
  var text = 'NutriMind Grocery List\n======================\n' +
    items.map(function (i) { return '[ ] ' + i; }).join('\n');
  var blob = new Blob([text], { type: 'text/plain' });
  var a = document.createElement('a');
  a.href = URL.createObjectURL(blob);
  a.download = 'grocery_list.txt';
  a.click();
}

/* ── Efficiency Badge (Protein-per-Rupee) ───────────── */
function renderEfficiencyBadge(totalProtein, totalBudgetUsed) {
  var row = document.getElementById('efficiencyBadgeRow');
  if (!row) return;
  row.innerHTML = '';

  var ppr = totalBudgetUsed > 0 ? (totalProtein / totalBudgetUsed).toFixed(2) : 0;

  var tier, label, cls;
  if (ppr >= 1.5)      { tier = '🏆'; label = 'Gold Efficiency';   cls = 'badge-gold';   }
  else if (ppr >= 1.0) { tier = '🥈'; label = 'Silver Efficiency'; cls = 'badge-silver'; }
  else if (ppr >= 0.6) { tier = '💚'; label = 'Good Value';        cls = 'badge-green';  }
  else                 { tier = '📊'; label = 'Budget Used';        cls = 'badge-blue';   }

  var badge = document.createElement('span');
  badge.className = 'efficiency-badge ' + cls;
  badge.innerHTML =
    tier + ' <strong>' + label + '</strong>' +
    ' &nbsp;·&nbsp; ' + ppr + 'g protein / ₹';
  row.appendChild(badge);

  // Also show a fridge savings tip if user added fridge items
  if (_fridgeItems.length > 0) {
    var tip = document.createElement('span');
    tip.className = 'efficiency-badge badge-green';
    tip.innerHTML = '🧊 <strong>Fridge First</strong> &nbsp;·&nbsp; ' + _fridgeItems.length + ' item(s) used from fridge first';
    row.appendChild(tip);
  }
}

/* ── Shared helpers ──────────────────────────────────── */
function _escHtml(s) {
  return String(s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;');
}
function _escAttr(s) {
  return String(s).replace(/'/g,"\\'").replace(/"/g,'&quot;');
}

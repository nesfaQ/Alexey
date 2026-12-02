const $ = (id) => document.getElementById(id);
let items = [], current = null, editing = null;
const settings = (() => { try { return JSON.parse(localStorage.getItem('matrix-settings')) || {}; } catch { return {}; } })();
$('sort').value = ['created_at', 'title', 'analysis.mean'].includes(settings.sort) ? settings.sort : 'created_at';
$('precision').value = ['2', '4', '6'].includes(settings.precision) ? settings.precision : '2';
function message(text, error = false) { $('status').textContent = text; $('status').className = error ? 'error' : ''; }
async function api(path, options = {}) {
  const response = await fetch(path, {headers: {'Content-Type': 'application/json'}, ...options});
  const body = response.status === 204 ? null : await response.json();
  if (!response.ok) throw new Error(body.error || `HTTP ${response.status}`);
  return body;
}
function node(tag, text, cls) { const el = document.createElement(tag); if (text !== undefined) el.textContent = text; if (cls) el.className = cls; return el; }
function number(value) { return value.toLocaleString('ru-RU', {maximumFractionDigits: Number($('precision').value)}); }
function show(item) {
  current = item; const root = $('result'); root.replaceChildren(node('h3', item.title));
  root.append(node('p', item.analysis.recommendation, 'recommendation'));
  const matrix = node('div', undefined, 'matrix'); matrix.style.gridTemplateColumns = `repeat(${item.result[0].length}, minmax(65px,1fr))`;
  for (const row of item.result) for (const value of row) matrix.append(node('span', number(value)));
  root.append(matrix); const stats = node('div', undefined, 'stats');
  for (const [label, key] of [['Минимум','minimum'],['Максимум','maximum'],['Среднее','mean'],['Медиана','median'],['Станд. отклонение','std'],['Отрицательных','negative_count']]) {
    const cell = node('div', undefined, 'stat'); cell.append(node('small', label), node('strong', number(item.analysis[key]))); stats.append(cell);
  }
  root.append(stats); if (item.note) root.append(node('p', item.note, 'hint'));
}
function render() {
  const query = $('search').value.toLocaleLowerCase(); $('rows').replaceChildren();
  const filtered = items.filter(x => x.title.toLocaleLowerCase().includes(query)); $('count').textContent = `${filtered.length} записей`;
  for (const item of filtered) {
    const tr = node('tr');
    for (const text of [item.title, `${item.matrix.length} × ${item.matrix[0].length}`, number(item.analysis.mean), new Date(item.created_at).toLocaleString('ru-RU')]) tr.append(node('td', text));
    const actions = node('td'); const open = node('button', 'Открыть');
    open.onclick = () => { show(item); editing = item._id; $('title').value = item.title; $('note').value = item.note; $('matrix').value = item.matrix.map(r => r.join(' ')).join('\n'); $('submit').textContent = 'Обновить запись →'; message('Редактирование выбранной записи'); };
    const remove = node('button', 'Удалить', 'delete');
    remove.onclick = async () => { try { await api(`/api/jobs/${item._id}`, {method:'DELETE'}); if (editing === item._id) reset(); if (current?._id === item._id) { current = null; $('result').replaceChildren(node('p', 'Запись удалена.')); } await load(); message('Запись удалена'); } catch (e) { message(e.message, true); } };
    actions.append(open, remove); tr.append(actions); $('rows').append(tr);
  }
}
async function load() { const sort = $('sort').value; items = await api(`/api/jobs?sort=${sort}&direction=${sort === 'created_at' ? 'desc' : 'asc'}`); render(); }
function reset() { editing = null; $('form').reset(); $('submit').textContent = 'Рассчитать и сохранить →'; message('Новый расчёт'); }
$('reset').onclick = reset;
$('form').onsubmit = async (event) => {
  event.preventDefault(); $('submit').disabled = true;
  try {
    if (!$('matrix').value.trim()) throw new Error('Введите непустую матрицу.');
    const matrix = $('matrix').value.trim().split(/\n+/).map(row => row.trim().split(/\s+/).map(value => { const n = Number(value.replace(',', '.')); if (!Number.isFinite(n)) throw new Error('Введите конечные числа через пробел.'); return n; }));
    if (!matrix[0].length || matrix.some(row => row.length !== matrix[0].length)) throw new Error('Все строки должны иметь одинаковую длину.');
    const item = await api(editing ? `/api/jobs/${editing}` : '/api/jobs', {method:editing ? 'PUT' : 'POST', body:JSON.stringify({title:$('title').value, note:$('note').value, matrix})});
    show(item); editing = item._id; $('submit').textContent = 'Обновить запись →'; await load(); message('Расчёт выполнен и сохранён в MongoDB');
  } catch (e) { message(e.message, true); } finally { $('submit').disabled = false; }
};
$('search').oninput = render;
for (const id of ['sort','precision']) $(id).onchange = async () => {
  try { localStorage.setItem('matrix-settings', JSON.stringify({sort:$('sort').value, precision:$('precision').value})); await load(); if (current) show(current); } catch (e) { message(e.message, true); }
};
(async () => { try { const health = await api('/api/health'); $('health').textContent = `${health.storage} · подключено`; await load(); if (items.length) show(items.find(x => x.title === 'Контрольная матрица') || items[0]); } catch (e) { $('health').textContent = 'Нет подключения'; message(e.message, true); } })();

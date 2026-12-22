/* 暇写 · 公共脚本 app.js：导航、夜间模式、fetch 封装 */

/* 统一 fetch：自动带错误处理 */
async function api(url, method = 'GET', body = null) {
  const opt = { method, headers: { 'Content-Type': 'application/json' } };
  if (body) opt.body = JSON.stringify(body);
  let res;
  try {
    res = await fetch(url, opt);
  } catch (e) {
    return { ok: false, msg: '网络异常，请检查网络后重试' };
  }
  const data = await res.json().catch(() => ({ ok: false, msg: '返回数据解析失败' }));
  if (res.status === 401) { location.href = '/login'; }
  if (!res.ok && data.ok !== false) data.ok = false;
  if (!data.msg && !res.ok) data.msg = '请求失败（' + res.status + '）';
  return data;
}

/* 渲染左侧导航高亮 */
function initNav(active) {
  const links = document.querySelectorAll('.nav a');
  links.forEach(a => { if (a.dataset.page === active) a.classList.add('active'); });
  const ham = document.querySelector('.hamburger');
  const nav = document.querySelector('.nav');
  const sidebar = document.querySelector('.sidebar');
  if (ham) ham.addEventListener('click', () => {
    const open = nav.classList.toggle('open');
    if (sidebar) sidebar.classList.toggle('menu-open', open);
  });
}

/* 夜间模式切换：记忆到 localStorage */
function initDarkMode() {
  const btn = document.getElementById('darkToggle');
  if (!btn) return;
  if (localStorage.getItem('xiaxie_dark') === '1') document.body.classList.add('dark');
  btn.addEventListener('click', () => {
    document.body.classList.toggle('dark');
    localStorage.setItem('xiaxie_dark', document.body.classList.contains('dark') ? '1' : '0');
  });
}

/* 退出登录 */
async function logout() {
  await api('/api/logout', 'POST');
  location.href = '/login';
}

/* 统一转义用户输入，防XSS */
function esc(s) {
  if (s == null) return '';
  return String(s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;').replace(/'/g,'&#39;');
}

/* 生成芒果封面 HTML */
function coverHTML(book) {
  const first = (book.title || '暇').trim().charAt(0);
  const color = book.cover_color || '#FFC93C';
  return `<div class="cover" style="background:linear-gradient(135deg, ${color}, #FF9F45)">
            🥭<span>${first}</span>
          </div>`;
}

/* 启动公共能力 */
document.addEventListener('DOMContentLoaded', () => {
  initNav(document.body.dataset.page);
  initDarkMode();
});

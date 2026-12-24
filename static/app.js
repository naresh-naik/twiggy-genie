const $ = selector => document.querySelector(selector);
const feed = $('#feed'), form = $('#settings'), input = $('#input');
let profile, mode, busy = false, events, previousOrder, fallback;

function add(parent, tag, text, className = '') {
  const element = document.createElement(tag);
  element.textContent = text;
  element.className = className;
  parent.append(element);
  return element;
}
function action(parent, text, onclick, className = '') {
  const button = add(parent, 'button', text, className);
  button.onclick = onclick;
  return button;
}
function message(text, style = 'reply') {
  $('#welcome').hidden = true;
  const element = add(feed, 'div', text, style);
  feed.scrollTop = feed.scrollHeight;
  return element;
}
// A bearer token instead of a cookie. The Codespaces tunnel can mix cookies between visitors.
const session = {
  get: () => localStorage.getItem('twiggy'),
  set: token => token ? localStorage.setItem('twiggy', token) : localStorage.removeItem('twiggy'),
  headers: () => session.get() ? {Authorization:'Bearer ' + session.get()} : {}
};
async function api(path, body, method = body ? 'POST' : 'GET') {
  const response = await fetch('/api/' + path, {
    method, headers: {'Content-Type':'application/json', ...session.headers()}, body:JSON.stringify(body)
  });
  if (response.ok && path === 'chat') return response;
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    if (response.status === 401 && profile) { session.set(null); location.reload(); }
    const detail = data.detail;
    throw Error(Array.isArray(detail) ? detail.map(d => d.msg).join(', ') : detail || 'Please try again.');
  }
  return data;
}

for (const name of ['peanut','tree_nut','shellfish','gluten','egg','dairy','soy']) {
  const label = add($('fieldset'), 'label', name.replace('_',' '));
  const box = document.createElement('input');
  Object.assign(box, {name:'allergens', value:name, type:'checkbox'});
  label.prepend(box);
}
function openForm(next) {
  mode = next;
  form.reset();
  $('#credentials').hidden = mode === 'profile';
  $('#profile').hidden = mode === 'login';
  for (const field of form.querySelectorAll('input,select')) {
    field.disabled = !!field.closest('[hidden]');
    if (profile && field.name === 'allergens') field.checked = profile.allergens.includes(field.value);
    else if (profile && field.name in profile) field.value = profile[field.name];
  }
  $('#error').textContent = '';
  $('#title').textContent = $('#save').textContent = {
    profile:'Save preferences', login:'Sign in', signup:'Create account'
  }[mode];
  $('#alternate').textContent = {
    profile:'Sign out', login:'Create an account', signup:'Already registered? Sign in'
  }[mode];
  $('#modal').showModal();
}
$('#close').onclick = () => $('#modal').close();
$('#account').onclick = () => openForm(profile ? 'profile' : 'login');
$('#join').onclick = $('#edit').onclick = $('#location').onclick = () => openForm(profile ? 'profile' : 'signup');
$('#alternate').onclick = async () => {
  if (mode !== 'profile') return openForm(mode === 'signup' ? 'login' : 'signup');
  try { await api('logout', {}); session.set(null); location.reload(); }
  catch (err) { $('#error').textContent = err.message; }
};
form.elements.city.onchange = () => {
  form.elements.lat.value = '';
  form.elements.lng.value = '';
};
form.onsubmit = async event => {
  event.preventDefault();
  $('#save').disabled = true;
  try {
    const data = new FormData(form);
    const {email, password, ...prefs} = Object.fromEntries(data);
    if (mode !== 'login') {
      prefs.budget = Number(prefs.budget);
      for (const key of ['lat','lng']) prefs[key] = prefs[key] ? Number(prefs[key]) : null;
      prefs.allergens = data.getAll('allergens');
    }
    if (mode === 'profile') await api('profile', prefs, 'PATCH');
    else {
      const account = await api(mode, {email, password, profile:mode === 'signup' ? prefs : undefined});
      session.set(account.token);
    }
    $('#modal').close();
    form.reset();
    disableReviews();
    await load();
    input.focus();
  } catch (err) { $('#error').textContent = err.message; }
  finally { $('#save').disabled = false; }
};

let reviewRef;
function disableReviews() {
  reviewRef = undefined;
  document.querySelectorAll('.preview button').forEach(b => b.disabled = true);
}
function renderCart(cart) {
  if (cartRevision !== undefined && cart.revision !== cartRevision) disableReviews();
  cartRevision = cart.revision;
  $('#share').disabled = !cart.lines.length;
  const lines = $('#lines');
  lines.replaceChildren();
  const count = cart.lines.reduce((sum, line) => sum + line.quantity, 0);
  $('#count').textContent = count;
  $('#compact').textContent = 'Cart ' + count;
  $('#total strong').textContent = '₹' + cart.total;
  if (!count) {
    const empty = add(lines, 'p', '', 'empty');
    add(empty, 'span', '🥡');
    add(empty, 'strong', 'Your cart is empty');
    add(empty, 'small', 'Your picks will appear here.');
    return;
  }
  add(lines,"h3",cart.restaurant_name);
  for (const line of cart.lines) {
    const row = add(lines,'div','','row');
    add(row,'strong',line.name);
    add(row,'span','₹' + line.price * line.quantity);
    const controls = add(lines,'div','','row');
    const edit = async delta => {
      if (busy) return;
      busy = true;
      disableReviews();
      try {
        const quantity = line.quantity + delta;
        renderCart(await api('cart/items', {dish_id:line.dish_id, operation:quantity ? 'set':'remove',
          quantity:quantity || 1, expected_revision:cart.revision}));
      } catch (err) { message(err.message); }
      finally { busy = false; }
    };
    action(controls,'−',() => edit(-1)).ariaLabel = 'Decrease ' + line.name;
    add(controls,'span',line.quantity);
    action(controls,'+',() => edit(1)).ariaLabel = 'Increase ' + line.name;
    add(controls,'small','Spice ' + line.spice_level + '/5');
  }
  add(lines,'p','Estimated delivery · ' + cart.eta_minutes + ' min');
  action(lines,'Review cart',() => send('preview'));
}
function showReview(cart) {
  renderCart(cart);
  reviewRef = cart.review_ref;
  const review = message('', 'preview');
  add(review,'h3','Review your order · ' + cart.restaurant_name);
  for (const line of cart.lines) add(review,'p',line.quantity + ' × ' + line.name + ' · ₹' + line.price * line.quantity);
  add(review,'p',profile.address + ', ' + profile.city);
  add(review,'p','₹' + cart.total + ' · ' + cart.eta_minutes + ' min');
  if (cart.total > 2000) add(review,'p','Orders above ₹2,000 require two approvals.');
  action(review,'Yes, confirm',() => send('yes'),'primary');
  action(review,'No',() => send('no'));
}
async function send(text) {
  if (!text.trim() || busy) return;
  input.value = text;
  if (!profile) return openForm('login');
  busy = true;
  const review_ref = reviewRef ?? '';
  disableReviews();
  input.value = '';
  $('#send').disabled = true;
  message(text,'mine');
  const pending = message('Checking…','trace');
  let reply;
  try {
    const response = await api('chat',{text,review_ref});
    let buffer = '';
    function consume(line) {
      if (!line.trim()) return;
      const event = JSON.parse(line);
      pending.remove();
      if (event.type === 'tool') message([event.name.replaceAll('_',' '),event.summary].filter(Boolean).join(' · '),'trace');
      if (event.type === 'model') message('understood by ' + event.name + ' · ' + event.summary,'trace');
      if (event.type === 'preview') showReview(event);
      if (event.type === 'error') message(event.message);
      if (event.type === 'text') {
        reply ??= message('');
        reply.textContent += event.text;
      }
      feed.scrollTop = feed.scrollHeight;
    }
    const reader = response.body.pipeThrough(new TextDecoderStream()).getReader();
    while (true) {
      const {value, done} = await reader.read();
      if (done) break;
      buffer += value;
      const lines = buffer.split('\n');
      buffer = lines.pop();
      lines.forEach(consume);
    }
    consume(buffer);
    if (reply && window.speechSynthesis) {
      action(feed,'Read aloud',() => speak(reply.textContent),'listen');
      if ($('#autoSpeak').checked) speak(reply.textContent);
    }
  } catch (err) { message(err.message); }
  finally {
    pending.remove();
    try { renderCart(await api('cart')); } catch (err) { message(err.message); }
    busy = false;
    wake();
    $('#send').disabled = false;
    feed.scrollTop = feed.scrollHeight;
  }
}
$('#composer').onsubmit = event => { event.preventDefault(); send(input.value); };
input.onkeydown = event => {
  if (event.key === 'Enter' && !event.shiftKey && !event.isComposing) {
    event.preventDefault();
    send(input.value);
  }
};
document.querySelectorAll('[data-text]').forEach(b => b.onclick = () => send(b.dataset.text));

const quiet = $('#quiet');
function silence() {
  window.speechSynthesis?.cancel();
  quiet.hidden = true;
}
function speak(text) {
  if ($('#mic').classList.contains('active')) return;
  silence();
  const speech = new SpeechSynthesisUtterance(text);
  speech.lang = 'en-IN';
  quiet.hidden = false;
  speech.onend = speech.onerror = () => {
    if (!speechSynthesis.speaking) quiet.hidden = true;
  };
  speechSynthesis.speak(speech);
}
quiet.onclick = silence;
$('#audioLabel').hidden = !window.speechSynthesis;
$('#autoSpeak').onchange = silence;
const Recognition = window.SpeechRecognition || window.webkitSpeechRecognition;
if (Recognition) {
  const mic = $('#mic');
  const recorder = new Recognition();
  $('#language').hidden = false;
  mic.hidden = false;
  mic.onclick = () => {
    if (mic.classList.contains('active')) return recorder.stop();
    silence();
    recorder.lang = $('#language').value;
    try { recorder.start(); }
    catch { $('#hint').textContent = 'Could not start dictation. Check microphone access.'; return; }
    mic.classList.add('active');
    $('#hint').textContent = 'Listening… Review your words before sending.';
  };
  recorder.onresult = event => {
    input.value = event.results[0][0].transcript;
    input.focus();
  };
  recorder.onend = () => {
    mic.classList.remove('active');
    if ($('#hint').textContent.startsWith('Listening')) $('#hint').textContent = 'Review your words before sending.';
  };
  recorder.onerror = event => {
    mic.classList.remove('active');
    $('#hint').textContent = event.error === 'not-allowed'
      ? 'Microphone blocked. Allow access in browser settings or type your request.'
      : ['network', 'service-not-allowed'].includes(event.error)
        ? 'This browser has no speech service. Open Genie in Chrome or type your request.'
        : 'I didn’t catch that. Try again or type your request.';
  };
}
let moving = false, wake = () => {};
function watchOrders() {
  moving = false;
  events?.abort();
  events = new AbortController();
  // A buffering proxy can hold an SSE response indefinitely. Fall back to snapshots.
  clearTimeout(fallback);
  const stream = events;
  async function poll() {
    if (stream !== events) return;
    stream.abort();
    try {
      const snapshot = await api('orders');
      if (stream === events) renderStatus(snapshot);
    } catch {
      // Reconnect on the next tick. Authentication failures already redirect.
    }
    if (stream === events) fallback = setTimeout(poll, 3000);
  }
  fallback = setTimeout(poll, 4500);
  // EventSource cannot send an Authorization header, so read the same event stream with fetch.
  async function listen() {
    while (!stream.signal.aborted) {
      try {
        const response = await fetch('/api/orders/events', {headers:session.headers(), signal:stream.signal});
        if (!response.ok) return;
        const reader = response.body.pipeThrough(new TextDecoderStream()).getReader();
        let buffer = '';
        while (true) {
          const {value, done} = await reader.read();
          if (done) break;
          buffer += value;
          const parts = buffer.split('\n\n');
          buffer = parts.pop();
          for (const part of parts.filter(p => p.startsWith('data: '))) {
            clearTimeout(fallback);
            renderStatus(JSON.parse(part.slice(6)));
          }
        }
      } catch { /* Reconnect below unless this stream was replaced. */ }
      // Some hosts end idle streams. Check rarely unless an order is moving or was just placed.
      const pause = moving ? 2000 : 15000;
      await new Promise(resolve => { wake = resolve; setTimeout(resolve, pause); });
      while (document.hidden && !moving && !stream.signal.aborted) {
        await new Promise(resolve => { wake = resolve; setTimeout(resolve, 5000); });
      }
    }
  }
  listen();
  function renderStatus({orders}) {
    const [latest] = orders;
    if (!latest) return;
    const {order_id, status, total} = latest;
    moving = !['DELIVERED','CANCELLED'].includes(status);
    const label = status.replaceAll('_',' ').toLowerCase();
    const key = order_id + status;
    if (previousOrder === key) return;
    if (previousOrder !== undefined) message('Order ' + label + ' · ₹' + total, 'trace');
    previousOrder = key;
    const box = $('#order');
    box.hidden = false;
    box.replaceChildren();
    add(box,'h3','Order ' + label);
    add(box,'p',order_id + ' · ₹' + total);
    if (['PLACED','ACCEPTED'].includes(status)) action(box,'Cancel order', async () => {
      if (!confirm('Cancel this order?')) return;
      try { await api('orders/' + encodeURIComponent(order_id) + '/cancel', {}); }
      catch (err) { message(err.message); }
    });
  };
}
async function load() {
  profile = await api('profile');
  $('#join').hidden = true;
  $('#account').textContent = 'Profile';
  $('#location').hidden = false;
  $('#location').textContent = profile.city + ' ⌄';
  $('#summary').textContent = [profile.diet, '₹' + profile.budget + ' budget',
    profile.allergens.length ? 'Avoid ' + profile.allergens.join(', ') : ''].filter(Boolean).join(' · ');
  $('#edit').textContent = 'Edit preferences →';
  renderCart(await api('cart'));
  watchOrders();
  await Promise.all([offerUsual(), loadIdeas()]);
  $('#sharing').hidden = false;
  if (inviteToken) await openMenu();
}
// Offer the most repeated past order that is still available under the current profile.
async function offerUsual() {
  $('#usual')?.remove();
  try {
    const {usuals} = await api('orders/usual');
    const best = usuals.find(b => !b.blockers.length);
    if (!best) return;
    const items = best.lines.map(d => d.quantity + ' × ' + d.name).join(', ');
    const button = action($('#suggestions'), 'Your usual from ' + best.restaurant_name + '? ' + items,
      () => send('my usual'));
    button.id = 'usual';
    $('#suggestions').prepend(button);
  } catch { /* A missing suggestion should not block ordering. */ }
}
let cartRevision;
renderCart({lines:[],total:0});
let inviteToken = new URLSearchParams(location.hash.slice(1)).get('group');
if (inviteToken) history.replaceState(null, '', location.pathname);
load().catch(err => {
  if (profile) message(err.message);
  else if (inviteToken) {
    openForm('login');
    $('#title').textContent = 'Sign in to join group';
  }
});

// Local meal-time suggestion. The same policy checks apply to chip clicks and typed requests.
const ideaButton = add($('#suggestions'), 'button', '');
const ANYTIME = ['pav bhaji','paneer','rice','khichdi','idli','vada','salad','gulab jamun','rasmalai'];
let menuNames; // Eligible dish names for the signed-in profile. Undefined before sign-in.
async function loadIdeas() {
  try {
    const {restaurants} = await api('restaurants');
    menuNames = restaurants.flatMap(r => r.dishes.map(d => d.name.toLowerCase()));
  } catch { menuNames = undefined; }
  refreshIdea();
}
function refreshIdea(now = new Date()) {
  const hour = Number(new Intl.DateTimeFormat('en-GB', {
    timeZone: 'Asia/Kolkata', hour: '2-digit', hourCycle: 'h23'
  }).format(now));
  const [period, ideas] = hour < 5 ? ['Late night',['khichdi','roll']] :
    hour < 11 ? ['Breakfast',['dosa','idli','upma']] :
    hour < 16 ? ['Lunch',['rice','thali','biryani']] :
    hour < 19 ? ['Snack',['chaat','vada pav','roll']] : ['Dinner',['paneer','thali','khichdi']];
  const orderable = list => menuNames ? list.filter(i => menuNames.some(name => name.includes(i))) : list;
  const choices = [orderable(ideas), orderable(ANYTIME)].find(list => list.length);
  ideaButton.hidden = !choices;
  if (!choices) return;
  const idea = choices[hour % choices.length];
  ideaButton.textContent = period + ' idea · ' + idea;
  ideaButton.onclick = () => send('Suggest ' + idea);
}
refreshIdea();
document.addEventListener("visibilitychange", () => refreshIdea());
setInterval(() => refreshIdea(), 60000);

// A share token lives only in this tab. Never send it in a URL or store it on disk.
const shareStatus = $('#shareStatus');
$('#share').onclick = async () => {
  try {
    const share = await api('groups', undefined, 'POST');
    $('#invite').value = location.origin + '/#group=' + encodeURIComponent(share.token);
    $('#linkbox').hidden = false;
    shareStatus.textContent = 'Expires at ' + new Date(share.expires_at * 1000).toLocaleTimeString();
  } catch (err) { shareStatus.textContent = err.message; }
};
$('#copy').onclick = async () => {
  try {
    await navigator.clipboard.writeText($('#invite').value);
    shareStatus.textContent = 'Private link copied. Share only with your group.';
  } catch {
    $('#invite').select();
    shareStatus.textContent = 'Copy the selected invitation manually.';
  }
};
$('#revoke').onclick = async () => {
  try {
    await api('groups', undefined, 'DELETE');
    $('#invite').value = '';
    $('#linkbox').hidden = true;
    shareStatus.textContent = 'Invite revoked.';
  } catch (err) { shareStatus.textContent = err.message; }
};
async function refreshHost(auto) {
  if (busy || !profile) return;
  const before = cartRevision;
  try {
    const cart = await api('cart');
    if (busy || before !== cartRevision) return;
    if (cart.revision !== before) {
      renderCart(cart);
      shareStatus.textContent = 'Cart updated. Review again before checkout.';
      message(shareStatus.textContent, 'trace');
    } else if (!auto) shareStatus.textContent = 'Cart is up to date.';
  } catch (err) { shareStatus.textContent = err.message; }
}
$('#refresh').onclick = () => refreshHost(false);
setInterval(() => {
  if (!document.hidden && (!$('#linkbox').hidden || $('#sharing details').open)) refreshHost(true);
}, 4000);
$('#leave').onclick = () => $('#group').close();
$('#group').onclose = () => {
  inviteToken = null;
  $('#menu').replaceChildren();
};
$('#retry').onclick = () => openMenu();
async function openMenu(notice = '') {
  const dialog = $('#group'), menu = $('#menu'), feedback = $('#groupNotice');
  if (!dialog.open) dialog.showModal();
  menu.replaceChildren();
  feedback.textContent = 'Finding options…';
  $('#retry').disabled = true;
  try {
    const data = await api('groups/menu', {token:inviteToken});
    if (!inviteToken) return;
    $('#groupTitle').textContent = data.restaurant_name;
    feedback.textContent = notice || (data.dishes.length ? '' : 'No eligible items available.');
    for (const dish of data.dishes) {
      const row = add(menu, 'div', '', 'row');
      const info = add(row, 'div', '');
      add(info, 'strong', dish.name + ' · ₹' + dish.price);
      add(info, 'small', dish.veg_type + ' · Spice ' + dish.spice_level + '/5');
      if (dish.allergens.length) add(info, 'small', 'Contains ' + dish.allergens.join(', '));
      const qty = add(row, 'select', '', 'guestQty');
      qty.setAttribute('aria-label', 'Quantity of ' + dish.name);
      for (let n = 1; n <= dish.max_quantity; n++) {
        add(qty, 'option', n + ' × ₹' + dish.price + ' = ₹' + n * dish.price).value = n;
      }
      action(row, 'Add', async () => {
        const quantity = Number(qty.value);
        for (const button of dialog.querySelectorAll('#menu button,#retry')) button.disabled = true;
        try {
          await api('groups/add', {token:inviteToken,dish_id:dish.dish_id,quantity,revision:data.revision});
          if (inviteToken) await openMenu('Added ' + quantity + ' × ' + dish.name + ' to the group cart.');
        } catch (err) {
          feedback.textContent = err.message + ' Refresh the menu to try again.';
          $('#retry').disabled = false;
        }
        dialog.scrollTop = 0;
      }, 'primary');
    }
  } catch (err) { feedback.textContent = err.message; }
  finally { $('#retry').disabled = false; }
}

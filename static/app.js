
const API = '/api';
function token(){ return localStorage.getItem('cosd_token'); }
function setToken(t){ localStorage.setItem('cosd_token', t); }
function authHeaders(){ return token() ? { 'Authorization': 'Bearer ' + token() } : {}; }

document.getElementById('btnLogin').onclick = async ()=>{
  const u = document.getElementById('username').value;
  const p = document.getElementById('password').value;
  const res = await fetch(API + '/login', { method:'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify({username:u,password:p}) });
  if(res.ok){
    const data = await res.json();
    setToken(data.token);
    document.getElementById('loginBox').classList.add('hidden');
    document.getElementById('appArea').classList.remove('hidden');
    loadData();
  }else{
    const err = await res.json();
    document.getElementById('loginMsg').innerText = err.detail || 'Login failed';
  }
};

document.getElementById('btn-logout').onclick = ()=>{ localStorage.removeItem('cosd_token'); location.reload(); };
document.getElementById('btn-refresh').onclick = ()=> loadData();
document.getElementById('btn-new').onclick = ()=> showForm({});
document.getElementById('btn-export').onclick = ()=> { window.location = API + '/export/coupons.csv'; };
document.getElementById('btn-undeposited').onclick = async ()=>{
  const res = await fetch(API + '/reports/undeposited', { headers: authHeaders() });
  const data = await res.json();
  let html = '<h3>Undeposited Report</h3><table><tr><th>Coupon</th><th>Guest</th><th>Amount</th><th>Deposited</th><th>Due</th></tr>';
  data.forEach(r => {
    html += `<tr><td>${r.coupon_number}</td><td>${r.guest_name}</td><td>${r.amount_received}</td><td>${r.amount_deposited_bank}</td><td>${r.due_to_deposit}</td></tr>`;
  });
  html += '</table>';
  document.getElementById('table-area').innerHTML = html;
};

async function loadData(){
  const res = await fetch(API + '/coupons', { headers: authHeaders() });
  if(res.status === 401){ alert('Session expired. Please login again.'); localStorage.removeItem('cosd_token'); location.reload(); return; }
  const data = await res.json();
  renderTable(data);
}
function renderTable(rows){
  const area = document.getElementById('table-area');
  if(rows.length === 0){ area.innerHTML = '<p>No records</p>'; return; }
  let html = '<table><thead><tr>' +
    '<th>ID</th><th>Serial</th><th>Guest</th><th>Coupon#</th><th>Amount</th><th>Resort</th><th>Booking</th><th>Actions</th>' +
    '</tr></thead><tbody>';
  rows.forEach(r => {
    html += `<tr>
      <td>${r.id}</td>
      <td>${r.serial_number || ''}</td>
      <td>${r.guest_name || ''}</td>
      <td>${r.coupon_number || ''}</td>
      <td>${r.amount_received || ''}</td>
      <td>${r.resort_name || ''}</td>
      <td>${r.booking_received ? 'Y' : 'N'}</td>
      <td>
        <button onclick="edit(${r.id})">Edit</button>
        <button onclick="del(${r.id})">Delete</button>
      </td>
    </tr>`;
  });
  html += '</tbody></table>';
  area.innerHTML = html;
}
async function del(id){
  if(!confirm('Delete record?')) return;
  await fetch(API + '/coupons/' + id, { method: 'DELETE', headers: authHeaders() });
  loadData();
}
async function edit(id){
  const res = await fetch(API + '/coupons/' + id, { headers: authHeaders() });
  const r = await res.json();
  showForm(r);
}
function showForm(data = {}){
  const area = document.getElementById('form-area');
  area.style.display = 'block';
  area.innerHTML = `
    <div style="margin-bottom:8px;"><label>Guest name<input id="guest_name" value="${data.guest_name || ''}" /></label></div>
    <div style="margin-bottom:8px;"><label>Coupon number<input id="coupon_number" value="${data.coupon_number || ''}" /></label></div>
    <div style="margin-bottom:8px;"><label>Amount received<input id="amount_received" value="${data.amount_received || ''}" /></label></div>
    <div style="margin-bottom:8px;"><label>Commission amount<input id="commission_amount" value="${data.commission_amount || ''}" /></label></div>
    <div style="margin-bottom:8px;"><label>Amount deposited in bank<input id="amount_deposited_bank" value="${data.amount_deposited_bank || ''}" /></label></div>
    <div style="margin-bottom:8px;"><label>Resort name<input id="resort_name" value="${data.resort_name || ''}" /></label></div>
    <div style="margin-bottom:8px;"><label>Booking received<select id="booking_received"><option value=\"false\">N</option><option value=\"true\">Y</option></select></label></div>
    <div><button id="saveBtn">Save</button> <button id="cancelBtn">Cancel</button></div>
  `;
  if(data.booking_received) document.getElementById('booking_received').value = 'true';
  document.getElementById('saveBtn').onclick = async ()=>{
    const payload = {
      guest_name: document.getElementById('guest_name').value,
      coupon_number: document.getElementById('coupon_number').value,
      amount_received: parseFloat(document.getElementById('amount_received').value) || 0,
      commission_amount: parseFloat(document.getElementById('commission_amount').value) || 0,
      amount_deposited_bank: parseFloat(document.getElementById('amount_deposited_bank').value) || 0,
      resort_name: document.getElementById('resort_name').value,
      booking_received: document.getElementById('booking_received').value === 'true'
    };
    if(data.id){
      await fetch(API + '/coupons/' + data.id, { method: 'PUT', headers: Object.assign({'Content-Type':'application/json'}, authHeaders()), body: JSON.stringify(payload) });
    }else{
      await fetch(API + '/coupons', { method: 'POST', headers: Object.assign({'Content-Type':'application/json'}, authHeaders()), body: JSON.stringify(payload) });
    }
    area.style.display = 'none';
    loadData();
  };
  document.getElementById('cancelBtn').onclick = ()=> area.style.display = 'none';
}

// if token exists, auto-show app
if(token()){
  document.getElementById('loginBox').classList.add('hidden');
  document.getElementById('appArea').classList.remove('hidden');
  loadData();
}

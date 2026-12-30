/* Garage Logbook's client: server-rendered shell, data over /api. Classic
   scripts sharing one global scope, loaded in order by index.html; boot.js,
   the last, starts the page. This one holds the helpers every other file uses. */

const PERM_LABELS={can_add_cars:'Add vehicles',can_edit_cars:'Edit vehicles',can_delete_cars:'Delete vehicles',can_add_records:'Add records',can_edit_records:'Edit records',can_delete_records:'Delete records',can_import:'Import records',can_export:'Export records',can_edit_shared_cars:'Edit shared vehicles'};
const RANGE_LABELS={all:'All time',year:'This year',month:'This month'};
const $=id=>document.getElementById(id);
const ic=(n,c='')=>`<svg class="i ${c}" aria-hidden="true"><use href="#i-${n}"/></svg>`;
const sleep=ms=>new Promise(res=>setTimeout(res,ms));

// ————— Text and dates —————
function esc(s){if(s==null||s==='')return'';const d=document.createElement('div');d.textContent=String(s);return d.innerHTML}
function attr(s){return esc(s).replace(/"/g,'&quot;')}
function formatDate(s,opts){if(!s)return'—';const d=new Date(s+(s.includes('T')?'':'T00:00:00'));return d.toLocaleDateString('en-US',opts||{year:'numeric',month:'short',day:'numeric'})}
function shortDate(s){if(!s)return'—';const d=new Date(s+'T00:00:00'),now=new Date();return d.toLocaleDateString('en-US',d.getFullYear()===now.getFullYear()?{month:'short',day:'numeric'}:{year:'numeric',month:'short',day:'numeric'})}
function n(v){return Number(v).toLocaleString('en-US')}
function plural(k,one,many){return`${n(k)} ${k===1?one:(many||one+'s')}`}
function typeClass(t){return't-'+String(t||'maintenance').toLowerCase()}
function initials(s){return(s||'?').split(/\s+/).map(w=>w[0]).join('').slice(0,2).toUpperCase()}
function debounce(fn,ms=300){let t;return(...a)=>{clearTimeout(t);t=setTimeout(()=>fn(...a),ms)}}

// ————— Server —————
async function api(url,opts){const r=await fetch(url,opts);if(r.status===401){window.location.href='/login';throw new Error('Signed out')}return r}
async function getJSON(url){const r=await api(url);if(!r.ok)throw new Error('Could not load '+url);return r.json()}
async function errorOf(r,fallback){try{return(await r.json()).error||fallback}catch(e){return fallback}}
// Options for a request that sends JSON.
function jsonOpts(method,body){return{method,headers:{'Content-Type':'application/json'},body:JSON.stringify(body)}}
function hasPerm(p){return USER_PERMS[p]===true}

// ————— Toasts —————
// One at a time, in the kit's style (static/ui/css/dialogs.css): a new one
// replaces the last.
// action: a button on it, {label, run}, with longer to reach it.
function toast(msg,type='success',action=null){
    document.querySelectorAll('.toast').forEach(t=>t.remove());
    const err=type==='error',el=document.createElement('div');
    el.className='toast'+(err?' toast--error':'');el.setAttribute('role',err?'alert':'status');el.textContent=msg;document.body.appendChild(el);
    if(action){const b=document.createElement('button');b.className='toast-action';b.textContent=action.label;b.onclick=()=>{el.remove();action.run()};el.appendChild(b)}
    setTimeout(()=>{el.classList.add('is-leaving');setTimeout(()=>el.remove(),260)},action?8000:err?5000:2800);
}

// ————— Markup several views build —————
function emptyBlock(title,text,extra='',attrs=''){return`<div class="empty"${attrs}><p class="empty-title">${title}</p><p class="empty-text">${text}</p>${extra}</div>`}
// The primary button an empty list offers, for users allowed to use it.
function addButton(perm,onclick,label){return hasPerm(perm)?`<button class="btn btn--primary" onclick="${onclick}">${ic('plus')}${label}</button>`:''}
function iconBtn(onclick,label,icon,danger){return`<button class="iconbtn iconbtn--sm${danger?' iconbtn--danger':''}" onclick="${onclick}" aria-label="${label}" title="${label}">${ic(icon)}</button>`}
// A settings row with a switch: the checkbox's id, its title, a line under it.
function switchRow(id,title,sub,checked){return`<label class="row-set"><span class="row-set-text"><span class="row-set-title">${title}</span>${sub?`<span class="row-set-sub">${sub}</span>`:''}</span><span class="switch"><input type="checkbox" id="${id}" ${checked?'checked':''}></span></label>`}
function kpiBody(label,value,note){return`<span class="kpi-label">${label}</span><span class="kpi-value">${value}</span><span class="kpi-note">${note}</span>`}
// A reminder's state as a chip: red overdue, amber due soon, else nothing.
function statusChip(status){return status==='overdue'?'<span class="chip chip--red">Overdue</span>':status==='due_soon'?'<span class="chip chip--amber">Due soon</span>':''}

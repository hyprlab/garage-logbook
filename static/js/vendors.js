// ————— Vendors —————
// A saved list per user, offered on the record's Vendor field. Records keep the
// vendor as plain text, so the field still takes anything typed.
let vendorList=[];
// Same matching rule as vendor_key() in app.py: case, accents, spacing and
// punctuation are ignored and '&' reads as 'and'.
function vendorKey(s){return(s||'').normalize('NFKD').replace(/\p{M}/gu,'').toLowerCase().replace(/&/g,'and').replace(/[^\p{L}\p{N}]/gu,'')}
async function loadVendors(){try{const r=await api('/api/vendors');if(r.ok)vendorList=await r.json()}catch(e){}return vendorList}
function sortVendors(){vendorList.sort((a,b)=>a.name.localeCompare(b.name,undefined,{sensitivity:'base'}))}
async function createVendor(name){
    name=name.replace(/\s+/g,' ').trim();if(!name)return null;
    const r=await api('/api/vendors',jsonOpts('POST',{name}));
    const d=await r.json();if(!r.ok)throw new Error(d.error||'The vendor could not be saved.');
    if(!vendorList.some(v=>v.id===d.id)){vendorList.push(d);sortVendors()}
    return{vendor:d,created:r.status===201};
}

// ————— The Vendor field: a combo box over the saved list —————
// c is one field's state: its input, its menu, the items listed and the one
// highlighted.
function initVendorCombo(input){
    const c={input,menu:input.parentElement.querySelector('.combo-menu'),active:-1,items:[]};
    input.addEventListener('focus',()=>comboRender(c,false));
    input.addEventListener('click',()=>{if(!comboOpen(c))comboRender(c,false)});
    input.addEventListener('input',()=>comboRender(c));
    input.addEventListener('blur',()=>comboClose(c));
    input.addEventListener('keydown',e=>comboKey(c,e),true);
    // mousedown, not click: keeps focus in the input so blur does not close the menu first.
    c.menu.addEventListener('mousedown',e=>{e.preventDefault();const el=e.target.closest('.combo-item');if(el)comboChoose(c,+el.dataset.i)});
}
const comboOpen=c=>c.menu.classList.contains('open');
function comboClose(c){c.menu.classList.remove('open');c.input.setAttribute('aria-expanded','false');c.active=-1}
function comboHighlight(c){c.menu.querySelectorAll('.combo-item').forEach((el,i)=>el.classList.toggle('active',i===c.active));const el=c.menu.querySelectorAll('.combo-item')[c.active];if(el)el.scrollIntoView({block:'nearest'})}
// filtering=false (focus, click, arrow keys) lists every vendor when the
// field already holds a saved one, so switching vendors needs no clearing.
function comboRender(c,filtering=true){
    const typed=c.input.value.replace(/\s+/g,' ').trim(),q=vendorKey(typed);
    c.items=comboItems(typed,q,filtering);
    c.menu.innerHTML=comboHtml(c.items);c.active=q&&c.items.length?Math.max(0,c.items.findIndex(it=>it.type==='pick'&&vendorKey(it.name)===q)):-1;comboHighlight(c);
    c.menu.classList.add('open');c.input.setAttribute('aria-expanded','true');
}
// The saved vendors matching what is typed, then an offer to save it when it is new.
function comboItems(typed,q,filtering){
    const saved=q&&vendorList.some(v=>vendorKey(v.name)===q),f=filtering||!saved?q:'';
    const items=vendorList.filter(v=>!f||vendorKey(v.name).includes(f)).map(v=>({type:'pick',name:v.name}));
    if(q&&!saved)items.push({type:'add',name:typed});
    return items;
}
function comboHtml(items){
    if(!items.length)return`<div class="combo-empty">No saved vendors yet. Type a name to add one.</div>`;
    return items.map((it,i)=>it.type==='pick'?`<div class="combo-item" role="option" data-i="${i}">${esc(it.name)}</div>`:`<div class="combo-item combo-add" role="option" data-i="${i}">${ic('plus')}Add “${esc(it.name)}” to vendors</div>`).join('');
}
async function comboChoose(c,i){
    const it=c.items[i];if(!it)return;
    if(it.type==='pick'){c.input.value=it.name;comboClose(c);return}
    try{const res=await createVendor(it.name);c.input.value=res.vendor.name;comboClose(c);toast(res.created?'Vendor added':'Vendor already saved')}catch(e){toast(e.message,'error')}
}
function comboKey(c,e){
    if(e.key==='ArrowDown'||e.key==='ArrowUp')comboMove(c,e);
    else if(e.key==='Enter'&&comboOpen(c)&&c.active>=0){e.preventDefault();comboChoose(c,c.active)}
    else if(e.key==='Escape'&&comboOpen(c)){e.stopPropagation();e.preventDefault();comboClose(c)}
    else if(e.key==='Tab')comboClose(c);
}
// The arrow keys open the list, then move through it, wrapping at either end.
function comboMove(c,e){
    e.preventDefault();if(!comboOpen(c)){comboRender(c,false);return}if(!c.items.length)return;
    c.active=e.key==='ArrowDown'?(c.active+1)%c.items.length:(c.active<=0?c.items.length-1:c.active-1);comboHighlight(c);
}

// ————— Vendors in Settings —————
async function loadVendorsSettings(){await loadVendors();renderVendorsSettings()}
function renderVendorsSettings(){
    $('vendorsList').innerHTML=vendorList.length?vendorList.map(v=>vendorItem(v)).join('')
        :'<div class="manage-empty">No saved vendors yet. Add one above, or from the Vendor field on a record.</div>';
}
function vendorItem(v){
    const actions=iconBtn(`editVendor(${v.id})`,'Rename','edit')+iconBtn(`deleteVendor(${v.id})`,'Remove','delete',true);
    return`<div class="manage-item" data-id="${v.id}"><div class="manage-meta"><span class="manage-title">${esc(v.name)}</span></div><div class="manage-actions">${actions}</div></div>`;
}
function editVendor(id){
    const v=vendorList.find(x=>x.id===id),row=document.querySelector(`.manage-item[data-id="${id}"]`);if(!v||!row)return;
    row.innerHTML=`<input type="text" class="input manage-edit" maxlength="100" value="${attr(v.name)}" aria-label="Vendor name"><button class="btn btn--sm btn--primary">Save</button><button class="btn btn--sm btn--ghost">Cancel</button>`;
    const inp=row.querySelector('input'),[save,cancel]=row.querySelectorAll('button');
    save.onclick=()=>saveVendorName(id,inp.value);cancel.onclick=renderVendorsSettings;
    inp.addEventListener('keydown',e=>{if(e.key==='Enter'){e.preventDefault();saveVendorName(id,inp.value)}else if(e.key==='Escape'){e.stopPropagation();renderVendorsSettings()}});
    inp.focus();inp.select();
}
async function saveVendorName(id,name){
    const v=vendorList.find(x=>x.id===id);name=name.replace(/\s+/g,' ').trim();if(!v)return;if(name===v.name){renderVendorsSettings();return}
    try{const r=await api('/api/vendors/'+id,jsonOpts('PUT',{name}));const d=await r.json();if(!r.ok)throw new Error(d.error||'The vendor could not be renamed.');v.name=d.name;sortVendors();renderVendorsSettings();toast('Vendor renamed')}
    catch(e){toast(e.message,'error')}
}
async function settingsAddVendor(e){
    e.preventDefault();const inp=$('newVendorName');if(!inp.value.trim())return;
    try{const res=await createVendor(inp.value);inp.value='';renderVendorsSettings();toast(res.created?'Vendor added':'Vendor already saved')}catch(err){toast(err.message,'error')}
}
async function deleteVendor(id){
    const v=vendorList.find(x=>x.id===id);if(!v||!confirm(`Remove “${v.name}” from saved vendors? Records that use it keep the name.`))return;
    try{const r=await api('/api/vendors/'+id,{method:'DELETE'});if(!r.ok)throw new Error(await errorOf(r,'The vendor could not be removed.'));vendorList=vendorList.filter(x=>x.id!==id);renderVendorsSettings();toast('Vendor removed')}
    catch(e){toast(e.message,'error')}
}

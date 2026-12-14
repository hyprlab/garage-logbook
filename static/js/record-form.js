// ————— Record form: the slideout, for adding and editing —————
let recordEditId=null;
// Without a record, a blank form to add one; with one, that record to edit.
async function openRecordPanel(rec){
    const f=$('recordForm'),editing=!!(rec&&rec.id),edited=editing?rec:null;
    if(!carsCache.length)await fetchCars().catch(()=>{});
    if(!carsCache.length){toast('Add a vehicle first, then log records against it.','error');openCarModal();return}
    if(!editing)viewedRecord=null;
    resetRecordForm(f,edited);
    const sel=fillRecordCars(edited);
    labelRecordForm(editing);
    if(editing)fillRecordForm(f,rec);
    else{
        f.service_date.valueAsDate=new Date();
        loadMaintResetOptions(+sel.value);
    }
    setCostMode(editing&&isItemized(rec));
    showRecordForm(f,editing);
}
// The panel slides in with the form, or turns to it when already open.
function showRecordForm(f,editing){
    const wasOpen=$('recordPanel').classList.contains('is-open');
    setRecordMode(editing?'edit':'add');openModal('recordPanel');
    setTimeout(()=>f.title.focus({preventScroll:true}),wasOpen?40:330);
}
// The form emptied, then given the parts and links of the record being edited.
function resetRecordForm(f,rec){
    f.reset();recordEditId=rec?rec.id:null;f.maint_id.value=recordEditId||'';
    $('galleryThumbs').innerHTML='';$('recordDocList').innerHTML='';
    $('partsList').innerHTML='';(rec?rec.parts||[]:[]).forEach(p=>addPartRow(p));
    $('recordLinks').innerHTML='';(rec?rec.links||[]:[]).forEach(l=>addLinkRow('recordLinks',l));
}
// The vehicle a record is for: its own when editing, which cannot change, else
// the one on screen or the first.
function fillRecordCars(rec){
    const sel=$('recordCar');
    sel.innerHTML=carOptions(carsCache);
    sel.value=String(rec?rec.car_id:(currentCarId||carsCache[0].id));
    sel.disabled=!!rec;
    return sel;
}
function labelRecordForm(editing){
    $('recordPanelTitle').textContent=editing?'Edit record':'Add service record';
    $('recordSubmitBtn').textContent=editing?'Save changes':'Save record';
    $('attachTitle').textContent=editing?'Add attachments':'Attachments';
}
function fillRecordForm(f,rec){
    f.title.value=rec.title;f.service_date.value=rec.service_date;f.odometer.value=rec.odometer??'';
    f.parts_vendor.value=rec.parts_vendor||'';f.cost.value=rec.cost??'';f.notes.value=rec.notes||'';
    const amt=v=>v!=null&&v!==''?moneyIn(v):'';COST_LINES.forEach(k=>f[k].value=amt(rec[k]));
    const ty=f.querySelector(`[name="maintenance_type"][value="${rec.maintenance_type}"]`);if(ty)ty.checked=true;
    $('maintResetBlock').classList.add('hidden');maintResetReminders=[];
}
// Cancel: back to the record when editing one that was open, else close.
function cancelRecordForm(){
    if(recordMode==='edit'&&viewedRecord){renderRecordView(viewedRecord);setRecordMode('view')}
    else closeModal('recordPanel');
}
function onRecordCarChange(){loadMaintResetOptions(+$('recordCar').value)}
function openEditMaintModal(id){const e=maintEntries.find(x=>x.id===id);if(e)openRecordPanel(e)}
async function submitRecord(e){
    e.preventDefault();const f=e.target,b=$('recordSubmitBtn'),label=b.textContent,carId=+$('recordCar').value,editId=recordEditId;
    const body=recordFormData(f);if(!body)return;
    b.disabled=true;b.textContent='Saving…';
    try{
        const r=editId?await api('/api/maintenance/'+editId,{method:'PUT',body})
                      :await api('/api/cars/'+carId+'/maintenance',{method:'POST',body});
        if(!r.ok)throw new Error(await errorOf(r,'The record could not be saved.'));
        toast(editId?'Record updated':'Record saved');
        await afterRecordSaved(editId,carId);
    }catch(err){toast(err.message,'error')}finally{b.disabled=false;b.textContent=label}
}
// The form's fields, with the parts and links as JSON; null, with the field
// focused, when a part has no name or a link no address.
function recordFormData(f){
    const itemized=costItemized();
    const unnamed=itemized&&[...$('partsList').children].find(row=>{const p=readPartRow(row);return!p.name&&(p.vendor||p.cost!=='')});
    if(unnamed){toast('Each part needs a name.','error');unnamed.querySelector('[data-k="name"]').focus();return null}
    f.parts.value=JSON.stringify(itemized?readParts():[]);
    if(!checkLinks('recordLinks'))return null;
    f.links.value=JSON.stringify(readLinks('recordLinks'));
    // A single cost drops any lines typed under Itemized before switching back.
    const body=new FormData(f);if(!itemized)COST_LINES.forEach(k=>body.set(k,''));
    return body;
}
async function afterRecordSaved(editId,carId){
    if(editId){   // back to the record, as it now reads
        const fresh=await freshRecord(carId,editId);afterRecordChange();
        if(fresh)openMaintDetail(fresh);else closeModal('recordPanel');
    }else{
        closeModal('recordPanel');
        if(currentView==='car-detail'&&currentCarId!==carId)go('car/'+carId);else afterRecordChange();
    }
}

// Counters to restart from the record being logged, rather than relying on the
// title matching.
let maintResetReminders=[];
async function loadMaintResetOptions(carId){
    maintResetReminders=[];const block=$('maintResetBlock'),list=$('maintResetList');
    block.classList.add('hidden');list.innerHTML='';if(!carId)return;
    try{const r=await api(`/api/cars/${carId}/reminders`);if(!r.ok)return;const rs=await r.json();if(+$('recordCar').value!==carId||recordEditId)return;maintResetReminders=rs}catch(e){return}
    if(!maintResetReminders.length)return;
    block.classList.remove('hidden');renderMaintResetOptions();
}
function renderMaintResetOptions(){
    const list=$('maintResetList');if(!list||!maintResetReminders.length)return;
    const f=$('recordForm'),odo=(f.odometer.value||'').trim(),sd=f.service_date.value;
    const ticked=new Set([...list.querySelectorAll('input:checked')].map(i=>i.value));
    list.innerHTML=maintResetReminders.map(r=>{
        const time=r.interval_type==='time',val=time?sd:odo;
        const to=val?(time?`from ${formatDate(val)}`:`from ${dist(val)}`):(time?'Set a service date first':'Enter an odometer first');
        return`<label class="reset-row${val?'':' disabled'}"><input type="checkbox" name="reset_reminders" value="${r.id}"${val?'':' disabled'}${val&&ticked.has(String(r.id))?' checked':''}><span class="reset-name">${esc(r.title)}</span><span class="reset-to">${to}</span></label>`;
    }).join('');
}

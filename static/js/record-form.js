// ————— Record form: the panel, for adding and editing —————
let recordEditId=null;
// Without a record, a blank form to add one; with one, that record to edit.
async function openRecordPanel(rec){
    if(formSaving('recordPanel')||(!rec&&addingRecord()))return;
    if(!carsCache.length)await fetchCars().catch(()=>{});
    if(!carsCache.length){toast('Add a vehicle first, then log records against it.','error');openCarForm();return}
    const f=$('recordForm'),edited=rec&&rec.id?rec:null;
    letGo('recordPanel');viewedRecord=edited;
    prepareRecordForm(f,edited);
    setRecordMode(edited?'edit':'add');openPanel('recordPanel');
    f.title.focus({preventScroll:true});
    watchForm('recordPanel',f,()=>openRecordPanel(rec),restoreRecord);
}
// Asked to add one with the form open for it already: that one goes on.
function addingRecord(){
    if(!isPanelOpen('recordPanel')||recordMode!=='add'||!drafts.recordPanel)return false;
    $('recordForm').title.focus();return true;
}
function prepareRecordForm(f,rec){
    resetRecordForm(f,rec);
    const sel=fillRecordCars(rec);
    labelRecordForm(!!rec);
    if(rec)fillRecordForm(f,rec);
    else{
        f.service_date.valueAsDate=new Date();
        loadMaintResetOptions(+sel.value);
    }
    setCostMode(!!rec&&isItemized(rec));
}
// What an Undo puts back besides the fields: the lines of the cost, and the
// reminders that were ticked.
async function restoreRecord(typed){
    $('partsList').innerHTML='';typed.parts.forEach(p=>addPartRow(p));
    setCostMode(costItemized());
    if(recordEditId)return;
    await loadMaintResetOptions(+$('recordCar').value);
    $('maintResetList').querySelectorAll('input').forEach(i=>{i.checked=typed.ticks.includes(i.value)});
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
    $('recordPanel-title').textContent=editing?'Edit record':'Add service record';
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
    if(recordMode==='edit'&&viewedRecord){letGo('recordPanel');renderRecordView(viewedRecord);setRecordMode('view');$('recordPanel-title').focus()}
    else closePanel();
}
function onRecordCarChange(){loadMaintResetOptions(+$('recordCar').value)}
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
    formSettled('recordPanel');
    if(!isPanelOpen('recordPanel')){afterRecordChange();return}   // closed while it was saved
    if(editId){   // back to the record, as it now reads
        const fresh=await freshRecord(carId,editId);afterRecordChange();
        if(fresh)openMaintDetail(fresh);else closePanel();
    }else{
        closePanel();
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

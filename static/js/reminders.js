// ————— Reminder wording —————
const MONTH_DAYS=30.44;
function reminderCountdown(r){
    if(r.interval_type==='time'){
        const rem=r.days_remaining;if(rem==null)return{big:'—',lbl:'no starting point'};
        const a=Math.abs(rem);
        if(rem<=0)return{big:n(a),lbl:a===1?'day overdue':'days overdue'};
        if(a<60)return{big:n(a),lbl:a===1?'day left':'days left'};
        const mo=Math.round(a/MONTH_DAYS);return{big:n(mo),lbl:mo===1?'month left':'months left'};
    }
    const rem=r.miles_remaining;if(rem==null)return{big:'—',lbl:'no starting point'};
    if(rem<=0)return{big:n(Math.abs(rem)),lbl:`${U.dist==='km'?'km':'miles'} overdue`};
    return{big:n(rem),lbl:`${U.dist==='km'?'km':'miles'} left`};
}
function reminderShort(r){
    if(r.interval_type==='time'){const d=r.days_remaining;if(d==null)return'—';const a=Math.abs(d);return(a<60?plural(a,'day'):Math.round(a/MONTH_DAYS)+' mo')+(d<=0?' over':'')}
    const m=r.miles_remaining;if(m==null)return'—';return dist(Math.abs(m))+(m<=0?' over':'');
}
function reminderSub(r){
    if(r.interval_type==='time'){
        const mo=Number(r.interval_months)||0,every=`Every ${plural(mo,'month')}`;
        return r.next_due_date?`${every}, next on ${formatDate(r.next_due_date)}`:`${every}. Log a matching record or set a last-done date.`;
    }
    const every=`Every ${dist(r.interval_miles)}`;
    return r.next_due_odometer!=null?`${every}, next at ${dist(r.next_due_odometer)}`:`${every}. Log a matching record or set a last-done mileage.`;
}
// A reminder's estimated cost, in whole units when it has no cents.
function reminderEstimate(r){const v=r.estimated_cost;return v==null?'':`Est. ${money(v,Number.isInteger(+v)?0:U.digits)}`}
function meter(r){const f=r.remaining_fraction;if(f==null)return'';const pct=Math.max(2,Math.min(100,Math.round((1-f)*100)));return`<div class="meter"><span style="width:${pct}%"></span></div>`}
// The interval empty lists suggest, in the user's distance unit.
function exampleInterval(){return U.dist==='km'?'10,000 kilometers':'5,000 miles'}

// ————— Reminders on a vehicle's page —————
async function loadReminders(){
    if(!currentCarId)return;const carId=currentCarId;
    let list;try{list=await getJSON(`/api/cars/${carId}/reminders`)}catch(e){console.error(e);return}
    if(carId!==currentCarId)return;
    $('remindersList').innerHTML=list.length?list.map(r=>reminderCard(r)).join('')
        :emptyBlock('No reminders',`Count down to the next service by mileage, like every ${exampleInterval()}, or by time, like every 24 months.`);
}
function reminderCard(r){
    const{big,lbl}=reminderCountdown(r);
    const est=r.estimated_cost!=null?`<div class="rem-est">${reminderEstimate(r)}</div>`:'';
    const links=(r.links||[]).length?`<div class="rem-links">${r.links.map(l=>linkTag(l,'rem-link')).join('')}</div>`:'';
    return`<div class="rem s-${r.status}">
            <div class="rem-title"><span>${esc(r.title)}</span>${statusChip(r.status)}</div>
            <div class="rem-sub">${reminderSub(r)}</div>
            ${est}
            ${links}
            <div class="rem-val">${big}</div><div class="rem-lbl">${lbl}</div>
            ${meter(r)}
            <div class="rem-actions">${reminderActions(r)}</div>
        </div>`;
}
function reminderActions(r){
    const edit=hasPerm('can_edit_records')?`<button class="iconbtn iconbtn--sm" title="Edit reminder" aria-label="Edit reminder" data-rem='${attr(JSON.stringify(r))}' onclick="openReminderForm(JSON.parse(this.dataset.rem))">${ic('edit')}</button>`:'';
    return edit+(hasPerm('can_delete_records')?`<button class="iconbtn iconbtn--sm iconbtn--danger" title="Delete reminder" aria-label="Delete reminder" onclick="deleteReminder(${r.id})">${ic('delete')}</button>`:'');
}

// ————— The reminder form, in the panel —————
// Fields for the inactive mode are disabled so they neither block validation
// while hidden nor get posted; on an edit that leaves their stored values alone.
function setReminderMode(isTime){
    const f=$('reminderForm');
    f.querySelectorAll('[data-mode]').forEach(g=>{const on=(g.dataset.mode==='time')===isTime;g.classList.toggle('hidden',!on);g.querySelectorAll('input').forEach(i=>{i.disabled=!on})});
    f.querySelector(`[name="interval_mode"][value="${isTime?'time':'miles'}"]`).checked=true;
}
function reminderBody(form){
    const b=Object.fromEntries(new FormData(form).entries());
    b.interval_type=b.interval_mode==='time'?'time':'miles';delete b.id;delete b.interval_mode;
    b.links=readLinks('reminderLinks');return b;
}
function openReminderForm(r,car=r?r.car_id:currentCarId){
    const f=$('reminderForm');
    if(formSaving('reminderPanel'))return;
    letGo('reminderPanel');f.reset();f.id.value=r?r.id:'';
    f.dataset.car=car;   // the page may show another vehicle by the time it is saved
    $('reminderPanel-title').textContent=r?'Edit reminder':'Add reminder';$('reminderSubmitBtn').textContent=r?'Save changes':'Add reminder';
    if(r)fillReminderForm(f,r);
    $('reminderLinks').innerHTML='';(r&&r.links||[]).forEach(l=>addLinkRow('reminderLinks',l));
    setReminderMode(!!r&&r.interval_type==='time');
    openPanel('reminderPanel');f.title.focus({preventScroll:true});
    watchForm('reminderPanel',f,()=>openReminderForm(r,car),()=>setReminderMode(f.querySelector('[name="interval_mode"]:checked').value==='time'));
}
function fillReminderForm(f,r){
    f.title.value=r.title;f.interval_miles.value=r.interval_miles||'';f.interval_months.value=r.interval_months||'';
    f.last_done_odometer.value=r.last_done_odometer==null?'':r.last_done_odometer;f.last_done_date.value=r.last_done_date||'';f.notes.value=r.notes||'';
    f.estimated_cost.value=r.estimated_cost!=null?moneyIn(r.estimated_cost):'';
}
async function submitReminder(e){
    e.preventDefault();const f=e.target,id=f.id.value,b=$('reminderSubmitBtn'),label=b.textContent;
    if(!id&&!f.dataset.car)return;
    if(!checkLinks('reminderLinks'))return;
    b.disabled=true;b.textContent='Saving…';
    try{
        const r=await api(id?'/api/reminders/'+id:`/api/cars/${f.dataset.car}/reminders`,jsonOpts(id?'PUT':'POST',reminderBody(f)));
        if(!r.ok)throw new Error(await errorOf(r,'The reminder could not be saved.'));
        toast(id?'Reminder updated':'Reminder added');formSettled('reminderPanel');if(isPanelOpen('reminderPanel'))closePanel();loadReminders();loadSidebarCars();
    }catch(err){toast(err.message,'error')}finally{b.disabled=false;b.textContent=label}
}
async function deleteReminder(id){
    if(!confirm('Delete this reminder?'))return;
    try{const r=await api('/api/reminders/'+id,{method:'DELETE'});if(!r.ok)throw new Error();toast('Reminder deleted');if(+$('reminderForm').id.value===id)closeForm('reminderPanel');loadReminders();loadSidebarCars()}
    catch(e){toast('The reminder could not be deleted.','error')}
}

// ————— Vehicles cache, shared by the sidebar, dashboard and forms —————
let carsCache=[];
async function fetchCars(){const cars=await getJSON('/api/cars');carsCache=cars;return cars}
function carName(c){return`${c.year} ${c.make} ${c.model}`}
function carThumb(c){return c.image?`<img src="/uploads/cars/${attr(c.image)}" alt="" loading="lazy">`:ic('car')}
function carAlert(c){const rs=c.reminders||[];return rs.some(r=>r.status==='overdue')?'overdue':rs.some(r=>r.status==='due_soon')?'due_soon':null}
function carOptions(cars){return cars.map(c=>`<option value="${c.id}">${esc(carName(c))}</option>`).join('')}
const noPhoto=()=>`<div class="photo-empty">${ic('car')}</div>`;

async function loadSidebarCars(){
    try{
        const cars=await fetchCars();
        $('navCarCount').textContent=cars.length||'';
        $('sidebarCars').innerHTML=cars.length?cars.map(c=>`<li><a class="sideitem" data-car="${c.id}" href="#car/${c.id}" title="${attr(carName(c))}"><span class="sideitem-thumb">${carThumb(c)}</span><span class="sideitem-title">${esc(carName(c))}</span>${sideCount(c)}</a></li>`).join(''):`<li class="sidelist-empty">No vehicles yet</li>`;
        setActiveSidebarCar(currentCarId);
    }catch(e){console.error(e)}
}
// How many reminders are due on a vehicle, red when one is overdue.
function sideCount(c){
    const due=c.reminders_due||0;if(!due)return'';
    return`<span class="count ${carAlert(c)==='overdue'?'count--alert':'count--warn'}" title="${plural(due,'reminder')} due">${due}</span>`;
}
function setActiveSidebarCar(id){document.querySelectorAll('.sideitem').forEach(b=>b.classList.toggle('is-active',id!=null&&String(b.dataset.car)===String(id)))}

// ————— Vehicle add and edit —————
function photoPrompt(){return`${ic('image')}<b>Add a photo</b><small>Shown on the vehicle's page and in the sidebar</small>`}
async function openCarForm(id){
    const f=$('carForm');if(formSaving('carPanel'))return;
    letGo('carPanel');f.reset();f.car_id.value='';
    const p=$('carImagePreview');p.classList.remove('has-preview');p.innerHTML=photoPrompt();
    $('carPanel-title').textContent=id?'Edit vehicle':'Add vehicle';$('carSubmitBtn').textContent=id?'Save changes':'Add vehicle';
    if(id){
        try{const c=await getJSON('/api/cars/'+id);f.car_id.value=c.id;f.year.value=c.year;f.make.value=c.make;f.model.value=c.model;f.vin.value=c.vin||'';f.purchase_date.value=c.purchase_date||'';
            if(c.image){p.classList.add('has-preview');p.innerHTML=`<img src="/uploads/cars/${attr(c.image)}" alt="">`}}
        catch(e){toast('That vehicle could not be loaded.','error');return}
    }
    await loadCarShares(id);
    openPanel('carPanel');f.year.focus({preventScroll:true});
    watchForm('carPanel',f,()=>openCarForm(id),typed=>renderCarShares(typed.ticks.map(t=>+t.split('_').pop())));
}
async function submitCar(e){
    e.preventDefault();const f=e.target,id=f.car_id.value,b=$('carSubmitBtn'),label=b.textContent;
    b.disabled=true;b.textContent='Saving…';
    try{
        const r=await api(id?'/api/cars/'+id:'/api/cars',{method:id?'PUT':'POST',body:new FormData(f)});
        if(!r.ok)throw new Error(await errorOf(r,'The vehicle could not be saved.'));
        const car=await r.json();f.car_id.value=car.id;await saveCarShares(car.id);formSettled('carPanel');if(isPanelOpen('carPanel'))closePanel();await loadSidebarCars();
        if(id){toast('Vehicle updated');if(currentCarId==id)showCar(+id);else route()}
        else{toast('Vehicle added');go('car/'+car.id)}
    }catch(err){toast(err.message,'error')}finally{b.disabled=false;b.textContent=label}
}
async function deleteCar(id){
    const c=carsCache.find(x=>x.id===id),name=c?carName(c):'this vehicle';
    if(!confirm(`Delete ${name} and all of its records? This cannot be undone.`))return;
    try{const r=await api('/api/cars/'+id,{method:'DELETE'});if(!r.ok)throw new Error();toast('Vehicle deleted');closeFormsOf(id);await loadSidebarCars();if(currentCarId==id)go('garage');else route()}
    catch(e){toast('The vehicle could not be deleted.','error')}
}
// What the panel has of a vehicle that is gone goes with it.
function closeFormsOf(id){
    if(+$('carForm').car_id.value===id)closeForm('carPanel');
    if(+$('reminderForm').dataset.car===id)closeForm('reminderPanel');
    if(viewedRecord?viewedRecord.car_id===id:+$('recordCar').value===id)closeForm('recordPanel');
}
function deleteCurrentCar(){if(currentCarId)deleteCar(currentCarId)}

// ————— Vehicle page —————
async function showCar(id){
    const changing=currentCarId!==id;currentCarId=id;
    let car;try{car=await getJSON('/api/cars/'+id)}catch(e){toast('That vehicle was not found.','error');go('dashboard');return}
    if(changing){$('maintSearch').value='';$('maintenanceList').innerHTML='';$('remindersList').innerHTML='';selectedIds.clear();maintEntries=[];updateSelectionUI()}
    renderCarHero(car);carMenuFor(car);
    showView('car-detail',`<a class="crumb" href="#garage">My Garage</a><span class="crumb-sep">/</span><span>${esc(carName(car))}</span>`);
    currentCarId=id;setActiveSidebarCar(id);
    loadMaintenance();loadReminders();
}
// Edit and delete in the vehicle's menu, for those who may: a shared vehicle is its owner's to delete.
function carMenuFor(car){$('carMenuEdit').hidden=!car.can_edit;$('carMenuDelete').hidden=$('carMenuDeleteSep').hidden=!car.can_delete}
function renderCarHero(car){
    const owner=car.owner_name;
    const photo=car.image?`<img src="/uploads/cars/${attr(car.image)}" alt="" onclick="openLightbox(['/uploads/cars/${attr(car.image)}'],0)">`:noPhoto();
    $('carDetailHero').innerHTML=`
        <div class="car-photo">${photo}</div>
        <div class="car-info">
            <div><h2 class="car-name">${esc(carName(car))}</h2>
                <div class="car-meta">${carMeta(car,owner)}</div>
            </div>
            <div class="panel kpis car-stats" id="carStats"></div>
        </div>`;
}
// The VIN, the date of purchase and, for admins or a vehicle shared with the user, the owner, when known.
function carMeta(car,owner){
    const vin=car.vin?`<span title="VIN">${ic('tag')}<span class="vin">${esc(car.vin)}</span></span>`:'';
    const since=car.purchase_date?`<span>${ic('calendar')}Owned since ${formatDate(car.purchase_date,{month:'long',year:'numeric'})}</span>`:'';
    return vin+since+(owner?`<span title="Owner">${ic('account')}${esc(owner)}</span>`:'');
}
function renderCarStats(entries){
    const el=$('carStats');if(!el)return;
    const odo=Math.max(0,...entries.map(e=>+e.odometer||0)),spent=entries.reduce((a,e)=>a+(+e.cost||0),0);
    const last=entries.map(e=>e.service_date).sort().pop();
    el.innerHTML=`<div class="kpi">${kpiBody('Odometer',odo?n(odo):'—',odo?distWord(true):'No mileage logged')}</div>
        <div class="kpi">${kpiBody('Records',n(entries.length),last?'Last on '+formatDate(last):'None yet')}</div>
        <div class="kpi">${kpiBody('Spent',moneySplit(spent),'All time')}</div>
        <div class="kpi">${kpiBody('Average',entries.length?money(spent/entries.length,0):'—','Per record')}</div>`;
}

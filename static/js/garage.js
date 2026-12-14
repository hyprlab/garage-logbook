// ————— My Garage: a bay for each vehicle —————
async function loadCars(){
    const q=$('carSearch').value.trim();
    let cars;try{cars=await getJSON('/api/cars?q='+encodeURIComponent(q))}catch(e){console.error(e);return}
    const grid=$('carGrid');
    if(!cars.length){grid.innerHTML=garageEmpty(q);return}
    const isAdmin=CURRENT_USER.role==='admin';
    grid.innerHTML=cars.map(car=>bayCard(car,isAdmin)).join('');
}
const debouncedSearchCars=debounce(()=>loadCars());
function garageEmpty(q){
    if(q)return emptyBlock(`No vehicles match “${esc(q)}”`,'Search looks at the year, make, model and VIN.','',' style="grid-column:1/-1"');
    return`<div class="empty empty--page" style="grid-column:1/-1"><img src="/static/garage-logbook_logo.png" alt=""><h2 class="empty-title">Your garage is empty</h2><p class="empty-text">Add a vehicle to start logging its service history.</p>${addButton('can_add_cars','openCarModal()','Add a vehicle')}</div>`;
}
function bayCard(car,isAdmin){
    const photo=car.image?carThumb(car):noPhoto(),owner=isAdmin&&car.owner_name?`<p class="bay-owner">${esc(car.owner_name)}</p>`:'';
    return`<article class="bay" onclick="go('car/${car.id}')" onkeydown="if(event.key==='Enter')go('car/${car.id}')" tabindex="0" aria-label="${attr(carName(car))}">
            <div class="bay-photo">${photo}
                ${bayFlag(car)}
            </div>
            <div class="bay-actions">${bayActions(car)}</div>
            <div class="bay-body">
                <div><h3 class="bay-name">${esc(carName(car))}</h3>${owner}</div>
                <div class="bay-stats">
                    <div><div class="bay-stat-v">${car.latest_odometer?n(car.latest_odometer):'—'}</div><div class="bay-stat-l">${distWord(true)}</div></div>
                    <div><div class="bay-stat-v">${n(car.maintenance_count)}</div><div class="bay-stat-l">Records</div></div>
                    <div><div class="bay-stat-v">${money(car.total_cost,0)}</div><div class="bay-stat-l">Spent</div></div>
                </div>
                <div class="bay-rems">${bayReminders(car)}</div>
            </div>
        </article>`;
}
// A flag on the photo when a reminder is due, red when one is overdue.
function bayFlag(car){
    const due=car.reminders_due||0;if(!due)return'';
    return`<span class="bay-flag">${statusChip(carAlert(car)==='overdue'?'overdue':'due_soon')}</span>`;
}
function bayActions(car){
    const edit=hasPerm('can_edit_cars')?iconBtn(`event.stopPropagation();openCarModal(${car.id})`,'Edit vehicle','edit'):'';
    return edit+(hasPerm('can_delete_cars')?iconBtn(`event.stopPropagation();deleteCar(${car.id})`,'Delete vehicle','delete',true):'');
}
// The next few reminders, then how many more there are.
function bayReminders(car){
    const rs=car.reminders||[],more=(car.reminders_total||0)-rs.length;
    if(!rs.length)return`<span class="bay-none">No reminders set</span>`;
    return rs.map(r=>`<div class="bay-rem s-${r.status}"><span class="bay-rem-name">${esc(r.title)}</span><span class="bay-rem-val">${reminderShort(r)}</span>${meter(r)}</div>`).join('')
        +(more>0?`<span class="bay-more">${plural(more,'more reminder')}</span>`:'');
}

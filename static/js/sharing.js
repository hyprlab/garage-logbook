// ————— Sharing vehicles with editors (admins): from the vehicle form, or from a user's dialog —————
// A switch for each choice, on for those shared.
function shareRows(listId,choices,on,title,sub,empty){
    $(listId).innerHTML=choices.length?choices.map(c=>switchRow(`${listId}_${c.id}`,esc(title(c)),esc(sub(c)),on.includes(c.id))).join('')
        :`<div class="row-set"><span class="row-set-sub">${empty}</span></div>`;
}
function sharedIds(listId){return[...$(listId).querySelectorAll('input:checked')].map(i=>+i.id.split('_').pop())}
function shareFailed(listId){$(listId).innerHTML='<div class="row-set"><span class="row-set-sub">This list could not be loaded.</span></div>'}
async function putShares(url,key,listId){
    const r=await api(url,jsonOpts('PUT',{[key]:sharedIds(listId)}));
    if(!r.ok)throw new Error(await errorOf(r,'Who the vehicle is shared with could not be saved.'));
}

// The vehicle form: the editors it is shared with. A new vehicle is the admin's, so any editor can have it.
async function loadCarShares(id){
    if(CURRENT_USER.role!=='admin')return;
    try{const d=id?await getJSON(`/api/cars/${id}/access`):{choices:(await getJSON('/api/users')).filter(u=>u.role==='editor'),user_ids:[]};
        shareRows('carShareList',d.choices,d.user_ids,u=>u.display_name||u.username,u=>'@'+u.username,'There are no editors to share it with yet.')}
    catch(e){shareFailed('carShareList')}
}
async function saveCarShares(id){if(CURRENT_USER.role==='admin')await putShares(`/api/cars/${id}/access`,'user_ids','carShareList')}

// A user's dialog: the vehicles other users own that this user can reach.
async function loadUserShares(uid){
    try{const d=await getJSON(`/api/users/${uid}/vehicles`);
        shareRows('editShareList',d.choices,d.car_ids,carName,c=>'Owned by '+c.owner_name,'No other user has a vehicle yet.')}
    catch(e){shareFailed('editShareList')}
}
async function saveUserShares(uid){await putShares(`/api/users/${uid}/vehicles`,'car_ids','editShareList')}

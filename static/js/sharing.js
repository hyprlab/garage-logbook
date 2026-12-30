// ————— A vehicle's owner, and sharing it with editors (admins): from the vehicle form, or from a user's dialog —————
// A switch for each choice, on for those shared.
function shareRows(listId,choices,on,title,sub,empty){
    $(listId).innerHTML=choices.length?choices.map(c=>switchRow(`${listId}_${c.id}`,esc(title(c)),esc(sub(c)),on.includes(c.id))).join('')
        :`<div class="row-set"><span class="row-set-sub">${empty}</span></div>`;
}
function sharedIds(listId){return[...$(listId).querySelectorAll('input:checked')].map(i=>+i.id.split('_').pop())}
function shareFailed(listId){$(listId).innerHTML='<div class="row-set"><span class="row-set-sub">This list could not be loaded.</span></div>'}
async function putShares(url,body){
    const r=await api(url,jsonOpts('PUT',body));
    if(!r.ok)throw new Error(await errorOf(r,'Who the vehicle is shared with could not be saved.'));
}

// The vehicle form: its owner and the editors it is shared with. A new vehicle starts as the admin's.
let carOwners=[];
async function loadCarShares(id){
    if(CURRENT_USER.role!=='admin')return;
    try{const d=id?await getJSON(`/api/cars/${id}/access`):{owners:await getJSON('/api/users'),owner_id:CURRENT_USER.id,user_ids:[]};
        carOwners=d.owners;
        $('carOwner').innerHTML=d.owners.map(u=>`<option value="${u.id}">${esc(u.display_name||u.username)} (@${esc(u.username)})</option>`).join('');
        $('carOwner').value=d.owner_id;renderCarShares(d.user_ids)}
    catch(e){shareFailed('carShareList')}
}
// The share list: every editor but the chosen owner, keeping what is ticked.
function renderCarShares(on=sharedIds('carShareList')){
    const owner=+$('carOwner').value,editors=carOwners.filter(u=>u.role==='editor'&&u.id!==owner);
    shareRows('carShareList',editors,on,u=>u.display_name||u.username,u=>'@'+u.username,'There are no other editors to share it with.');
}
async function saveCarShares(id){
    if(CURRENT_USER.role==='admin')await putShares(`/api/cars/${id}/access`,{owner_id:+$('carOwner').value,user_ids:sharedIds('carShareList')});
}

// A user's dialog: the vehicles other users own that this user can reach.
async function loadUserShares(uid){
    try{const d=await getJSON(`/api/users/${uid}/vehicles`);
        shareRows('editShareList',d.choices,d.car_ids,carName,c=>'Owned by '+c.owner_name,'No other user has a vehicle yet.')}
    catch(e){shareFailed('editShareList')}
}
async function saveUserShares(uid){await putShares(`/api/users/${uid}/vehicles`,{car_ids:sharedIds('editShareList')})}

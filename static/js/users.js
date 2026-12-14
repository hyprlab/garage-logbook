// ————— Users and their permissions (admins) —————
async function loadUsers(){
    if(CURRENT_USER.role!=='admin')return;
    try{const users=await getJSON('/api/users');
        $('usersList').innerHTML=users.map(u=>userItem(u)).join('');
    }catch(e){console.error(e)}
}
function userItem(u){
    const self=u.id===CURRENT_USER.id,del=!self?iconBtn(`deleteUser(${u.id},'${attr(u.username)}')`,'Delete user','delete',true):'';
    const actions=iconBtn(`openEditUser(${u.id})`,'Edit user','edit')+del;
    return`<div class="manage-item"><span class="avatar avatar--${u.role}">${initials(u.display_name||u.username)}</span>
                <div class="manage-meta"><span class="manage-title">${esc(u.display_name||u.username)}${self?'<span class="chip">You</span>':''}</span><span class="manage-sub">@${esc(u.username)}, ${u.role==='admin'?'Admin':'Editor'}</span></div>
                <div class="manage-actions">${actions}</div></div>`;
}
function buildPermGrid(prefix,perms){
    $(prefix+'PermGrid').innerHTML=Object.entries(PERM_LABELS).map(([k,label])=>switchRow(`${prefix}Perm_${k}`,label,'',perms[k])).join('');
}
function getPermsFromGrid(prefix){const perms={};Object.keys(PERM_LABELS).forEach(k=>{const cb=$(prefix+'Perm_'+k);perms[k]=cb?cb.checked:false});return perms}
function togglePermPanel(prefix){
    const role=$(prefix+'Role').value,panel=$(prefix+'PermPanel');panel.hidden=role!=='editor';if(prefix==='edit')$('editSharePanel').hidden=role!=='editor';
    if(role==='editor')buildPermGrid(prefix,prefix==='new'?{can_add_cars:true,can_edit_cars:true,can_delete_cars:true,can_add_records:true,can_edit_records:true,can_delete_records:true,can_import:false,can_export:true}:getPermsFromGrid(prefix));
}
async function submitNewUser(){
    const u=$('newUsername').value.trim(),d=$('newDisplayName').value.trim(),p=$('newPassword').value,r=$('newRole').value;
    if(!u||!p){toast('A username and password are required.','error');return}
    try{const res=await api('/api/users',jsonOpts('POST',{username:u,display_name:d,password:p,role:r,permissions:r==='editor'?getPermsFromGrid('new'):{}}));
        if(!res.ok)throw new Error(await errorOf(res,'The user could not be added.'));
        toast('User added');closeModal('addUserModal');['newUsername','newDisplayName','newPassword'].forEach(id=>$(id).value='');loadUsers()}
    catch(e){toast(e.message,'error')}
}
async function openEditUser(uid){
    try{const users=await getJSON('/api/users'),u=users.find(x=>x.id===uid);if(!u)return;
        $('editUserId').value=u.id;$('editUsername').value=u.username;$('editDisplayName').value=u.display_name||'';$('editRole').value=u.role;$('editPassword').value='';
        $('editPermPanel').hidden=$('editSharePanel').hidden=u.role!=='editor';
        if(u.role==='editor')buildPermGrid('edit',u.effective_permissions||{});
        await loadUserShares(u.id);
        openModal('editUserModal')}catch(e){toast('That user could not be loaded.','error')}
}
async function submitEditUser(){
    const id=$('editUserId').value,role=$('editRole').value,pw=$('editPassword').value;
    const body={display_name:$('editDisplayName').value.trim(),role,permissions:role==='editor'?getPermsFromGrid('edit'):{}};if(pw)body.password=pw;
    try{const r=await api('/api/users/'+id,jsonOpts('PUT',body));if(!r.ok)throw new Error(await errorOf(r,'The user could not be saved.'));
        if(role==='editor')await saveUserShares(id);toast('User updated');closeModal('editUserModal');loadUsers()}
    catch(e){toast(e.message,'error')}
}
async function deleteUser(id,un){
    if(!confirm(`Delete the user “${un}”? Their vehicles and records are deleted with them.`))return;
    try{const r=await api('/api/users/'+id,{method:'DELETE'});if(!r.ok)throw new Error(await errorOf(r,'The user could not be deleted.'));toast('User deleted');loadUsers()}
    catch(e){toast(e.message,'error')}
}

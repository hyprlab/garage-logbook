// ————— The signed-in user: what they may do, their menu, their password —————
function applyPermVisibility(){
    document.querySelectorAll('.admin-only').forEach(el=>{if(CURRENT_USER.role!=='admin')el.hidden=true});
    Object.keys(PERM_LABELS).forEach(p=>{document.querySelectorAll('.perm-'+p).forEach(el=>{if(!USER_PERMS[p])el.hidden=true})});
}
function populateUserMenu(){
    const name=CURRENT_USER.display_name||CURRENT_USER.username;
    $('userAvatar').textContent=initials(name);$('userName').textContent=name;$('userRole').textContent=CURRENT_USER.role;
    $('profileAvatar').textContent=initials(name);$('profileName').textContent=name;
    $('profileSub').textContent='@'+CURRENT_USER.username+(CURRENT_USER.role==='admin'?', administrator':', editor');
}

async function doLogout(){await fetch('/api/auth/logout',{method:'POST'});window.location.href='/login'}
async function changePassword(){
    const c=$('currentPw').value,nw=$('newPw').value,c2=$('confirmPw').value;
    if(!c||!nw||!c2){toast('Fill in all three password fields.','error');return}
    if(nw!==c2){toast('The new passwords do not match.','error');return}
    if(nw.length<4){toast('The new password needs at least 4 characters.','error');return}
    try{const r=await api('/api/auth/change-password',jsonOpts('POST',{current_password:c,new_password:nw}));if(!r.ok)throw new Error(await errorOf(r,'The password could not be changed.'));toast('Password updated');['currentPw','newPw','confirmPw'].forEach(id=>$(id).value='')}catch(e){toast(e.message,'error')}
}
async function forceChangePassword(){
    const nw=$('forceNewPw').value,c=$('forceConfirmPw').value;
    if(!nw||!c){toast('Fill in both fields.','error');return}
    if(nw!==c){toast('The passwords do not match.','error');return}
    if(nw.length<4){toast('The password needs at least 4 characters.','error');return}
    try{const r=await api('/api/auth/change-password',jsonOpts('POST',{current_password:'admin',new_password:nw}));if(!r.ok)throw new Error(await errorOf(r,'The password could not be set.'));CURRENT_USER.must_change_password=0;toast('Password set');closeModal('forceChangePwModal')}catch(e){toast(e.message,'error')}
}

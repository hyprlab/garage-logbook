// ————— Backup and restore (admins) —————
function formatBytes(b){const u=['bytes','KB','MB','GB'];let i=0;while(b>=1024&&i<u.length-1){b/=1024;i++}return`${i?b.toFixed(b<10?1:0):b} ${u[i]}`}
async function loadBackupSummary(){
    resetRestore();
    const el=$('backupSummary');el.textContent='';
    try{const s=await getJSON('/api/backup/summary');
        el.textContent=`${plural(s.users,'user')}, ${plural(s.vehicles,'vehicle')}, ${plural(s.records,'record')}, ${plural(s.reminders,'reminder')} and ${plural(s.files,'photo or receipt','photos and receipts')}, about ${formatBytes(s.bytes)} before compression.`}
    catch(e){el.textContent=''}
}
// A plain download, so the browser saves a large backup straight to disk.
function downloadBackup(){
    toast('Preparing the backup. It downloads when it is ready.');
    const a=document.createElement('a');a.href='/api/backup';a.download='';document.body.appendChild(a);a.click();a.remove();
}
function resetRestore(){
    const i=$('restoreFile');i.value='';$('restoreBtn').disabled=true;$('restoreBtn').textContent='Restore backup';
    $('restoreLabel').innerHTML=`${ic('upload')}<span><b>Choose a backup file</b><small>The .zip that Download backup saves</small></span>`;
}
function onRestoreFile(input){
    const f=input.files&&input.files[0];if(!f){resetRestore();return}
    $('restoreLabel').innerHTML=`${ic('file')}<span><b>${esc(f.name)}</b><small>${formatBytes(f.size)}</small></span>`;
    $('restoreBtn').disabled=false;
}
// The backup goes up in pieces the server names the size of (90 MB), so a
// proxy's limit on one request, like Cloudflare's 100 MB, never applies. Each
// piece is retried a few times; then the restore runs on the server and the
// page asks how it is going until it is done.
function sendPiece(id,offset,blob,onProgress){
    return new Promise((resolve,reject)=>{
        const x=new XMLHttpRequest();x.open('PUT',`/api/backup/restore/${id}/chunk?offset=${offset}`);
        x.setRequestHeader('Content-Type','application/octet-stream');
        x.upload.onprogress=e=>{if(e.lengthComputable)onProgress(e.loaded)};
        x.onload=()=>{let d={};try{d=JSON.parse(x.responseText)}catch(e){}
            if(x.status===200)resolve(d.received);
            else{const err=new Error(d.error||(x.status===413?'The server refused a piece as too large.':`The upload failed (${x.status}).`));err.status=x.status;err.received=d.received;reject(err)}};
        x.onerror=()=>reject(Object.assign(new Error('The upload stopped. Check the connection and try again.'),{status:0}));
        x.send(blob);
    });
}
// One piece, tried up to four times; resolves to where the next piece starts.
async function sendPieceRetrying(id,offset,blob,onProgress,b){
    for(let attempt=1;;attempt++){
        try{return await sendPiece(id,offset,blob,onProgress)}
        catch(err){
            if(err.status===409&&typeof err.received==='number')return err.received;   // the server has more or less than we thought: carry on from there
            if(attempt>=4||(err.status>=400&&err.status<500))throw err;
            b.textContent=`Retrying (${attempt})`;await sleep(attempt*2000);
        }
    }
}
async function uploadBackup(f,id,size,b){
    const show=done=>{b.textContent=`Uploading ${Math.floor(done/f.size*100)}%`};
    let offset=0;
    while(offset<f.size){
        const end=Math.min(offset+size,f.size);
        offset=await sendPieceRetrying(id,offset,f.slice(offset,end),loaded=>show(offset+loaded),b);
        show(offset);
    }
}
// Plain fetch from here: the restore signs this session out when it finishes.
async function waitForRestore(id){
    for(;;){
        await sleep(1500);
        let st;try{st=await(await fetch(`/api/backup/restore/${id}`)).json()}catch(e){continue}
        if(st.state==='done'){toast('Backup restored. Sign in with an account from the backup.');setTimeout(()=>{window.location.href='/login'},1800);return}
        if(st.state==='failed')throw new Error(st.error||'The backup could not be restored.');
    }
}
async function restoreBackup(){
    const f=$('restoreFile').files[0];if(!f)return;
    if(!confirm('Restore this backup?\n\nEverything in this install is replaced by what is in the backup, and everyone is signed out. This cannot be undone. Download a backup of this install first if you may want it back.'))return;
    const b=$('restoreBtn'),fail=msg=>{toast(msg,'error');b.disabled=false;b.textContent='Restore backup'};
    b.disabled=true;b.textContent='Uploading 0%';
    try{
        const r=await api('/api/backup/restore',jsonOpts('POST',{size:f.size}));
        if(!r.ok)throw new Error(await errorOf(r,'The restore could not start.'));
        const{id,chunk_size:size}=await r.json();
        await uploadBackup(f,id,size,b);
        b.textContent='Restoring…';
        const fin=await api(`/api/backup/restore/${id}/finish`,{method:'POST'});
        if(!fin.ok)throw new Error(await errorOf(fin,'The restore could not start.'));
        await waitForRestore(id);
    }catch(err){fail(err.message)}
}

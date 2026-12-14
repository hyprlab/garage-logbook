// ————— Vehicle import from CSV (admins): every row checked, then the rows that pass added —————
let vehicleCsv=null;
function onVehicleCsv(input){
    vehicleCsv=input.files&&input.files[0]||null;$('vimpPreview').hidden=true;$('vimpDone').hidden=true;settingsWide(false);
    vehicleCsvLabel();if(vehicleCsv)vehicleImportSend(false);
}
// The file box names the chosen file, or asks for one.
function vehicleCsvLabel(){
    const face=$('vimpLabel');face.dataset.empty??=face.innerHTML;
    face.innerHTML=vehicleCsv?`${ic('file')}<span><b>${esc(vehicleCsv.name)}</b><small>${(vehicleCsv.size/1024).toFixed(1)} KB. Choose another file to replace it.</small></span>`:face.dataset.empty;
}
async function vehicleImportSend(commit){
    if(!vehicleCsv)return;const btn=$('vimpCommit');btn.disabled=true;
    const fd=new FormData();fd.append('file',vehicleCsv);if(commit)fd.append('commit','1');
    try{const r=await api('/api/import/vehicles',{method:'POST',body:fd});const d=await r.json();if(!r.ok)throw new Error(d.error);
        if(commit)vehicleImportDone(d.added);else renderVehiclePreview(d)}
    catch(e){toast(e.message,'error');btn.disabled=false}
}
function renderVehiclePreview(d){
    $('vimpSummary').innerHTML=importSummary(d.rows.length,d.valid_count);
    $('vimpHead').innerHTML=['','Row','Year','Make','Model','VIN','Purchased','Owner','Shared with','Problems'].map(c=>`<th>${c}</th>`).join('');
    $('vimpBody').innerHTML=d.rows.map(r=>vehicleRow(r)).join('');
    const b=$('vimpCommit');b.disabled=!d.valid_count;b.textContent=d.valid_count?`Import ${plural(d.valid_count,'vehicle')}`:'Nothing to import';
    $('vimpPreview').hidden=false;settingsWide(true);
}
function vehicleRow(r){
    const cells=[r._row_num,r.year,r.make,r.model,r.vin,r.purchase_date&&formatDate(r.purchase_date),r.owner,r.shared_with.join(', ')].map(v=>`<td>${esc(v)||'—'}</td>`).join('');
    return`<tr class="${r._valid?'row-valid':'row-invalid'}"><td><span class="row-status ${r._valid?'valid':'invalid'}"></span></td>${cells}${importProblems(r)}</tr>`;
}
function vehicleImportDone(added){
    vehicleCsv=null;$('vimpFile').value='';$('vimpPreview').hidden=true;vehicleCsvLabel();settingsWide(false);
    $('vimpDoneMsg').textContent=`${plural(added,'vehicle')} added.`;$('vimpDone').hidden=false;
    loadSidebarCars();if(currentView==='garage')loadCars();if(currentView==='dashboard')loadDashboard();
}

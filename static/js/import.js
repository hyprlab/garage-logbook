// ————— CSV import: upload, map columns, preview, import —————
let csvFile=null,csvHeaders=[],importPreviewData=null,importTargetCarId=null;
function importGoToStep(s){for(let i=1;i<=4;i++){$('importStep'+i).style.display='none';$('importStep'+i+'Indicator').classList.remove('active','done')}$('importStep'+s).style.display='';$('importStep'+s+'Indicator').classList.add('active');for(let i=1;i<s;i++)$('importStep'+i+'Indicator').classList.add('done');settingsWide(s===3)}
async function importLoadCars(preselect){
    const sel=$('importCarSelect'),cv=preselect?String(preselect):sel.value;
    try{const cars=await fetchCars();sel.innerHTML='<option value="">Choose a vehicle</option>'+carOptions(cars);if(cv)sel.value=cv}catch(e){}
    $('importNextStep1').disabled=!(sel.value&&csvFile);
}
function onCsvFileSelected(input){
    const info=$('csvFileInfo'),btn=$('importNextStep1');
    if(input.files&&input.files[0]){csvFile=input.files[0];info.style.display='block';info.innerHTML=`<span class="file-name">${esc(csvFile.name)}</span>, ${(csvFile.size/1024).toFixed(1)} KB`;
        const reader=new FileReader();reader.onload=e=>{const t=e.target.result;csvHeaders=parseCSVLine(t.split(/\r?\n/)[0]);const rc=t.split(/\r?\n/).filter(l=>l.trim()).length-1;info.innerHTML+=`, ${plural(csvHeaders.length,'column')}, ${plural(rc,'row')}`};reader.readAsText(csvFile);
        btn.disabled=!$('importCarSelect').value}
    else{csvFile=null;csvHeaders=[];info.style.display='none';btn.disabled=true}
}
document.addEventListener('change',e=>{if(e.target.id==='importCarSelect')$('importNextStep1').disabled=!(e.target.value&&csvFile)});
function parseCSVLine(l){const r=[];let c='',q=false;for(let i=0;i<l.length;i++){const ch=l[i];if(q){if(ch==='"'&&l[i+1]==='"'){c+='"';i++}else if(ch==='"')q=false;else c+=ch}else{if(ch==='"')q=true;else if(ch===','){r.push(c.trim());c=''}else c+=ch}}r.push(c.trim());return r}
function importGoToMapping(){if(!csvFile||!$('importCarSelect').value)return;importTargetCarId=$('importCarSelect').value;buildMappingUI();importGoToStep(2)}
function buildMappingUI(){
    const fields=[{key:'title',label:'Title',hint:'What was done',required:true},{key:'maintenance_type',label:'Type',hint:'Maintenance, Repair, Upgrade or Inspection'},{key:'service_date',label:'Service date',hint:'For example 2024-05-31',required:true},{key:'odometer',label:'Odometer',hint:'Mileage'},{key:'parts_vendor',label:'Vendor',hint:'Shop or parts supplier'},{key:'cost',label:'Cost',hint:'Amount paid'},{key:'notes',label:'Notes',hint:'Anything else'}];
    $('mappingGrid').innerHTML=fields.map(f=>mappingRow(f)).join('');
}
function mappingRow(f){
    const opts=csvHeaders.map(h=>`<option value="${attr(h)}" ${isAutoMatch(h,f.key)?'selected':''}>${esc(h)}</option>`).join('');
    return`<div class="mapping-row"><div class="mapping-field-label"><span>${f.label}${f.required?' <span class="req">*</span>':''}</span><span class="field-hint">${f.hint}</span></div><div class="mapping-arrow">${ic('arrow')}</div><div class="field"><select class="mapping-select" data-field="${f.key}"><option value="">Skip</option>${opts}</select></div></div>`;
}
function isAutoMatch(h,k){const nn=h.toLowerCase().replace(/[_\-\s]+/g,'');const m={title:['title','name','description','summary'],maintenance_type:['type','maintenancetype','category'],service_date:['date','servicedate'],odometer:['odometer','mileage','miles','kilometers','km','odo'],parts_vendor:['vendor','partsvendor','supplier','shop'],cost:['cost','price','amount','total'],notes:['notes','comment','comments','memo']};return(m[k]||[]).some(x=>nn===x||nn.includes(x))}
function getMapping(){const m={};document.querySelectorAll('.mapping-select').forEach(s=>{if(s.value)m[s.value]=s.dataset.field});return m}
async function importRunDryRun(){
    const m=getMapping(),mv=Object.values(m);
    if(!mv.includes('title')){toast('Choose the column that holds the title.','error');return}
    if(!mv.includes('service_date')){toast('Choose the column that holds the service date.','error');return}
    const btn=$('importNextStep2');btn.disabled=true;btn.textContent='Checking…';
    try{const fd=new FormData();fd.append('file',csvFile);fd.append('mapping',JSON.stringify(m));fd.append('car_id',importTargetCarId);
        const r=await api('/api/import/preview',{method:'POST',body:fd});const d=await r.json();if(!r.ok)throw new Error(d.error);
        importPreviewData=d;renderDryRunPreview(d);importGoToStep(3)}
    catch(e){toast(e.message,'error')}finally{btn.disabled=false;btn.textContent='Preview import'}
}
// The counts over an import preview: rows, ready, and with problems when any are.
function importSummary(rows,valid){
    const inv=rows-valid,bad=inv?`<div class="import-summary-stat bad"><span class="val">${n(inv)}</span><span class="lbl">With problems</span></div>`:'';
    return`<div class="import-summary-stat"><span class="val">${n(rows)}</span><span class="lbl">Rows</span></div><div class="import-summary-stat good"><span class="val">${n(valid)}</span><span class="lbl">Ready to import</span></div>${bad}`;
}
function renderDryRunPreview(d){
    $('importSummary').innerHTML=importSummary(d.row_count,d.valid_count);
    const eb=$('importErrors');
    if(d.errors.length){eb.style.display='';$('importErrorCount').textContent=plural(d.errors.length,'warning');$('importErrorsList').innerHTML=d.errors.map(e=>esc(e)).join('<br>')}else eb.style.display='none';
    $('importPreviewHead').innerHTML=['','Row','Title','Type','Date','Odometer','Vendor','Cost','Problems'].map(c=>`<th>${c}</th>`).join('');
    $('importPreviewBody').innerHTML=d.preview_rows.map(r=>previewRow(r)).join('');
    const cb=$('importCommitBtn');cb.disabled=d.valid_count===0;cb.textContent=d.valid_count?`Import ${plural(d.valid_count,'record')}`:'Nothing to import';
}
function previewRow(r){
    return`<tr class="${r._valid?'row-valid':'row-invalid'}"><td><span class="row-status ${r._valid?'valid':'invalid'}"></span></td><td>${r._row_num}</td><td>${esc(r.title)||'—'}</td><td>${esc(r.maintenance_type)}</td><td>${r.service_date||'—'}</td><td>${r.odometer!=null?n(r.odometer):'—'}</td><td>${esc(r.parts_vendor)||'—'}</td><td>${r.cost!=null?money(r.cost):'—'}</td>${importProblems(r)}</tr>`;
}
// A preview row's problems cell, which wraps rather than being cut off.
function importProblems(r){return`<td class="cell-problems">${r._errors.length?`<span class="cell-error">${esc(r._errors.join('; '))}</span>`:''}</td>`}
async function importCommit(){
    if(!importPreviewData||!importPreviewData.valid_count)return;const btn=$('importCommitBtn');btn.disabled=true;btn.textContent='Importing…';
    try{const r=await api('/api/import/commit',jsonOpts('POST',{car_id:importTargetCarId,rows:importPreviewData.preview_rows}));const d=await r.json();if(!r.ok)throw new Error(d.error);
        $('importDoneMsg').textContent=`${plural(d.imported,'record')} imported.${d.skipped?' '+plural(d.skipped,'row')+' skipped.':''}`;importGoToStep(4);loadSidebarCars();if(currentView==='dashboard')loadDashboard();if(currentCarId==importTargetCarId)afterRecordChange()}
    catch(e){toast(e.message,'error');btn.disabled=false;btn.textContent='Try again'}
}
function importReset(){csvFile=null;csvHeaders=[];importPreviewData=null;importTargetCarId=null;$('csvFileInput').value='';$('csvFileInfo').style.display='none';$('importNextStep1').disabled=true;importLoadCars();importGoToStep(1)}
function importViewCar(){if(importTargetCarId){closeModal('settingsModal');go('car/'+importTargetCarId)}}

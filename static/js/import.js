// ————— CSV import, of records or vehicles: upload, map columns, preview, import —————
// IMPORTS[kind] says what one kind of import needs: its fields, the preview's columns, how it is sent
// and saved. The records import is at the end of this file; the vehicle import in vehicle-import.js.
// The steps' markup is the import_wizard macro, whose ids all start with the kind.
const IMPORTS={},importState={};
function importStep(kind,s){
    for(let i=1;i<=4;i++){$(kind+'Step'+i).hidden=i!==s;const ind=$(kind+'Step'+i+'Ind');ind.classList.toggle('active',i===s);ind.classList.toggle('done',i<s)}
    settingsWide(s===3);
}
// The file box names the chosen file with its columns and rows, or asks for one.
function importFileChosen(kind,input){
    const st=importState[kind]={file:input.files&&input.files[0]||null,headers:[]},face=$(kind+'FileFace');
    face.dataset.empty??=face.innerHTML;
    if(!st.file){face.innerHTML=face.dataset.empty;importReady(kind);return}
    const reader=new FileReader();
    reader.onload=e=>{const lines=e.target.result.split(/\r?\n/),rows=lines.filter(l=>l.trim()).length-1;st.headers=parseCSVLine(lines[0]);
        face.innerHTML=`${ic('file')}<span><b>${esc(st.file.name)}</b><small>${plural(st.headers.length,'column')}, ${plural(rows,'row')}. Choose another file to replace it.</small></span>`;importReady(kind)};
    reader.readAsText(st.file);
}
// Map columns opens once there is a file and whatever else the import asks for first.
function importReady(kind){const st=importState[kind]||{};$(kind+'Next1').disabled=!(st.file&&(IMPORTS[kind].ready?.()??true))}
function parseCSVLine(l){const r=[];let c='',q=false;for(let i=0;i<l.length;i++){const ch=l[i];if(q){if(ch==='"'&&l[i+1]==='"'){c+='"';i++}else if(ch==='"')q=false;else c+=ch}else{if(ch==='"')q=true;else if(ch===','){r.push(c.trim());c=''}else c+=ch}}r.push(c.trim());return r}
function importToMapping(kind){
    const imp=IMPORTS[kind],st=importState[kind];if(!st?.file)return;imp.start?.(st);
    $(kind+'Mapping').innerHTML=imp.fields.map(f=>mappingRow(f,st.headers)).join('');importStep(kind,2);
}
function mappingRow(f,headers){
    const opts=headers.map(h=>`<option value="${attr(h)}" ${isAutoMatch(h,f.match)?'selected':''}>${esc(h)}</option>`).join('');
    return`<div class="mapping-row"><div class="mapping-field-label"><span>${f.label}${f.required?' <span class="req">*</span>':''}</span><span class="field-hint">${f.hint}</span></div><div class="mapping-arrow">${ic('arrow')}</div><div class="field"><select class="mapping-select" data-field="${f.key}"><option value="">Skip</option>${opts}</select></div></div>`;
}
function isAutoMatch(h,names){const nn=h.toLowerCase().replace(/[_\-\s]+/g,'');return names.some(x=>nn===x||nn.includes(x))}
function getMapping(kind){const m={};document.querySelectorAll(`#${kind}Mapping .mapping-select`).forEach(s=>{if(s.value)m[s.value]=s.dataset.field});return m}
// The file and its mapping, as both the preview and a vehicle import's commit send them.
function importForm(kind){const st=importState[kind],fd=new FormData();fd.append('file',st.file);fd.append('mapping',JSON.stringify(st.mapping));IMPORTS[kind].form?.(fd,st);return fd}
async function importPost(url,opts){const r=await api(url,opts),d=await r.json();if(!r.ok)throw new Error(d.error);return d}
async function importPreview(kind){
    const imp=IMPORTS[kind],st=importState[kind];st.mapping=getMapping(kind);
    const missing=imp.fields.find(f=>f.required&&!Object.values(st.mapping).includes(f.key));
    if(missing){toast(`Choose the column that holds the ${missing.label.toLowerCase()}.`,'error');return}
    const btn=$(kind+'Next2');btn.disabled=true;btn.textContent='Checking…';
    try{st.preview=await importPost(imp.url,{method:'POST',body:importForm(kind)});renderPreview(kind,st.preview);importStep(kind,3)}
    catch(e){toast(e.message,'error')}finally{btn.disabled=false;btn.textContent='Preview import'}
}
// The counts over an import preview: rows, ready, and with problems when any are.
function importSummary(rows,valid){
    const inv=rows-valid,bad=inv?`<div class="import-summary-stat bad"><span class="val">${n(inv)}</span><span class="lbl">With problems</span></div>`:'';
    return`<div class="import-summary-stat"><span class="val">${n(rows)}</span><span class="lbl">Rows</span></div><div class="import-summary-stat good"><span class="val">${n(valid)}</span><span class="lbl">Ready to import</span></div>${bad}`;
}
function renderPreview(kind,d){
    const imp=IMPORTS[kind],rows=d.preview_rows,warnings=rows.flatMap(r=>r._errors.map(e=>`Row ${r._row_num}: ${e}`));
    $(kind+'Summary').innerHTML=importSummary(d.row_count,d.valid_count);
    $(kind+'Errors').hidden=!warnings.length;$(kind+'ErrorCount').textContent=plural(warnings.length,'warning');$(kind+'ErrorsList').innerHTML=warnings.map(w=>esc(w)).join('<br>');
    $(kind+'Head').innerHTML=['','Row',...imp.columns,'Problems'].map(c=>`<th>${c}</th>`).join('');
    $(kind+'Body').innerHTML=rows.map(r=>previewRow(r,imp.cells(r))).join('');
    const b=$(kind+'Commit');b.disabled=!d.valid_count;b.textContent=d.valid_count?`Import ${plural(d.valid_count,imp.noun)}`:'Nothing to import';
}
// One row of the preview: its state, number and cells, then its problems, which wrap rather than being cut off.
function previewRow(r,cells){
    const tds=cells.map(v=>`<td>${v==null||v===''?'—':esc(v)}</td>`).join(''),problems=r._errors.length?`<span class="cell-error">${esc(r._errors.join('; '))}</span>`:'';
    return`<tr class="${r._valid?'row-valid':'row-invalid'}"><td><span class="row-status ${r._valid?'valid':'invalid'}"></span></td><td>${r._row_num}</td>${tds}<td class="cell-problems">${problems}</td></tr>`;
}
async function importCommit(kind){
    const imp=IMPORTS[kind],st=importState[kind];if(!st?.preview?.valid_count)return;
    const btn=$(kind+'Commit');btn.disabled=true;btn.textContent='Importing…';
    try{$(kind+'DoneMsg').textContent=await imp.commit(st);importStep(kind,4);loadSidebarCars();if(currentView==='dashboard')loadDashboard();imp.after?.(st)}
    catch(e){toast(e.message,'error');btn.disabled=false;btn.textContent='Try again'}
}
function importReset(kind){
    importState[kind]={};$(kind+'File').value='';const face=$(kind+'FileFace');if(face.dataset.empty)face.innerHTML=face.dataset.empty;
    importReady(kind);importStep(kind,1);
}
function importOpen(kind){closeModal('settingsModal');IMPORTS[kind].open(importState[kind])}

// ————— Importing a vehicle's service records —————
IMPORTS.records={url:'/api/import/preview',noun:'record',
    fields:[{key:'title',label:'Title',hint:'What was done',required:true,match:['title','name','description','summary']},
        {key:'maintenance_type',label:'Type',hint:'Maintenance, Repair, Upgrade or Inspection',match:['type','maintenancetype','category']},
        {key:'service_date',label:'Service date',hint:'For example 2024-05-31',required:true,match:['date','servicedate']},
        {key:'odometer',label:'Odometer',hint:'Mileage',match:['odometer','mileage','miles','kilometers','km','odo']},
        {key:'parts_vendor',label:'Vendor',hint:'Shop or parts supplier',match:['vendor','partsvendor','supplier','shop']},
        {key:'cost',label:'Cost',hint:'Amount paid',match:['cost','price','amount','total']},
        {key:'notes',label:'Notes',hint:'Anything else',match:['notes','comment','comments','memo']}],
    columns:['Title','Type','Date','Odometer','Vendor','Cost'],
    cells:r=>[r.title,r.maintenance_type,r.service_date,r.odometer!=null?n(r.odometer):'',r.parts_vendor,r.cost!=null?money(r.cost):''],
    ready:()=>!!$('recordsCar').value,
    start:st=>{st.carId=$('recordsCar').value},
    form:(fd,st)=>fd.append('car_id',st.carId),
    async commit(st){
        const d=await importPost('/api/import/commit',jsonOpts('POST',{car_id:st.carId,rows:st.preview.preview_rows}));
        return`${plural(d.imported,'record')} imported.${d.skipped?' '+plural(d.skipped,'row')+' skipped.':''}`;
    },
    after:st=>{if(currentCarId==st.carId)afterRecordChange()},
    open:st=>go('car/'+st.carId),
};
async function importLoadCars(preselect){
    const sel=$('recordsCar'),cv=preselect?String(preselect):sel.value;
    try{const cars=await fetchCars();sel.innerHTML='<option value="">Choose a vehicle</option>'+carOptions(cars);if(cv)sel.value=cv}catch(e){}
    importReady('records');
}
document.addEventListener('change',e=>{if(e.target.id==='recordsCar')importReady('records')});

// ————— Record rows: a vehicle's records, and the dashboard's recent ones —————
let maintSort='date_desc',maintEntries=[];
// Rows on a vehicle's page can be ticked for export, when the user may export.
const canSelect=()=>hasPerm('can_export');
function recordRow(e,showCar){
    const att=(e.images||[]).length,sel=!showCar&&canSelect(),on=sel&&selectedIds.has(e.id);
    const open=showCar?`goToMaintRecord(${e.car_id},${e.id})`:`openMaintDetailById(${e.id})`;
    const start=sel?selectableRowStart(e,open,on):`<button class="rrow" onclick="${open}">`;
    const clip=att?`<span class="r-attach" title="${plural(att,'attachment')}">${ic('paperclip')}${att}</span>`:'';
    return`${start}
        <span class="r-date">${shortDate(e.service_date)}</span>
        <span class="r-main"><span class="r-title">${esc(e.title)}${clip}</span><span class="r-sub">${showCar?esc(carName(e)):esc(e.parts_vendor||'No vendor')}</span></span>
        <span class="r-type tag ${typeClass(e.maintenance_type)}"><i class="dot"></i>${esc(e.maintenance_type)}</span>
        <span class="r-num r-odo">${e.odometer?dist(e.odometer):'—'}</span>
        <span class="r-num r-cost">${amountOrDash(e.cost)}</span>
    ${sel?'</div>':'</button>'}`;
}
// A row that can be ticked is a div acting as a button, with its checkbox.
function selectableRowStart(e,open,on){
    return`<div class="rrow rrow--sel${on?' is-selected':''}" role="button" tabindex="0" data-id="${e.id}" onclick="${open}" onkeydown="if(event.key==='Enter'&&event.target===this)${open}">
        <label class="r-check" onclick="event.stopPropagation()" title="Select"><input type="checkbox" ${on?'checked':''} onchange="toggleRecordSelect(${e.id},this.checked)" aria-label="Select ${attr(e.title)}"></label>`;
}
function recordHead(selectable){
    const all=selectable?`<label class="r-check" title="Select all"><input type="checkbox" id="selectAll" onchange="selectAllRecords(this.checked)" aria-label="Select all records"></label>`:'';
    return`<div class="rhead">${all}<span>Date</span><span>Service</span><span class="r-type">Type</span><span class="r-num r-odo">Odometer</span><span class="r-num">Cost</span></div>`;
}
async function goToMaintRecord(carId,maintId){pendingRecordId=maintId;go('car/'+carId)}

async function loadMaintenance(){
    if(!currentCarId)return;const carId=currentCarId,q=$('maintSearch').value.trim();
    let entries;try{entries=await getJSON(`/api/cars/${carId}/maintenance?q=${encodeURIComponent(q)}&sort=${maintSort}`)}catch(e){console.error(e);return}
    if(carId!==currentCarId)return;
    maintEntries=entries;
    if(!q)renderCarStats(entries);
    renderRecordList(entries,q);
    // A record deleted since it was ticked drops out of the selection.
    if(!q){const ids=new Set(entries.map(e=>e.id));selectedIds.forEach(id=>{if(!ids.has(id))selectedIds.delete(id)})}
    updateSelectionUI();
    if(pendingRecordId){const e=entries.find(x=>x.id===pendingRecordId);pendingRecordId=null;if(e)openMaintDetail(e)}
}
function renderRecordList(entries,q){
    $('recordsCount').textContent=q?`${plural(entries.length,'match','matches')}`:(entries.length?plural(entries.length,'record'):'');
    $('maintenanceList').closest('.records-panel').classList.toggle('is-selectable',canSelect());
    $('maintenanceList').innerHTML=entries.length?recordHead(canSelect())+entries.map(e=>recordRow(e,false)).join('')
        :q?emptyBlock(`No records match “${esc(q)}”`,'Search looks at the title, vendor, notes and parts.')
          :emptyBlock('No records yet','Log the first service, repair or upgrade for this vehicle.',addButton('can_add_records','openRecordPanel()','Add record'));
}
const debouncedSearchMaintenance=debounce(()=>loadMaintenance());

// ————— Selecting records, and exporting them as a PDF —————
const selectedIds=new Set();
function toggleRecordSelect(id,on){if(on)selectedIds.add(id);else selectedIds.delete(id);updateSelectionUI()}
function selectAllRecords(on){maintEntries.forEach(e=>on?selectedIds.add(e.id):selectedIds.delete(e.id));updateSelectionUI()}
function clearSelection(){selectedIds.clear();updateSelectionUI()}
function updateSelectionUI(){
    const n=selectedIds.size,shown=maintEntries.length,shownSel=maintEntries.filter(e=>selectedIds.has(e.id)).length;
    document.querySelectorAll('#maintenanceList .rrow--sel').forEach(r=>{const on=selectedIds.has(+r.dataset.id);r.classList.toggle('is-selected',on);const c=r.querySelector('input');if(c)c.checked=on});
    const all=$('selectAll');if(all){all.checked=shown>0&&shownSel===shown;all.indeterminate=shownSel>0&&shownSel<shown}
    $('selBar').hidden=!n||currentView!=='car-detail';
    $('selCount').innerHTML=`${n}<span class="selbar-noun"> ${n===1?'record':'records'}</span> selected`;
    const btn=$('selAllBtn');btn.hidden=shownSel===shown;btn.textContent=`Select all ${n&&shown?shown:''}`.trim();
    if(!$('selExportBtn').disabled)$('selExportLabel').textContent=n>1?`Export ${n} PDFs`:'Export PDF';
}
// The vehicle's whole history, combined into one PDF.
function exportAllPdf(){if(currentCarId)downloadExport(`/api/cars/${currentCarId}/export.pdf?sort=${maintSort}`,null,'Preparing the PDF…')}
// One PDF per chosen record. Several arrive together in a zip, because
// browsers block a page that starts many downloads at once.
function exportRecordPdfs(ids,btn,carId){
    carId=carId||currentCarId;if(!carId||!ids.length)return;
    downloadExport(`/api/cars/${carId}/export-records?ids=${ids.join(',')}&sort=${maintSort}`,btn,
        ids.length>1?`Preparing ${ids.length} PDFs…`:'Preparing the PDF…',ids.length>1?`${ids.length} PDFs saved in one zip file`:null);
}
// Fetches the file rather than navigating to it, so the button can show that
// it is working and a failure is reported instead of replacing the page.
async function downloadExport(url,btn,busy,done){
    const label=btn&&btn.innerHTML;
    if(btn){btn.disabled=true;(btn.querySelector('span')||btn).textContent='Preparing…'}else toast(busy);
    try{
        const r=await api(url);
        if(!r.ok)throw new Error(await errorOf(r,'The export could not be created.'));
        const blob=await r.blob(),m=/filename="([^"]+)"/.exec(r.headers.get('Content-Disposition')||'');
        const a=document.createElement('a');a.href=URL.createObjectURL(blob);a.download=m?m[1]:'export';
        document.body.appendChild(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(a.href),10000);
        if(done)toast(done);
    }catch(e){toast(e.message,'error')}
    finally{if(btn){btn.disabled=false;btn.innerHTML=label;updateSelectionUI()}}
}
function exportCarCSV(){if(currentCarId)window.location.href='/api/cars/'+currentCarId+'/export'}
function openImportForCar(){openSettings('import',currentCarId)}

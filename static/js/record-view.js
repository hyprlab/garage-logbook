// ————— A record: viewed in the panel beside the page, which turns into its form to edit —————
let recordMode=null,viewedRecord=null;   // recordMode: 'view', 'add' or 'edit'
function openMaintDetailById(id){const e=maintEntries.find(x=>x.id===id);if(e&&!formSaving('recordPanel'))openMaintDetail(e)}
function setRecordMode(mode){
    recordMode=mode;
    $('recordView').hidden=mode!=='view';$('recordForm').hidden=mode==='view';
    $('recordBack').hidden=!(mode==='edit'&&viewedRecord);
    const body=(mode==='view'?$('recordView'):$('recordForm')).querySelector('.sidepanel-body');
    body.scrollTop=0;body.classList.remove('is-entering');void body.offsetWidth;body.classList.add('is-entering');
}
function openMaintDetail(e){
    letGo('recordPanel');viewedRecord=e;renderRecordView(e);setRecordMode('view');openPanel('recordPanel');
    history.replaceState(null,'',`#car/${e.car_id}/record/${e.id}`);
}
// The record's own address goes with the panel.
function onRecordClosing(){
    letGo('recordPanel');
    if(viewedRecord&&location.hash.endsWith('/record/'+viewedRecord.id))history.replaceState(null,'',location.hash.replace(/\/record\/\d+$/,''));
}
// Going to another page leaves a record that was only being read.
function leaveRecord(){
    if(isPanelOpen('recordPanel')&&recordMode==='view'&&!pendingRecordId&&!/\/record\/\d+$/.test(location.hash))closePanel();
}
function renderRecordView(e){
    const images=(e.images||[]).filter(i=>i.file_type!=='document'),docs=(e.images||[]).filter(i=>i.file_type==='document');
    const urls=images.map(i=>'/uploads/maintenance/'+i.filename),car=carsCache.find(c=>c.id===e.car_id);
    const carTag=car?`<span class="detail-car">${esc(carName(car))}</span>`:'';
    const notes=e.notes?detailSection('Notes',`<p class="detail-notes">${esc(e.notes)}</p>`):'';
    const logged=e.created_at?`<p class="record-meta">Logged ${formatDate(e.created_at.slice(0,10))}</p>`:'';
    $('recordPanel-title').textContent='Service record';
    $('viewMaintContent').innerHTML=`
        <div class="record-head">
            <div class="detail-type ${typeClass(e.maintenance_type)}"><i class="dot"></i>${esc(e.maintenance_type)}${carTag}</div>
            <h3 class="record-title">${esc(e.title)}</h3>
        </div>
        <div class="detail-grid">${detailCell('Date',formatDate(e.service_date))}${detailCell('Odometer',e.odometer?dist(e.odometer):'—')}${detailCell('Cost',amountOrDash(e.cost))}${detailCell('Vendor',esc(e.parts_vendor)||'—')}</div>
        ${partsTable(e)}
        ${notes}
        ${linksSection(e)}
        ${docsSection(docs)}
        ${photosSection(urls)}
        ${recordEmptyNote(e,docs,images)}
        ${logged}`;
    $('viewMaintContent').querySelectorAll('.gallery img').forEach(img=>img.addEventListener('click',()=>openLightbox(urls,+img.dataset.idx)));
    $('viewMaintActions').innerHTML=recordActions(e);
}
function detailCell(l,v){return`<div class="detail-cell"><span class="l">${l}</span><span class="v">${v}</span></div>`}
function detailSection(label,body){return`<section><h4 class="detail-label">${label}</h4>${body}</section>`}
function linksSection(e){
    if(!(e.links||[]).length)return'';
    return detailSection(`Links <span class="detail-count">${e.links.length}</span>`,`<div class="link-list">${e.links.map(linkItem).join('')}</div>`);
}
function docsSection(docs){
    if(!docs.length)return'';
    const links=docs.map(d=>`<a href="/uploads/maintenance/${attr(d.filename)}" target="_blank" rel="noopener" class="doc-link">${ic('file')}<span>${esc(d.original_name||'Document.pdf')}</span></a>`).join('');
    return detailSection('Receipts and documents',`<div class="docs">${links}</div>`);
}
function photosSection(urls){
    if(!urls.length)return'';
    const imgs=urls.map((u,idx)=>`<img src="${attr(u)}" alt="" loading="lazy" data-idx="${idx}">`).join('');
    return detailSection('Photos',`<div class="gallery">${imgs}</div>`);
}
function recordEmptyNote(e,docs,images){
    if(e.notes||isItemized(e)||(e.links||[]).length||docs.length||images.length)return'';
    return`<p class="record-empty">No parts, notes, links, photos or receipts on this record.${hasPerm('can_edit_records')?' Edit it to add some.':''}</p>`;
}
// Delete on the left, then export, duplicate and edit, as the user may.
function recordActions(e){
    let btns='';
    if(hasPerm('can_delete_records'))btns+=`<button class="btn btn--danger btn--xs" onclick="deleteMaintenance(${e.id})" aria-label="Delete record" title="Delete record">${ic('delete')}<span class="btn-label">Delete</span></button>`;
    btns+='<span class="spacer"></span>';
    if(hasPerm('can_export'))btns+=`<button class="btn btn--xs" onclick="exportRecordPdfs([${e.id}],this,${e.car_id})" aria-label="Export PDF" title="Export PDF">${ic('file')}<span class="btn-label">Export PDF</span></button>`;
    if(hasPerm('can_add_records'))btns+=`<button class="btn btn--xs" onclick="duplicateMaintenance(${e.id},this)" aria-label="Duplicate record" title="Duplicate record">${ic('copy')}<span class="btn-label">Duplicate</span></button>`;
    if(hasPerm('can_edit_records'))btns+=`<button class="btn btn--primary btn--xs" onclick="openRecordPanel(viewedRecord)">${ic('edit')}Edit</button>`;
    return btns;
}
// The parts on a record, as a short invoice: each part with its vendor, then
// shipping and tax when there are any, then the total.
function partsTable(e){
    const parts=e.parts||[];if(!isItemized(e))return'';
    const sub=parts.reduce((a,p)=>a+(+p.cost||0),0);
    const extras=[['Labor',e.labor],['Shipping',e.shipping],['Tax',e.tax]].filter(x=>x[1]!=null);
    const title=parts.length?`Parts${e.labor!=null?' and labor':''} <span class="detail-count">${parts.length}</span>`:e.labor!=null?'Labor':'Cost';
    const rows=parts.map(p=>partLine(p)).join('');
    return`<section><h4 class="detail-label">${title}</h4><div class="pt">
        ${rows}
        ${parts.length&&extras.length?ptSum('Parts',money(sub)):''}${extras.map(([l,v])=>ptSum(l,money(v))).join('')}
        ${ptSum('Total',amountOrDash(e.cost),' pt-total')}
    </div></section>`;
}
function partLine(p){
    const vendor=p.vendor?`<small>${esc(p.vendor)}</small>`:'';
    return`<div class="pt-row"><span class="pt-name">${esc(p.name)}${vendor}</span><span class="pt-cost">${amountOrDash(p.cost)}</span></div>`;
}
function ptSum(l,v,cls=''){return`<div class="pt-sum${cls}"><span>${l}</span><span>${v}</span></div>`}

// The record as it is now, after a save: from the list if it is showing,
// otherwise from the vehicle's full list (a search may be hiding it).
async function freshRecord(carId,id){
    await loadMaintenance();
    return maintEntries.find(x=>x.id===id)||(await getJSON(`/api/cars/${carId}/maintenance`)).find(x=>x.id===id);
}
function afterRecordChange(){loadMaintenance();loadReminders();loadSidebarCars();if(currentView==='dashboard')loadDashboard()}
async function deleteMaintenance(id){
    if(!confirm('Delete this record and its attachments? This cannot be undone.'))return;
    try{const r=await api('/api/maintenance/'+id,{method:'DELETE'});if(!r.ok)throw new Error();toast('Record deleted');if(viewedRecord&&viewedRecord.id===id&&isPanelOpen('recordPanel')){closePanel();viewedRecord=null}afterRecordChange()}
    catch(e){toast('The record could not be deleted.','error')}
}
// The copy opens in the form, since a copy is nearly always made to be changed.
async function duplicateMaintenance(id,btn){
    if(btn)btn.disabled=true;
    try{const r=await api('/api/maintenance/'+id+'/duplicate',{method:'POST'});if(!r.ok)throw new Error(await errorOf(r,'The record could not be duplicated.'));
        const copy=await r.json(),fresh=await freshRecord(copy.car_id,copy.id);afterRecordChange();
        toast('Record duplicated');if(fresh){viewedRecord=fresh;history.replaceState(null,'',`#car/${fresh.car_id}/record/${fresh.id}`);openRecordPanel(fresh)}}
    catch(e){toast(e.message,'error')}finally{if(btn)btn.disabled=false}
}

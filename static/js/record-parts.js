// ————— Parts on the record form —————
// Rows are plain inputs without names; on save they go to the server as one
// JSON list in the hidden "parts" field. Blank rows are dropped.
function addPartRow(p,focus){
    const list=$('partsList'),rows=list.children,prev=rows.length?readPartRow(rows[rows.length-1]).vendor:'';
    // A new line starts with the vendor of the one above it, or the record's.
    const vendor=p?p.vendor||'':prev||$('recordForm').parts_vendor.value.trim();
    list.insertAdjacentHTML('beforeend',`<div class="part-row">
        <input type="text" class="input" data-k="name" maxlength="200" placeholder="Part" aria-label="Part" autocomplete="off" value="${attr(p?p.name:'')}">
        <div class="combo"><input type="text" class="input" data-k="vendor" maxlength="100" placeholder="Vendor" aria-label="Vendor" autocomplete="off" role="combobox" aria-autocomplete="list" aria-expanded="false" value="${attr(vendor)}"><div class="combo-menu" role="listbox"></div></div>
        <span class="affix"><span class="affix-pre" data-cur>${esc(U.sym)}</span><input type="number" data-k="cost" min="0" step="any" placeholder="${moneyIn(0)}" data-money aria-label="Cost" value="${p&&p.cost!=null?moneyIn(p.cost):''}"></span>
        <button type="button" class="iconbtn iconbtn--sm iconbtn--danger" onclick="removePartRow(this)" aria-label="Remove part" title="Remove part">${ic('close')}</button>
    </div>`);
    const row=list.lastElementChild;initVendorCombo(row.querySelector('[data-k="vendor"]'));
    updatePartsTotals();
    if(focus)row.querySelector('[data-k="name"]').focus();
    return row;
}
function removePartRow(btn){
    const row=btn.closest('.part-row'),next=row.nextElementSibling||row.previousElementSibling;row.remove();updatePartsTotals();
    (next?next.querySelector('[data-k="name"]'):document.querySelector('.parts-add')).focus();
}
function readPartRow(row){const v=k=>row.querySelector(`[data-k="${k}"]`).value.trim();return{name:v('name'),vendor:v('vendor'),cost:v('cost')}}
function readParts(){return[...$('partsList').children].map(readPartRow).filter(p=>p.name||p.vendor||p.cost!=='')}
// Cost is either one amount typed in, or itemized: parts, labor, shipping and
// tax, which add up to it. A record with any of those opens itemized.
const COST_LINES=['labor','shipping','tax'];
const isItemized=rec=>(rec.parts||[]).length>0||COST_LINES.some(k=>rec[k]!=null);
const costItemized=()=>$('recordForm').querySelector('[name="cost_mode"][value="itemized"]').checked;
function setCostMode(itemized){
    const f=$('recordForm');
    f.querySelector(`[name="cost_mode"][value="${itemized?'itemized':'single'}"]`).checked=true;
    $('costSingle').hidden=itemized;$('partsBlock').hidden=!itemized;
    updatePartsTotals();
}
// Itemized, Cost is the lines' total; the single field keeps it, so switching
// back starts from that amount.
function updatePartsTotals(){
    const f=$('recordForm'),parts=readParts(),rows=$('partsList').children.length>0;
    const sub=parts.reduce((a,p)=>a+(+p.cost||0),0);
    const total=sub+COST_LINES.reduce((a,k)=>a+(+f[k].value||0),0);
    $('partsCols').hidden=!rows;$('partsSubtotalRow').hidden=!rows;
    $('partsSubtotal').textContent=money(sub);$('partsTotal').textContent=money(total);
    if(costItemized())f.cost.value=parts.length||COST_LINES.some(k=>f[k].value!=='')?moneyIn(total):'';
}
function initPartsForm(){
    const list=$('partsList'),f=$('recordForm');
    list.addEventListener('input',updatePartsTotals);
    COST_LINES.forEach(k=>f[k].addEventListener('input',updatePartsTotals));
    // Enter in a part line goes to a new line instead of saving the record.
    list.addEventListener('keydown',e=>{
        if(e.key!=='Enter'||e.defaultPrevented||!e.target.matches('input'))return;
        e.preventDefault();const row=e.target.closest('.part-row');
        if(row===list.lastElementChild){if(readPartRow(row).name)addPartRow(null,true)}
        else row.nextElementSibling.querySelector('[data-k="name"]').focus();
    });
}

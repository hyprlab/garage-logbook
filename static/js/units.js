// ————— Units: the user's currency and distance unit. Labels only: amounts
// and odometer readings are stored as typed, never converted. —————
const U={cur:'USD',digits:2,sym:'$',dist:'mi',fmts:{}};
const DIST_WORDS={mi:'miles',km:'kilometers'};
function curFmt(dec){return U.fmts[dec]||(U.fmts[dec]=new Intl.NumberFormat('en-US',{style:'currency',currency:U.cur,minimumFractionDigits:dec,maximumFractionDigits:dec}))}
function distWord(cap){const w=DIST_WORDS[U.dist];return cap?w[0].toUpperCase()+w.slice(1):w}
function dist(v){return`${n(v)} ${U.dist}`}
function money(v,dec=U.digits){return curFmt(dec).format(Number(v||0))}
function moneySplit(v){const s=money(v),i=s.lastIndexOf('.');return i<0||!U.digits?s:`${s.slice(0,i)}<small>${s.slice(i)}</small>`}
function moneyAxis(v){return new Intl.NumberFormat('en-US',{style:'currency',currency:U.cur,notation:'compact',minimumFractionDigits:0,maximumFractionDigits:v<1000?0:1}).format(v)}
function moneyIn(v){return(+v).toFixed(U.digits)}
// An amount that may be missing, as money or a dash.
function amountOrDash(v){return v!=null&&v!==''?money(v):'—'}
function applyUnits(){
    U.dist=userSettings.distance_unit==='km'?'km':'mi';U.cur=userSettings.currency||'USD';U.fmts={};
    try{U.digits=new Intl.NumberFormat('en-US',{style:'currency',currency:U.cur}).resolvedOptions().maximumFractionDigits}catch(e){U.cur='USD';U.digits=2}
    U.sym=curFmt(U.digits).formatToParts(0).find(p=>p.type==='currency').value;
    document.querySelectorAll('[data-cur]').forEach(el=>{el.textContent=U.sym});
    document.querySelectorAll('[data-dist]').forEach(el=>{el.textContent=distWord()});
    document.querySelectorAll('[data-dist-short]').forEach(el=>{el.textContent=U.dist});
    document.querySelectorAll('[data-money]').forEach(el=>{el.placeholder=moneyIn(0)});
}

// ————— Changing units: convert what is logged, or only relabel it —————
// Converting changes the user's own vehicles on the server: distances by
// 1.609344, amounts by a rate the user types. With nothing logged, or without
// permission to edit records, the change is a relabel.
let unitsChange=null;
function curName(code){const o=$('settingCurrency').querySelector(`option[value="${code}"]`);return o?o.textContent.replace(/\s*\([A-Z]{3}\)$/,''):code}
function fmtIn(code,v){return new Intl.NumberFormat('en-US',{style:'currency',currency:code}).format(v)}
async function setUnits(){
    const cur=$('settingCurrency').value,du=$('settingDistance').value;
    const kind=cur!==U.cur?'currency':du!==U.dist?'distance':null;if(!kind)return;
    let sum={vehicles:0,records:0,reminders:0,others:0};
    try{sum=await getJSON('/api/settings/units')}catch(e){}
    unitsChange={kind,cur,du,sum};
    if(!sum.records&&!sum.reminders)return submitUnits(false);
    const canConvert=hasPerm('can_edit_records');
    $('unitsTitle').textContent=kind==='currency'?`Change to ${curName(cur)}`:`Change to ${DIST_WORDS[du]}`;
    $('unitsIntro').textContent=unitsIntro(kind,sum);
    $('unitsModes').hidden=!canConvert;
    document.querySelector(`[name="units_mode"][value="${canConvert?'convert':'relabel'}"]`).checked=true;
    $('unitsRate').value='';$('unitsRatePre').textContent=`1 ${U.cur} =`;$('unitsRatePost').textContent=cur;
    openModal('unitsModal');renderUnitsModal();
    if(canConvert&&kind==='currency')$('unitsRate').focus();
}
// The dialog's question: what is logged, and in which unit.
function unitsIntro(kind,sum){
    const what=[sum.records&&plural(sum.records,'record'),sum.reminders&&plural(sum.reminders,'reminder')].filter(Boolean).join(' and ');
    return`Your ${sum.vehicles===1?'vehicle has':plural(sum.vehicles,'vehicle')+' have'} ${what} logged in ${kind==='currency'?U.cur:DIST_WORDS[U.dist]}. Convert their values, or keep the numbers and change only the label?`
        +(sum.others?` Other users' vehicles are not changed.`:'');
}
const unitsConvertChosen=()=>document.querySelector('[name="units_mode"]:checked').value==='convert';
function renderUnitsModal(){
    const c=unitsChange;if(!c)return;
    const convert=unitsConvertChosen(),rate=+$('unitsRate').value;
    $('unitsRateField').hidden=!(convert&&c.kind==='currency');
    let hint=c.kind==='distance'?distanceHint(c,convert):currencyHint(c,convert,rate);
    if(!hasPerm('can_edit_records'))hint+=' Converting needs permission to edit records.';
    $('unitsHint').textContent=hint;
    const b=$('unitsSubmit');b.textContent=convert?'Convert':'Relabel';b.disabled=convert&&c.kind==='currency'&&!(rate>0);
}
function distanceHint(c,convert){
    const f=c.du==='km'?1.609344:1/1.609344;
    return convert?`Odometer readings and mileage intervals are ${c.du==='km'?'multiplied':'divided'} by 1.609344 and rounded to whole ${DIST_WORDS[c.du]}: ${dist(5000)} becomes ${n(Math.round(5000*f))} ${c.du}.`
        :`The numbers stay as they are: ${dist(5000)} becomes ${n(5000)} ${c.du}. Choose this if they were entered in ${DIST_WORDS[c.du]}.`;
}
function currencyHint(c,convert,rate){
    if(!convert)return`The amounts stay as they are: ${money(100)} becomes ${fmtIn(c.cur,100)}. Choose this if they were entered in ${c.cur}.`;
    return rate>0?`Every cost, part, labor, shipping, tax and estimate is multiplied by the rate: ${money(100)} becomes ${fmtIn(c.cur,100*rate)}.`:`Enter what one ${U.cur} is worth in ${c.cur}. The same rate applies to every amount, old and new.`;
}
async function submitUnits(fromModal){
    const c=unitsChange;if(!c)return;
    const convert=fromModal&&unitsConvertChosen();
    const body={currency:c.cur,distance_unit:c.du,convert_currency:convert&&c.kind==='currency',convert_distance:convert&&c.kind==='distance',rate:$('unitsRate').value};
    const b=$('unitsSubmit');b.disabled=true;
    try{
        const r=await api('/api/settings/units',jsonOpts('POST',body));
        if(!r.ok)throw new Error(await errorOf(r,'The units could not be changed.'));
        Object.assign(userSettings,{currency:c.cur,distance_unit:c.du});applyUnits();unitsChange=null;
        closeModal('unitsModal');if(convert)toast(c.kind==='currency'?`Amounts converted to ${c.cur}`:`Distances converted to ${DIST_WORDS[c.du]}`);
        route();
    }catch(e){toast(e.message,'error');if(!fromModal)revertUnitSelects()}
    finally{b.disabled=false}
}
function revertUnitSelects(){$('settingCurrency').value=U.cur;$('settingDistance').value=U.dist}

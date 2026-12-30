// ————— What is typed in a panel's form —————
// The page stays in use beside the panel, so a form may be closed, or give way
// to something else, with changes in it. Those are let go with an Undo.
const drafts={};   // by panel: its form, how it is opened again, and what it held then

// Called once a form is filled. reopen opens it again as it was; settle puts
// back what follows from the fields.
function watchForm(panelId,form,reopen,settle){drafts[panelId]={form,reopen,settle,clean:formState(form)}}
// Saved or deleted: nothing left to keep.
function formSettled(panelId){delete drafts[panelId]}
// Closes the panel on what is no longer there.
function closeForm(panelId){if(isPanelOpen(panelId)){formSettled(panelId);closePanel()}}
// While it is being saved, a form is not given up for another.
function formSaving(panelId){const d=drafts[panelId];return!!d&&d.form.querySelector('[type="submit"]').disabled}
function letGo(panelId){
    const d=drafts[panelId];if(!d||formSaving(panelId))return;
    formSettled(panelId);if(formState(d.form)===d.clean)return;
    const typed=typedIn(d.form);
    toast('Changes discarded','success',{label:'Undo',run:async()=>{letGo(panelId);await d.reopen();putBack(d.form,typed);if(d.settle)await d.settle(typed)}});
}
// A tick to restart a reminder counts, but not the list of them, which arrives late.
function formState(f){
    const parts=[...f.elements].filter(el=>el.matches('input,select,textarea')&&(el.name!=='reset_reminders'||el.checked));
    return JSON.stringify(parts.map(el=>el.type==='file'?[...el.files].map(x=>x.name):isTick(el)?el.checked:el.value));
}
const isTick=el=>el.type==='checkbox'||el.type==='radio';
// The rows a form adds by itself ([data-rows]) are kept apart, as each list has its own way back.
function typedIn(f){
    const fields=[...f.elements].filter(el=>(el.name||el.id)&&el.matches('input,select,textarea')&&!el.closest('[data-rows]'));
    return{fields:fields.map(el=>[el,el.type==='file'?copyFiles(el.files):isTick(el)?el.checked:el.value]),
        parts:readParts(),links:[...f.querySelectorAll('.links-edit')].map(l=>[l.id,readLinks(l.id)]),
        ticks:[...f.querySelectorAll('[data-rows] input[type="checkbox"]:checked')].map(i=>i.name==='reset_reminders'?i.value:i.id)};
}
function copyFiles(files){const d=new DataTransfer();[...files].forEach(x=>d.items.add(x));return d.files}
function putBack(f,typed){
    typed.fields.forEach(([el,v])=>{
        if(el.type!=='file'){el[isTick(el)?'checked':'value']=v;return}
        el.files=v;if(v.length)el.dispatchEvent(new Event('change'));   // draws its preview
    });
    typed.links.forEach(([id,links])=>{$(id).innerHTML='';links.forEach(l=>addLinkRow(id,l))});
}

// ————— Links on records and reminders —————
// Like parts, the rows are inputs without names; on save they go to the server
// as one list, blank rows dropped. The server keeps only http and https links.
function addLinkRow(listId,l,focus){
    const list=$(listId);
    list.insertAdjacentHTML('beforeend',`<div class="link-row">
        <input type="text" class="input" data-k="label" maxlength="200" placeholder="Label" aria-label="Label" autocomplete="off" value="${attr(l&&l.label||'')}">
        <input type="text" class="input" data-k="url" maxlength="2000" inputmode="url" placeholder="https://" aria-label="Web address" autocomplete="off" spellcheck="false" value="${attr(l?l.url:'')}">
        <button type="button" class="iconbtn iconbtn--sm iconbtn--danger" onclick="removeLinkRow(this)" aria-label="Remove link" title="Remove link">${ic('close')}</button>
    </div>`);
    const row=list.lastElementChild;
    if(focus)row.querySelector('[data-k="label"]').focus();
    return row;
}
function removeLinkRow(btn){
    const row=btn.closest('.link-row'),list=row.parentElement,next=row.nextElementSibling||row.previousElementSibling;row.remove();
    (next?next.querySelector('[data-k="label"]'):list.parentElement.querySelector('.parts-add')).focus();
}
// An address typed without its scheme, like amazon.com/..., gets https://.
function normalizeUrl(u){u=(u||'').trim();return u&&!/^[a-z][a-z0-9+.-]*:/i.test(u)?'https://'+u.replace(/^\/+/,''):u}
function readLinkRow(row){const v=k=>row.querySelector(`[data-k="${k}"]`).value.trim();return{label:v('label'),url:normalizeUrl(v('url'))}}
function readLinks(listId){return[...$(listId).children].map(readLinkRow).filter(l=>l.url||l.label)}
function checkLinks(listId){
    const row=[...$(listId).children].find(r=>{const l=readLinkRow(r);return l.label&&!l.url});
    if(row){toast('Each link needs a web address.','error');row.querySelector('[data-k="url"]').focus();return false}
    return true;
}
function initLinkLists(){
    ['recordLinks','reminderLinks'].forEach(id=>{
        const list=$(id);
        list.addEventListener('focusout',e=>{if(e.target.dataset.k==='url')e.target.value=normalizeUrl(e.target.value)});
        // Enter moves to the next line, or starts one, instead of saving the form.
        list.addEventListener('keydown',e=>{
            if(e.key!=='Enter'||!e.target.matches('input'))return;
            e.preventDefault();const row=e.target.closest('.link-row');
            if(e.target.dataset.k==='label'){row.querySelector('[data-k="url"]').focus();return}
            if(row===list.lastElementChild){if(readLinkRow(row).url)addLinkRow(id,null,true)}
            else row.nextElementSibling.querySelector('[data-k="label"]').focus();
        });
    });
}

// ————— How links show —————
function linkParts(u){try{const x=new URL(u);return{host:x.hostname.replace(/^www\./,''),path:x.pathname.replace(/\/$/,'')}}catch(e){return{host:u,path:''}}}
function linkIcon(u){
    const{host,path}=linkParts(u);
    if(/(^|\.)(youtube\.com|youtu\.be|vimeo\.com)$/i.test(host))return'video';
    return/\.pdf$/i.test(path)?'file':'link';
}
// Only http and https ever become a link; anything else shows as text.
const safeHref=u=>/^https?:\/\//i.test(u||'');
function linkTag(l,cls){
    const{host,path}=linkParts(l.url),text=l.label||host+path;
    return safeHref(l.url)?`<a class="${cls}" href="${attr(l.url)}" target="_blank" rel="noopener noreferrer" title="${attr(l.url)}">${ic(linkIcon(l.url))}<span>${esc(text)}</span></a>`:`<span class="${cls}">${esc(text)}</span>`;
}
// In the record view: the label, with the site under it.
function linkItem(l){
    const{host,path}=linkParts(l.url),inner=`${ic(linkIcon(l.url))}<span class="link-text"><b>${esc(l.label||host+path)}</b><small>${esc(l.label?host:'')}</small></span>`;
    return safeHref(l.url)?`<a class="link-item" href="${attr(l.url)}" target="_blank" rel="noopener noreferrer" title="${attr(l.url)}">${inner}</a>`:`<div class="link-item">${inner}</div>`;
}

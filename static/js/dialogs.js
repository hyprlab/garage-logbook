// ————— Menus —————
function initMenus(){
    document.querySelectorAll('.menu').forEach(menu=>{
        const btn=menu.querySelector('.menubtn'),pop=menu.querySelector('.menupop');
        btn.addEventListener('click',e=>{e.stopPropagation();const open=!menu.classList.contains('is-open');closeMenus();menu.classList.toggle('is-open',open);pop.hidden=!open;btn.setAttribute('aria-expanded',open)});
        pop.addEventListener('click',e=>{if(e.target.closest('.menuopt'))closeMenus()});
    });
    document.addEventListener('click',e=>{if(!e.target.closest('.menu'))closeMenus()});
    document.querySelectorAll('[data-range]').forEach(b=>b.addEventListener('click',()=>{
        userSettings.dashboard_range=b.dataset.range;syncRangeMenu();saveSettings();loadDashboard();
    }));
    document.querySelectorAll('[data-sort]').forEach(b=>b.addEventListener('click',()=>{
        maintSort=b.dataset.sort;syncSortMenu();loadMaintenance();
    }));
    syncSortMenu();
}
function syncSortMenu(){
    document.querySelectorAll('[data-sort]').forEach(b=>{const on=b.dataset.sort===maintSort;b.classList.toggle('is-active',on);if(on)$('sortLabel').textContent=b.textContent.trim()});
}
function closeMenus(){document.querySelectorAll('.menu.is-open').forEach(m=>{m.classList.remove('is-open');m.querySelector('.menupop').hidden=true;m.querySelector('.menubtn').setAttribute('aria-expanded','false')})}

// ————— Keyboard —————
document.addEventListener('keydown',e=>{
    if(e.key==='Escape'){onEscape();return}
    if(lightboxOpen()){if(e.key==='ArrowLeft')lightboxPrev();if(e.key==='ArrowRight')lightboxNext();return}
    if(!pageShortcut(e))return;
    if(e.key==='/'){const s=document.querySelector('.topbar-actions.is-active .search input');if(s){e.preventDefault();s.focus()}}
});
// A key press that is the page's own: not typed into a field, with no dialog
// open and no modifier held.
function pageShortcut(e){
    const typing=/^(INPUT|TEXTAREA|SELECT)$/.test(e.target.tagName)||e.target.isContentEditable;
    return!(typing||modalStack.length||e.metaKey||e.ctrlKey||e.altKey);
}
// Escape closes what is on top: the lightbox, a menu, a dialog, the phone
// sidebar, and last the selection of records.
function onEscape(){
    if(lightboxOpen()){closeLightbox();return}
    if(document.querySelector('.menu.is-open')){closeMenus();return}
    const top=modalStack[modalStack.length-1];
    if(top){escapeDialog(top);return}
    if($('sidebar').classList.contains('is-open')){toggleSidebar(false);return}
    if(selectedIds.size&&currentView==='car-detail')clearSelection();
}
// A record being edited goes back to the record, and Settings on a phone back
// to its list, before either closes.
function escapeDialog(top){
    if(top==='recordPanel'&&recordMode==='edit'&&viewedRecord){cancelRecordForm();return}
    if(top==='settingsModal'&&settingsPanel().classList.contains('is-showing-pane')&&matchMedia('(max-width: 700px)').matches){settingsBack();return}
    closeModal(top);
}

// ————— Dialogs —————
const modalStack=[];
function openModal(id){
    const el=$(id);if(!el||el.classList.contains('is-open'))return;
    clearTimeout(el._closeTimer);el.classList.remove('is-closing');el.classList.add('is-open');
    modalStack.push(id);document.documentElement.style.overflow='hidden';
    toggleSidebar(false);closeMenus();
    if(id==='settingsModal')loadSettingsUI();
}
function closeModal(id){
    if(id==='forceChangePwModal'&&CURRENT_USER.must_change_password)return;
    const el=$(id);if(!el||!el.classList.contains('is-open'))return;
    const i=modalStack.lastIndexOf(id);if(i>=0)modalStack.splice(i,1);
    onModalClose(id);
    const done=()=>{el.classList.remove('is-open','is-closing');if(!modalStack.length)document.documentElement.style.overflow=''};
    if(el.classList.contains('overlay--side')&&!reducedMotion()){el.classList.add('is-closing');el._closeTimer=setTimeout(done,270)}
    else done();
}
// What closing a dialog undoes: the record's own address, an unfinished
// change of units.
function onModalClose(id){
    if(id==='recordPanel'&&/\/record\/\d+$/.test(location.hash))history.replaceState(null,'',location.hash.replace(/\/record\/\d+$/,''));
    if(id==='unitsModal'){unitsChange=null;revertUnitSelects()}
}
// A click that both starts and ends on the backdrop closes the dialog; a text
// selection dragged out of a field does not.
let pressOnBackdrop=null;
document.addEventListener('mousedown',e=>{pressOnBackdrop=e.target.classList&&e.target.classList.contains('overlay')?e.target:null});
document.addEventListener('click',e=>{if(pressOnBackdrop&&e.target===pressOnBackdrop)closeModal(e.target.id);pressOnBackdrop=null});

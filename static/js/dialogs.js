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
    // What the page takes, the panel beside it (static/ui/js/panel.js) leaves alone.
    if(e.key==='Escape'){if(onEscape())e.preventDefault();return}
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
// sidebar, the panel, and last the selection of records. True when it did.
function onEscape(){
    if(lightboxOpen()){closeLightbox();return true}
    if(document.querySelector('.menu.is-open')){closeMenus();return true}
    const top=modalStack[modalStack.length-1];
    if(top){escapeDialog(top);return true}
    if($('sidebar').classList.contains('is-open')){toggleSidebar(false);return true}
    return escapePanel();
}
// A record being edited goes back to the record before the panel closes, which
// is the panel's own doing.
function escapePanel(){
    if(isPanelOpen('recordPanel')&&recordMode==='edit'&&viewedRecord){cancelRecordForm();return true}
    if(document.querySelector('.sidepanel:not([inert])')||!selectedIds.size||currentView!=='car-detail')return false;
    clearSelection();return true;
}
// Settings on a phone goes back to its list before it closes.
function escapeDialog(top){
    if(top==='settingsModal'&&settingsPanel().classList.contains('is-showing-pane')&&matchMedia('(max-width: 700px)').matches){settingsBack();return}
    closeModal(top);
}

// ————— Dialogs —————
const modalStack=[];
function openModal(id){
    const el=$(id);if(!el||el.classList.contains('is-open'))return;
    el.classList.add('is-open');
    modalStack.push(id);document.documentElement.style.overflow='hidden';
    toggleSidebar(false);closeMenus();
    if(id==='settingsModal')loadSettingsUI();
}
function closeModal(id){
    if(id==='forceChangePwModal'&&CURRENT_USER.must_change_password)return;
    const el=$(id);if(!el||!el.classList.contains('is-open'))return;
    const i=modalStack.lastIndexOf(id);if(i>=0)modalStack.splice(i,1);
    onModalClose(id);
    el.classList.remove('is-open');if(!modalStack.length)document.documentElement.style.overflow='';
}
// What closing a dialog undoes: an unfinished change of units.
function onModalClose(id){
    if(id==='unitsModal'){unitsChange=null;revertUnitSelects()}
}
// A click that both starts and ends on the backdrop closes the dialog; a text
// selection dragged out of a field does not.
let pressOnBackdrop=null;
document.addEventListener('mousedown',e=>{pressOnBackdrop=e.target.classList&&e.target.classList.contains('overlay')?e.target:null});
document.addEventListener('click',e=>{if(pressOnBackdrop&&e.target===pressOnBackdrop)closeModal(e.target.id);pressOnBackdrop=null});

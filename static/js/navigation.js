// ————— Routing: every page has an address —————
// What the page shows: the view, the vehicle on it, and a record to open once
// that vehicle's records have loaded.
let currentCarId=null,currentView=null,pendingRecordId=null;
function route(){
    const h=location.hash.replace(/^#\/?/,'');let m;
    if((m=h.match(/^car\/(\d+)(?:\/record\/(\d+))?$/))){if(m[2])pendingRecordId=+m[2];return showCar(+m[1])}
    showView(h==='garage'?'garage':'dashboard');
}
function go(h){if(location.hash==='#'+h)route();else location.hash=h}
function switchView(v){go(v==='car-detail'&&currentCarId?'car/'+currentCarId:v)}
function showView(v,title){
    const changed=currentView!==v;currentView=v;
    document.querySelectorAll('.view').forEach(el=>el.classList.toggle('is-active',el.id==='view-'+v));
    document.querySelectorAll('.navitem').forEach(b=>b.classList.toggle('is-active',b.dataset.view===v));
    document.querySelectorAll('.topbar-actions').forEach(a=>a.classList.toggle('is-active',a.dataset.for===v));
    if(v!=='car-detail'){currentCarId=null;setActiveSidebarCar(null);selectedIds.clear();$('selBar').hidden=true}
    const titles={dashboard:'Dashboard',garage:'My Garage'};
    $('contextTitle').innerHTML=title||esc(titles[v]);
    document.title=(v==='car-detail'?$('contextTitle').textContent.split('/').pop().trim():titles[v])+' · Garage Logbook';
    if(v==='dashboard')loadDashboard();
    if(v==='garage')loadCars();
    toggleSidebar(false);closeMenus();
    if(changed)window.scrollTo(0,0);
}
function toggleSidebar(open){
    $('sidebar').classList.toggle('is-open',open);$('scrim').hidden=!open;
}
// The top fade of the sidebar's scrolling rows follows the scroll offset, up to
// 40px, so it grows as the rows scroll under the wordmark and is gone the
// moment the list is back at the top (style.css, .sidebar-scroll).
(function sidebarFade(){
    const s=document.querySelector('.sidebar-scroll');if(!s)return;
    const sync=()=>s.style.setProperty('--fade-top',Math.min(Math.max(s.scrollTop,0),40)+'px');
    s.addEventListener('scroll',sync,{passive:true});sync();
})();

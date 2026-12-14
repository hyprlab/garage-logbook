// ————— Settings storage —————
let userSettings={dashboard_range:'all',show_vehicles:true,show_records:true,show_cost:true,show_due:true,theme:'dark',currency:'USD',distance_unit:'mi'};
async function loadSettings(){try{const r=await api('/api/settings');if(r.ok)userSettings=Object.assign(userSettings,await r.json())}catch(e){}}
async function saveSettings(){
    try{const r=await api('/api/settings',jsonOpts('PUT',userSettings));if(!r.ok)throw new Error()}
    catch(e){toast('Your settings could not be saved. Check the connection and try again.','error')}
}
function loadSettingsUI(){
    $('settingShowVehicles').checked=userSettings.show_vehicles!==false;
    $('settingShowRecords').checked=userSettings.show_records!==false;
    $('settingShowCost').checked=userSettings.show_cost!==false;
    $('settingShowDue').checked=userSettings.show_due!==false;
    $('settingCurrency').value=U.cur;$('settingDistance').value=U.dist;
    applyTheme();
}
const saveSettingsDebounced=debounce(()=>{
    Object.assign(userSettings,{show_vehicles:$('settingShowVehicles').checked,show_records:$('settingShowRecords').checked,show_cost:$('settingShowCost').checked,show_due:$('settingShowDue').checked});
    saveSettings();if(currentView==='dashboard')loadDashboard();
},250);
function syncRangeMenu(){
    const r=userSettings.dashboard_range||'all';$('rangeLabel').textContent=RANGE_LABELS[r]||'All time';
    document.querySelectorAll('[data-range]').forEach(b=>b.classList.toggle('is-active',b.dataset.range===r));
}

// ————— Theme —————
const darkQuery=matchMedia('(prefers-color-scheme: dark)');
function resolvedTheme(){const t=userSettings.theme||'dark';return t==='system'?(darkQuery.matches?'dark':'light'):t}
function applyTheme(){
    document.documentElement.setAttribute('data-theme',resolvedTheme());
    try{localStorage.setItem('gl-theme',userSettings.theme||'dark')}catch(e){}
    document.querySelectorAll('input[name="theme"]').forEach(r=>{r.checked=r.value===(userSettings.theme||'dark')});
}
darkQuery.addEventListener('change',()=>{if(userSettings.theme==='system')applyTheme()});
function setTheme(t){userSettings.theme=t;applyTheme();saveSettings()}
function toggleTheme(){setTheme(resolvedTheme()==='dark'?'light':'dark')}

// ————— Settings window —————
let settingsSection='dashboard';
const settingsPanel=()=>$('settingsModal').querySelector('.settings-modal');
function openSettings(section,importCarId){
    const modal=settingsPanel();
    openModal('settingsModal');
    if(section){switchSettingsTab(section,importCarId)}
    else{const visible=[...document.querySelectorAll('.settings-navitem')].filter(b=>!b.hidden).map(b=>b.dataset.section);
        switchSettingsTab(visible.includes(settingsSection)?settingsSection:'dashboard');modal.classList.remove('is-showing-pane')}
}
// The window at the viewport's full width, for an import preview's table.
function settingsWide(on){settingsPanel().classList.toggle('is-wide',on)}
function switchSettingsTab(tab,importCarId){
    settingsSection=tab;settingsWide(false);
    document.querySelectorAll('.settings-navitem').forEach(b=>{const on=b.dataset.section===tab;b.classList.toggle('is-active',on);b.setAttribute('aria-selected',on)});
    let title='';
    document.querySelectorAll('.settings-pane').forEach(p=>{const on=p.dataset.pane===tab;p.classList.toggle('is-active',on);if(on){title=p.dataset.title;p.scrollTop=0}});
    $('settingsSectionTitle').textContent=title;
    settingsPanel().classList.add('is-showing-pane');
    if(tab==='users')loadUsers();
    if(tab==='vendors')loadVendorsSettings();
    if(tab==='import'){importLoadCars(importCarId);importStep('records',1)}
    if(tab==='vehicle-import')importStep('vehicles',1);
    if(tab==='backup')loadBackupSummary();
    if(tab==='signin')loadTurnstileSettings();
}
function settingsBack(){settingsPanel().classList.remove('is-showing-pane')}

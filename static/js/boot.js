// ————— Start: loaded last, once every other script has defined its part —————
document.addEventListener('DOMContentLoaded',()=>{
    applyPermVisibility();populateUserMenu();initMenus();
    document.querySelectorAll('[data-vendor-combo]').forEach(initVendorCombo);loadVendors();initPartsForm();initLinkLists();
    loadSettings().then(()=>{applyTheme();applyUnits();syncRangeMenu();route();loadSidebarCars()});
    window.addEventListener('hashchange',route);
    if(CURRENT_USER.must_change_password)openModal('forceChangePwModal');
    if(CURRENT_USER.role==='admin')togglePermPanel('new');
});

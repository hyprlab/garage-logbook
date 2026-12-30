// ————— Importing vehicles (admins), through the import wizard in import.js —————
// The server checks every row again when the rows are added, so the commit sends the file and mapping, not the preview.
IMPORTS.vehicles={url:'/api/import/vehicles',noun:'vehicle',
    fields:[{key:'year',label:'Year',hint:'For example 2019',required:true,match:['year']},
        {key:'make',label:'Make',hint:'For example Ford',required:true,match:['make','manufacturer','brand']},
        {key:'model',label:'Model',hint:'For example Transit',required:true,match:['model']},
        {key:'vin',label:'VIN',hint:'Skipped when already in the garage',match:['vin']},
        {key:'purchase_date',label:'Purchase date',hint:'For example 2019-06-01 or 06/01/2019',match:['purchasedate','purchased','dateofpurchase','bought']},
        {key:'owner',label:'Owner',hint:'A username; when left out, the vehicle is yours',match:['owner']},
        {key:'shared_with',label:'Shared with',hint:'Usernames of editors who log its service, separated by semicolons',match:['sharedwith','shared','access']}],
    columns:['Year','Make','Model','VIN','Purchased','Owner','Shared with'],
    cells:r=>[r.year,r.make,r.model,r.vin,r.purchase_date&&formatDate(r.purchase_date),r.owner,r.shared_with.join(', ')],
    async commit(){
        const fd=importForm('vehicles');fd.append('commit','1');
        const d=await importPost(this.url,{method:'POST',body:fd});
        return`${plural(d.added,'vehicle')} added.`;
    },
    after:()=>{if(currentView==='garage')loadCars()},
    open:()=>go('garage'),
};

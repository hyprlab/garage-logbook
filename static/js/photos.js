// ————— File previews —————
// Most browsers cannot show a HEIC photo until the server has turned it into a
// JPEG, so a preview that fails to load shows the file's name instead.
function previewFile(input,pid){
    const p=$(pid),f=input.files&&input.files[0];if(!f)return;
    const img=new Image();img.alt='';
    img.onload=()=>{p.classList.add('has-preview');p.innerHTML='';p.appendChild(img)};
    img.onerror=()=>{p.classList.remove('has-preview');p.innerHTML=`${ic('image')}<b>${esc(f.name)}</b><small>Shown once saved</small>`};
    img.src=URL.createObjectURL(f);
}
function previewGallery(input){
    const c=$('galleryThumbs');c.innerHTML='';if(!input.files)return;
    Array.from(input.files).forEach(f=>{
        const img=document.createElement('img');img.alt='';img.title=f.name;
        img.onerror=()=>img.replaceWith(Object.assign(document.createElement('span'),{className:'thumb-ph',title:f.name,innerHTML:`${ic('image')}<small>${esc((f.name.split('.').pop()||'').toUpperCase())}</small>`}));
        img.src=URL.createObjectURL(f);c.appendChild(img);
    });
}
function previewDocuments(input,listId){const c=$(listId);c.innerHTML='';if(input.files)Array.from(input.files).forEach(f=>{c.innerHTML+=`<div class="doc-item">${ic('file')}${esc(f.name)}</div>`})}

// ————— Lightbox —————
let lightboxImages=[],lightboxIndex=0;
const lightboxOpen=()=>$('lightbox').classList.contains('open');
function openLightbox(imgs,idx){lightboxImages=imgs;lightboxIndex=idx;$('lightboxImg').src=imgs[idx];$('lightbox').classList.add('open');document.querySelectorAll('.lightbox-nav').forEach(b=>b.hidden=imgs.length<2)}
function closeLightbox(){$('lightbox').classList.remove('open')}
function lightboxPrev(){lightboxIndex=(lightboxIndex-1+lightboxImages.length)%lightboxImages.length;$('lightboxImg').src=lightboxImages[lightboxIndex]}
function lightboxNext(){lightboxIndex=(lightboxIndex+1)%lightboxImages.length;$('lightboxImg').src=lightboxImages[lightboxIndex]}

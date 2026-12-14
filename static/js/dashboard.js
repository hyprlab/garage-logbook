// ————— Dashboard —————
const TYPES=['Maintenance','Repair','Upgrade','Inspection'];
async function loadDashboard(){
    const range=userSettings.dashboard_range||'all';
    let s,up,cars;
    try{[s,up,cars]=await Promise.all([getJSON('/api/stats?range='+range),getJSON('/api/reminders/upcoming'),fetchCars()])}
    catch(e){console.error(e);toast('The dashboard could not be loaded. Reload the page to try again.','error');return}
    if(currentView!=='dashboard')return;
    const empty=!cars.length;
    $('dash').hidden=empty;$('dashEmpty').hidden=!empty;
    $('dashAddRecord').hidden=empty||!hasPerm('can_add_records');
    if(empty)return;
    renderKpis(s,up,cars,range);
    renderUpcoming(up);
    renderSpending(s.monthly||[]);
    renderRecent(s.recent_entries||[]);
    renderTypes(s.by_type||[],range);
    renderDashVehicles(cars);
}

// ————— The totals strip, each total shown unless turned off in Settings —————
function renderKpis(s,up,cars,range){
    const rl=RANGE_LABELS[range].toLowerCase(),show=k=>userSettings[k]!==false;
    const cells=[];
    if(show('show_cost'))cells.push(spentKpi(s,range));
    if(show('show_records'))cells.push(recordsKpi(s,range,rl));
    if(show('show_vehicles'))cells.push(vehiclesKpi(s,cars));
    if(show('show_due'))cells.push(dueKpi(up));
    const k=$('kpis');k.hidden=!cells.length;k.style.setProperty('--kpi-n',cells.length||1);k.innerHTML=cells.join('');
}
function spentKpi(s,range){
    const note=`${range==='all'?'All time':RANGE_LABELS[range]}, across ${plural(s.total_maintenance,'record')}`;
    return`<div class="kpi">${kpiBody('Spent',moneySplit(s.total_cost),note)}</div>`;
}
function recordsKpi(s,range,rl){
    const note=s.last_service?`Last on <b>${formatDate(s.last_service)}</b>`:`None logged ${range==='all'?'yet':rl}`;
    return`<div class="kpi">${kpiBody('Service records',n(s.total_maintenance),note)}</div>`;
}
function vehiclesKpi(s,cars){
    const withDue=cars.filter(c=>c.reminders_due).length,note=withDue?`${plural(withDue,'needs','need')} attention`:'All up to date';
    return`<button class="kpi" onclick="go('garage')">${kpiBody('Vehicles',n(s.total_cars),note)}</button>`;
}
function dueKpi(up){
    const over=up.overdue||0,soon=up.due_soon||0,due=over+soon;
    const note=due?[over&&`<b>${n(over)}</b> overdue`,soon&&`<b>${n(soon)}</b> due soon`].filter(Boolean).join(', '):'Nothing due';
    return`<button class="kpi ${over?'kpi--alert':soon?'kpi--warn':''}" onclick="document.getElementById('upcomingBlock').scrollIntoView({behavior:'smooth',block:'center'})">${kpiBody('Service due',n(due),note)}</button>`;
}

// ————— Monthly spending: one series, so no legend; the hover gives each month's figures —————
let spendData=[];
function renderSpending(months){
    spendData=months;
    const total=months.reduce((a,m)=>a+m.cost,0),active=months.filter(m=>m.count).length;
    const withService=active?`, ${plural(active,'month')} with service`:'';
    $('spendTotal').textContent=money(total,0);
    $('spendSub').textContent=total?`Average ${money(total/12,0)} a month${withService}`:'No costs recorded in the last 12 months';
    drawSpendChart();
}
function niceStep(max){const raw=max/3,p=Math.pow(10,Math.floor(Math.log10(raw||1))),f=raw/p;return(f<=1?1:f<=2?2:f<=2.5?2.5:f<=5?5:10)*p}
function drawSpendChart(){
    const host=$('spendChart');if(!host||!host.offsetWidth)return;
    const months=spendData,W=host.offsetWidth,H=Math.max(220,host.offsetHeight),L=46,B=26,T=8,plotW=W-L,plotH=H-B-T;
    const max=Math.max(...months.map(m=>m.cost),0),step=niceStep(max||100),top=Math.max(step,Math.ceil(max/step)*step);
    const y=v=>T+plotH-(v/top)*plotH,slot=plotW/months.length,bw=Math.min(28,slot*.56);
    let g='';for(let v=0;v<=top+1e-9;v+=step){g+=`<line x1="${L}" x2="${W}" y1="${y(v)}" y2="${y(v)}"/><text x="${L-10}" y="${y(v)+4}" text-anchor="end">${moneyAxis(v)}</text>`}
    let bars='',xs='',hits='';
    months.forEach((m,i)=>{
        const cx=L+slot*i+slot/2,x=cx-bw/2,d=new Date(m.month+'-01T00:00:00');
        // Narrow plots label every other month, counting back from this one.
        const showLbl=slot>=40||(months.length-1-i)%2===0;
        const lbl=showLbl?d.toLocaleDateString('en-US',{month:'short'})+((d.getMonth()===0||i===0)&&slot>=48?` ’${String(d.getFullYear()).slice(2)}`:''):'';
        if(m.cost>0){const h=Math.max(4,(m.cost/top)*plotH),yy=T+plotH-h,r=Math.min(4,bw/2,h);
            bars+=`<path class="bar" data-i="${i}" d="M${x},${T+plotH}V${yy+r}a${r},${r} 0 0 1 ${r},-${r}h${bw-2*r}a${r},${r} 0 0 1 ${r},${r}V${T+plotH}Z"/>`}
        else bars+=`<rect class="bar bar--empty" data-i="${i}" x="${x}" y="${T+plotH-2}" width="${bw}" height="2" rx="1"/>`;
        xs+=`<text x="${cx}" y="${H-6}" text-anchor="middle">${lbl}</text>`;
        hits+=`<rect class="hit" data-i="${i}" x="${L+slot*i}" y="${T}" width="${slot}" height="${plotH+B}"/>`;
    });
    host.innerHTML=`<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Spending by month for the last 12 months"><g class="grid">${g}</g><g>${bars}</g><g class="xaxis">${xs}</g><g>${hits}</g></svg><div class="chart-tip" hidden></div>`;
    const tip=host.querySelector('.chart-tip'),svg=host.querySelector('svg');
    const show=i=>{const m=months[i],d=new Date(m.month+'-01T00:00:00'),cx=L+slot*i+slot/2,top_=m.cost>0?y(m.cost):T+plotH;
        host.classList.add('is-hovering');svg.querySelectorAll('.bar').forEach(b=>b.classList.toggle('is-hot',+b.dataset.i===i));
        tip.innerHTML=`${d.toLocaleDateString('en-US',{month:'long',year:'numeric'})}<b>${money(m.cost)}</b>${m.count?plural(m.count,'record'):'No records'}`;
        tip.hidden=false;const tw=tip.offsetWidth;tip.style.left=Math.max(tw/2,Math.min(W-tw/2,cx))+'px';tip.style.top=top_+'px'};
    const hide=()=>{host.classList.remove('is-hovering');tip.hidden=true};
    svg.querySelectorAll('.hit').forEach(h=>{h.addEventListener('mouseenter',()=>show(+h.dataset.i));h.addEventListener('click',()=>show(+h.dataset.i))});
    svg.addEventListener('mouseleave',hide);
}
new ResizeObserver(debounce(()=>{if(currentView==='dashboard'&&spendData.length)drawSpendChart()},60)).observe(document.getElementById('spendChart'));

// ————— Coming up: reminders across every vehicle —————
function renderUpcoming(up){
    const all=(up.reminders||[]).filter(x=>x.status!=='no_baseline'),list=all.slice(0,6);
    $('attnCount').textContent=attnCount(all,up);
    $('upcomingList').innerHTML=list.length?list.map(r=>attnItem(r)).join('')+upcomingFoot(all)
        :emptyBlock('Nothing coming up',`Add a reminder on a vehicle's page, such as an oil change every ${exampleInterval()}, and it counts down here.`);
}
function attnCount(all,up){
    const over=up.overdue||0,soon=up.due_soon||0;if(!all.length)return'';
    return over||soon?[over&&`${n(over)} overdue`,soon&&`${n(soon)} due soon`].filter(Boolean).join(', '):`${plural(all.length,'reminder')}`;
}
function attnItem(r){
    const{big,lbl}=reminderCountdown(r),est=r.estimated_cost!=null?` · ${reminderEstimate(r)}`:'';
    return`<button class="attn-item s-${r.status}" onclick="go('car/${r.car_id}')"><span class="dot"></span><span class="attn-title">${esc(r.title)}</span><span class="attn-val">${big}</span><span class="attn-car">${esc(r.car_name)}${est}</span><span class="attn-lbl">${lbl}</span></button>`;
}
// What the overdue and due-soon work is estimated to cost, when any of it has an estimate.
function upcomingFoot(all){
    const due=all.filter(r=>r.status==='overdue'||r.status==='due_soon'),est=due.reduce((a,r)=>a+(+r.estimated_cost||0),0);
    return due.some(r=>r.estimated_cost!=null)?`<div class="attn-foot"><span>Estimated for overdue and due soon</span><b>${money(est,Number.isInteger(est)?0:U.digits)}</b></div>`:'';
}

// ————— Recent service, spending by type, vehicles —————
function renderRecent(list){
    $('recentActivity').innerHTML=list.length?recordHead()+list.map(e=>recordRow(e,true)).join('')
        :emptyBlock('No service logged yet','Records you add appear here, newest first.');
}
function renderTypes(rows,range){
    $('typeRange').textContent=RANGE_LABELS[range];
    const by=Object.fromEntries(rows.map(r=>[r.type,r])),total=rows.reduce((a,r)=>a+r.cost,0);
    if(!rows.length){$('typeBreakdown').innerHTML=`<p class="empty-text" style="padding:6px 0 2px">No records ${range==='all'?'yet':RANGE_LABELS[range].toLowerCase()}.</p>`;return}
    const order=TYPES.filter(t=>by[t]).sort((a,b)=>by[b].cost-by[a].cost);
    $('typeBreakdown').innerHTML=(total?typeSplit(order,by):'')+typeLegend(order,by);
}
function typeSplit(order,by){
    const parts=order.filter(t=>by[t].cost>0).map(t=>`<span class="${typeClass(t)}" style="flex:${by[t].cost}" title="${t}: ${money(by[t].cost)}"></span>`).join('');
    return`<div class="split" role="img" aria-label="Share of spending by type">${parts}</div>`;
}
function typeLegend(order,by){
    const rows=order.map(t=>`<div class="legend-row ${typeClass(t)}"><i class="dot"></i><span>${t}</span><span class="legend-n">${plural(by[t].count,'record')}</span><span class="legend-v">${money(by[t].cost,0)}</span></div>`).join('');
    return`<div class="legend">${rows}</div>`;
}
function renderDashVehicles(cars){$('dashVehicles').innerHTML=cars.map(c=>dashVehicle(c)).join('')}
function dashVehicle(c){
    const r=(c.reminders||[])[0];
    const next=r?`<span class="vrow-next s-${r.status}"><span class="vrow-next-v">${reminderShort(r)}</span><span class="vrow-next-l">${esc(r.title)}</span></span>`:`<span class="vrow-next"><span class="vrow-next-l">No reminders</span></span>`;
    return`<a class="vrow" href="#car/${c.id}"><span class="vrow-thumb">${carThumb(c)}</span><span class="vrow-main"><span class="vrow-name">${esc(carName(c))}</span><span class="vrow-sub">${c.latest_odometer?dist(c.latest_odometer):'No mileage yet'}</span></span>${next}</a>`;
}

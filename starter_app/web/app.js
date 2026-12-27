/* FareForge AI. NEVER present fictional demo data as live travel offers. */
const el = id => document.getElementById(id);
const money = v => typeof v === 'number' && Number.isFinite(v)
  ? new Intl.NumberFormat('en-US', {style:'currency',currency:'USD'}).format(v) : 'Not available';
const safe = value => String(value ?? '').replace(/[&<>"']/g, m => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[m]));
let searchVersion = 0;
const scenarios = {
  nyc: { origin:'DALLAS',destination:'NYC',depart_date:'2027-03-11',return_date:'2027-03-15',travelers:1,carry_on:true,checked_bag:false },
  tokyo:{origin:'DALLAS',destination:'TOKYO',depart_date:'2027-04-23',return_date:'2027-04-30',travelers:2,carry_on:true,checked_bag:true},
  vegas:{origin:'DALLAS',destination:'LAS VEGAS',depart_date:'2027-05-20',return_date:'2027-05-23',travelers:2,carry_on:true,checked_bag:false}
};
const getRequest = () => ({
  ...(el('mode').value==='live' ? {
    origin_metro:el('originMetro').checked,destination_metro:el('destinationMetro').checked,
    flex_days:Number(el('flexDays').value)
  } : {
    demo_miles:Number(el('demoMiles').value),demo_hotel:Number(el('demoHotel').value),
    demo_stepped:el('demoStepped').checked
  }),
  ...(el('nonstop').checked?{nonstop:true}:{}),
  origin:el('origin').value.trim(),destination:el('destination').value.trim(),
  depart_date:el('departDate').value,return_date:el('returnDate').value,
  travelers:Number(el('travelers').value),mode:el('mode').value,
  checked_bag:el('checkedBag').checked,carry_on:el('carryOn').checked,
  card_name:el('cardName').value,card_multiplier:Number(el('cardMultiplier').value),
  point_value_cents:Number(el('pointValue').value),award_points_balance:el('mode').value==='demo'?Number(el('pointsBalance').value):0
});
for(const button of document.querySelectorAll('[data-case]')){
  button.addEventListener('click',()=>{
    resetPreferences();
    const s=scenarios[button.dataset.case];
    el('origin').value=s.origin;el('destination').value=s.destination;
    el('departDate').value=s.depart_date;el('returnDate').value=s.return_date;
    el('travelers').value=s.travelers;el('mode').value='demo';
    el('carryOn').checked=s.carry_on;
    el('checkedBag').checked=s.checked_bag;
    doSearch();
  });
}
el('tripForm').addEventListener('submit',event=>{
  event.preventDefault();
  doSearch(event.submitter===el('refreshPrices'));
});
function refreshControls(){
  el('pointsBalance').disabled=el('mode').value==='live';
  el('demoOptions').hidden=el('pointsBalance').disabled;
  for(const field of el('demoOptions').querySelectorAll('input'))field.disabled=el('demoOptions').hidden;
  el('pointsBalance').closest('label').hidden=el('pointsBalance').disabled;
  el('flexOptions').hidden=el('mode').value!=='live';
  el('refreshControls').hidden=el('mode').value!=='live';
}
el('mode').addEventListener('change',refreshControls);

let previewVersion=0, previewKey=null;
async function previewScope(){
  const version=++previewVersion;
  previewKey=null;
  const request=getRequest();
  if(request.mode!=='live')return;
  const preview=el('scopePreview');
  preview.textContent='Checking airports and request limit…';
  try{
    const response=await fetch('/api/plan',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(request)});
    const plan=await response.json();
    if(version!==previewVersion)return;
    if(!response.ok)throw new Error(plan.error);
    const count=plan.rows.filter(row=>row.planned).length;
    const projection=count<plan.rows.length?' Full coverage would use '+plan.projected+' requests.':'';
    const starts=[...new Set(plan.rows.filter(row=>row.planned).map(row=>row.depart_date))];
    const requested=new Set(plan.rows.map(row=>row.depart_date)).size;
    let dateWarning='';
    if(starts.length<requested){
      dateWarning=starts.length===1
        ? ' Only your original dates fit the request limit. Choose fewer airports to compare other dates.'
        : ' '+starts.length+' of '+requested+' departure dates fit the request limit. Choose fewer airports to compare more dates.';
    }
    const dates=plan.rows.length>1?' Planned departures · '+starts.join(', ')+'.':'';
    preview.textContent=plan.origins.join(', ')+' ↔ '+plan.destinations.join(', ')+
      ' · '+count+' of '+plan.rows.length+' combinations planned · up to '+plan.limit+' provider requests.'+dateWarning+projection+dates;
    previewKey=JSON.stringify(request);
  }catch(error){
    if(version===previewVersion)preview.textContent=error.message;
  }
}
el('tripForm').addEventListener('input',previewScope);

function showCoverage(matrix){
  if(!matrix)return;
  const rows=matrix.rows.map((row,index)=>{
    const selected=index===matrix.selected;
    return `<tr class="${selected?'chosen':''}"><th scope="row">${safe(row.origin)} ↔ ${safe(row.destination)}${selected?' · Shown':''}</th>
      <td>${safe(row.depart_date)} to ${safe(row.return_date)}${row.arrival_change?' · Check arrival day':''}</td>
      <td>${row.price===null?'—':money(row.price)}</td><td>${safe(row.status)}</td></tr>`;
  }).join('');
  const note=matrix.successful?'Showing the lowest known flight + stay estimate among priced combinations only. Fees and transfers may change the ranking.':'No combination returned both prices.';
  el('coverage').innerHTML=`<p>${matrix.attempted} of ${matrix.rows.length} attempted · ${matrix.successful} priced. ${note}</p>
    <div class="grid-scroll" tabindex="0" role="region" aria-label="Airport and date estimates">
      <table><thead><tr><th>Airports</th><th>Stay</th><th>Known USD</th><th>Status</th></tr></thead><tbody>${rows}</tbody></table>
    </div>`;
}

/* ---------- formatting helpers (all output passes through safe()) ---------- */
// Only provider-supplied http(s) links are rendered; anything else is dropped.
function safeLink(url,label){
  try{
    const parsed=new URL(String(url));
    if(parsed.protocol!=='https:'&&parsed.protocol!=='http:')return '';
    return `<a class="source-link" href="${safe(parsed.href)}" target="_blank" rel="noopener noreferrer">${safe(label)} ↗</a>`;
  }catch{return '';}
}
function utcTime(iso){
  const d=new Date(iso);
  if(!iso||Number.isNaN(d.getTime()))return 'Unknown';
  return d.toLocaleString('en-US',{timeZone:'UTC',month:'short',day:'numeric',year:'numeric',hour:'2-digit',minute:'2-digit',hourCycle:'h23'})+' UTC';
}
// Provider times look like "2027-03-11 06:00" (local airport time).
function legTime(value){
  const m=/^(\d{4})-(\d{2})-(\d{2})[ T](\d{2}:\d{2})/.exec(String(value||''));
  if(!m)return 'time unknown';
  const month=new Date(Date.UTC(+m[1],+m[2]-1,+m[3])).toLocaleString('en-US',{month:'short',day:'numeric',timeZone:'UTC'});
  return `${month} ${m[4]}`;
}
const hours=mins=>typeof mins==='number'&&mins>0?`${Math.round(mins/60*10)/10} h`:'Duration unknown';
const stopsLabel=n=>typeof n!=='number'?'Stops unknown':n===0?'Nonstop':`${n} stop${n===1?'':'s'}`;
const isLive=offer=>String(offer.data_status||'').startsWith('LIVE');
const isDemo=offer=>String(offer.data_status||'').includes('FICTIONAL');

/* ---------- price completeness ---------- */
// Prefer the backend's price_complete; when absent, treat fees_incomplete conservatively.
const offerComplete=offer=>typeof offer.price_complete==='boolean'?offer.price_complete:!offer.fees_incomplete;
function unknownFees(offer,isHotel,query){
  if(Array.isArray(offer.unknown_fee_categories))return offer.unknown_fee_categories;
  if(!offer.fees_incomplete)return [];
  const list=[];
  if(isHotel){
    list.push('Resort / mandatory fees');
  }else{
    if(query.carry_on&&offer.carry_on_included==null)list.push('Carry-on bag');
    if(query.checked_bag&&offer.checked_bag_included==null)list.push('Checked bag');
  }
  return list.length?list:['Fees not confirmed by provider'];
}
function bagStatus(included,fee,selected,incomplete){
  if(included===true)return 'Included';
  if(fee==null || (included==null&&incomplete))return 'Unknown';
  const amount=`${money(Number(fee)||0)} / traveler`;
  return selected?amount:`${amount} (not selected)`;
}

/* ---------- offer cards ---------- */
function statusTag(offer){
  if(isDemo(offer))return '<span class="tag fake">Fictional demo</span>';
  if(isLive(offer))return '<span class="tag live">Live listing · unverified</span>';
  return `<span class="tag">${safe(offer.data_status||'Source status unknown')}</span>`;
}
function legsHtml(offer){
  if(!Array.isArray(offer.legs)||!offer.legs.length){
    return `<div class="facts"><span>Out ${safe(offer.depart_date||'date unknown')}</span><span>Return ${safe(offer.return_date||'date unknown')}</span></div>`;
  }
  return `<div class="legs">${offer.legs.map(leg=>`<div class="leg"><span class="leg-dir">${leg.direction==='return'?'Return':'Out'}</span><span class="leg-main"><strong>${safe(legTime(leg.depart_time))}</strong> ${safe(leg.from||'?')} → <strong>${safe(legTime(leg.arrive_time))}</strong> ${safe(leg.to||'?')}</span><span class="leg-sub">${safe(leg.carrier)}${leg.flight_numbers&&leg.flight_numbers.length?' · '+safe(leg.flight_numbers.join(', ')):''} · ${safe(stopsLabel(leg.stops))} · ${safe(hours(leg.duration_minutes))} · ${money(leg.price_per_adult_usd)} / adult</span></div>`).join('')}</div>`;
}
function flightAwardFees(offer){
  const missing=offer.award_unknown_fee_categories||[];
  const taxes=offer.award_taxes_usd;
  const bags=offer.award_baggage_usd;
  return `<br>Award taxes: ${taxes==null?'Unknown':money(taxes)} · Selected bags: ${bags==null?'Unknown':money(bags)}`
    +(missing.length?`<br>Excluded from comparison. Unknown: ${safe(missing.join(', '))}.`:'');
}

// Retrieval and upstream processing are evidence about the listing, not a quote.
function ageLabel(value){
  const seconds=Math.floor((Date.now()-Date.parse(value))/1000);
  if(!Number.isFinite(seconds) || seconds<0)return 'Age unknown';
  if(seconds<60)return 'Under a minute old';
  return (seconds>=300?'Stale · ':'')+Math.floor(seconds/60)+' min old';
}
function listingAge(offer){
  const times=[offer,...(offer.legs||[])].flatMap(item=>[item.observed_utc,item.provider_processed_utc]);
  const valid=times.filter(value=>Number.isFinite(Date.parse(value)));
  const oldest=valid.sort((a,b)=>Date.parse(a)-Date.parse(b))[0]||'';
  return `<span data-observed="${safe(oldest)}">${ageLabel(oldest)}</span>`;
}
setInterval(()=>{
  for(const label of document.querySelectorAll('[data-observed]')){
    label.textContent=ageLabel(label.dataset.observed);
  }
},30000);

function providerInfo(info){
  if(!info)return;
  const source={hit:'Local cache',shared:'Shared search',refresh:'Refresh requested',miss:'Provider lookup'};
  const scope=info.scope;
  el('providerInfo').textContent=[
    source[info.cache],info.provider+' · '+info.request_count+' of '+info.request_limit+' requests',
    scope.origin+' ↔ '+scope.destination,scope.hotel_query,
    'Provider results may be cached. Quote time unknown.'
  ].join(' · ');
}

function evidenceHtml(offer,isHotel,query,missing,observed,link){
  const price=value=>Number.isFinite(value)?money(value):'Unknown';
  const fees=isHotel?offer.mandatory_fees_usd:offer.mandatory_per_traveler_usd;
  const before=offer.stay_rate_before_taxes_usd;
  const taxes=isHotel && Number.isFinite(before) && Number.isFinite(offer.stay_rate_usd)
    ? money(offer.stay_rate_usd-before)+' in listed taxes and fees combined'
    : 'No separate tax amount supplied';
  const rows=[
    ['Source',offer.source||'Unknown'],
    ['Observed',observed],
    ['Party',query.travelers+(query.travelers===1?' traveler':' travelers')],
    ['Price basis',isHotel?offer.rate_basis||'Full stay':offer.price_basis||'Per traveler × party size'],
    [isHotel?'Stay rate':'Base per traveler',price(isHotel?offer.stay_rate_usd:offer.base_per_traveler_usd)],
    [isHotel?'Mandatory fees':'Fees per traveler',offer.fees_incomplete && !fees?'Unknown':price(fees)],
    ['Taxes',taxes],
    ['Missing costs',missing.join(', ')||'None flagged for this cash price']
  ];
  if(isHotel){
    rows.push(['Room',offer.room_type||'Unknown'],
              ['Cancellation',offer.refundable==null?'Unknown':offer.refundable?'Refundable listed':'Nonrefundable listed']);
  }
  if(isLive(offer)){
    rows.push(['Estimated rewards',fmtPts(offer.reward_points_earned)+' points at '+query.card_multiplier+' per dollar'],
              ['After rewards',price(offer.cash_after_rewards_estimate_usd)+' estimated cost at '+query.point_value_cents+'¢ per point. Cash due is unchanged.']);
    rows.push(['Provider processed',utcTime(offer.provider_processed_utc)],['Quote time',utcTime(offer.quote_utc)]);
    for(const leg of offer.legs||[]){
      const name=leg.direction==='return'?'Return':'Outbound';
      rows.push([name+' retrieved',utcTime(leg.observed_utc)],[name+' processed',utcTime(leg.provider_processed_utc)]);
    }
  }
  if(!isHotel){
    for(const [key,label] of [['carry_on','Carry-on'],['checked_bag','Checked bag']]){
      rows.push([label,query[key]?bagStatus(offer[key+'_included'],offer[key+'_per_traveler_usd'],true,offer.fees_incomplete):'Not selected']);
    }
  }
  if(offer.award_program)rows.push(['Award program',offer.award_program]);
  return `<details class="evidence"><summary>Price breakdown and source</summary>
    <dl class="detail-list">${rows.map(([label,value])=>`<div><dt>${label}</dt><dd>${safe(value)}</dd></div>`).join('')}</dl>
    ${link}</details>`;
}

function offerHtml(offer,index,isHotel,query,marks=null){
  const complete=offerComplete(offer);
  const missing=complete?[]:unknownFees(offer,isHotel,query);
  const title=isHotel?offer.name:`${offer.origin} → ${offer.destination} · ${offer.carrier}`;
  const priceNote=isHotel
    ?(complete?'full stay':'known stay price')
    :`${complete?'total ·':'known fare ·'} ${query.travelers} traveler${query.travelers===1?'':'s'}`;
  let body;
  if(isHotel){
    const nights=offer.nights?` (${offer.nights} night${offer.nights===1?'':'s'})`:'';
    const occupancy=offer.max_occupancy
      ?`Up to ${offer.max_occupancy} guest${offer.max_occupancy===1?'':'s'}`
      :`Searched for ${offer.searched_adults||query.travelers} adult(s); room capacity not confirmed`;
    const refund=offer.refundable===true?'Refundable listed':offer.refundable===false?'Nonrefundable listed':'Cancellation terms unknown';
    body=`<div class="facts"><span>${safe(offer.checkin)} → ${safe(offer.checkout)}${safe(nights)}</span>${offer.property_type?`<span>${safe(offer.property_type)}</span>`:''}</div>
      <dl class="detail-list"><div><dt>Room</dt><dd>${safe(offer.room_type||'Room type unknown')}</dd></div><div><dt>Occupancy</dt><dd>${safe(occupancy)}</dd></div><div><dt>Cancellation</dt><dd>${safe(refund)}</dd></div>${offer.rate_basis?`<div><dt>Price basis</dt><dd>${safe(offer.rate_basis)}</dd></div>`:''}</dl>`;
  }else{
    const incomplete=Boolean(offer.fees_incomplete);
    body=`${legsHtml(offer)}
      <div class="facts"><span>${safe(stopsLabel(offer.stops))}</span><span>${safe(hours(offer.duration_minutes))} total</span></div>
      <dl class="detail-list"><div><dt>Carry-on</dt><dd>${safe(bagStatus(offer.carry_on_included,offer.carry_on_per_traveler_usd,query.carry_on,incomplete))}</dd></div><div><dt>Checked bag</dt><dd>${safe(bagStatus(offer.checked_bag_included,offer.checked_bag_per_traveler_usd,query.checked_bag,incomplete))}</dd></div><div><dt>Fare</dt><dd>${safe(offer.fare_label||'Fare not specified')}</dd></div>${offer.price_basis?`<div><dt>Price basis</dt><dd>${safe(offer.price_basis)}</dd></div>`:''}</dl>`;
  }
  const unknownBox=missing.length?`<div class="unknown-fees"><strong>Unknown, not included:</strong> ${safe(missing.join(', '))}. This is not an all-in price.</div>`:'';
  const award=offer.points_required > 0?`<div class="award">${offer.award_affordable?'Points scenario — availability unverified':'Not enough entered points'}: <strong>${offer.points_required.toLocaleString()} points + ${offer.award_price_complete === false?'unknown cash fees':money(offer.award_fees_usd)}</strong>${isHotel?'':flightAwardFees(offer)}<br>Economic cost at your valuation: ${offer.award_price_complete === false?'Unknown':money(offer.award_economic_cost_usd)}</div>`:'';
  const observed=isDemo(offer)?'Fictional demo · no live price':`Retrieved ${utcTime(offer.observed_utc)}`;
  const link=safeLink(offer.source_url,isHotel?'Listing link':'View search');
  const est=offer.points_estimate||null;
  const rankTags=marks
    ?`${marks.cheapest?`<span class="tag best">${isLive(offer)?'Lowest retrieved cash estimate':'Lowest modeled cash price'}</span>`:''}${marks.fewestPoints?'<span class="tag points">Fewest points shown</span>':''}`
    :index===0?'<span class="tag best">Lowest known price</span>':'';
  const programTag=est?`<span class="tag program">${safe(est.programs.map(p=>p.short).join(' + '))} · ${safe(est.cards.map(c=>c.card_short).join(' + '))}</span>`
    :isLive(offer)?'<span class="tag no-points">Chase/Amex coverage unverified</span>':'';
  return `<article tabindex="-1" id="${isHotel?'hotels':'flights'}-${safe(offer.id)}" class="offer ${index===0?'offer-best':''}" data-offer-id="${safe(offer.id)}">
    <div class="offer-top"><div>${marks?`<span class="rank">#${index+1}</span>`:''}<h4>${safe(title)}</h4><div class="sourceline">${safe(offer.source||'Source unknown')}</div></div><div class="cost">${money(offer.total_cash_usd)}<small>${safe(priceNote)}</small></div></div>
    <div class="tags">${statusTag(offer)}${rankTags}${programTag}<span class="tag">${safe(offer.id)}</span></div>
    ${body}${unknownBox}${award}${est?pointsEstimateHtml(est):''}
    ${evidenceHtml(offer,isHotel,query,missing,observed,link)}
    <div class="offer-foot"><span>${safe(observed)}${isLive(offer)?' · '+listingAge(offer):''}</span><span>${offer.checkout_verified?'Checkout verified':'Not checkout verified'}</span></div></article>`;
}

const fmtPts=n=>typeof n==='number'?n.toLocaleString('en-US'):'—';
// Wallet entries live only in this page. Never include them in a search or rate refresh.
const balances=new Map();
function showWallet(){
  const names=new Map();
  for(const list of Object.values(lists)){
    for(const item of list.items){
      for(const card of item.points_estimate?.cards || []){
        names.set(card.card,card.card_name);
        for(const program of card.programs)names.set(program.program,program.name);
      }
    }
  }
  el('wallet').hidden=currentMode!=='live'||!names.size;
  el('walletFields').replaceChildren();
  for(const [id,name] of names){
    const label=document.createElement('label');
    label.textContent=name;
    const input=document.createElement('input');
    Object.assign(input,{type:'number',min:'0',max:'100000000',step:'1',autocomplete:'off',
      placeholder:'Unknown',value:balances.get(id)??''});
    input.addEventListener('input',()=>{
      if(input.validity.valid && input.value!=='')balances.set(id,input.valueAsNumber);
      else balances.delete(id);
      input.setAttribute('aria-invalid',String(!input.validity.valid));
      for(const kind of Object.keys(lists))renderList(kind,false);
    });
    label.append(input);
    el('walletFields').append(label);
  }
}
el('clearWallet').onclick=()=>{
  balances.clear();
  showWallet();
  for(const kind of Object.keys(lists))renderList(kind,false);
};

function shortfall(n,name){
  return fmtPts(n)+' '+safe(name)+(n===1?' point short':' points short');
}
function walletStatus(card){
  const available=balances.get(card.card);
  const short=card.programs.filter(p=>balances.has(p.program)&&balances.get(p.program)<p.program_points);
  if(card.programs.every(p=>balances.get(p.program)>=p.program_points))return 'Program balances cover this estimate';
  const issuer=available===undefined?'Issuer balance unknown':available>=card.card_points?
    'Issuer balance covers this estimate':shortfall(card.card_points-available,'issuer');
  const gaps=short.map(p=>shortfall(p.program_points-balances.get(p.program),p.short));
  return [issuer,...gaps].join(' · ');
}

function routeEvidence(p){
  const t=p.transfer;
  const source=safeLink(t.source_url,'Source')||'Source missing';
  const bonus=t.bonus_expires_at?' · Bonus ends '+safe(t.bonus_expires_at):'';
  return '<p>'+safe(p.short)+' · '+fmtPts(t.card_points)+' issuer points → '+fmtPts(p.program_points)+
    ' needed · Minimum '+fmtPts(t.minimum)+' · Step '+fmtPts(t.increment)+'</p><p class="pe-source">'+
    safe(t.status)+' · '+source+' · Effective '+safe(t.effective_at||'unknown')+
    ' · Checked '+safe(t.verified_at||'unknown')+bonus+'</p>';
}

el('refreshRates').onclick=async()=>{
  const query=currentQuery;
  if(!query)return;
  const button=el('refreshRates');
  button.disabled=true;
  el('rateStatus').textContent='Checking rates…';
  try{
    const flights=lists.flights.items.map(f=>f.legs.map(({segment_carriers,direction,price_per_adult_usd})=>
      ({segment_carriers,direction,price_per_adult_usd})));
    const hotels=lists.hotels.items.map(h=>({name:h.name,basis:h.stay_rate_before_taxes_usd||h.total_cash_usd}));
    const response=await fetch('/api/transfers',{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({flights,hotels,travelers:query.travelers})});
    if(!response.ok)throw new Error();
    const updated=await response.json();
    if(currentQuery!==query)return;
    for(const [kind,list] of Object.entries(lists)){
      list.items.forEach((item,i)=>{
        item.points_estimate=updated[kind][i];
        item.points_sort_value=item.points_estimate?.lowest_card_points??null;
      });
      const filter=el(kind+'Program');
      const previous=filter.value;
      populatePrograms(kind);
      filter.value=previous;
      if(filter.selectedIndex<0)filter.selectedIndex=0;
      renderList(kind,false);
    }
    showWallet();
    el('rateStatus').textContent='Estimates recalculated. Check each source and date below.';
  }catch{
    if(currentQuery===query)el('rateStatus').textContent='Refresh failed. Previous estimates may be stale.';
  }finally{button.disabled=false;}
};

function pointsEstimateHtml(est){
  const programs=est.programs.map(p=>`<p>≈ ${fmtPts(p.program_points)} ${safe(p.name)} points${est.programs.length>1?` (${safe(p.covers.join(' + '))})`:''}${p.via_partner?' <span class="tag partner">partner booking</span>':''}: ${money(p.cash_basis_usd)} ÷ ${safe(p.cents_per_point)}¢ per point</p>`).join('');
  const cards=est.cards.map(c=>`<li><span>${safe(c.card_name)} <small>${safe(c.ratios.join(', '))}</small><p><b>${walletStatus(c)}</b></p>${c.programs.map(routeEvidence).join('')}</span><strong>${fmtPts(c.card_points)}</strong></li>`).join('');
  const fallback=est.cards.some(c=>c.programs.some(p=>p.transfer.catalog_checked_on!==undefined));
  const notes=est.cards.flatMap(c=>c.notes.map(n=>`<p class="pe-note">${safe(c.card_short)} → ${safe(n)}.</p>`)).join('');
  return `<div class="points-estimate"><div class="pe-head"><strong>≈ ${fmtPts(est.lowest_card_points)} ${safe(est.lowest_cards.join(' or '))} points</strong><span class="tag est">Estimated transfer</span></div>
    ${programs}<p class="pe-source">${fallback?'Fallback catalog · Transfer ratios last checked '+safe(est.rates_checked_on || 'on an unknown date')+'. ':''}Verify current rates with your issuer.</p>
    <ul>${cards}</ul>${notes}<p class="pe-source">Values: ${safeLink(est.valuation_url,est.valuation_source)||safe(est.valuation_source)}</p></div>`;
}

/* ---------- sorting flights and hotels (cash / points) ---------- */
const lists={flights:{sort:'cash',items:[],isHotel:false},hotels:{sort:'cash',items:[],isHotel:true}};
let currentQuery=null;
let currentMode='demo';
// Program names describe available estimates and demo scenarios, not eligibility.
function programs(offer){
  const names=new Set();
  if(offer.award_program)names.add(offer.award_program);
  for(const card of offer.points_estimate?.cards || []){
    names.add(card.card_name);
    for(const partner of card.programs)names.add(partner.name);
  }
  return [...names];
}

function matchesFilters(offer,filters){
  if(filters.Max!=='' && offer.total_cash_usd>Number(filters.Max))return false;
  if(filters.Fees && filters.Fees!==(offerComplete(offer)?'known':'unknown'))return false;
  if(filters.Program){
    const names=programs(offer);
    if(filters.Program==='unknown' ? names.length>0 : !names.includes(filters.Program))return false;
  }
  const matches=(key,actual)=>!filters[key] || filters[key]===actual;
  const yesNo=(value,yes,no)=>value==null?'unknown':value?yes:no;
  const bag=key=>{
    if(offer[key+'_included']===true)return 'included';
    if(offer[key+'_included']==null || offer[key+'_per_traveler_usd']==null)return 'unknown';
    return offer[key+'_per_traveler_usd']>0?'extra':'included';
  };
  if(!matches('Refund',yesNo(offer.refundable,'yes','no')))return false;
  if(!matches('Bags',bag('checked_bag')))return false;
  if(!matches('Carry',bag('carry_on')))return false;
  if(!matches('Stops',offer.stops==null?'unknown':String(Math.min(2,offer.stops))))return false;
  if(!filters.Duration)return true;
  const minutes=offer.duration_minutes;
  return filters.Duration==='unknown' ? !(minutes>0) : minutes>0 && minutes<=Number(filters.Duration);
}

function filterControls(kind){
  return [...el(kind+'Filters').querySelectorAll('input, select')];
}

function resetFilters(kind){
  for(const control of filterControls(kind))control.value='';
}

function populatePrograms(kind){
  const list=lists[kind];
  const select=el(kind+'Program');
  select.length=2; // Any and Unknown are always present.
  for(const name of [...new Set(list.items.flatMap(programs))].sort()){
    select.add(new Option(name,name));
  }
}
function prepareFilters(kind){
  resetFilters(kind);
  populatePrograms(kind);
  el(kind+'Filters').hidden=!lists[kind].items.length;
}

function visibleOffers(kind){
  const filters={};
  for(const control of filterControls(kind))filters[control.id.slice(kind.length)]=control.value;
  return lists[kind].items.filter(item=>matchesFilters(item,filters));
}

for(const kind of Object.keys(lists)){
  el(kind+'Filters').addEventListener('input',()=>renderList(kind,false));
  el(kind+'Reset').addEventListener('click',()=>{
    resetFilters(kind);
    renderList(kind,false);
  });
}

// Preserve the server's whole-search comparison even when a filter hides a pick.
function updatePickLinks(){
  for(const link of el('recommendations').querySelectorAll('[data-pick]')){
    const hidden=!el(link.dataset.pick);
    const listName=link.dataset.kind==='flights'?'flight':'hotel';
    link.textContent=link.dataset.label+(hidden?' (hidden · reset '+listName+' filters to show)':'');
  }
}

el('recommendations').addEventListener('click',event=>{
  const link=event.target.closest('[data-pick]');
  if(!link)return;
  const {kind,pick}=link.dataset;
  if(!el(pick)){
    resetFilters(kind);
    renderList(kind,false);
  }
  el(pick)?.focus();
});

function pickLinks(summary,award){
  const links=[];
  for(const kind of ['flights','hotels']){
    const type=kind==='flights'?'Flight':'Hotel';
    const cashId=kind==='flights'?summary.flight_offer_id:summary.hotel_offer_id;
    const awardId=award?.kind===type.toLowerCase()?award.offer_id:null;
    for(const id of new Set([cashId,awardId])){
      if(!id)continue;
      const payment=id===awardId ? (id===cashId?'cash and points':'points') : 'cash';
      const label=type+' '+id+' · '+payment;
      const target=kind+'-'+id;
      links.push(`<a href="#${safe(encodeURIComponent(target))}" data-kind="${kind}" data-pick="${safe(target)}" data-label="${safe(label)}">${safe(label)}</a>`);
    }
  }
  return links.length?`<nav class="pick-links" aria-label="Compared offers">${links.join('')}</nav>`:'';
}

const byCash=(a,b)=>a.total_cash_usd-b.total_cash_usd;
function sortOffers(items,mode){
  const copy=[...items];
  if(mode!=='points')return copy.sort(byCash);
  // Fewest points regardless of card; offers with no points figure go last.
  return copy.sort((a,b)=>{
    const pa=a.points_sort_value,pb=b.points_sort_value;
    if(pa==null||pb==null)return pa==null&&pb==null?byCash(a,b):pa==null?1:-1;
    return pa-pb||byCash(a,b);
  });
}
function offerMarks(items){
  const cheapest=items.length?sortOffers(items,'cash')[0].id:null;
  const withPoints=items.filter(o=>o.points_sort_value!=null);
  const fewest=withPoints.length?sortOffers(withPoints,'points')[0].id:null;
  return id=>({cheapest:id===cheapest,fewestPoints:id===fewest});
}
const sortNote=(kind,mode)=>mode==='points'
  ?`Fewest points among displayed offers first. For live estimates we use the lower Chase or Amex amount. Live points are estimates; ${kind} without a points figure go last.`
  :'Lowest displayed cash amount first. Unknown fees are excluded.';
function renderList(kind,animate){
  const list=lists[kind];
  const container=el(kind);
  for(const button of document.querySelectorAll(`[data-list="${kind}"] [data-sort]`))button.setAttribute('aria-pressed',String(button.dataset.sort===list.sort));
  el(kind+'SortNote').textContent=list.items.length?sortNote(kind,list.sort):'';
  if(!list.items.length){
    container.innerHTML=currentQuery?emptyHtml(kind,currentMode):'';
    if(currentQuery)el(list.isHotel?'hotelCount':'flightCount').textContent='0 '+kind;
    return;
  }
  const visible=visibleOffers(kind);
  const count=el(list.isHotel?'hotelCount':'flightCount');
  count.innerHTML=`${visible.length} of ${list.items.length} ${kind} ${sourceBadge(list.items,currentMode)}`;
  if(!visible.length){
    container.innerHTML=`<p class="empty">No ${kind} match. Reset or change the filters above.</p>`;
    updatePickLinks();
    return;
  }
  const order=sortOffers(visible,list.sort);
  const marks=offerMarks(visible);
  const existing=new Map([...container.querySelectorAll('[data-offer-id]')].map(node=>[node.dataset.offerId,node]));
  if(!animate||existing.size!==order.length||!order.every(o=>existing.has(o.id))){
    container.innerHTML=order.map((o,i)=>offerHtml(o,i,list.isHotel,currentQuery,marks(o.id))).join('');
    updatePickLinks();
    return;
  }
  // FLIP: remember where each card was, move it in the DOM, then animate from old to new position.
  const before=new Map([...existing].map(([id,node])=>[id,node.getBoundingClientRect().top]));
  const oldRank=new Map([...existing.keys()].map((id,i)=>[id,i]));
  order.forEach(o=>container.appendChild(existing.get(o.id)));
  const reduceMotion=typeof matchMedia==='function'&&matchMedia('(prefers-reduced-motion: reduce)').matches;
  order.forEach((o,i)=>{
    const node=existing.get(o.id);
    node.classList.toggle('offer-best',i===0);
    const rank=node.querySelector('.rank');if(rank)rank.textContent=`#${i+1}`;
    node.classList.remove('moved-up','moved-down');
    const delta=before.get(o.id)-node.getBoundingClientRect().top;
    if(!delta||reduceMotion)return;
    node.style.transition='none';
    node.style.transform=`translateY(${delta}px)`;
    if(i<oldRank.get(o.id))node.classList.add('moved-up');else if(i>oldRank.get(o.id))node.classList.add('moved-down');
  });
  void container.offsetHeight;
  for(const node of existing.values()){
    if(!node.style.transform)continue;
    node.style.transition='transform 500ms cubic-bezier(.2,.8,.2,1)';
    node.style.transform='';
    node.addEventListener('transitionend',()=>{node.style.transition='';},{once:true});
  }
}
for(const button of document.querySelectorAll('[data-list] [data-sort]')){
  button.addEventListener('click',()=>{
    const kind=button.closest('[data-list]').dataset.list;
    if(button.dataset.sort===lists[kind].sort)return;
    lists[kind].sort=button.dataset.sort;
    renderList(kind,true);
  });
}

/* ---------- summary ---------- */
function sourceBadge(list,mode){
  if(mode==='demo')return '<span class="source-badge demo">Fictional demo</span>';
  return list.length?'<span class="source-badge live">Live listing · unverified</span>':'<span class="source-badge none">No live results</span>';
}
function emptyHtml(kind,mode){
  return mode==='demo'
    ?`<div class="empty">No matching ${kind}. The fictional demo only covers the three sample trips; choose a demo trip or switch to Live listing.</div>`
    :`<div class="empty">No priced live ${kind} for this search. See the warnings above for the reason. Fictional demo prices are never substituted.</div>`;
}

function showTripContext(query){
  const bags=[];
  if(query.carry_on)bags.push('carry-on');
  if(query.checked_bag)bags.push('checked bag');
  const baggage=bags.length ? 'Bag costs: '+bags.join(' + ') : 'No bag costs selected';
  el('tripRoute').textContent=query.origin+' → '+query.destination;
  el('tripDates').textContent=query.depart_date+' to '+query.return_date;
  el('tripParty').textContent=query.travelers+(query.travelers===1?' traveler':' travelers')+' · '+baggage;
  el('tripContext').hidden=false;
}

function combinationHtml(result){
  if(!result)return '';
  const labels={cash:'Cash only',flight:'Flight award',hotel:'Hotel award',both:'Both awards'};
  const reasons={unknown_award_fees:'incomplete award fees',unsupported_program:'unsupported program',
    insufficient_points:'insufficient shared points'};
  const same=(a,b)=>a.kind===b.kind && a.flight_id===b.flight_id && a.hotel_id===b.hotel_id;
  const plans=Object.keys(labels).map(kind=>result.best_by_kind[kind]).filter(Boolean);
  if(!plans.some(p=>same(p,result.lowest_outlay)))plans.push(result.lowest_outlay);
  const rows=plans.map(p=>{
    const pool=p.ledger.demo_pool;
    const ledger=['Demo Miles','Demo Hotel Points'].map(program=>{
      const row=p.ledger[program];
      return `<p><b>${program}</b> · ${fmtPts(row.available)} starting · ${fmtPts(row.issuer_points)} shared → ${fmtPts(row.transferred_in)} received · ${fmtPts(row.consumed)} used · ${fmtPts(row.remaining)} left (${fmtPts(row.excess)} from rounding)</p>`;
    }).join('');
    return `<div class="combo" data-plan="${p.kind}">
      <strong>${labels[p.kind]}</strong><div class="combo-badges">
      ${same(p,result.lowest_cost)?'<span class="tag best">Lowest economic cost</span>':''}
      ${same(p,result.lowest_outlay)?'<span class="tag points">Lowest cash outlay</span>':''}
      </div><p>${safe(p.flight_id)} + ${safe(p.hotel_id)}</p>
      <p><b>${money(p.cash_outlay_usd)}</b> cash · ${fmtPts(p.points_debited)} points spent</p>
      <p>Economic cost <b>${money(p.economic_cost_usd)}</b></p>
      <details><summary>Point balances</summary><p><b>Shared pool</b> · ${fmtPts(pool.available)} starting · ${fmtPts(pool.transferred_out)} sent · ${fmtPts(pool.remaining)} left</p>${ledger}</details>
    </div>`;
  }).join('');
  const skipped=Object.entries(result.rejected).map(([k,n])=>fmtPts(n)+' × '+safe(reasons[k]||k)).join(' · ');
  return `<section class="reco-box combinations" id="combinations" aria-labelledby="comboTitle">
    <h3 id="comboTitle">Compare award combinations</h3>
    <p>Fictional demo · Best economic cost for each available payment method, plus the lowest cash outlay. Filters do not change these totals.</p>
    <p>${result.stepped?'Each 1,000-point step buys 800 miles or 2,000 hotel points. Flight transfers require at least 2,000 shared points.':'Shared points transfer 1 to 1.'}
    Program balances are used first. Cost includes cash plus the value of existing points spent and shared points sent. Rounded leftovers receive no credit.</p>
    <div class="combo-grid">${rows}</div>
    <p>${result.pairs_checked} pairs checked${skipped?' · Excluded '+skipped:''}.</p>
    ${result.truncated?'<p><strong>Limited comparison.</strong> Only the first ten awards per category sorted by points and fees were considered.</p>':''}
  </section>`;
}

function render(data){
  showTripContext(data.query);
  const mode=data.query.mode;
  el('modeBanner').className=`mode-banner ${mode}`;
  el('modeBanner').innerHTML=mode==='demo'
    ?'<strong>Fictional demo</strong> · These sample offers cannot be booked.'
    :'<strong>Live listing</strong> · SerpApi prices may omit fees. Verify at checkout.';
  el('warnings').innerHTML=(data.warnings||[]).map((w,i)=>`<div class="warn">${i===0?'<strong>Important:</strong> ':''}${safe(w)}</div>`).join('');
  currentQuery=data.query;currentMode=mode;
  lists.flights.items=data.flights;lists.hotels.items=data.hotels;
  showWallet();
  el('rateStatus').textContent='Refreshing rates keeps the same travel prices.';
  for(const kind of Object.keys(lists)){
    prepareFilters(kind);
    renderList(kind,false);
  }
  evidence=data;
  showRecommendations(data);
  explainCurrent();
}

function showRecommendations(data){
  if(el('cashOnly').checked){
    el('recommendations').textContent=TripPlanner.explain(data,preferences());
    return;
  }
  const summary=data.summary;
  const hasTrip=typeof summary.modeled_trip_cash_usd==='number';
  const hasKnown=typeof summary.known_trip_cash_usd==='number';
  const a=summary.comparison_illustrative_award || summary.best_illustrative_award;
  const savings=a?Number(a.economic_savings_usd):null;
  const verdict=a?(savings>0?`Points offer better modeled value by ${money(savings)}.`:savings<0?`Cash offers better modeled value by ${money(-savings)}.`:'Cash and points have equal modeled value.'):'No eligible points scenario to compare with the shared balance alone.';
  const unavailable=!hasTrip?'A complete trip price is needed before comparing points.':'No affordable points option with complete fee information was returned.';
  const feeGaps=[];
  for(const [kind,id] of [['flights',summary.flight_offer_id],['hotels',summary.hotel_offer_id]]){
    const pick=lists[kind].items.find(item=>item.id===id);
    if(pick && !offerComplete(pick)){
      feeGaps.push(id+' · '+unknownFees(pick,kind==='hotels',data.query).join(', '));
    }
  }
  const gaps=feeGaps.length?`<p><strong>Missing cash costs</strong> ${safe(feeGaps.join(' / '))}</p>`:'';
  const comparison=`<div class="payment-comparison"><div><small>PAY CASH</small><strong>${hasTrip?money(summary.modeled_trip_cash_usd):hasKnown?money(summary.known_trip_cash_usd):'Not available'}</strong><p>${hasTrip?'Flight + hotel cash outlay':hasKnown?'Known estimate — required fees unknown':'Flight or hotel results missing'}</p></div><div><small>ONE AWARD + CASH · SHARED BALANCE ONLY</small><strong>${a?money(a.trip_cash_outlay_usd):'Not available'}</strong><p>${a?`Plus ${Number(a.points).toLocaleString()} points<br>Value of points used: ${money(Number(a.points)*data.query.point_value_cents/100)}<br>Total economic cost: <b>${money(a.trip_economic_cost_usd)}</b><br>${a.kind==='flight'?'Flight':'Hotel'} award scenario · ${safe(a.offer_id)}${a.kind==='flight'?flightAwardFees(a):''}`:safe(unavailable)}</p></div></div><p><strong>${safe(verdict)}</strong></p>${a?'<p>Economic cost = cash paid + the value you assign to points spent. Ask the program for an award quote before transferring points.</p>':''}`;
  el('recommendations').innerHTML=`<div class="reco-box"><h3>Your cash-versus-points comparison</h3>
    <p><strong>Unfiltered comparison</strong> · Filters change the lists below. These totals use all returned offers.</p>
    ${gaps}${comparison}${pickLinks(summary,a)}${summary.recommendations.map(s=>`<p>${safe(s)}</p>`).join('') || '<p>No recommendation available. Try another search.</p>'}<p><strong>Before booking:</strong> Verify exact flights, room conditions, required fees, and award availability with the provider.</p></div>${combinationHtml(summary.award_combinations)}`;
}
function clearResults(){
  evidence=null;
  el('cashSummary').textContent=el('explanation').textContent=el('reply').textContent='';
  el('tripContext').hidden=true;
  el('coverage').replaceChildren();
  el('providerInfo').textContent='';
  for(const kind of Object.keys(lists))el(kind+'Filters').hidden=true;
  el('warnings').textContent='';
  el('modeBanner').className='mode-banner';el('modeBanner').innerHTML='';
  for(const id of ['flights','hotels','recommendations','flightCount','hotelCount'])el(id).innerHTML='';
  el('wallet').hidden=true;
  currentQuery=null;lists.flights.items=[];lists.hotels.items=[];
  el('flightsSortNote').textContent='';el('hotelsSortNote').textContent='';
}
// Editing a search also invalidates responses that have not arrived yet.
el('tripForm').addEventListener('input',()=>{
  if(!currentQuery && !el('searchButton').disabled && !el('status').textContent)return;
  ++searchVersion;
  clearResults();
  el('status').textContent='';
  el('results').setAttribute('aria-busy','false');
  el('searchButton').disabled=false;
  el('refreshPrices').disabled=false;
  el('editNotice').textContent='Search details changed. Search again to update the comparison.';
});

async function doSearch(refresh=false){
  refreshControls();
  const request=getRequest();
  if(request.mode==='live' && previewKey!==JSON.stringify(request)){
    await previewScope();
    if(previewKey)el('editNotice').textContent='Review the request limit, then search again.';
    return;
  }
  if(refresh && request.mode==='live')request.refresh=true;
  el('refreshPrices').disabled=true;
  el('editNotice').textContent='';
  const version=++searchVersion;
  const button=el('searchButton');button.disabled=true;
  el('results').setAttribute('aria-busy','true');
  clearResults();
  el('status').textContent='Searching and comparing. Live API calls may take longer…';
  try{
    const response=await fetch('/api/search',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(request)});
    const payload=await response.json();
    if(version!==searchVersion)return;
    providerInfo(payload.provider_search);
    if(response.status===502){
      el('status').textContent=payload.error||'Live search unavailable.';
      el('warnings').innerHTML='<div class="warn">Live results are unavailable. Try again later. No demo prices were substituted.</div>';
      return;
    }
    if(!response.ok)throw new Error(payload.error||'Search failed');
    showCoverage(payload.matrix);
    render(payload);
    const label=payload.partial_results?'Partial results':'Search complete';
    el('status').textContent=`${label} • ${payload.query.mode==='demo'?'Fictional demo':'Live listing · unverified'} • prices in USD`;
  }catch(error){
    if(version!==searchVersion)return;
    el('status').textContent='Error: '+error.message;
    clearResults();
    el('warnings').innerHTML='<div class="warn">Check your inputs or live API configuration. See README.md.</div>';
  }finally{if(version===searchVersion){button.disabled=false;el('refreshPrices').disabled=false;el('results').setAttribute('aria-busy','false');}}
}
// Keep the form authoritative. Never send the message, cash budget or issuer balances.
let evidence=null, pendingNights=0;
if(typeof TripPlanner==='undefined'){
  el('planner').hidden=true;
  el('cashOnly').disabled=true;
}
function preferences(){
  return {budget:Number(el('budget').value),scope:el('scope').value,cashOnly:el('cashOnly').checked};
}
function explainCurrent(){
  if(typeof TripPlanner==='undefined')return;
  const explanation=TripPlanner.explain(evidence,preferences());
  el('explanation').textContent=explanation;
  if(el('cashOnly').checked && evidence){
    el('recommendations').textContent=explanation;
  }
  el('cashSummary').textContent=el('budget').value && evidence && !el('cashOnly').checked ? explanation : '';
}
setInterval(()=>{if(evidence?.query.mode==='live')explainCurrent();},30000);

function resetPreferences(){
  pendingNights=0;
  el('nonstop').checked=el('cashOnly').checked=false;
  el('budget').value=el('scope').value='';
  el('budgetRow').hidden=true;
  el('scope').required=false;
  el('reply').textContent=el('message').value='';
}
el('resetPlan').onclick=()=>{
  resetPreferences();
  el('tripForm').dispatchEvent(new Event('input'));
  el('reply').textContent='Preferences cleared. Travel details and wallet balances kept.';
};

// Budget and payment views reuse the same evidence, even with provider caching off.
for(const id of ['budget','scope','cashOnly']){
  el(id).addEventListener('input',event=>{
    event.stopPropagation();
    el('scope').required=!!el('budget').value;
    if(id==='cashOnly' && evidence)showRecommendations(evidence);
    explainCurrent();
  });
}
el('plannerForm').onsubmit=event=>{
  event.preventDefault();
  const reply=el('reply');
  const departDate=el('departDate').value, returnDate=el('returnDate').value;
  const nights=departDate&&returnDate?(Date.parse(returnDate)-Date.parse(departDate))/86400000:pendingNights;
  let change;
  try{
    change=TripPlanner.parse(el('message').value,{departDate,returnDate,nights});
  }catch(error){
    reply.textContent=error.message;
    return;
  }
  const labels={origin:'departure airport',destination:'arrival airport',departDate:'departure date',
    returnDate:'return date',travelers:'travelers',checkedBag:'checked bag',nonstop:'nonstop',
    cashOnly:'cash preference',budget:'budget',scope:'budget scope'};
  const edits=[];
  let invalidate=false;
  for(const id of Object.keys(labels)){
    if(!(id in change))continue;
    const input=el(id);
    const field=input.type==='checkbox'?'checked':'value';
    if(String(input[field])!==String(change[id]) && !['budget','scope','cashOnly'].includes(id))invalidate=true;
    input[field]=change[id];
    if(change[id]!=='')edits.push(labels[id]);
  }
  if('nights' in change)pendingNights=change.nights;
  for(const [key,label] of [['chase_ur','Chase'],['amex_mr','Amex']]){
    if(key in change){
      balances.set(key,change[key]);
      edits.push(label+' '+change[key].toLocaleString('en-US')+' points (live wallet only)');
    }
  }
  el('scope').required=!!el('budget').value;
  el('budgetRow').hidden=!el('scope').required;
  if(invalidate)el('tripForm').dispatchEvent(new Event('input'));
  else if(evidence){
    if('cashOnly' in change)showRecommendations(evidence);
    if('chase_ur' in change||'amex_mr' in change){
      showWallet();
      for(const kind of Object.keys(lists))renderList(kind,false);
    }
  }
  const questions=[];
  if(!el('departDate').value || !el('returnDate').value)
    questions.push(pendingNights?'Which departure date, including year, for '+pendingNights+' nights?':'Enter both dates as YYYY-MM-DD to YYYY-MM-DD.');
  if(el('budget').value&&!el('scope').value)questions.push('Is the budget total or per person?');
  reply.textContent=[edits.length?'Updated '+edits.join(', ')+'.':'',...questions,
    invalidate?'Review the form and search again.':''].join(' ');
  el('message').value='';
  if(evidence||change.explain)explainCurrent();
};

doSearch();

// Persist only explicitly selected travel fields. Never serialize the form or a response.
function setupSavedSearches(){
  const prefix='fareforge.trip.v1.';
  const list=el('savedTrips'), status=el('savedStatus');
  const unavailable='Browser storage is unavailable. You can still search.';
  const fields=['origin','destination','departDate','returnDate','travelers','mode',
    'carryOn','checkedBag','nonstop','originMetro','destinationMetro','flexDays'];

  function readForm(){
    const trip={};
    for(const id of fields){
      const input=el(id);
      trip[id]=input.type==='checkbox'?input.checked:input.value.trim();
    }
    if(trip.mode==='demo'){
      trip.originMetro=trip.destinationMetro=false;
      trip.flexDays='0';
    }
    return trip;
  }

  function valid(trip){
    if(!trip || !fields.every(id=>{
      const input=el(id), value=trip[id];
      if(input.type==='checkbox')return typeof value==='boolean';
      if(typeof value!=='string' || !value)return false;
      if(input.tagName==='SELECT')return [...input.options].some(o=>!o.disabled && o.value===value);
      const copy=input.cloneNode();
      copy.value=value;
      return copy.value===value && copy.validity.valid;
    }))return false;
    return trip.origin.length<=30 && trip.destination.length<=40 &&
      trip.origin.toUpperCase()!==trip.destination.toUpperCase() && trip.returnDate>trip.departDate;
  }

  function load(key){
    try{
      const entry=JSON.parse(localStorage.getItem(key));
      if(valid(entry?.trip) && Number.isSafeInteger(entry.savedAt) &&
         Number.isFinite(new Date(entry.savedAt).getTime()))return entry;
    }catch(error){
      if(!(error instanceof SyntaxError))throw error;
    }
    return null;
  }

  function refresh(selected=list.value){
    list.replaceChildren();
    try{
      const entries=Object.keys(localStorage).filter(key=>key.startsWith(prefix))
        .map(key=>({key,entry:load(key)})).sort((a,b)=>(b.entry?.savedAt||0)-(a.entry?.savedAt||0));
      for(const {key,entry} of entries){
        const t=entry?.trip;
        const label=t?t.origin+' → '+t.destination+' · '+t.departDate+' · '+t.mode+' · '+new Date(entry.savedAt).toLocaleString()
          :'Unavailable search · erase to remove';
        list.add(new Option(label,key,false,key===selected));
      }
    }catch{status.textContent=unavailable;}
    const empty=!list.length;
    if(empty)list.add(new Option('No saved searches',''));
    list.disabled=el('restoreTrip').disabled=el('eraseTrip').disabled=empty;
    alerts?.select();
  }

  // Serialize saved-trip mutations with schedule claims and delivery across tabs.
  const edit=fn=>navigator.locks?navigator.locks.request('fareforge.price-alerts.v1',fn)
    .catch(()=>{status.textContent=unavailable;}):fn();
  el('saveTrip').onclick=()=>edit(()=>{
    const trip=readForm();
    if(!valid(trip)){
      status.textContent='Check the route, dates and number of travelers before saving.';
      return;
    }
    try{
      const same=Object.keys(localStorage).find(key=>key.startsWith(prefix) &&
        JSON.stringify(load(key)?.trip)===JSON.stringify(trip));
      const key=same||prefix+crypto.getRandomValues(new Uint32Array(4)).join('-');
      const alert=same?load(key)?.alert:undefined;
      localStorage.setItem(key,JSON.stringify({trip,savedAt:Date.now(),alert}));
      refresh(key);
      status.textContent='Saved in this browser. No prices saved.';
    }catch{status.textContent='Could not save. Check browser storage permissions and space.';}
  });
  el('restoreTrip').onclick=()=>{
    let entry;
    try{entry=load(list.value);}catch{status.textContent=unavailable;return;}
    if(!entry){
      status.textContent='This search is unavailable. You can erase it.';
      return;
    }
    resetPreferences();
    for(const id of fields){
      const input=el(id);
      input[input.type==='checkbox'?'checked':'value']=entry.trip[id];
    }
    refreshControls();
    el('tripForm').dispatchEvent(new Event('input'));
    status.textContent='Restored trip details. Review them and search again for prices.';
  };
  el('eraseTrip').onclick=()=>{
    const key=list.value;
    return edit(()=>{
      try{
        if(!key.startsWith(prefix))return;
        localStorage.removeItem(key);
        alerts?.forget(key);
        refresh();
        status.textContent='Saved search erased from this browser.';
      }catch{status.textContent=unavailable;}
    });
  };
  const alerts=typeof setupPriceAlerts==='function'?setupPriceAlerts({prefix,list,load}):null;
  window.addEventListener('storage',event=>{
    if(event.key===null || (event.key.startsWith(prefix) && !event.newValue))alerts?.forget(event.key);
    if(event.key===null || event.key.startsWith(prefix))refresh();
  });
  refresh();
}
setupSavedSearches();

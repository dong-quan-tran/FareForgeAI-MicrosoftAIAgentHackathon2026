// One schedule per saved trip. Only the crossing state survives a reload, never quotes.
function setupPriceAlerts({prefix,list,load}){
  const hour=3600000, day=24*hour;
  const $=id=>document.getElementById(id);
  const panel=$('alertOptions'), form=$('alertForm'), state=$('alertState'), inbox=$('alertInbox');
  const pending=new Map();
  const storageError='Cannot update alerts. Check browser storage permissions and space.';
  const lock=fn=>navigator.locks?navigator.locks.request('fareforge.price-alerts.v1',fn):fn();
  const usd=cents=>(cents/100).toLocaleString('en-US',{style:'currency',currency:'USD'});
  const label=t=>t.origin+' → '+t.destination+' · '+t.departDate+' to '+t.returnDate+
    ' · '+t.travelers+(t.travelers==='1'?' traveler · ':' travelers · ')+(t.carryOn?'carry-on':'no carry-on')+
    ' · '+(t.checkedBag?'checked bag':'no checked bag')+(t.nonstop?' · nonstop':'');
  const exact=t=>!t.originMetro && !t.destinationMetro && t.flexDays==='0' &&
    !t.origin.includes(',') && !t.destination.includes(',');
  const departure=t=>Date.parse(t.departDate+'T00:00:00Z');

  function valid(t,a){
    return a && exact(t) && typeof a.id==='string' && [6,12,24].includes(a.hours) &&
      Number.isSafeInteger(a.target) && a.target>0 && a.target<=1e10 &&
      Number.isSafeInteger(a.started) && Number.isSafeInteger(a.until) &&
      a.until<=Math.min(departure(t),a.started+30*day) && Number.isSafeInteger(a.next) &&
      Number.isInteger(a.count) && typeof a.below==='boolean' && typeof a.subtotal==='boolean' &&
      a.currency==='USD' && (t.mode==='demo'?!a.subtotal:a.paid===true);
  }

  let selectedKey;
  function select(){
    if(selectedKey!==list.value){
      form.reset();
      selectedKey=list.value;
    }
    const entry=list.disabled?null:load(list.value);
    panel.hidden=!entry;
    if(!entry)return;
    const {trip:t,alert:a}=entry;
    const live=t.mode==='live';
    $('alertTrip').textContent=(live?'Live':'Fictional demo')+' · '+label(t);
    $('liveAlertTerms').hidden=!live;
    $('paidAlert').required=live;
    const active=valid(t,a) && Date.now()<a.until;
    form.hidden=true;
    $('cancelAlert').hidden=!a;
    if(!navigator.locks)state.textContent='This browser cannot coordinate alert checks across tabs.';
    else if(!exact(t))state.textContent='Save one airport pair with exact dates to set an alert.';
    else if(active){
      state.textContent=(a.subtotal?'Known subtotal':'Complete trip')+' at or below '+usd(a.target)+
        ' every '+a.hours+' hours. Ends '+new Date(a.until).toLocaleString()+'. Checks completed · '+a.count+
        '. '+(a.note||'Checking…');
    }else{
      form.hidden=departure(t)<=Date.now();
      state.textContent=form.hidden?'Departure has passed.':a?'Expired or invalid alert.':'Starts now and stops by departure day (UTC).';
    }
  }

  function forget(key){
    for(const [id,controller] of pending)if(!key||id===key)controller.abort();
    for(const item of [...inbox.children])if(!key||item.dataset.key===key)item.remove();
  }

  function write(key,entry){
    localStorage.setItem(key,JSON.stringify(entry));
    if(key===list.value)select();
  }

  // Reserve before any network work. Failures consume a slot too. Erasing a trip
  // never resets the profile-wide rolling allowance. No trip identifiers in this key.
  function reserve(mode,now){
    const key='fareforge.checks.v1.'+mode;
    const times=JSON.parse(localStorage.getItem(key)??'[]');
    if(!Array.isArray(times)||!times.every(Number.isSafeInteger))throw Error();
    const recent=times.filter(t=>t>now-day);
    if(recent.length>=(mode==='live'?4:24))return Math.min(...recent)+day;
    localStorage.setItem(key,JSON.stringify([...recent,now]));
    return 0;
  }

  function claim(key){
    const entry=load(key);
    if(!entry?.alert)return;
    const {trip:t,alert:a}=entry, now=Date.now();
    if(!valid(t,a)||now>=a.until){
      delete entry.alert;
      write(key,entry);
      forget(key);
      if(key===list.value)state.textContent='Expired. No further checks.';
      return;
    }
    if(now<a.next)return;
    const retry=reserve(t.mode,now);
    a.next=retry||now+a.hours*hour;
    a.note=retry?'Check limit reached. Next slot '+new Date(retry).toLocaleString()+'.':'Checking…';
    write(key,entry);
    if(!retry)return entry;
  }

  // Check both selected offers and the result scope before comparing integer cents.
  function quote(data,query,subtotal){
    const q=data.query,s=data.summary;
    if(!q || !s || q.currency!=='USD' || data.partial_results || data.matrix ||
       Object.keys(query).some(k=>q[k]!==query[k]))return null;
    const chosen=(items,id)=>items?.filter(o=>id && o.id===id);
    const flights=chosen(data.flights,s.flight_offer_id), hotels=chosen(data.hotels,s.hotel_offer_id);
    if(flights?.length!==1||hotels?.length!==1)return null;
    const f=flights[0], h=hotels[0], live=q.mode==='live';
    if(f.depart_date!==q.depart_date || f.return_date!==q.return_date ||
       h.checkin!==q.depart_date || h.checkout!==q.return_date || (q.nonstop && f.stops!==0))return null;
    if(live && (f.origin!==q.origin || f.destination!==q.destination))return null;
    if(![f,h].every(o=>o.data_status?.startsWith(live?'LIVE':'FICTIONAL') &&
        Number.isFinite(o.total_cash_usd) && o.total_cash_usd>0))return null;
    if(!subtotal && (s.price_complete!==true || [f,h].some(o=>o.price_complete!==true ||
        o.fees_incomplete || o.unknown_fee_categories?.length)))return null;
    if(live){
      if(data.provider_search?.cache!=='refresh'||data.provider_search.status!=='complete')return null;
      const now=Date.now();
      for(const item of [f,h,...(f.legs||[])]){
        for(const time of [item.observed_utc,item.provider_processed_utc||item.observed_utc]){
          const age=now-Date.parse(time);
          if(!(age>=0 && age<300000))return null;
        }
      }
    }
    const total=subtotal?s.known_trip_cash_usd:s.modeled_trip_cash_usd;
    const cents=Math.round(total*100);
    return Number.isFinite(total) && cents===Math.round(f.total_cash_usd*100)+Math.round(h.total_cash_usd*100)
      ?cents:null;
  }

  async function check(key){
    const entry=await lock(()=>claim(key));
    if(!entry)return;
    const {trip:t,alert:a}=entry, live=t.mode==='live';
    const controller=new AbortController();
    pending.set(key,controller);
    const timeout=setTimeout(()=>controller.abort(),45000);
    const query={origin:t.origin.toUpperCase(),destination:t.destination.toUpperCase(),mode:t.mode,
      depart_date:t.departDate,return_date:t.returnDate,travelers:Number(t.travelers),
      carry_on:t.carryOn,checked_bag:t.checkedBag,nonstop:t.nonstop};
    async function post(path,body){
      const r=await fetch(path,{method:'POST',headers:{'Content-Type':'application/json'},
        signal:controller.signal,body:JSON.stringify(body)});
      if(!r.ok)throw Error();
      return r.json();
    }
    let cents=null, note='Check failed. Will retry at the next interval.';
    try{
      if(live){
        const plan=await post('/api/plan',query);
        if(plan.rows.length!==1||!plan.rows[0].planned||plan.limit!==4 ||
           plan.rows[0].depart_date!==query.depart_date||plan.rows[0].return_date!==query.return_date)throw Error();
        query.origin=plan.rows[0].origin;
        query.destination=plan.rows[0].destination;
      }
      if(load(key)?.alert?.id!==a.id||Date.now()>=a.until)return;
      const data=await post('/api/search',live?{...query,refresh:true}:query);
      cents=quote(data,query,a.subtotal);
      note=cents===null?'No fresh, comparable price.':cents<=a.target?'Target met.':'Above target.';
    }catch{/* Do not expose provider errors or saved details. */}
    finally{clearTimeout(timeout);pending.delete(key);}
    await lock(()=>{
      const current=load(key), alert=current?.alert;
      if(alert?.id!==a.id || alert.next!==a.next || Date.now()>=alert.until)return;
      const notify=cents!==null && cents<=alert.target && !alert.below;
      if(cents!==null)alert.below=cents<=alert.target;
      alert.count++;
      alert.note=note;
      write(key,current);
      if(notify){
        const item=document.createElement('li');
        item.dataset.key=key;
        item.textContent=(live?'Live estimate':'Fictional demo')+' · '+label(t)+' · '+
          (alert.subtotal?'Known subtotal, extra fees may apply':'Complete modeled total')+' '+usd(cents)+
          ' · checked '+new Date().toLocaleString()+'.';
        inbox.prepend(item);
        if(inbox.children.length>10)inbox.lastElementChild.remove();
      }
    });
  }

  async function tick(){
    if(!navigator.locks)return;
    try{
      for(const key of Object.keys(localStorage).filter(k=>k.startsWith(prefix))){
        if(!pending.has(key) && load(key)?.alert)await check(key);
      }
    }catch{state.textContent=storageError;}
  }

  list.addEventListener('change',select);
  form.onsubmit=async event=>{
    event.preventDefault();
    if(!navigator.locks)return;
    const key=list.value, now=Date.now(), hours=Number($('alertEvery').value);
    const target=Math.round($('alertLimit').valueAsNumber*100);
    const days=Number($('alertDays').value), paid=$('paidAlert').checked, subtotal=$('subtotalAlert').checked;
    try{
      await lock(()=>{
        const entry=load(key);
        if(!entry || key!==list.value || (entry.alert && entry.alert.until>now))return;
        const id=crypto.getRandomValues(new Uint32Array(4)).join('-');
        entry.alert={id,started:now,until:Math.min(now+days*day,departure(entry.trip)),next:now,
          hours,target,currency:'USD',paid,subtotal,count:0,below:false};
        if(!valid(entry.trip,entry.alert)||entry.alert.until<=now)return;
        write(key,entry);
        form.reset();
      });
      await tick();
    }catch{state.textContent=storageError;}
  };
  $('cancelAlert').onclick=async()=>{
    const key=list.value;
    try{
      await lock(()=>{
        const entry=load(key);
        if(!entry)return;
        delete entry.alert;
        write(key,entry);
        forget(key);
        state.textContent='Alert cancelled. No further checks.';
      });
    }catch{state.textContent=storageError;}
  };
  window.addEventListener('storage',e=>{
    if(e.key?.startsWith(prefix) && !load(e.key)?.alert)forget(e.key);
  });
  setInterval(tick,60000);
  tick();
  return {select,forget};
}

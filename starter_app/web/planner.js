// Local, fixed vocabulary. Only typed changes leave the parser.
const TripPlanner = (() => {
  const months = 'january february march april may june july august september october november december'.split(' ');
  const numbers = 'zero one two three four five six seven eight nine ten'.split(' ');
  const cities = 'new york|las vegas|dallas|tokyo|[a-z]{3}';
  const day = 86400000;

  function shift(value, days){
    const time=Date.parse(value+'T00:00:00Z');
    if(value.startsWith('0000-') || !Number.isFinite(time) || new Date(time).toISOString().slice(0,10)!==value)
      throw Error('Enter a valid date with a year.');
    const changed=new Date(time+days*day).toISOString().slice(0,10);
    if(changed.startsWith('0000-') || !/^\d{4}-/.test(changed))throw Error('Enter a valid year.');
    return changed;
  }

  function parse(message, previous){
    if(!message.trim() || message.length>400)throw Error('Enter a request of up to 400 characters.');
    const text=message.toLowerCase().replace(/\b(zero|one|two|three|four|five|six|seven|eight|nine|ten)\b/g,
      word=>numbers.indexOf(word));
    const patch={};
    function single(pattern){
      const matches=[...text.matchAll(pattern)];
      if(matches.length>1)throw Error('Please choose one value for each detail.');
      return matches[0];
    }
    if(/\b(book|reserve|buy|purchase|transfer|guarantee\w*|pay|cancel|redeem)\b/.test(text))
      throw Error('This planner is read-only. I cannot book, guarantee prices or move points.');
    if(/[€£¥]|\b(eur|gbp|jpy|cad)\b/.test(text))throw Error('Only USD is supported.');
    if(/\b(alerts?|cars?|cruises?|trains?|business class|first class|pets?)\b/.test(text))
      throw Error('I only support flight and hotel searches with the options shown.');
    const route=single(new RegExp('\\bfrom ('+cities+') to ('+cities+')\\b','g'));
    if(route){
      if(route[1]===route[2])throw Error('Choose different airports.');
      Object.assign(patch,{origin:route[1].toUpperCase(),destination:route[2].toUpperCase()});
    }else if(/\bfrom [a-z]/.test(text))throw Error('Use airport codes, like from DAL to JFK.');
    const party=single(/(-?\d+(?:\.\d+)?)\s+(?:travelers?|people|adults?|passengers?)\b/g);
    if(party){
      const count=Number(party[1]);
      if(!Number.isInteger(count)||count<1||count>6)throw Error('Choose 1–6 travelers.');
      patch.travelers=count;
    }
    const scope=single(/\b(per person|each|total|altogether)\b/g);
    const amount=single(/\$\s*([\d.,-]*\d)/g);
    if(text.includes('$')){
      if(!amount || !/^(?:\d+|\d{1,3}(?:,\d{3})+)(?:\.\d{1,2})?$/.test(amount[1]))
        throw Error('Enter a valid USD budget, like $1500 total.');
      patch.budget=Number(amount[1].replaceAll(',',''));
      if(!(patch.budget>0 && patch.budget<=100000000))throw Error('Enter a positive budget up to $100,000,000.');
      patch.scope='';
    }
    if(scope)patch.scope=['each','per person'].includes(scope[1])?'each':'total';
    for(const [issuer,key] of [['chase','chase_ur'],['amex','amex_mr']]){
      const balance=single(new RegExp('([\\d.,-]+) '+issuer+' points?\\b','g'));
      if(balance){
        const value=Number(balance[1].replaceAll(',',''));
        if(!/^(?:\d+|\d{1,3}(?:,\d{3})+)$/.test(balance[1]) || value>100000000)
          throw Error('Enter a whole points balance up to 100,000,000.');
        patch[key]=value;
      }
    }
    const stops=single(/\b(non-?stop|allow stops)\b/g);
    if(stops)patch.nonstop=stops[1]!=='allow stops';
    const payment=single(/\b(cash only|include points)\b/g);
    if(payment)patch.cashOnly=payment[1]==='cash only';
    if(/\bchecked bags?\b/.test(text))patch.checkedBag=!/\b(no|without|remove) (?:a )?checked/.test(text);

    const nights=single(/([\d.,/+-]+)\s+nights?\b/g);
    if(nights && !/^\d+$/.test(nights[1]))throw Error('Choose 1–365 whole nights.');
    const month=single(new RegExp('\\b('+months.join('|')+')\\b(?: (\\d{1,2})\\b(?:,? (\\d{4}))?)?','g'));
    const dates=text.match(/\b\d{4}-\d{2}-\d{2}\b/g)||[];
    const move=single(/\b(?:a|1) day (later|earlier)\b/g);
    if(move && (dates.length||route||month||nights))throw Error('Choose one date change at a time.');
    if(move){
      const offset=move[1]==='later'?1:-1;
      patch.departDate=shift(previous.departDate,offset);
      patch.returnDate=shift(previous.returnDate,offset);
    }else if(route||nights||month||dates.length){
      if(month?.[2]&&!month[3])throw Error('Include the year, for example April 23, 2027.');
      if(month?.[3])dates.push(month[3]+'-'+String(months.indexOf(month[1])+1).padStart(2,'0')+'-'+month[2].padStart(2,'0'));
      if(dates.length>2)throw Error('Choose one departure and return.');
      const start=dates[0]||(!route&&!month?previous.departDate:'');
      const length=nights?Number(nights[1]):route?0:previous.nights;
      if(nights && !(length>=1&&length<=365))throw Error('Choose 1–365 nights.');
      if(start)shift(start,0);
      const end=dates[1]||(start&&length?shift(start,length):'');
      if(end){
        shift(end,0);
        if(nights && shift(start,length)!==end)throw Error('The dates conflict with the stay length.');
      }
      Object.assign(patch,{departDate:start,returnDate:end,nights:end?(Date.parse(end)-Date.parse(start))/day:length,
        month:start?Number(start.slice(5,7)):month?months.indexOf(month[1])+1:0});
    }
    if(patch.departDate && patch.returnDate){
      const duration=(Date.parse(patch.returnDate)-Date.parse(patch.departDate))/day;
      if(duration<=0)throw Error('Return must be after departure.');
      if(duration>365)throw Error('Choose 1–365 nights.');
    }
    if(/\b(explain|why|summarize)\b/.test(text))patch.explain=true;
    if(!Object.keys(patch).length)throw Error('I support routes, dates, travelers, budgets, bags, nonstop and cash only. Try the form for other details.');
    return patch;
  }

  function explain(data, preferences, now=Date.now()){
    if(!data)return 'Search to see matching offers.';
    const {summary,flights,hotels,query}=data;
    const fallback='I cannot verify this total. Review the individual listings.';
    if(!summary || query?.currency!=='USD')return fallback;
    if(!flights?.length || !hotels?.length)return 'No matching flight and stay together. Try other dates or airports.';
    const find=(items,id)=>items.filter(o=>id && o.id===id);
    const flight=find(flights,summary.flight_offer_id), hotel=find(hotels,summary.hotel_offer_id);
    if(flight.length!==1||hotel.length!==1)return fallback;
    const f=flight[0], h=hotel[0], total=summary.known_trip_cash_usd;
    if(![total,f.total_cash_usd,h.total_cash_usd].every(v=>Number.isFinite(v)&&v>=0) ||
       Math.round(total*100)!==Math.round((f.total_cash_usd+h.total_cash_usd)*100))return fallback;
    const demo=query.mode==='demo';
    const expected=demo?'FICTIONAL':'LIVE';
    if(![f,h].every(o=>String(o.data_status).startsWith(expected)))return fallback;
    if(!demo){
      if(query.mode!=='live')return fallback;
      const evidence=[f,h,...(f.legs||[])];
      if(evidence.some(o=>!Number.isFinite(Date.parse(o.observed_utc)) ||
        [o.observed_utc,o.provider_processed_utc].some(t=>t && !(now-Date.parse(t)>=0 && now-Date.parse(t)<300000))))
        return 'Listings are stale or missing times. Refresh prices before comparing.';
    }
    const usd=n=>'$'+n.toFixed(2);
    const complete=summary.price_complete && f.price_complete && h.price_complete;
    const lines=[demo?'Fictional demo.':'Live estimate. Verify availability and transfers.',
      f.id+' '+usd(f.total_cash_usd)+' + '+h.id+' '+usd(h.total_cash_usd)+' = '+usd(total)+' cash for the party.'];
    const award=summary.best_illustrative_award;
    if(complete && demo && award && !preferences.cashOnly){
      const isFlight=award.kind==='flight';
      const matches=find(isFlight?flights:hotels,award.offer_id);
      const offer=matches[0], other=isFlight?h:f;
      if(matches.length===1 && ['flight','hotel'].includes(award.kind) && offer.award_price_complete &&
         offer.award_affordable && Number.isInteger(award.points) && award.points>0 &&
         award.points===offer.points_required && Number.isFinite(award.trip_cash_outlay_usd) &&
         Math.round(award.trip_cash_outlay_usd*100)===Math.round((other.total_cash_usd+offer.award_fees_usd)*100)){
        lines.push('Demo alternative with '+award.offer_id+' and '+other.id+': '+
          usd(award.trip_cash_outlay_usd)+' cash plus '+award.points+' shared points. Check the value of points spent.');
      }
    }
    if(!complete)lines.push('Required fees are unknown.');
    if(data.partial_results)lines.push('Coverage is partial.');
    if(preferences.budget && preferences.scope){
      const cap=preferences.budget*(preferences.scope==='each'?query.travelers:1);
      lines.push('Party budget '+usd(cap)+'. '+(total>cap?'Known costs exceed it.':
        complete&&demo?'Within the demo budget.':'Final cost may exceed it.'));
    }
    return lines.join(' ');
  }
  return {parse,explain};
})();

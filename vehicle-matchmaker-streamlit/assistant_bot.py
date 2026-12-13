"""Vehicle assistant: optional OpenAI-powered answers with a useful offline fallback."""
import json, os, re, urllib.request, urllib.error
from matcher import find_matches, fmt_inr


def _local_answer(question, vehicles):
    q = question.lower()
    if re.search(r'\b(hello|hi|hey|namaste)\b', q):
        return 'Hello! I am your Vehicle Matchmaker assistant. Tell me your budget, preferred vehicle type, fuel or family size and I will help you shortlist options.'
    if 'how' in q and any(w in q for w in ['work','match','recommend']):
        return 'I compare your budget, vehicle type, fuel, transmission, seats, road conditions and priorities. The Python recommendation engine filters unsuitable vehicles and scores the remaining options out of 100.'
    if any(w in q for w in ['price','cost','budget','under','below','lakh']):
        nums = re.findall(r'\d+(?:\.\d+)?', q)
        budget = 800000
        if nums:
            n = float(nums[0]); budget = int(n * 100000 if n < 1000 else n)
        typ = next((c for c in ['SUV','Sedan','Hatchback','MUV','Scooter','Motorcycle'] if c.lower() in q), 'Any type')
        fuel = next((f for f in ['Electric','Diesel','Petrol','CNG','Hybrid'] if f.lower() in q), 'No preference')
        result = find_matches({'budget':budget,'type':typ,'fuel':fuel,'seats':7 if '7 seater' in q or '7-seater' in q else 4,'road':'A mix of roads','usage':[],'prio':[]})
        if result['matches']:
            lines = [f"• {v['make']} {v['model']} — {fmt_inr(v['price_min'])} starting price, {v['score']}% match" for v in result['matches'][:5]]
            return f"Here are options around {fmt_inr(budget)} (ex-showroom):\n" + '\n'.join(lines) + '\nPrices are indicative/listing-based; please confirm with a dealer.'
        return 'I could not find a match within that budget and filter. Try increasing your budget or relaxing the fuel/type requirement.'
    if any(w in q for w in ['compare','difference','better','best','recommend']):
        hits = [v for v in vehicles if (v['make']+' '+v['model']).lower() in q or v['model'].lower() in q]
        if hits:
            return '\n'.join([f"{v['make']} {v['model']}: {fmt_inr(v['price_min'])}–{fmt_inr(v['price_max'])}, {', '.join(v['fuels'])}, {v['seats']} seats, mileage: {v.get('mileage') or 'not verified'}." for v in hits[:4]])
    if any(w in q for w in ['mileage','kmpl','fuel efficient']):
        ranked = sorted([v for v in vehicles if v.get('kmpl')], key=lambda x:x['kmpl'], reverse=True)[:5]
        return 'Highest listed km/l figures in the catalogue:\n' + '\n'.join(f"• {v['make']} {v['model']}: {v['kmpl']} km/l (claimed)" for v in ranked)
    return 'I can help with vehicle recommendations, prices, mileage, fuel types, seating, comparisons and how the matching system works. Try asking: “Suggest an SUV under 15 lakh” or “Which vehicles have the best mileage?”'


def answer(question, vehicles):
    key = os.getenv('OPENAI_API_KEY')
    if key:
        catalog = [{'name':v['make']+' '+v['model'],'category':v['category'],'price':f"{v['price_min']}-{v['price_max']}",'fuel':v['fuels'],'seats':v['seats'],'mileage':v.get('mileage')} for v in vehicles]
        payload = {'model':os.getenv('OPENAI_MODEL','gpt-4o-mini'),'messages':[{'role':'system','content':'You are Vehicle Matchmaker assistant for Indian vehicle buyers. Answer simply, only use the supplied catalogue for factual vehicle data, mention prices are ex-showroom and may change. If data is missing say not verified. Catalogue: '+json.dumps(catalog,ensure_ascii=False)},{'role':'user','content':question}],'temperature':0.4}
        req=urllib.request.Request('https://api.openai.com/v1/chat/completions',data=json.dumps(payload).encode(),headers={'Authorization':'Bearer '+key,'Content-Type':'application/json'})
        try:
            with urllib.request.urlopen(req,timeout=18) as r: return json.loads(r.read())['choices'][0]['message']['content']
        except Exception:
            pass
    return _local_answer(question, vehicles)

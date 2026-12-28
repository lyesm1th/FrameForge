"""Fail closed on absent capability or unverified cost. Only catalog and endpoint metadata are public."""
import base64,json,re,time
from decimal import Decimal
import connections as c

def zero(price,image=False):
    required={'prompt','completion'}  # :free variant covers image tokens too; reject every nonzero field
    return required<=price.keys() and all(v is not None and Decimal(str(v))==0 for v in price.values())

def route(vision):
    catalog=c.call('/api/v1/models',cloud=True)['data']
    for m in catalog:
        model=m['id']
        capabilities=m.get('architecture',{})
        if vision:
            if model!='particle-ai/particle-1:free':continue
            if not re.fullmatch(r'[\w.-]+/[\w.-]+:free',model):continue
            if 'image' not in capabilities.get('input_modalities',[]):continue
            if 'text' not in capabilities.get('output_modalities',[]):continue
        elif model!='openrouter/free':continue
        if not zero(m['pricing'],vision):continue
        rule=dict(max_price=dict(prompt=0,completion=0,request=0),allow_fallbacks=False)
        if vision:
            endpoints=c.call('/api/v1/models/'+model+'/endpoints',cloud=True)['data']['endpoints']
            provider=next((e.get('tag') for e in endpoints if e.get('tag')=='particle-ai/fp8' and e.get('status')==0 and zero(e['pricing'],True) and e.get('tag')),None)
            if not provider:continue
            rule.update(only=[provider],data_collection='deny')
        return model,rule
    raise ValueError('No verified free route')

def describe(make_jpeg,opts):
    if opts.get('vision') is not True or opts.get('model')!='free':
        return None
    if not c.vault.exists() or time.time()<c.blocked:return None
    try:
        model,rule=route(True)
        c.quota()
        image=make_jpeg()
        if not image.startswith(b'\xff\xd8') or len(image)>250000:raise ValueError()
        payload=[dict(type='text',text='Describe visible objects in Ukrainian. No speculation. JSON only: {"objects":["..."]}'),
                 dict(type='image_url',image_url={'url':'data:image/jpeg;base64,'+base64.b64encode(image).decode()})]
        body=dict(model=model,provider=rule,max_tokens=128,messages=[dict(role='user',content=payload)])
        result=c.call('/api/v1/chat/completions',body,True,True)
        if result['model']!=model:raise ValueError()
        tags=json.loads(result['choices'][0]['message']['content'])['objects']
        if not isinstance(tags,list) or not 1<=len(tags)<=10 or not all(type(x)==str and 0<len(x)<=50 for x in tags):raise ValueError()
        return dict(model=model,objects=tags)
    except Exception:
        c.blocked=time.time()+3600
        return None

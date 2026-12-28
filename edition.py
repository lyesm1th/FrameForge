"""Publication preparation only. No network calls."""
from datetime import datetime,timedelta,timezone
import re

def calendar(rows):
    lines=['BEGIN:VCALENDAR','VERSION:2.0','PRODID:-//FrameForge//Studio//UK','CALSCALE:GREGORIAN']
    for row in rows:
        if not row.get('approved') or not row.get('date'):continue
        start=datetime.fromisoformat(row['date'])
        label=re.sub(r'[^\w .ĄĘŚŁŻŹĆŃÓ-]',' ',row.get('brand','Studio'))[:26]
        lines.extend(['BEGIN:VEVENT','UID:'+row['id']+'@frameforge.invalid',
                      'DTSTAMP:'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ'),
                      'DTSTART:'+start.strftime('%Y%m%dT%H%M%S'),
                      'DTEND:'+(start+timedelta(minutes=15)).strftime('%Y%m%dT%H%M%S'),
                      'SUMMARY:'+label+' · v'+str(row.get('version',1)),
                      'DESCRIPTION:FrameForge '+row['id'],'END:VEVENT'])
    return ('\r\n'.join(lines+['END:VCALENDAR',''])).encode('utf8')

def outline(plan):
    lines=[plan['goal']+' · '+str(plan.get('beat','—'))+' с орієнтир темпу']
    t=0
    for i,(src,a,b,text) in enumerate(plan['clips']):
        role='Вступ' if not i else 'Завершення' if i==len(plan['clips'])-1 else 'Деталі'
        lines.append(f'{t:.1f}–{t+b-a:.1f} с · {role} · {text or "Відеоряд без розпізнаної мови"}')
        t+=b-a
    for mark in plan.get('graphics',[]):lines.append(f"Графіка {mark['start']:.1f}–{mark['end']:.1f} с · {mark['kind']}")
    for item in plan.get('overlays',[]):
        lines.append(f"Вставка {item['at']:.1f} с · {item['duration']:.1f} с · {item['edit']} · голос основного запису")
    if plan.get('visual_montage'):lines.append('Візуальний монтаж · усі придатні джерела · без випадкових титрів')
    bp=plan.get('beat_plan')
    if bp:
        lines.append(f"Завантажена аудіодоріжка · {bp['start']:.2f}–{bp['end']:.2f} с · {bp['bpm'] or 'BPM не визначено'} · {bp['mode']}")
        if bp.get('source') or bp.get('platforms'):lines.append('Походження/дозволені платформи (вказано власником, не автоматично перевірено): '+bp.get('source','')+' · '+', '.join(bp.get('platforms',[])))
        for cut in bp['cuts']:lines.append(f"Склейка {cut['seconds']:.2f} с · {'у ритм' if cut['aligned'] else 'збережено природну межу'}")
        for freeze in bp['freezes']:lines.append(f"Стоп-кадр {freeze['at']:.2f} с · {(freeze['last']-freeze['first']+1)/30:.2f} с")
    elif plan.get('music_mode'):lines.append('Звук · оригінальний локально синтезований інструментальний супровід')
    if 'material' in plan:
        lines.append('\nАНАЛІЗ ДЖЕРЕЛ · візуальні описи не є заводськими характеристиками')
        used=set(plan.get('selected_sources',[]))
        for s in plan['material'].get('sources',[]):
            lines.append(f"Файл {s['source']+1} · {s['duration']} с · {s['scenes']} сцен · якість {s['mean_quality']} · {'використано' if s['source'] in used else 'не відібрано у фінальний хронометраж'} · {s['vision']}")
            if s['description']:lines.append(s['description'])
        ref=plan['material'].get('reference')
        if ref:lines.append(f"Стиль-референс · {ref['layout']} · {', '.join(ref['palette'])} · {ref['method']} · акцент {ref.get('accent_applied','профіль бренду')} · не включений у відео")
        for s in plan.get('auto_story',[]):
            lines.append(f"{s['start']:.1f}–{s['end']:.1f} с · файл {s['source']+1} · {s['role']} · {s['transition']} · ефект {s['effect']} · {s['reason']}")
    return '\n'.join(lines)

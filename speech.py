"""Local display normalization. Raw Whisper output stays in the source cache."""
import re
import unicodedata

def key(text):
    return unicodedata.normalize('NFC',text).casefold().strip(".,!?;:«»()\"")

def normalize(words,language='uk'):
    result=[]
    corrections=[]
    def log(a,old,new):
        if old!=new:corrections.append(dict(at=a,original=old,replacement=new))
    for start,end,text in words:
        a,b=round(start,3),round(end,3)
        text=text.strip()
        if not text or b<=a:continue
        if result:a=max(a,result[-1][1])
        if a>=b:
            if result:result[-1][2]+=' '+text
            continue
        if language!='uk':
            result.append([a,b,text])
            continue
        original=text
        if re.fullmatch(r'(?i)wi[sś]niowski[.,;:!?]?',text):
            text=re.sub(r'(?i)^wi[sś]niowski','WIŚNIOWSKI',text)
        text=re.sub(r'(?i)^[cс]r[mм](?=$|[.,;:!?-])','CRM',text)
        text=re.sub(r'(?i)^приоритеті(?=$|[.,;:!?])','пріоритеті',text)
        log(a,original,text)
        if result and 0<=a-result[-1][1]<=.12:
            prev=result[-1]
            pair=prev[2]+' '+text
            combined=None
            if key(prev[2])=='польські' and key(text)=='брами' and prev[2].casefold()=='польські':
                prev[2]='Польські'
                text=re.sub(r'(?i)брами','Брами',text)
                log(prev[0],pair,prev[2]+' '+text)
            elif prev[2]=='CRM' and re.fullmatch(r'-?систем(а|и|і|у|ою|ах|ами)[.,;:!?]?',text):
                combined='CRM-'+text.lstrip('-')
            elif prev[2].casefold()=='за' and re.fullmatch(r'бчастин(и|у|ою|ах|ами)?[.,;:!?]?',text):
                combined=prev[2]+'п'+text[1:]
            elif prev[2].casefold()=='за' and key(text)=='здалегідь':
                combined=prev[2]+text
            elif text.startswith(("'","’","ʼ")) and prev[2][-1].isalpha():
                combined=prev[2]+text
            elif re.fullmatch(r'[.,!?;:]|%',text):
                combined=prev[2]+text
            if combined:
                log(prev[0],pair,combined)
                prev[1:]=[b,combined]
                continue
        result.append([a,b,text])
    return result,corrections

def readable(cues):
    """Merge flashes with a neighbor only within 120 ms. Never bridge a long pause."""
    output=[]
    for group in cues:
        items=[]
        for start,end,word in group:
            if items and start-items[-1][1]<=.12 and (end-start<.10 or items[-1][1]-items[-1][0]<.10):
                prev=items.pop()
                items.append((prev[0],end,prev[2]+' '+word))
            else:items.append((start,end,word))
        for i in range(len(items)-1):
            a,b,t=items[i]
            nxt=items[i+1][0]
            if 0<nxt-b<=.12:items[i]=(a,nxt,t)
        if items:output.append(items)
    return output

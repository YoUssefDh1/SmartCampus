"""Generate A2 v2 offline. No network, training or model calls."""
import json
import random
import re
from pathlib import Path
import csv

ROOT = Path(__file__).resolve().parents[1] / "data"
BASE = ROOT / "translator_eval"
OUT = BASE / "a2_v2"
PROGRAMS = [
    ("Génie Civil", "IIT"), ("Génie Mécanique", "IIT"),
    ("Génie Industriel", "IIT"), ("Génie des Procédés", "IIT"),
    ("Big Data et Analyse de données", "IIT"), ("MBA", "ISB"),
    ("Master Digital Marketing", "ISB"), ("Master Droit des affaires", "ISB"),
    ("Bachelor in Business Intelligence", "ISB"), ("Licence en Sciences infirmières", "2I2S"),
]
courses = PROGRAMS + [("Architecture", "ISA"), ("Réseaux et Cybersécurité", "IIT")]
names = [f"{p} ({s})" for p, s in courses]
# Independently worded follow-ups for held-out families.
follow = {
    "debouches": "Une fois diplômé, je pourrai travailler dans quoi ?",
    "credits_transfert": "Les crédits que j’ai déjà validés ailleurs, je peux les transférer ?",
    "handicap": "Est-ce que les étudiants en situation de handicap ont droit à des adaptations ? Lesquelles ?",
    "jury": "Qui fait partie du jury quand on soutient ?",
    "double": "نجم نتحصّل منها على زوز ديبلومات مع بعضهم؟",
    "soir": "ena ma najem na7dher ken ba3d 18h, possible ?",
    "dossier_tardif": "فاتني آخر أجل، مازال ينجموا يشوفوا مطلبي؟",
    "absence_bac": "Mazelt nestanna résultat bac, najem npostuli men taw ?",
    "stage_etranger": "Do internships have to be local or can I go abroad?",
    "gel": "كان نحب نوقّف عام واحد ونرجع نكمّل، نجم؟",
    "oral": "Can I present my final project online instead of going in person?",
}
def normalize(text):
    return re.sub(r"[^\w]+", " ", text.casefold()).strip()


def forms(rng, name, other, intent, parts, j):
    tn, ar, en, mix = parts
    pick = rng.choice
    if j % 3 == 0:
        for a,b in [('najjem','njm'),('najem','njm'),('kifeh','kifh'),('famma','fama'),
                    ('9adech','9dh'),('bech','bch'),('dossier','dossié'),('diplome','diplom')]:
            ar = ar.replace(a,b)
    yield 'tn', pick([f'{tn} في {name}؟',f'بالله بالنسبة لـ {name}، {tn}؟',
        f'نخمّم في {name}. {tn}؟',f'{name}، {tn}؟',f'ناوي نقدّم لـ {name} وحبيت نعرف، {tn}؟']), []
    yield 'arabizi', pick([f'{ar} fi {name} ?', f'slm, {name}: {ar}?', f'bellehi {ar} fel {name}',
        f'{name} — {ar} ?',f'ena interessé b {name}. {ar}',f'n7eb nes2el 3la {name}, {ar} ?']), []
    yield 'en', pick([f'For {name}, {en[0].lower()+en[1:]}?', f'{name}: {en}?',
        f"I’m considering {name}. {en}?", f"{en}? I’m asking about {name}.",
        f"I’m looking into {name}. {en}?",f"{en}? The program is {name}."]), []
    yield 'mix', pick([f'Pour {name}, {mix} ?', f'{mix} في {name}؟',
        f'nheb nes2el 3la {name}. {mix} ?', f'{name} : {mix} ?',f'عندي سؤال على {name}. {mix}؟']), []
    user, assistant = 'user', 'assistant'
    turns = [
        [(user,f'Je me renseigne sur {name}.')],
        [(user,f'nheb na9ra {name}'),(assistant,'Que voulez-vous savoir sur cette formation ?')],
        [(user,f'بين {other} و{name} نحب نسأل على الثاني.')],
        [(user,f'Je préfère {name} à {other}. Ma question concerne mon premier choix.')],
        [(user,f'Je pensais à {other}.'),(assistant,'Vous confirmez ce choix ?'),(user,f'لا، بدلّت رايي. نحب {name}.')],
        [(user,f'{other} walla {name} ?'),(assistant,'Laquelle souhaitez-vous examiner ?'),(user,'ethenya')],
        [(user,f'What about {name} and {other}?'),(assistant,'Which one should we discuss?'),(user,'The first one please.')],
        [(user,f'كنت نخمم في {other} أما توّا نسأل على {name}.')],
    ]
    history = [dict(role=r,content=t) for r,t in turns[(j+sum(map(ord,intent)))%len(turns)]]
    query = follow[intent] if intent in follow and j==0 else [ar+' ?',tn+'؟',mix+' ?',en+'?'][j%4]
    yield 'followup',query,history


def generate():
    pilot = json.loads((BASE/'pilot.json').read_text(encoding='utf8'))
    inputs = {normalize(x['message']):'pilot' for x in pilot}
    families, targets, identifiers, pairs = {}, {}, set(), set()
    banks = [l.split('|') for l in (BASE/'intents.psv').read_text(encoding='utf8').splitlines()]
    social = [l.split('|') for l in (BASE/'social.psv').read_text(encoding='utf-8-sig').splitlines()]
    outputs = {}
    sample = []
    for split, count, size in [('train',12,3600),('validation',9,450),('test',10,600)]:
        rows = []
        for i, (_,src,intent,ref,*parts) in enumerate(x for x in banks if x[0]==split):
            if intent in families or len(parts)!=4:
                raise ValueError(intent)
            families[intent]=split
            rng=random.Random(intent)
            for j in range(count):
                pos=(j+i)%len(names)
                name=names[pos]
                other=rng.choice([s for s in names if s!=name])
                # Vary dates and hours jointly in the question and its reference.
                slot = {"capacite": ("2027", str(2026+j%4)),
                        "inscrits": ("2025", str(2022+j%4)),
                        "soir": ("18", str(18+j%3))}.get(intent)
                question=ref[0].lower()+ref[1:]
                if slot:
                    question=question.replace(*slot)
                target=rng.choice([f'Pour la formation {name}, {question} ?',
                    f'Concernant la formation {name}, {question} ?',
                    f'Dans le cadre de la formation {name}, {question} ?',
                    f'Au sujet du cursus {name}, {question} ?'])
                for lang,msg,hist in forms(rng,name,other,intent,parts,j):
                    if slot:
                        msg=msg.replace(*slot)
                        if slot[1] not in msg or slot[1] not in target:
                            raise ValueError(msg)
                    if name not in (msg+str(hist)) or other in target:
                        raise ValueError(msg)
                    rows.append(dict(id=f'{intent}-{pos:02}-{lang}',family=intent,language=lang,
                        inspiration=src,history=hist,input=msg,output=target,synthetic=True))
        for j,msg in enumerate(m for group,*items in social if group==split for m in items):
            rows.append(dict(id=f'none-{split}-{j:03}',family='social',language='social',
                    inspiration='original',history=[],input=msg,output='NONE',synthetic=True))
        if len(rows)!=size:
            raise ValueError((split,len(rows)))
        random.Random(42).shuffle(rows)
        sampled={}
        for row in rows:
            msg=normalize(row['input'])
            pair=(normalize(str(row['history'])),msg)
            target=row['output']
            if (pair in pairs or row['id'] in identifiers or inputs.setdefault(msg,split)!=split
                or len(target)>300 or (target!='NONE' and (not target.endswith('?')
                or targets.setdefault(normalize(target),split)!=split))):
                raise ValueError(row)
            pairs.add(pair)
            identifiers.add(row['id'])
            kind=row['language']
            if sampled.get(kind,0)<5:
                sample.append([split,row['id'],' / '.join(t['content'] for t in row['history']),
                               row['input'],target,'','',''])
                sampled[kind]=sampled.get(kind,0)+1
        outputs[split]=rows
    OUT.mkdir(exist_ok=True)
    for split,rows in outputs.items():
        (OUT/f'{split}.jsonl').write_text(''.join(json.dumps(x,ensure_ascii=False)+'\n' for x in rows),encoding='utf8')
        print(split,len(rows))
    with (OUT/'revision.csv').open('w',encoding='utf-8-sig',newline='') as f:
        writer=csv.writer(f,delimiter=';')
        writer.writerow(['lot','id','historique','message','référence','sens /2','naturel /2','correction'])
        writer.writerows(sample)


if __name__=='__main__':
    generate()

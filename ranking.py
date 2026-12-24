"""Position-preserving scoring. A wrong choice never cancels a hit elsewhere."""
import json

def slots(values, allowed):
    if type(values)!=list:
        return []
    return [v if type(v)==int and v in allowed else None for v in values[:3]]

def parse(content,row):
    def unique(pairs):
        if len(dict(pairs))!=len(pairs):
            raise ValueError('duplicate key')
        return dict(pairs)
    try:
        obj=json.loads(content,object_pairs_hook=unique)
        if type(obj)!=dict or set(obj)!={'anchor_steps'}:
            raise ValueError('invalid schema')
    except (ValueError,TypeError):
        return dict(id=row['id'],anchor_steps=[]), 'invalid_json'
    valid={m['step'] for m in row['messages'] if m['role']=='assistant'}
    a=obj['anchor_steps']
    choices=slots(a,valid)
    status='ok' if len(choices)==3 and len(a)==3 and None not in choices and len(set(choices))==3 else 'invalid_steps'
    return dict(id=row['id'],anchor_steps=choices),status

def parse_one(content,row):
    def unique(pairs):
        if len(dict(pairs))!=len(pairs):
            raise ValueError('duplicate key')
        return dict(pairs)
    try:
        obj=json.loads(content,object_pairs_hook=unique)
        if type(obj)!=dict or set(obj)!={'anchor_step'}:
            raise ValueError('invalid schema')
    except (ValueError,TypeError):
        return dict(id=row['id'],anchor_step=None),'invalid_json'
    v=obj['anchor_step']
    allowed={m['step'] for m in row['messages'] if m['role']=='assistant'}
    valid=type(v)==int and v in allowed
    return dict(id=row['id'],anchor_step=v if type(v)==int and -9999<=v<=9999 else None),'ok' if valid else 'invalid_step'

def score_pair(single, choices, anchors):
    top1=int(single in anchors)
    top3=int(any(v in anchors for v in choices[:3]))
    return top1,top3

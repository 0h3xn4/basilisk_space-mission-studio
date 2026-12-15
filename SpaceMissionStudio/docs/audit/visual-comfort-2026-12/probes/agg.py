import json,sys,collections
d=sys.argv[1]; kinds=sys.argv[2].split(',') if len(sys.argv)>2 else None
r=json.load(open(d+'/report.json'))
g=collections.defaultdict(list)
for s in r['shots']:
    for i in s['issues']:
        if kinds and i['kind'] not in kinds: continue
        g[(i['kind'],i['text'][:90],i['path'][:110])].append((s['file'][:3],i['need'],i['have'],i['rect']))
for k,v in sorted(g.items()):
    print(len(v), k[0], repr(k[1]), '|', k[2], '|', v[0])

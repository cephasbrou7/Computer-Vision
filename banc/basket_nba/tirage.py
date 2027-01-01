"""Tirage fait avant de regarder une vidéo : 12 matchs et 6 de réserve parmi les 255, puis un ordre des extraits dans chaque match."""
import json,random,collections
d=sorted({x['video'] for x in json.load(open('cap.json'))});M=collections.defaultdict(list)
for v in d:M[v[:10]].append(v[:-4])
r=random.Random(20270101);J=r.sample(sorted(M),18)
json.dump({'matchs':J[:12],'reserve':J[12:],'ordre':{j:r.sample(M[j],len(M[j])) for j in J}},open('tirage.json','w'),indent=1)
print(J);open('motifs.txt','w').write(''.join(f'cap_train_video/{j}_*.mp4\n' for j in J))

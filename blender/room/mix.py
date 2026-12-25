"""mix.py name [moods...] : mixes cache/name_{window,sun,lamp}.exr with weather.js weights -> shots/room/<name>_<mood>.png"""
import sys, re, os; from tone import *
H=os.path.dirname(os.path.abspath(__file__)); js=open(H+'/../../src/shared/weather.js').read(); W={}
for m in re.finditer(r"(\w+):\s*\{ label.*?light: \{ sun: \[(.*?)\], window: \[(.*?)\], lamp: \[(.*?)\] \}, exposure: ([\d.]+)",js,re.S): W[m[1]]=[np.array([float(v) for v in m[i].split(',')]) for i in (2,3,4)]+[float(m[5])]
if __name__=='__main__':
    n=sys.argv[1]; c={k:load(f'{H}/cache/{n}_{k}.exr') for k in ('sun','window','lamp')}
    for md in sys.argv[2:] or W: s,w,l,e=W[md]; out(c['sun']*s+c['window']*w+c['lamp']*l,f'{H}/../../shots/room/{n}_{md}.png',e)

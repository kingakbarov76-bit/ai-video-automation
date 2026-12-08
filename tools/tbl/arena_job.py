import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gen
name, mach, seed, hues, title, yt, hook = sys.argv[1], sys.argv[2], int(sys.argv[3]), [int(x) for x in sys.argv[4].split(',')], sys.argv[5], sys.argv[6], sys.argv[7]
om = {'clock': 0.85, 'katana': 1.0, 'claws': 0.9, 'fan': 0.9}.get(mach, 0.9)
p = dict(machine=mach, seed=seed, r=8.5, cap=2300, tmax=45.0, pre=0.0, om=om, cd=0.45, wave=1.3, post=45, burst=True, n0=2, hues=hues, title=title, tsize=78, yt=yt, hook=hook)
gen.MECH['arena'](name, p)
print('RESULT', name)

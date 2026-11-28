import sys, json
import gen
V = []
# (mechanic, params) ; interleaved later
grow = [
 dict(title="How big can it get?", sub="every bounce makes the ball bigger", yt="How Big Can This Ball Get? Every Bounce Grows It", hook="Every bounce makes the ball bigger. How big can it get?", r0=20.0, vx=260.0, g=1800.0, grow=1.12, h0=0),
 dict(title="Will it fill the circle?", sub="it grows a little with every hit", yt="Will This Ball Fill The Whole Circle?", hook="The ball grows with every hit. Will it fill the circle?", r0=20.0, vx=-300.0, g=1500.0, grow=1.12, h0=60),
 dict(title="Watch it grow", sub="bounce after bounce", yt="Watch This Ball Grow With Every Bounce", hook="Bounce after bounce, the ball keeps growing.", r0=24.0, vx=180.0, g=2100.0, grow=1.12, h0=110),
 dict(title="How big can it get?", sub="a tiny ball, a huge ending", yt="Tiny Ball, Huge Ending: Satisfying Growth Simulation", hook="A tiny ball with a huge ending.", r0=20.0, vx=340.0, g=1300.0, grow=1.12, h0=140),
 dict(title="Can it get stuck?", sub="every bounce makes the ball bigger", yt="Can This Growing Ball Get Stuck?", hook="The ball grows with every bounce. Can it get stuck?", r0=18.0, vx=-220.0, g=1900.0, grow=1.12, h0=30),
 dict(title="Bounce = bigger", sub="how many bounces until it is full?", yt="How Many Bounces Until The Circle Is Full?", hook="How many bounces until the circle is full?", r0=22.0, vx=300.0, g=1700.0, grow=1.12, h0=90),
 dict(title="Growing ball", sub="satisfying and a little scary", yt="Satisfying Growing Ball Simulation", hook="Satisfying, and a little scary.", r0=20.0, vx=-260.0, g=1600.0, grow=1.12, h0=160),
]
escape = [
 dict(title="Which color escapes last?", sub="the gap keeps spinning", yt="Which Color Escapes Last? Pick One", hook="Pick a color. Which one escapes last?", teams=4, per=4, speed=720.0, omega=1.1, gap=0.7, seed=1),
 dict(title="Pick a color", sub="the last ball wins", yt="Pick A Color: The Last Ball Wins", hook="Pick a color. The last ball in the ring wins.", teams=3, per=5, speed=720.0, omega=1.3, gap=0.65, seed=2),
 dict(title="Who escapes last?", sub="4 colors, 1 winner", yt="4 Colors, 1 Winner: Who Escapes Last?", hook="4 colors, 1 winner. Who escapes last?", teams=4, per=4, speed=720.0, omega=-1.0, gap=0.7, seed=3),
 dict(title="Last color standing", sub="the gap keeps spinning", yt="Last Color Standing: Satisfying Escape Simulation", hook="The gap keeps spinning. Last color standing wins.", teams=5, per=3, speed=720.0, omega=1.5, gap=0.7, seed=4),
 dict(title="Which team wins?", sub="the last ball decides", yt="Which Team Wins? The Last Ball Decides", hook="Which team wins? The last ball decides.", teams=3, per=5, speed=720.0, omega=-1.2, gap=0.7, seed=5),
 dict(title="Can you guess the winner?", sub="the gap keeps spinning", yt="Can You Guess The Winner? Spinning Gap Simulation", hook="Can you guess the winner before the end?", teams=4, per=4, speed=720.0, omega=1.0, gap=0.75, seed=6),
 dict(title="Escape the ring", sub="pick a color and watch", yt="Escape The Ring: Pick A Color And Watch", hook="Pick a color and watch it escape.", teams=4, per=4, speed=720.0, omega=-1.4, gap=0.7, seed=7),
]
plinko = [
 dict(title="Which bucket wins?", sub="250 balls, 7 buckets", yt="Which Bucket Wins? 250 Balls Plinko", hook="250 balls, 7 buckets. Which bucket wins?", total=220, nb=7, step=84, rate=2, h0=100, seed=1),
 dict(title="Pick a bucket", sub="200 balls, 5 buckets", yt="Pick A Bucket: Satisfying Plinko Simulation", hook="Pick a bucket and watch 200 balls fall.", total=200, nb=5, step=90, rate=2, h0=20, seed=2),
 dict(title="Where will they land?", sub="300 balls, 9 buckets", yt="Where Will 300 Balls Land? 9 Buckets", hook="300 balls, 9 buckets. Where will they land?", total=240, nb=9, step=84, rate=2, h0=60, seed=3),
 dict(title="Which bucket wins?", sub="200 balls, 6 buckets", yt="Which Of The 6 Buckets Wins?", hook="200 balls, 6 buckets. Which one wins?", total=200, nb=6, step=76, rate=2, h0=140, seed=4),
 dict(title="Pick a bucket", sub="300 balls, 7 buckets", yt="300 Balls, 7 Buckets: Pick Your Winner", hook="Pick your winner before the balls land.", total=240, nb=7, step=90, rate=2, h0=0, seed=5),
 dict(title="Where will they land?", sub="250 balls, 8 buckets", yt="Satisfying Plinko: 250 Balls, 8 Buckets", hook="Satisfying plinko with 250 balls.", total=220, nb=8, step=84, rate=2, h0=90, seed=6),
 dict(title="Which bucket wins?", sub="180 balls, 5 buckets", yt="Plinko Simulation: Which Bucket Wins?", hook="180 balls, 5 buckets. Which one wins?", total=180, nb=5, step=76, rate=2, h0=120, seed=7),
]
pend = [
 dict(title="Pendulum wave", sub="chaos becomes order", yt="Pendulum Wave: Watch Chaos Become Order", hook="Watch the chaos turn into order.", n=15, cycle=16.0, k0=13, h0=0),
 dict(title="Can you hear the pattern?", sub="every swing plays a note", yt="Pendulum Wave That Plays Music", hook="Every swing plays a note. Can you hear the pattern?", n=15, cycle=16.0, k0=13, h0=60),
 dict(title="Chaos to order", sub="wait for the end", yt="Chaos To Order: Satisfying Pendulum Wave", hook="Wait for the end.", n=15, cycle=16.0, k0=13, h0=100),
 dict(title="Pendulum wave", sub="watch until they align", yt="Watch Until They Align: Pendulum Wave", hook="Watch until they all align again.", n=15, cycle=16.0, k0=13, h0=140),
 dict(title="Hypnotic waves", sub="wait for the end", yt="Hypnotic Pendulum Waves", hook="Hypnotic waves, with a perfect ending.", n=15, cycle=16.0, k0=13, h0=30),
 dict(title="Can you hear the pattern?", sub="every swing plays a note", yt="Pendulum Music: Can You Hear The Pattern?", hook="Can you hear the pattern?", n=15, cycle=16.0, k0=13, h0=90),
 dict(title="Chaos to order", sub="wait for the end", yt="Satisfying Pendulum Wave: Chaos To Order", hook="Satisfying chaos with a perfect ending.", n=15, cycle=16.0, k0=13, h0=160),
]
order = []
for i in range(7):
    order += [("grow", grow[i]), ("escape", escape[i]), ("plinko", plinko[i]), ("pendulum", pend[i])]
if __name__ == '__main__':
    a = sys.argv[1:]
    sel = range(len(order)) if not a else [int(x) for x in a]
    for idx in sel:
        mech, p = order[idx]
        gen.MECH[mech](f"{idx + 1:03d}", p)
